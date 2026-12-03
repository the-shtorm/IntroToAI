"""Play a v2 scooter dispatch case in the supplied browser visualizer."""

import argparse
from collections import deque
from errno import EACCES, EADDRINUSE
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from math import inf, isclose
from pathlib import Path
from runpy import run_path
import socket
from threading import Lock

from . import BUNDLED_BENCHMARK, BUNDLED_DATA
from .live import Simulation
from .routing import EPS


BRIDGE = Path(__file__).with_name("play_test_day.js")
STYLE = Path(__file__).with_name("live_presentation.css")
DEFAULT_DEMO_CASE = BUNDLED_DATA.parent / "examples" / "riverside_district.json"
BENCHMARK_CONTROL_CASE = "edge_closure_detour.json"
BUNDLED_VISUALIZER = BUNDLED_DATA / "vizualizator.html"
REPLAY_FILENAMES = ("case.json", "solution.json", "evaluation.json", "live_trace.json", "reroutes.json", "comparison.json")
SCORE_FIELDS = ("complete", "distance_km", "makespan_minutes", "unmet_target")


class DemoDay:
    def __init__(self, case_data):
        self.sim = Simulation(case_data)
        self.schedule = sorted(case_data["events"], key=lambda event: event["at_minute"])
        self.pending = deque(self.schedule)
        self.official = None

    def start(self):
        self.sim.reset()
        self.pending = deque(self.schedule)
        self.official = None
        initial = []
        while self.pending and self.pending[0]["at_minute"] <= EPS:
            initial.append(self.pending.popleft())
        self.sim.start(initial)

    def _next_closure(self, arrival):
        if self.pending and arrival < inf and self.pending[0]["at_minute"] <= arrival + EPS:
            return self.pending[0]
        return None

    def step(self):
        if not self.sim.started:
            raise ValueError("Press Play test day first.")
        event = self._next_closure(self.sim.next_arrival())
        if event is None:
            self.sim.step()
            return
        minute = event["at_minute"]
        self.sim.advance(max(self.sim.minute, minute))
        fresh = set(event["edge_ids"]) - self.sim.closures.keys()
        if fresh:
            self.sim.close_edges(fresh, at_minute=minute)
        self.pending.popleft()

    def frame(self):
        state = self.sim.snapshot()
        next_minute = state["next_minute"]
        event = self._next_closure(next_minute if next_minute is not None else inf)
        frame = {"state": state, "events": self.sim.events,
                 "next_minute": event["at_minute"] if event is not None else next_minute}
        if self.official is not None:
            frame["official"] = self.official
        return frame


def visualizer_page(path):
    source = path.read_text(encoding="utf-8-sig")
    prefix, end, suffix = source.rpartition("</body>")
    if not end or "</head>" not in prefix or 'id="btn-play"' not in prefix:
        raise ValueError("Choose the supplied vizualizator HTML file.")
    prefix = prefix.replace("</head>", '<link rel="stylesheet" href="/live-presentation.css">\n</head>', 1)
    return (prefix + '<script src="/play-test-day.js"></script>\n' + end + suffix).encode()


def default_visualizer(benchmark):
    for name in ("vizualizator (2).html", BUNDLED_VISUALIZER.name):
        candidate = benchmark.parent / name
        if candidate.is_file():
            return candidate
    return BUNDLED_VISUALIZER


def score_greedy(case, evaluate, greedy):
    baseline = {"method": "greedy with evaluator routing"}
    try:
        # Both initial plans use the open network.
        baseline["solution"] = greedy({**case, "events": []})
        baseline["evaluation"] = evaluate(case, baseline["solution"])
    except ValueError as error:
        baseline["error"] = str(error)
    return baseline


def export_run(day, output, evaluate, greedy):
    sim = day.sim
    case, solution = sim.replay()
    state = sim.snapshot()
    result = evaluate(case, solution)
    if (not result["complete"] or result["final_stock"] != state["stock"]
            or not isclose(result["distance_km"], state["distance_km"], abs_tol=1e-9)
            or not isclose(result["makespan_minutes"], state["minute"], abs_tol=1e-9)):
        raise ValueError("The official evaluator disagrees with the live replay.")
    for route in result["routes"]:
        if route["traversals"] != sim.vans[route["truck_id"]].driven:
            raise ValueError("The live and official traversal histories differ.")
    # Include any later closures that occur after the team finishes but could
    # affect the baseline. The live replay separately retains observed events.
    baseline = score_greedy({**case, "events": day.schedule}, evaluate, greedy)
    team_summary = {key: result[key] for key in SCORE_FIELDS}
    comparison = {"team": team_summary, "baseline": baseline, "scheduled_closures": day.schedule}
    output.mkdir(parents=True, exist_ok=True)
    values = (case, solution, result, state["trace"], {"reroutes": state["reroutes"]}, comparison)
    for filename, value in zip(REPLAY_FILENAMES, values, strict=True):
        (output / filename).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    baseline_summary = ({key: baseline["evaluation"][key] for key in SCORE_FIELDS}
                        if "evaluation" in baseline else {"error": baseline["error"]})
    return {**team_summary, "baseline": baseline_summary}


class DemoServer(ThreadingHTTPServer):
    # Windows SO_REUSEADDR can let a second server take traffic from the first.
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")

    def __init__(self, address, handler):
        self.state_lock = Lock()
        super().__init__(address, handler)

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class DemoHandler(BaseHTTPRequestHandler):
    # Browsers may connect before they have a request to send.
    timeout = 5

    def __init__(self, *args, day, output, evaluate, greedy, page, **kwargs):
        self.day, self.output, self.evaluate, self.greedy, self.page = day, output, evaluate, greedy, page
        super().__init__(*args, **kwargs)

    def _send(self, status, content, mime):
        self.send_response(status)
        self.send_header("Content-Type", f"{mime}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def _json(self, data, status=200):
        self._send(status, json.dumps(data).encode(), "application/json")

    def _is_local(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") == host and self.headers.get("Origin") in (None, f"http://{host}"):
            return True
        self._json({"error": f"Open the demo at http://{host}."}, 403)
        return False

    def do_GET(self):
        if not self._is_local():
            return
        if self.path == "/":
            self._send(200, self.page, "text/html")
        elif self.path == "/play-test-day.js":
            self._send(200, BRIDGE.read_bytes(), "text/javascript")
        elif self.path == "/live-presentation.css":
            self._send(200, STYLE.read_bytes(), "text/css")
        elif self.path == "/api/session":
            with self.server.state_lock:
                session = json.dumps({"case": self.day.sim.case_data, "plan": self.day.sim.initial_plan,
                                      **self.day.frame()}).encode()
            self._send(200, session, "application/json")
        else:
            self._json({"error": "Page not found."}, 404)

    def do_POST(self):
        if not self._is_local():
            return
        controls = {"/api/start": self.day.start, "/api/step": self.day.step}
        if self.path not in controls:
            self._json({"error": "Control not found."}, 404)
            return
        try:
            if self.headers.get_content_type() != "application/json":
                raise ValueError("Use the live playback controls to run the test day.")
            with self.server.state_lock:
                controls[self.path]()
                frame = self.day.frame()
                if frame["state"]["status"] == "complete" and "official" not in frame:
                    self.day.official = export_run(self.day, self.output, self.evaluate, self.greedy)
                    frame["official"] = self.day.official
                response = json.dumps(frame).encode()
        except ValueError as error:
            self._json({"error": str(error)}, 400)
        except OSError as error:
            self._json({"error": f"Could not save replay: {error}"}, 500)
        else:
            self._send(200, response, "application/json")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, nargs="?",
                        help="v2 case JSON (default: examples/riverside_district.json for local data)")
    parser.add_argument("--benchmark", type=Path, default=BUNDLED_BENCHMARK,
                        help="benchmark v2 directory (default: local data/benchmarks_v2)")
    parser.add_argument("--visualizer", type=Path,
                        help="visualizer HTML (default: beside the benchmark or local data/vizualizator.html)")
    parser.add_argument("--output", type=Path, default=Path("live-output"),
                        help="directory for verified replay files (default: %(default)s)")
    parser.add_argument("--port", type=int, default=8765,
                        help="local browser port, or 0 to pick a free port (default: %(default)s)")
    parser.add_argument("--record", action="store_true", help="run the same test day and export it without a browser")
    args = parser.parse_args(argv)
    if not args.record and not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    try:
        output = args.output.resolve()
        benchmark = args.benchmark.resolve()
        default_case = (DEFAULT_DEMO_CASE if benchmark == BUNDLED_BENCHMARK.resolve()
                        else benchmark / "cases" / BENCHMARK_CONTROL_CASE)
        case_path = (args.case or default_case).resolve()
        if output.is_relative_to(benchmark):
            raise ValueError("Choose a replay output directory outside the benchmark inputs.")
        if any((output / name).resolve() == case_path for name in REPLAY_FILENAMES):
            raise ValueError("Choose a replay output directory separate from the input case JSON.")
        official = run_path(str(benchmark / "benchmark.py"))
        case = json.loads(case_path.read_text(encoding="utf-8"))
        official["validate_case"](case)
        day = DemoDay(case)
        evaluate, greedy = official["evaluate"], official["greedy"]
        if args.record:
            day.start()
            while day.sim.next_arrival() < inf:
                day.step()
            print(json.dumps(export_run(day, output, evaluate, greedy)))
        else:
            visualizer = args.visualizer or default_visualizer(benchmark)
            handler = partial(DemoHandler, day=day, output=output, evaluate=evaluate, greedy=greedy,
                              page=visualizer_page(visualizer))
            try:
                server = DemoServer(("127.0.0.1", args.port), handler)
            except OSError as error:
                if error.errno in (EACCES, EADDRINUSE) or getattr(error, "winerror", None) in (10013, 10048):
                    raise ValueError(f"Port {args.port} is unavailable. Stop the previous demo or choose another --port.") from error
                raise
            with server:
                print(f"Open http://127.0.0.1:{server.server_port} and press Play test day.", flush=True)
                server.serve_forever()
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(1, f"Live demo: {error}\n")
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
