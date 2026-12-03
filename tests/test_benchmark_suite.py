"""Regression checks for freezing greedy routes and comparing complete runs."""

import unittest

from scooter_solver.benchmark_suite import GREEDY, TEAM, _route_stop_plan, freeze_paths, summarize
from scooter_solver.model import Case, Edge, Station, Truck


class BenchmarkSuiteTests(unittest.TestCase):
    def test_freeze_slices_cumulative_traversals_in_stop_order(self):
        solution = {"routes": [{"truck_id": "v0", "stops": [
            {"station_id": "a", "pickup": 4},
            {"station_id": "b", "drop": 2},
            {"station_id": "b", "drop": 2},
            {"station_id": "a"},
        ]}]}
        evaluation = {"routes": [{
            "truck_id": "v0",
            "traversals": [{"edge_id": edge} for edge in ("s_a", "a_b", "b_c", "c_a")],
            "visits": [
                {"station_id": "a", "pickup": 4, "drop": 0, "edges_traversed": 1},
                {"station_id": "b", "pickup": 0, "drop": 2, "edges_traversed": 2},
                {"station_id": "b", "pickup": 0, "drop": 2, "edges_traversed": 2},
                {"station_id": "a", "pickup": 0, "drop": 0, "edges_traversed": 4},
            ],
        }]}
        frozen = freeze_paths(solution, evaluation)["routes"][0]["stops"]
        self.assertEqual([stop["edge_ids"] for stop in frozen],
                         [["s_a"], ["a_b"], [], ["b_c", "c_a"]])
        self.assertNotIn("edge_ids", solution["routes"][0]["stops"][0])

    def test_summary_excludes_incomplete_runs_from_paired_comparisons(self):
        rows = [
            dict(case=case, difficulty="easy", method=method, status=status,
                 complete=status == "complete", distance_km=distance, makespan_minutes=minutes)
            for case, method, status, distance, minutes in (
                ("a", TEAM, "complete", 5, 6), ("a", GREEDY, "complete", 10, 4),
                ("b", TEAM, "complete", 15, 20), ("b", GREEDY, "complete", 20, 10),
                ("c", TEAM, "incomplete", 0, 0), ("c", GREEDY, "complete", 33, 99),
            )
        ]
        result = summarize(rows)["easy"]
        self.assertEqual(result["cases"], 3)
        self.assertEqual(result["team_complete"], 2)
        self.assertEqual(result["greedy_complete"], 3)
        self.assertEqual(result["paired_complete"], 2)
        self.assertAlmostEqual(result["paired_distance_change_pct"], -100 / 3)
        self.assertEqual(result["paired_team_median_makespan_minutes"], 13)
        self.assertEqual(result["paired_greedy_median_makespan_minutes"], 7)
        self.assertEqual(result["median_paired_makespan_change_minutes"], 6)

    def test_same_router_preserves_actions_but_replaces_paths_with_timed_legs(self):
        case = Case(
            nodes=frozenset("SABC"),
            edges={eid: Edge(eid, *eid.upper().split("_"), 1, 1) for eid in ("s_a", "a_b", "a_c", "c_b")},
            stations={"a": Station("a", "A", 3, 0), "b": Station("b", "B", 0, 3)},
            trucks={"v0": Truck("v0", "S", 10, 0)},
            deadline=10,
            closures={"a_b": 1},
        )
        source = {"routes": [{"truck_id": "v0", "stops": [
            {"station_id": "a", "pickup": 3}, {"station_id": "b", "drop": 3, "edge_ids": ["a_b"]},
        ]}]}
        routed = _route_stop_plan(case, source)
        self.assertEqual(routed, {"routes": [{"truck_id": "v0", "stops": [
            {"station_id": "a", "pickup": 3, "edge_ids": ["s_a"]},
            {"station_id": "b", "drop": 3, "edge_ids": ["a_c", "c_b"]},
        ]}]})


if __name__ == "__main__":
    unittest.main()
