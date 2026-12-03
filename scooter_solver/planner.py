"""First-improvement hill climbing for allocation, with explicit road routes."""

from collections import Counter, deque
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import combinations

from .model import Case
from .routing import EPS, Path, Router
from .validation import PlanError, validate_solution

DEFAULT_IMPROVE_BUDGET = 160


class StockShortage(ValueError):
    """Total stock cannot meet the targets."""


class SearchFailed(ValueError):
    """The bounded search did not construct a complete plan."""


@dataclass(frozen=True)
class Transfer:
    source: str
    destination: str
    quantity: int


@dataclass(frozen=True)
class ScheduledTransfer:
    transfer: Transfer
    pickup: Path
    drop: Path

    @property
    def km(self):
        return self.pickup.km + self.drop.km


def serialize(schedule: dict[str, list[ScheduledTransfer]]) -> dict:
    routes = []
    for truck_id in sorted(schedule):
        jobs = schedule[truck_id]
        if not jobs:
            continue
        stops = []
        for job in jobs:
            move = job.transfer
            stops.extend((
                {"station_id": move.source, "pickup": move.quantity,
                 "edge_ids": list(job.pickup.edge_ids)},
                {"station_id": move.destination, "drop": move.quantity,
                 "edge_ids": list(job.drop.edge_ids)},
            ))
        routes.append({"truck_id": truck_id, "stops": stops})
    return {"routes": routes}


def _position(case, tid, jobs):
    if jobs:
        last = jobs[-1]
        return case.stations[last.transfer.destination].node, last.drop.arrival
    return case.trucks[tid].start, 0.0


def _greedy(case, surplus, deficit, paths_from, strategy):
    schedule = {tid: [] for tid in sorted(case.trucks)}
    while deficit:
        options = []
        for tid, jobs in schedule.items():
            node, minute = _position(case, tid, jobs)
            reachable = paths_from(node, minute)
            for source in surplus:
                source_node = case.stations[source].node
                pickup = reachable.path_to(source_node)
                if pickup is None or pickup.arrival > case.deadline + EPS:
                    continue
                onward = paths_from(source_node, pickup.arrival)
                for destination in deficit:
                    drop = onward.path_to(case.stations[destination].node)
                    if drop is None or drop.arrival > case.deadline + EPS:
                        continue
                    quantity = min(surplus[source], deficit[destination], case.trucks[tid].capacity)
                    options.append((tid, ScheduledTransfer(Transfer(source, destination, quantity), pickup, drop)))

        if not options:
            return None

        # On retries, prioritize a constrained receiver or try different mileage/volume tradeoffs.
        arrivals = Counter(job.transfer.destination for _, job in options) if strategy == "scarcity" else None

        def rank(option):
            tid, job = option
            move = job.transfer
            common = (job.drop.arrival, job.km, tid, move.source, move.destination)
            if strategy == "scarcity":
                return (arrivals[move.destination], *common)
            if strategy == "distance":
                return (job.km, *common)
            if strategy == "volume":
                return (-move.quantity, *common)
            return common

        tid, job = min(options, key=rank)
        move = job.transfer
        schedule[tid].append(job)
        surplus[move.source] -= move.quantity
        deficit[move.destination] -= move.quantity
        if not surplus[move.source]:
            del surplus[move.source]
        if not deficit[move.destination]:
            del deficit[move.destination]
    return schedule


def _baseline(case, router):
    surplus = {}
    deficit = {}
    for sid in sorted(case.stations):
        station = case.stations[sid]
        balance = station.available - station.target
        if balance > 0:
            surplus[sid] = balance
        elif balance < 0:
            deficit[sid] = -balance
    shortage = sum(deficit.values()) - sum(surplus.values())
    if shortage > 0:
        raise StockShortage(f"{shortage} more scooters are needed to meet all targets")

    @lru_cache(maxsize=256)
    def paths_from(node, minute):
        # This cache is local to one solve with a fixed closure schedule.
        return router.paths_from(node, minute, case.closures)

    for strategy in ("earliest", "scarcity", "distance", "volume"):
        schedule = _greedy(case, surplus.copy(), deficit.copy(), paths_from, strategy)
        if schedule is not None:
            return schedule
    raise SearchFailed("no complete plan found within the greedy search attempts")


def _retime(case, router, tid, prefix, moves, *, first_pickup=None, first_drop=None):
    jobs = prefix.copy()
    node, minute = _position(case, tid, jobs)
    for move in moves:
        if move.quantity > case.trucks[tid].capacity:
            return None
        source = case.stations[move.source].node
        target = case.stations[move.destination].node
        pickup = first_pickup or router.find_path(node, source, minute, case.closures)
        if pickup is None or pickup.arrival > case.deadline + EPS:
            return None
        drop = first_drop or router.find_path(source, target, pickup.arrival, case.closures)
        if drop is None or drop.arrival > case.deadline + EPS:
            return None
        jobs.append(ScheduledTransfer(move, pickup, drop))
        node, minute = target, drop.arrival
        first_pickup = first_drop = None
    return jobs


def _reorders(orders):
    for tid, moves in orders.items():
        for left, right in combinations(range(len(moves)), 2):
            reordered = moves.copy()
            reordered[left], reordered[right] = reordered[right], reordered[left]
            yield {tid: reordered}


def _relocations(orders):
    for source, moves in orders.items():
        for target, receiving in orders.items():
            if source == target:
                continue
            for index, move in enumerate(moves):
                for position in range(len(receiving) + 1):
                    yield {
                        source: moves[:index] + moves[index + 1:],
                        target: receiving[:position] + [move] + receiving[position:],
                    }


def _exchanges(orders):
    for left, right in combinations(orders, 2):
        first, second = orders[left], orders[right]
        if max(len(first), len(second)) > 1:
            yield {left: second, right: first}
        for i, a in enumerate(first):
            for j, b in enumerate(second):
                yield {
                    left: first[:i] + [b] + first[i + 1:],
                    right: second[:j] + [a] + second[j + 1:],
                }


def _destination_swaps(orders):
    transfers = [(tid, index, move) for tid, moves in orders.items() for index, move in enumerate(moves)]
    for (left, i, a), (right, j, b) in combinations(transfers, 2):
        # Equal quantities preserve both station totals and the load of each van.
        if a.quantity != b.quantity or a.source == b.source or a.destination == b.destination:
            continue
        change = {left: orders[left].copy()}
        if right != left:
            change[right] = orders[right].copy()
        change[left][i] = replace(a, destination=b.destination)
        change[right][j] = replace(b, destination=a.destination)
        yield change


def _changed_orders(case, router, schedule, changes):
    for change in changes:
        candidate = schedule.copy()
        for tid, moves in change.items():
            old = schedule[tid]
            first = next(
                (i for i, (job, move) in enumerate(zip(old, moves)) if job.transfer != move),
                min(len(old), len(moves)),
            )
            jobs = _retime(case, router, tid, old[:first], moves[first:])
            if jobs is None:
                yield None
                break
            candidate[tid] = jobs
        else:
            yield candidate


def _shorter_legs(case, router, schedule, orders):
    for tid, jobs in schedule.items():
        for index, job in enumerate(jobs):
            prefix = jobs[:index]
            node, minute = _position(case, tid, prefix)
            source = case.stations[job.transfer.source].node
            target = case.stations[job.transfer.destination].node
            legs = (
                (node, source, minute, job.pickup),
                (source, target, job.pickup.arrival, job.drop),
            )
            for leg_index, (start, goal, depart, current) in enumerate(legs):
                if not current.edge_ids:
                    continue
                path = router.distance_candidate(start, goal, depart, case.closures)
                if path is None or path.km >= current.km:
                    yield None
                    continue
                pickup, drop = (path, None) if leg_index == 0 else (job.pickup, path)
                rebuilt = _retime(
                    case, router, tid, prefix, orders[tid][index:],
                    first_pickup=pickup, first_drop=drop,
                )
                if rebuilt is None:
                    yield None
                else:
                    yield {**schedule, tid: rebuilt}


def _neighbors(case, router, schedule):
    orders = {tid: [job.transfer for job in jobs] for tid, jobs in schedule.items()}
    streams = deque(
        _changed_orders(case, router, schedule, changes(orders))
        for changes in (_reorders, _relocations, _exchanges)
    )
    streams.append(_shorter_legs(case, router, schedule, orders))
    streams.append(_changed_orders(case, router, schedule, _destination_swaps(orders)))
    while streams:
        stream = streams.popleft()
        try:
            yield next(stream)
        except StopIteration:
            continue
        streams.append(stream)


def solve(case: Case, improve_budget: int = DEFAULT_IMPROVE_BUDGET) -> dict:
    """Seed a feasible schedule and hill-climb by mileage, then makespan."""
    if type(improve_budget) is not int or improve_budget < 0:
        raise ValueError("improve_budget must be a nonnegative integer")
    router = Router(case)
    schedule = _baseline(case, router)
    best = serialize(schedule)
    best_metrics = validate_solution(case, best)
    neighbors = _neighbors(case, router, schedule)

    for _ in range(improve_budget):
        try:
            candidate = next(neighbors)
        except StopIteration:
            break
        if candidate is None:
            continue
        solution = serialize(candidate)
        try:
            metrics = validate_solution(case, solution)
        except PlanError:
            continue
        if metrics < best_metrics:
            best, best_metrics = solution, metrics
            neighbors = _neighbors(case, router, candidate)
    return best
