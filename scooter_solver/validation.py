"""Replay a complete explicit solution with benchmark v2 stop ordering."""

from dataclasses import dataclass

from .model import Case, count, identifier
from .routing import EPS, is_open


class PlanError(ValueError):
    """Invalid or incomplete solution."""


@dataclass(frozen=True, order=True)
class Metrics:
    distance_km: float
    makespan_minutes: float


def validate_solution(case: Case, solution: object) -> Metrics:
    try:
        return _replay(case, solution)
    except (ValueError, KeyError) as error:
        raise PlanError(str(error)) from error


def _replay(case, solution):
    if not isinstance(solution, dict) or set(solution) != {"routes"}:
        raise ValueError("solution must contain only routes")
    if not isinstance(solution["routes"], list):
        raise ValueError("routes must be a list")

    visits = []
    distances = dict.fromkeys(case.trucks, 0.0)
    arrivals = dict.fromkeys(case.trucks, 0.0)
    seen = set()
    for route in solution["routes"]:
        if not isinstance(route, dict) or set(route) != {"truck_id", "stops"}:
            raise ValueError("a route needs truck_id and stops only")
        tid = identifier(route["truck_id"], "truck_id")
        if tid not in case.trucks or tid in seen:
            raise ValueError(f"unknown or repeated truck {tid!r}")
        seen.add(tid)
        if not isinstance(route["stops"], list):
            raise ValueError("stops must be a list")
        node, minute = case.trucks[tid].start, 0.0
        for index, stop in enumerate(route["stops"]):
            if (not isinstance(stop, dict) or
                    set(stop) - {"station_id", "pickup", "drop", "edge_ids"}):
                raise ValueError("invalid stop fields")
            sid = identifier(stop["station_id"], "station_id")
            if sid not in case.stations:
                raise ValueError(f"unknown station {sid!r}")
            pickup = count(stop.get("pickup", 0), "pickup")
            drop = count(stop.get("drop", 0), "drop")
            if "edge_ids" not in stop or not isinstance(stop["edge_ids"], list):
                raise ValueError("every stop needs an explicit edge_ids list")
            for edge_id in stop["edge_ids"]:
                edge = case.edges.get(identifier(edge_id, "edge ID"))
                if edge is None or edge.source != node or not is_open(edge_id, minute, case.closures):
                    raise ValueError(f"{tid}: invalid or closed edge {edge_id} at minute {minute:g}")
                minute += edge.minutes
                if minute > case.deadline + EPS:
                    raise ValueError(f"{tid}: deadline exceeded")
                distances[tid] += edge.km
                node = edge.target
            if node != case.stations[sid].node:
                raise ValueError(f"{tid}: explicit path does not reach {sid}")
            visits.append((minute, tid, index, sid, pickup, drop))
        arrivals[tid] = minute

    stock = {sid: s.available for sid, s in case.stations.items()}
    loads = {tid: t.initial_load for tid, t in case.trucks.items()}
    # The evaluator queues travel by (minute, truck ID) and serves same-node stops in order.
    for _, tid, _, sid, pickup, drop in sorted(visits):
        if drop > loads[tid] or pickup > stock[sid] + drop:
            raise ValueError(f"{tid}: insufficient stock or load at {sid}")
        loads[tid] += pickup - drop
        if loads[tid] > case.trucks[tid].capacity:
            raise ValueError(f"{tid}: capacity exceeded")
        stock[sid] += drop - pickup

    if any(loads.values()):
        raise ValueError("all trucks must finish empty")
    if any(stock[sid] < s.target for sid, s in case.stations.items()):
        raise ValueError("unmet station targets")
    return Metrics(sum(distances.values(), 0.0), max(arrivals.values(), default=0.0))
