from contextlib import closing, redirect_stderr, redirect_stdout
from functools import partial
from http.client import HTTPConnection
from http.server import HTTPServer
from io import StringIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from scooter_solver import BUNDLED_BENCHMARK
from scooter_solver.live import Simulation
from scooter_solver.live_demo import DemoDay, DemoHandler, DemoServer, main, score_greedy


def detour_case():
    roads = [("A", "X", 1, 2), ("X", "D", 1, 2), ("X", "C", 1.2, 3),
             ("C", "D", 1.2, 3), ("B", "D", 1.5, 3)]
    return {
        "id": "live-test", "period": "morning", "deadline_minutes": 20,
        "nodes": [{"id": node} for node in "ABCDX"],
        "edges": [
            {"id": f"{a}_{b}", "from": a, "to": b, "distance_km": km,
             "travel_minutes": {"morning": minutes}}
            for source, target, km, minutes in roads
            for a, b in ((source, target), (target, source))
        ],
        "stations": [
            {"id": node.lower(), "node_id": node, "available": available, "target": target}
            for node, available, target in [("A", 6, 0), ("B", 6, 0), ("D", 138, 150)]
        ],
        "trucks": [{"id": f"v{i}", "start_node_id": node, "capacity": 10, "initial_load": 0}
                   for i, node in enumerate("AB")],
        "events": [{"at_minute": 1, "edge_ids": ["X_D", "D_X"]}],
    }


class LiveSimulationTests(unittest.TestCase):
    def setUp(self):
        self.case = detour_case()
        self.sim = Simulation(self.case)
        self.sim.start()

    def test_injected_closure_reroutes_at_next_junction(self):
        self.sim.advance(1)
        self.sim.close_road("X_D")
        before = self.sim.snapshot()
        self.assertEqual(before["minute"], 1)
        self.assertEqual(before["vans"][0]["in_flight"]["edge_id"], "A_X")
        self.assertEqual(before["vans"][0]["load"], 6)
        self.assertEqual(before["reroutes"], [])
        self.sim.step()
        after = self.sim.snapshot()
        self.assertEqual(after["minute"], 2)
        self.assertEqual(after["reroutes"][0]["old_edge_ids"], ["X_D"])
        self.assertEqual(after["reroutes"][0]["new_edge_ids"], ["X_C", "C_D"])
        self.assertEqual(after["vans"][0]["eta"], 8)
        self.sim.finish()
        replay_case, solution = self.sim.replay()
        self.assertEqual(replay_case["events"], [{"at_minute": 1, "edge_ids": ["D_X", "X_D"]}])
        self.assertEqual(solution["routes"][0]["stops"][1]["edge_ids"], ["A_X", "X_C", "C_D"])
        self.assertEqual(self.sim.snapshot()["status"], "complete")
        self.assertAlmostEqual(self.sim.snapshot()["distance_km"], 4.9)
        self.assertEqual(self.sim.snapshot()["minute"], 8)
        self.assertEqual(self.sim.snapshot()["stock"], {"a": 0, "b": 0, "d": 150})

    def test_control_at_exact_departure(self):
        self.sim.advance(2)
        self.sim.close_road("X_D")
        self.sim.finish()
        self.assertEqual(self.sim.snapshot()["reroutes"][0]["at_minute"], 2)

    def test_decimal_departure_defers_dispatch_until_closure_control(self):
        self.case["nodes"].append({"id": "Y"})
        self.case["edges"] = [edge for edge in self.case["edges"] if edge["id"] != "A_X"]
        for source, target, minutes in [("A", "Y", 0.1), ("Y", "X", 0.7)]:
            self.case["edges"].append({"id": f"{source}_{target}", "from": source, "to": target,
                                       "distance_km": 0.5, "travel_minutes": {"morning": minutes}})
        sim = Simulation(self.case)
        sim.start()
        sim.advance(0.8)
        sim.close_road("X_D")
        sim.finish()
        self.assertAlmostEqual(sim.snapshot()["reroutes"][0]["at_minute"], 0.8)
        self.assertEqual(sim.snapshot()["status"], "complete")

    def test_closure_must_be_strictly_between_start_and_deadline(self):
        with self.assertRaisesRegex(ValueError, "between start and the deadline"):
            self.sim.close_road("X_D")
        self.case["deadline_minutes"] = 4
        sim = Simulation(self.case)
        sim.start()
        sim.advance(4)
        with self.assertRaisesRegex(ValueError, "between start and the deadline"):
            sim.close_road("A_X")
        sim.finish()
        self.assertEqual(sim.replay()[0]["events"], [])

    def test_closure_during_traversal_does_not_interrupt_it(self):
        self.sim.advance(3)
        self.sim.close_road("X_D")
        self.sim.finish()
        self.assertEqual(self.sim.snapshot()["minute"], 4)
        self.assertEqual(self.sim.snapshot()["reroutes"], [])
        self.assertAlmostEqual(self.sim.snapshot()["distance_km"], 3.5)

    def test_blocked_van_retains_load_and_other_van_finishes(self):
        self.sim.advance(1)
        for road in ("X_D", "X_C", "A_X"):
            self.sim.close_road(road)
        self.sim.finish()
        state = self.sim.snapshot()
        self.assertEqual(state["status"], "incomplete")
        self.assertEqual(state["vans"][0]["load"], 6)
        self.assertEqual(state["vans"][1]["load"], 0)
        self.assertEqual(state["stock"]["d"], 144)
        self.assertIsNone(state["reroutes"][0]["new_edge_ids"])
        with self.assertRaises(ValueError):
            self.sim.replay()

    def test_late_command_cannot_close_a_road_entered_at_same_minute(self):
        self.sim.step()
        with self.assertRaises(ValueError):
            self.sim.close_road("X_D")
        self.sim.finish()
        self.assertEqual(self.sim.snapshot()["status"], "complete")

    def test_detour_that_misses_deadline_is_reported(self):
        self.case["deadline_minutes"] = 5
        sim = Simulation(self.case)
        sim.start()
        sim.advance(1.5)
        sim.close_road("D_X")
        sim.finish()
        state = sim.snapshot()
        self.assertEqual(state["status"], "incomplete")
        self.assertIn("deadline", state["vans"][0]["error"])
        self.assertEqual(state["vans"][0]["load"], 6)
        self.assertEqual(state["vans"][1]["load"], 0)


class DemoDayTests(unittest.TestCase):
    def test_test_day_delivers_unknown_closure_during_the_trip(self):
        case = detour_case()
        # A one-way event must stay one-way, even on a two-way road.
        case["events"][0]["edge_ids"] = ["X_D"]
        day = DemoDay(case)
        day.start()
        self.assertEqual(day.frame()["next_minute"], 1)
        self.assertEqual(day.sim.closures, {})
        self.assertEqual(day.sim.vans["v0"].path, ["X_D"])

        day.step()
        self.assertEqual(day.sim.minute, 1)
        self.assertEqual(day.sim.vans["v0"].in_flight["edge_id"], "A_X")
        self.assertEqual(day.sim.closures, {"X_D": 1})
        self.assertEqual(day.sim.reroutes, [])

        day.step()
        self.assertEqual(day.sim.reroutes[0]["at_minute"], 2)
        self.assertEqual(day.sim.reroutes[0]["new_edge_ids"], ["X_C", "C_D"])
        while day.frame()["next_minute"] is not None:
            day.step()
        self.assertEqual(day.sim.snapshot()["status"], "complete")
        self.assertAlmostEqual(day.sim.distance, 4.9)
        self.assertEqual(day.sim.minute, 8)

        day.start()
        self.assertEqual(day.sim.minute, 0)
        self.assertEqual(day.sim.closures, {})
        self.assertEqual(day.frame()["next_minute"], 1)

    def test_scheduled_closure_wins_a_tie_with_edge_departure(self):
        case = detour_case()
        case["events"][0]["at_minute"] = 2
        day = DemoDay(case)
        day.start()
        day.step()
        self.assertEqual(day.sim.minute, 2)
        self.assertEqual(day.sim.reroutes, [])
        day.step()
        self.assertEqual(day.sim.minute, 2)
        self.assertEqual(day.sim.vans["v0"].in_flight["edge_id"], "X_C")

    def test_rounding_preserves_the_published_closure_time(self):
        case = detour_case()
        case["events"] = [{"at_minute": 2, "edge_ids": ["X_D"]}]
        for edge in case["edges"]:
            if edge["id"] in {"A_X", "B_D"}:
                edge["travel_minutes"]["morning"] = 2 - (1.5e-9 if edge["id"] == "A_X" else 0.8e-9)
        day = DemoDay(case)
        day.start()
        day.step()
        self.assertEqual(day.sim.vans["v0"].in_flight["edge_id"], "X_D")
        day.step()
        self.assertEqual(day.sim.events, case["events"])
        while day.frame()["next_minute"] is not None:
            day.step()
        self.assertEqual(day.sim.snapshot()["status"], "complete")

    def test_closure_within_startup_tolerance_precedes_departure(self):
        case = detour_case()
        case["events"] = [{"at_minute": 1e-10, "edge_ids": ["A_X"]}]
        day = DemoDay(case)
        day.start()
        self.assertEqual(day.sim.events, case["events"])
        self.assertNotIn("A_X", [leg["edge_id"] for leg in day.sim.vans["v0"].driven])


class DemoCliTests(unittest.TestCase):
    def test_baseline_plans_before_closures_and_scores_with_the_schedule(self):
        case = detour_case()
        plan = {"routes": []}

        def greedy(open_case):
            self.assertEqual(open_case, {**case, "events": []})
            return plan

        def evaluate(scheduled_case, solution):
            self.assertEqual(scheduled_case, case)
            self.assertIs(solution, plan)
            return {"complete": False, "unmet_target": 12}

        self.assertEqual(score_greedy(case, evaluate, greedy)["evaluation"],
                         {"complete": False, "unmet_target": 12})

    @unittest.skipUnless((BUNDLED_BENCHMARK / "benchmark.py").is_file(),
                         "Local organizer benchmark files are required for the official replay")
    def test_record_uses_local_case_and_creates_output_directory(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "new-output"
            stdout = StringIO()
            with redirect_stdout(stdout):
                self.assertEqual(main(["--record", "--output", str(output)]), 0)
            result = json.loads(stdout.getvalue())
            self.assertTrue(result["complete"])
            self.assertEqual(result["unmet_target"], 0)
            self.assertTrue(result["baseline"]["complete"])
            comparison = json.loads((output / "comparison.json").read_text(encoding="utf-8"))
            self.assertEqual(result["baseline"]["distance_km"], comparison["baseline"]["evaluation"]["distance_km"])
            case = json.loads((output / "case.json").read_text(encoding="utf-8"))
            self.assertEqual(case["id"], "riverside_district")
            self.assertEqual(case["period"], "evening")
            self.assertEqual(len(case["trucks"]), 4)
            self.assertEqual(len(comparison["scheduled_closures"]), 2)
            reroutes = json.loads((output / "reroutes.json").read_text(encoding="utf-8"))["reroutes"]
            self.assertEqual({edge for event in reroutes for edge in event["closed_edge_ids"]},
                             {"West_East", "Market_Quay"})
            self.assertTrue(all(event["new_edge_ids"] for event in reroutes))

    def test_record_rejects_an_output_that_would_overwrite_a_custom_input(self):
        with TemporaryDirectory() as directory:
            for name in ("solution.json", "comparison.json"):
                with self.subTest(name=name):
                    case = Path(directory) / name
                    case.write_text("{}", encoding="utf-8")
                    stderr = StringIO()
                    with redirect_stderr(stderr), self.assertRaises(SystemExit) as result:
                        main([str(case), "--record", "--output", directory])
                    self.assertEqual(result.exception.code, 1)
                    self.assertIn("separate from the input case", stderr.getvalue())
                    self.assertEqual(case.read_text(encoding="utf-8"), "{}")


class DemoServerTests(unittest.TestCase):
    def setUp(self):
        handler = partial(DemoHandler, day=DemoDay(detour_case()), output=None,
                          evaluate=None, greedy=None, page=b"Visualizer")
        self.server = DemoServer(("127.0.0.1", 0), handler)
        self.addCleanup(self.server.server_close)

    def test_idle_socket_does_not_block_page_or_session(self):
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        with socket.create_connection(self.server.server_address, timeout=1):
            with closing(HTTPConnection(*self.server.server_address, timeout=1)) as client:
                client.request("GET", "/")
                self.assertEqual(client.getresponse().read(), b"Visualizer")
                client.request("GET", "/api/session")
                state = json.load(client.getresponse())["state"]
                self.assertEqual(state["status"], "ready")

    def test_second_server_cannot_claim_the_same_port(self):
        with self.assertRaises(OSError):
            with HTTPServer(self.server.server_address, DemoHandler):
                pass


if __name__ == "__main__":
    unittest.main()
