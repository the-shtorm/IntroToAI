"""Greedy transfer assignment and explicit route construction."""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

from .model import Case
from .routing import EPS, Path, Router
from .validation import validate_solution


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


def _greedy(case, surplus, deficit, paths_from, strategy):
    schedule = {tid: [] for tid in sorted(case.trucks)}
    while deficit:
        options = []
        for tid, jobs in schedule.items():
            truck = case.trucks[tid]
            node, minute = truck.start, 0.0
            if jobs:
                last = jobs[-1]
                node = case.stations[last.transfer.destination].node
                minute = last.drop.arrival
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
                    quantity = min(surplus[source], deficit[destination], truck.capacity)
                    options.append((tid, ScheduledTransfer(Transfer(source, destination, quantity), pickup, drop)))

        if not options:
            return None

        # On retries, prioritize a constrained receiver or try different mileage/volume tradeoffs.
        arrivals = Counter(job.transfer.destination for _, job in options)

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


def solve(case: Case) -> dict:
    solution = serialize(_baseline(case, Router(case)))
    validate_solution(case, solution)
    return solution
