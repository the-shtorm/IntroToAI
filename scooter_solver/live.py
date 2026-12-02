"""Run the team router against road closures announced during a trip."""

from copy import deepcopy
from dataclasses import dataclass, field
from math import inf

from .model import number, parse_case
from .planner import solve
from .routing import EPS, Router, is_open


@dataclass
class Van:
    node: str
    stops: list[dict]
    load: int = 0
    path: list[str] = field(default_factory=list)
    leg: list[str] = field(default_factory=list)
    driven: list[dict] = field(default_factory=list)
    visits: list[dict] = field(default_factory=list)
    in_flight: dict | None = None
    error: str | None = None

    @property
    def pending(self):
        return self.stops[len(self.visits):]


class Simulation:
    def __init__(self, case_data: dict):
        if not isinstance(case_data, dict):
            raise ValueError("The case must be a JSON object.")
        self.case_data = deepcopy(case_data)
        self.case_data["events"] = []
        self.case = parse_case(self.case_data)
        self.router = Router(self.case)
        self.initial_plan = solve(self.case, improve_budget=0)
        self.reset()

    def reset(self):
        stops = {route["truck_id"]: route["stops"] for route in self.initial_plan["routes"]}
        self.vans = {
            tid: Van(truck.start, stops.get(tid, []))
            for tid, truck in sorted(self.case.trucks.items())
        }
        self.stock = {sid: station.available for sid, station in self.case.stations.items()}
        self.minute = 0.0
        self.closures = {}
        self.events = []
        self.trace = []
        self.reroutes = []
        self.started = False
        self.distance = 0.0

    def start(self, initial_closures=()):
        if self.started:
            raise ValueError("Reset to start another run.")
        self.started = True
        self.trace.append({"type": "start", "at_minute": 0})
        for event in initial_closures:
            fresh = set(event["edge_ids"]) - self.closures.keys()
            if fresh:
                self.close_edges(fresh, at_minute=event["at_minute"])
        self._process(0)

    def next_arrival(self):
        return min((van.in_flight["arrive_minute"] for van in self.vans.values()
                    if van.in_flight), default=inf)

    def step(self):
        self._require_started()
        minute = self.next_arrival()
        if minute < inf:
            self.trace.append({"type": "step", "at_minute": self.minute, "until_minute": minute})
            self._process(minute)

    def advance(self, minute):
        """Stop just before actions due at minute, so a closure can take precedence."""
        self._require_started()
        minute = number(minute, "minute", allow_zero=True)
        if not self.minute <= minute <= self.case.deadline:
            raise ValueError("Choose a minute from the current time through the deadline.")
        self.trace.append({"type": "advance", "at_minute": self.minute, "until_minute": minute})
        next_minute = self.next_arrival()
        while next_minute + EPS < minute:
            self._process(next_minute)
            next_minute = self.next_arrival()
        if next_minute < inf:
            # Preserve the actual edge time when the requested minute rounds slightly up.
            self.minute = min(minute, next_minute)

    def finish(self):
        self._require_started()
        self.trace.append({"type": "finish", "at_minute": self.minute})
        minute = self.next_arrival()
        while minute < inf:
            self._process(minute)
            minute = self.next_arrival()

    def close_road(self, edge_id: str):
        if not isinstance(edge_id, str) or edge_id not in self.case.edges:
            raise ValueError("Choose a road from the map.")
        edge = self.case.edges[edge_id]
        reverse = (road.id for road in self.case.edges.values()
                   if (road.source, road.target) == (edge.target, edge.source))
        self.close_edges((edge_id, *reverse))

    def close_edges(self, edge_ids, *, at_minute=None):
        """Apply exactly the announced directions at the current clock."""
        self._require_started()
        minute = self.minute if at_minute is None else at_minute
        if not 0 < minute < self.case.deadline:
            raise ValueError("Advance to a minute between start and the deadline before closing a road.")
        if minute > self.minute + EPS or self.minute > minute + EPS:
            raise ValueError("A road closure must occur at the current simulation time.")
        if self.next_arrival() == inf and self.minute != 0:
            raise ValueError("The run has ended. Reset to inject another closure.")
        roads = set(edge_ids)
        if not roads or not roads <= self.case.edges.keys():
            raise ValueError("The closure must reference known road IDs.")
        fresh = sorted(roads - self.closures.keys())
        if not fresh:
            raise ValueError("That road is already closed.")
        if any(leg["edge_id"] in fresh and minute <= leg["depart_minute"] + EPS
               for van in self.vans.values() for leg in van.driven):
            raise ValueError("A van already departed on that road at this minute. Advance the clock first.")
        self.closures.update(dict.fromkeys(fresh, minute))
        event = {"at_minute": minute, "edge_ids": fresh}
        self.events.append(event)
        self.trace.append({"type": "closure", **event})

    def _require_started(self):
        if not self.started:
            raise ValueError("Start the run first.")

    def _process(self, minute):
        self.minute = minute
        for tid, van in self.vans.items():
            if van.in_flight:
                if van.in_flight["arrive_minute"] != minute:
                    continue
                edge = self.case.edges[van.in_flight["edge_id"]]
                van.node = edge.target
                self.distance += edge.km
                van.in_flight = None
            self._dispatch(tid, van)

    def _dispatch(self, tid, van):
        if van.error:
            return
        for stop in van.pending:
            sid = stop["station_id"]
            target = self.case.stations[sid].node
            if van.node == target:
                if not self._visit(tid, van, stop):
                    return
                continue

            if not van.leg:
                van.path = list(stop["edge_ids"])
            closed = self._blocked_edges(van.path, self.minute)
            if closed or not van.path or self.case.edges[van.path[0]].source != van.node:
                path = self.router.find_path(van.node, target, self.minute, self.closures)
                new = list(path.edge_ids) if path else None
                if closed:
                    event = {"at_minute": self.minute, "truck_id": tid, "node_id": van.node,
                             "station_id": sid, "closed_edge_ids": closed,
                             "old_edge_ids": van.path, "new_edge_ids": new}
                    self.reroutes.append(event)
                    self.trace.append({"type": "reroute", **event})
                van.path = new or []
                if path is None or path.arrival > self.case.deadline + EPS:
                    reason = "No open route" if path is None else "Cannot reach stop by deadline"
                    self._block(tid, van, f"{reason}: {sid}")
                    return

            arrival = self.minute + sum(self.case.edges[edge].minutes for edge in van.path)
            if arrival > self.case.deadline + EPS:
                self._block(tid, van, f"Cannot reach stop by deadline: {sid}")
                return
            edge_id, *van.path = van.path
            arrival = self.minute + self.case.edges[edge_id].minutes
            leg = {"edge_id": edge_id, "depart_minute": self.minute, "arrive_minute": arrival}
            van.in_flight = leg
            van.driven.append(leg)
            van.leg.append(edge_id)
            self.trace.append({"type": "departure", "truck_id": tid, "at_minute": self.minute, **leg})
            return

    def _blocked_edges(self, path, minute):
        blocked = set()
        for edge_id in path:
            if not is_open(edge_id, minute, self.closures):
                blocked.add(edge_id)
            minute += self.case.edges[edge_id].minutes
        return sorted(blocked)

    def _block(self, tid, van, reason):
        van.error = reason
        self.trace.append({"type": "blocked", "truck_id": tid, "at_minute": self.minute, "reason": reason})

    def _visit(self, tid, van, stop):
        sid = stop["station_id"]
        pickup, drop = stop.get("pickup", 0), stop.get("drop", 0)
        load = van.load + pickup - drop
        if drop > van.load or pickup > self.stock[sid] + drop or load > self.case.trucks[tid].capacity:
            self._block(tid, van, f"Stock or capacity prevents serving {sid}")
            return False
        self.stock[sid] += drop - pickup
        van.load = load
        van.visits.append({**stop, "edge_ids": van.leg})
        van.path = []
        van.leg = []
        self.trace.append({"type": "visit", "truck_id": tid, "at_minute": self.minute,
                           "station_id": sid, "pickup": pickup, "drop": drop, "load": load})
        return True

    def _forecast(self, van):
        """Project remaining stop ETAs from the next junction without changing the route."""
        if van.error:
            return []
        node, minute = van.node, self.minute
        if van.in_flight:
            node = self.case.edges[van.in_flight["edge_id"]].target
            minute = van.in_flight["arrive_minute"]
        arrivals = []
        for stop in van.pending:
            sid = stop["station_id"]
            target = self.case.stations[sid].node
            edge_ids = van.path if not arrivals else stop["edge_ids"]
            if edge_ids and self.case.edges[edge_ids[0]].source == node and not self._blocked_edges(edge_ids, minute):
                arrival = minute + sum(self.case.edges[edge].minutes for edge in edge_ids)
            else:
                path = self.router.find_path(node, target, minute, self.closures)
                arrival = path.arrival if path else inf
            if arrival > self.case.deadline + EPS:
                arrivals.append({"station_id": sid, "at_minute": None})
                break
            arrivals.append({"station_id": sid, "at_minute": arrival})
            minute, node = arrival, target
        return arrivals

    def snapshot(self):
        next_minute = self.next_arrival()
        deficit = sum(max(0, station.target - self.stock[sid])
                      for sid, station in self.case.stations.items())
        complete = (all(not van.pending and not van.load for van in self.vans.values())
                    and all(self.stock[sid] == s.target for sid, s in self.case.stations.items()))
        if not self.started:
            status = "ready"
        elif next_minute < inf:
            status = "running"
        else:
            status = "complete" if complete else "incomplete"
        vans = []
        for tid, van in self.vans.items():
            arrivals = self._forecast(van) if self.started else []
            vans.append({"truck_id": tid, "node": van.node, "load": van.load,
                         "capacity": self.case.trucks[tid].capacity, "in_flight": van.in_flight,
                         "traversals": van.driven, "path": van.path,
                         "next_stop": van.pending[0]["station_id"] if van.pending else None,
                         "eta": arrivals[0]["at_minute"] if arrivals else None,
                         "forecast": arrivals, "error": van.error})
        return {"minute": self.minute, "status": status,
                "next_minute": next_minute if next_minute < inf else None,
                "stock": dict(self.stock), "vans": vans, "closed": sorted(self.closures),
                "reroutes": self.reroutes, "trace": self.trace, "distance_km": self.distance,
                "deficit": deficit}

    def replay(self):
        if self.snapshot()["status"] != "complete":
            raise ValueError("Finish a complete run to export an official replay.")
        return ({**self.case_data, "events": self.events},
                {"routes": [{"truck_id": tid, "stops": van.visits} for tid, van in self.vans.items()]})
