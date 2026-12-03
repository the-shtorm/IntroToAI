"""Directed uniform-cost search with permanent, timed road closures."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from heapq import heappop, heappush
from math import inf

from .model import Case, Edge

# The benchmark applies events at entry time with this tolerance.
EPS = 1e-9
ClosureState = Mapping[str, float]


def is_open(edge_id: str, entry_minute: float, closures: ClosureState) -> bool:
    return closures.get(edge_id, inf) > entry_minute + EPS


@dataclass(frozen=True)
class Path:
    arrival: float
    edge_ids: tuple[str, ...]
    km: float


@dataclass
class SearchTree:
    start: str
    costs: dict[str, tuple[float, float]]
    parents: dict[str, Edge]

    def path_to(self, goal: str) -> Path | None:
        cost = self.costs.get(goal)
        if cost is None:
            return None
        edges = []
        node = goal
        while node != self.start:
            edge = self.parents[node]
            edges.append(edge.id)
            node = edge.source
        arrival, km = cost
        return Path(arrival, tuple(reversed(edges)), km)


class Router:
    def __init__(self, case: Case):
        self.nodes = case.nodes
        outgoing = defaultdict(list)
        for edge in sorted(case.edges.values(), key=lambda road: road.id):
            outgoing[edge.source].append(edge)
        self.outgoing = dict(outgoing)

    def find_path(
        self, start_node: str, goal_node: str, depart_minute: float, closure_state: ClosureState
    ) -> Path | None:
        """Find the earliest arrival using only the supplied closure schedule."""
        if start_node not in self.nodes or goal_node not in self.nodes:
            raise ValueError("start and goal must be known graph nodes")
        return self._search(start_node, depart_minute, closure_state, goal_node).path_to(goal_node)

    def distance_candidate(
        self, start: str, goal: str, minute: float, closures: ClosureState
    ) -> Path | None:
        """Try a short path, keeping only one distance label per node."""
        return self._search(start, minute, closures, goal, by_distance=True).path_to(goal)

    def paths_from(self, start: str, minute: float, closures: ClosureState) -> SearchTree:
        """Reuse one earliest-arrival search for several destinations."""
        return self._search(start, minute, closures)

    def _search(
        self, start: str, minute: float, closures: ClosureState, goal: str | None = None,
        *, by_distance: bool = False,
    ) -> SearchTree:
        # With permanent closures, earlier arrivals dominate for fastest-path search.
        # A shorter prefix can arrive later, so distance search only proposes a candidate.
        initial = (0.0, minute) if by_distance else (minute, 0.0)
        queue = [(*initial, start)]
        costs = {start: initial}
        parents = {}
        while queue:
            first, second, node = heappop(queue)
            if (first, second) != costs[node]:
                continue
            if node == goal:
                break
            arrival, km = (second, first) if by_distance else (first, second)
            for edge in self.outgoing.get(node, ()):
                if not is_open(edge.id, arrival, closures):
                    continue
                next_arrival, next_km = arrival + edge.minutes, km + edge.km
                candidate = (next_km, next_arrival) if by_distance else (next_arrival, next_km)
                if candidate < costs.get(edge.target, (inf, inf)):
                    costs[edge.target] = candidate
                    parents[edge.target] = edge
                    heappush(queue, (*candidate, edge.target))
        if by_distance:
            costs = {node: (arrival, km) for node, (km, arrival) in costs.items()}
        return SearchTree(start, costs, parents)
