"""Routing, replay, and end-to-end single-case solver tests."""

from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scooter_solver.__main__ import main
from scooter_solver.live import Simulation
from scooter_solver.model import CaseError, parse_case
from scooter_solver.planner import SearchFailed, StockShortage, solve
from scooter_solver.routing import Router
from scooter_solver.validation import Metrics, PlanError, validate_solution


def road(edge_id, source, target, minutes=1, km=1):
    return {"id": edge_id, "from": source, "to": target,
            "distance_km": km, "travel_minutes": {"morning": minutes}}


def station(sid, node, available, target):
    return {"id": sid, "node_id": node, "available": available, "target": target}


def truck(tid, start, capacity=3):
    return {"id": tid, "start_node_id": start, "capacity": capacity, "initial_load": 0}


def make_case(edges, stations, trucks, deadline=20):
    nodes = {edge[field] for edge in edges for field in ("from", "to")}
    nodes.update(s["node_id"] for s in stations)
    nodes.update(t["start_node_id"] for t in trucks)
    return {
        "version": 2, "period": "morning", "deadline_minutes": deadline,
        "nodes": [{"id": node} for node in sorted(nodes)], "edges": edges,
        "stations": stations, "trucks": trucks, "events": [],
    }


def transfer_case(quantity=3):
    return make_case(
        [road("ab", "A", "B"), road("ba", "B", "A"), road("sa", "S", "A")],
        [station("donor", "A", quantity, 0), station("receiver", "B", 0, quantity)],
        [truck("van", "S")],
    )


class RoutingTests(unittest.TestCase):
    def setUp(self):
        edges = [road("ab", "A", "B", 2), road("bd", "B", "D", 1),
                 road("bc", "B", "C", 2), road("cd", "C", "D", 2), road("db", "D", "B")]
        self.router = Router(parse_case(make_case(edges, [], [])))

    def test_closure_at_entry_and_during_traversal(self):
        for close_at, expected, arrival in (
            (1, ("ab", "bc", "cd"), 6),
            (2, ("ab", "bc", "cd"), 6),
            (2 + 5e-10, ("ab", "bc", "cd"), 6),
            (2.5, ("ab", "bd"), 3),
        ):
            with self.subTest(close_at=close_at):
                path = self.router.find_path("A", "D", 0, {"bd": close_at})
                self.assertEqual((path.edge_ids, path.arrival), (expected, arrival))

    def test_directed_edges_and_reusable_closure_state(self):
        router = self.router
        self.assertEqual(router.find_path("B", "D", 4, {}).edge_ids, ("bd",))
        self.assertIsNone(router.find_path("B", "D", 4, {"bd": 3, "bc": 4}))
        self.assertEqual(router.find_path("D", "B", 4, {"bd": 3}).edge_ids, ("db",))
        self.assertIsNone(router.find_path("B", "A", 4, {}))
        self.assertEqual(router.find_path("B", "B", 4, {}).edge_ids, ())

    def test_earliest_arrival_beats_shorter_road_and_resolves_ties(self):
        edges = [road("z", "A", "B", 1, 2), road("a", "A", "B", 1, 2),
                 road("slow", "A", "B", 2, 1)]
        for order in (edges, list(reversed(edges))):
            router = Router(parse_case(make_case(order, [], [])))
            self.assertEqual(router.find_path("A", "B", 0, {}).edge_ids, ("a",))


class SolverTests(unittest.TestCase):
    def test_single_transfer_uses_start_and_station_ids(self):
        case = parse_case(transfer_case())
        solution = solve(case, improve_budget=0)
        self.assertEqual(solution, {"routes": [{"truck_id": "van", "stops": [
            {"station_id": "donor", "pickup": 3, "edge_ids": ["sa"]},
            {"station_id": "receiver", "drop": 3, "edge_ids": ["ab"]},
        ]}]})
        self.assertEqual(validate_solution(case, solution), Metrics(2, 2))

    def test_capacity_splits_trips_from_actual_previous_stop(self):
        case = parse_case(transfer_case(7))
        solution = solve(case, improve_budget=0)
        stops = solution["routes"][0]["stops"]
        self.assertEqual([stop["pickup"] for stop in stops[::2]], [3, 3, 1])
        self.assertEqual([stop["edge_ids"] for stop in stops[::2]], [["sa"], ["ba"], ["ba"]])
        self.assertEqual(validate_solution(case, solution), Metrics(6, 6))

    def test_same_node_stops_and_residual_surplus(self):
        case = parse_case(make_case([], [station("a", "A", 5, 1), station("b", "A", 0, 3)],
                                    [truck("van", "A")]))
        solution = solve(case, improve_budget=0)
        stops = solution["routes"][0]["stops"]
        self.assertEqual(stops, [{"station_id": "a", "pickup": 3, "edge_ids": []},
                                 {"station_id": "b", "drop": 3, "edge_ids": []}])
        self.assertEqual(validate_solution(case, solution), Metrics(0, 0))

    def test_second_leg_starts_after_pickup_and_cannot_enter_closed_edge(self):
        data = transfer_case()
        data["events"] = [{"at_minute": 1, "edge_ids": ["ab"]}]
        with self.assertRaises(SearchFailed):
            solve(parse_case(data))

    def test_shortage_and_deadline_have_distinct_errors(self):
        data = transfer_case()
        data["stations"][0]["available"] = 2
        with self.assertRaises(StockShortage):
            solve(parse_case(data))
        data["stations"][0]["available"] = 3
        data["deadline_minutes"] = 1.99
        with self.assertRaises(SearchFailed):
            solve(parse_case(data))
        data["deadline_minutes"] = 2
        self.assertEqual(validate_solution(parse_case(data), solve(parse_case(data))), Metrics(2, 2))

    def test_retry_uses_the_only_supplier_for_a_constrained_receiver(self):
        case = parse_case(make_case(
            [road("ax", "A", "X"), road("ay", "A", "Y", 2), road("bx", "B", "X", 3)],
            [station("a", "A", 1, 0), station("b", "B", 1, 0),
             station("x", "X", 0, 1), station("y", "Y", 0, 1)],
            [truck("van-a", "A"), truck("van-b", "B")],
        ))
        solution = solve(case, improve_budget=0)
        self.assertEqual([route["stops"][-1]["station_id"] for route in solution["routes"]], ["y", "x"])
        self.assertEqual(validate_solution(case, solution), Metrics(2, 3))

    def test_nonempty_initial_load_is_rejected(self):
        data = transfer_case()
        data["trucks"][0]["initial_load"] = 1
        with self.assertRaisesRegex(CaseError, "initially empty"):
            parse_case(data)


class ImprovementTests(unittest.TestCase):
    def test_hill_climbing_changes_which_donor_supplies_each_destination(self):
        data = make_case(
            [road("ax", "A", "X", 1, 8), road("by", "B", "Y", 1, 8),
             road("ay", "A", "Y", 2, 2), road("bx", "B", "X", 2, 2)],
            [station("a", "A", 3, 0), station("b", "B", 3, 0),
             station("x", "X", 0, 3), station("y", "Y", 0, 3)],
            [truck("van-a", "A"), truck("van-b", "B")],
        )
        case = parse_case(data)
        self.assertEqual(validate_solution(case, solve(case, improve_budget=0)), Metrics(16, 1))
        plan = solve(case)
        pairs = [(r["stops"][0]["station_id"], r["stops"][1]["station_id"]) for r in plan["routes"]]
        self.assertEqual(pairs, [("a", "y"), ("b", "x")])
        self.assertEqual(validate_solution(case, plan), Metrics(4, 2))
        self.assertEqual(Simulation(data).initial_plan, plan)

    def test_shorter_path_and_same_budget_are_deterministic(self):
        data = transfer_case()
        data["edges"].append(road("short", "A", "B", 3, .25))
        case = parse_case(data)
        baseline = solve(case, improve_budget=0)
        improved = solve(case, improve_budget=12)
        self.assertEqual(json.dumps(improved), json.dumps(solve(case, improve_budget=12)))
        self.assertEqual(validate_solution(case, baseline), Metrics(2, 2))
        self.assertEqual(validate_solution(case, improved), Metrics(1.25, 4))
        self.assertEqual(improved["routes"][0]["stops"][-1]["edge_ids"], ["short"])

    def test_shorter_pickup_retimes_drop_and_preserves_a_complete_incumbent(self):
        data = transfer_case()
        data["edges"].append(road("short", "S", "A", 3, .25))
        data["events"] = [{"at_minute": 3, "edge_ids": ["ab"]}]
        case = parse_case(data)
        self.assertEqual(solve(case, improve_budget=12), solve(case, improve_budget=0))

    def test_shorter_delivery_retimes_the_next_transfer_and_checks_deadline(self):
        data = transfer_case(quantity=6)
        data["edges"].append(road("short", "A", "B", 3, .25))
        data["deadline_minutes"] = 5
        case = parse_case(data)
        self.assertEqual(solve(case, improve_budget=12), solve(case, improve_budget=0))
        data["deadline_minutes"] = 9
        case = parse_case(data)
        changed = solve(case, improve_budget=12)
        self.assertEqual(validate_solution(case, changed), Metrics(2.5, 8))

    def test_transfer_exchange_lowers_mileage(self):
        case = parse_case(make_case(
            [road("pa", "P", "A", 1, 5), road("qa", "Q", "A", 3, 1),
             road("pb", "P", "B", 3, 1), road("qb", "Q", "B", 1, 5),
             road("ad", "A", "D"), road("bd", "B", "D")],
            [station("a", "A", 1, 0), station("b", "B", 1, 0), station("d", "D", 0, 2)],
            [truck("p", "P"), truck("q", "Q")],
        ))
        self.assertEqual(validate_solution(case, solve(case, improve_budget=0)), Metrics(12, 2))
        self.assertEqual(validate_solution(case, solve(case, improve_budget=12)), Metrics(4, 4))

    def test_equal_mileage_prefers_lower_makespan(self):
        case = parse_case(make_case(
            [road("sa", "S", "A"), road("sb", "S", "B", 2),
             road("ax", "A", "X"), road("by", "B", "Y"),
             road("xb", "X", "B", 10), road("ya", "Y", "A")],
            [station("a", "A", 1, 0), station("b", "B", 1, 0),
             station("x", "X", 0, 1), station("y", "Y", 0, 1)],
            [truck("van", "S")],
        ))
        self.assertEqual(validate_solution(case, solve(case, improve_budget=0)), Metrics(4, 13))
        self.assertEqual(validate_solution(case, solve(case, improve_budget=12)), Metrics(4, 5))

    def test_negative_budget_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "nonnegative integer"):
            solve(parse_case(transfer_case()), improve_budget=-1)


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.data = make_case(
            [road("ac", "A", "C", .1), road("cb", "C", "B", .2),
             road("ab", "A", "B", .3), road("xb", "X", "B", .3)],
            [station("a", "A", 1, 0), station("shared", "B", 0, 0), station("final", "B", 0, 1)],
            [truck("z", "X"), truck("a", "A")],
        )
        self.solution = {"routes": [
            {"truck_id": "z", "stops": [
                {"station_id": "shared", "pickup": 1, "edge_ids": ["xb"]},
                {"station_id": "final", "drop": 1, "edge_ids": []},
            ]},
            {"truck_id": "a", "stops": [
                {"station_id": "a", "pickup": 1, "edge_ids": []},
                {"station_id": "shared", "drop": 1, "edge_ids": ["ab"]},
            ]},
        ]}

    def test_equal_stop_times_use_truck_id_then_stop_order(self):
        self.assertEqual(validate_solution(parse_case(self.data), self.solution), Metrics(2, .3))

    def test_fractional_stop_times_remain_in_exact_chronological_order(self):
        self.solution["routes"][1]["stops"][1]["edge_ids"] = ["ac", "cb"]
        with self.assertRaisesRegex(PlanError, "z: insufficient stock"):
            validate_solution(parse_case(self.data), self.solution)

    def test_missing_explicit_path_is_rejected(self):
        del self.solution["routes"][1]["stops"][0]["edge_ids"]
        with self.assertRaisesRegex(PlanError, "explicit edge_ids"):
            validate_solution(parse_case(self.data), self.solution)

    def test_drop_precedes_pickup_at_a_single_stop(self):
        route = self.solution["routes"][1]
        route["stops"][1]["pickup"] = 1
        route["stops"].append({"station_id": "final", "drop": 1, "edge_ids": []})
        self.solution["routes"] = [route]
        self.assertEqual(validate_solution(parse_case(self.data), self.solution), Metrics(1, .3))


class CliTests(unittest.TestCase):
    def test_bad_input_shortage_and_search_failure_never_publish_a_plan(self):
        shortage = transfer_case()
        shortage["stations"][0]["available"] = 0
        late = transfer_case()
        late["deadline_minutes"] = 1
        with TemporaryDirectory() as directory:
            source = Path(directory) / "case.json"
            output = Path(directory) / "solution.json"
            output.write_text("existing output", encoding="utf-8")
            for data, code, message in (
                ({"nodes": []}, 2, "Invalid input"),
                (shortage, 3, "Insufficient stock"),
                (late, 4, "Search failed"),
            ):
                with self.subTest(code=code):
                    source.write_text(json.dumps(data), encoding="utf-8")
                    stderr = StringIO()
                    with redirect_stderr(stderr):
                        result = main(["solve", str(source), "--output", str(output)])
                    self.assertEqual(result, code)
                    self.assertIn(message, stderr.getvalue())
                    self.assertEqual(output.read_text(encoding="utf-8"), "existing output")
            self.assertEqual(set(Path(directory).iterdir()), {source, output})


if __name__ == "__main__":
    unittest.main()
