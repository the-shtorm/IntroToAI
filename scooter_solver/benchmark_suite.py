"""Verify and score benchmark v2 cases with the supplied official evaluator."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import re
from statistics import median
import sys
from time import perf_counter
from types import ModuleType

from . import BUNDLED_BENCHMARK
from .model import parse_case
from .planner import DEFAULT_IMPROVE_BUDGET, solve
from .routing import Router


TEAM = "team explicit paths"
GREEDY = "bundled greedy with evaluator routing"
TEAM_SAME_ROUTER = "team stop plan with team earliest-arrival routing"
GREEDY_SAME_ROUTER = "bundled greedy stop plan with team earliest-arrival routing"
SCORES = ("unmet_target", "distance_km", "makespan_minutes")
CSV_FIELDS = (
    "case", "difficulty", "period", "case_sha256_verified", "method", "status",
    "complete", *SCORES, "runtime_ms", "explicit_replay_verified", "automatic_reroutes", "error",
)
CASE_ERRORS = (KeyError, OSError, TypeError, ValueError)


def _read_json(path):
    return json.loads(path.read_bytes())


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _manifest_cases(manifest, selected):
    cases = manifest["cases"]
    if manifest["version"] != 2 or manifest["total_cases"] != len(cases):
        raise ValueError("invalid benchmark v2 manifest version or case count")
    ids = {case["id"] for case in cases}
    if len(ids) != len(cases) or any(not re.fullmatch(r"[A-Za-z0-9_-]+", cid) for cid in ids):
        raise ValueError("duplicate or invalid IDs in the manifest")
    if missing := set(selected) - ids:
        raise ValueError(f"unknown manifest cases: {', '.join(sorted(missing))}")
    return [case for case in cases if not selected or case["id"] in selected]


def _init_worker(evaluator_path, expected_sha256):
    # Read the official source directly to avoid changing the archive or using stale bytecode.
    source = evaluator_path.read_bytes()
    if sha256(source).hexdigest() != expected_sha256:
        raise ValueError("the official evaluator changed during benchmark setup")
    module = ModuleType("official_benchmark_v2")
    module.__file__ = str(evaluator_path)
    exec(compile(source, str(evaluator_path), "exec"), module.__dict__)
    global evaluate
    evaluate = module.evaluate


def _require_explicit(solution):
    for route in solution["routes"]:
        for stop in route["stops"]:
            path = stop.get("edge_ids")
            if not isinstance(path, list) or any(not isinstance(edge, str) or not edge for edge in path):
                raise ValueError("every stop must have a list of explicit edge IDs")


def _evaluated_legs(route):
    offset = 0
    traversals = route["traversals"]
    for visit in route["visits"]:
        end = visit["edges_traversed"]
        if not offset <= end <= len(traversals):
            raise ValueError("invalid cumulative traversal count in evaluator visit")
        yield visit, traversals[offset:end]
        offset = end


def freeze_paths(solution, evaluation):
    """Turn the recorded automatic traversals into explicit paths for the same stops."""
    recorded = {route["truck_id"]: route for route in evaluation["routes"]}
    routes = []
    for route in solution["routes"]:
        tid = route["truck_id"]
        stops = route["stops"]
        driven = recorded[tid]
        if len(stops) != len(driven["visits"]):
            raise ValueError(f"{tid}: automatic replay did not reach every stop")
        frozen = []
        for stop, (visit, traversals) in zip(stops, _evaluated_legs(driven), strict=True):
            for key, default in (("station_id", None), ("pickup", 0), ("drop", 0)):
                if visit[key] != stop.get(key, default):
                    raise ValueError(f"{tid}: automatic replay visit differs from the submitted stop")
            frozen.append({**stop, "edge_ids": [edge["edge_id"] for edge in traversals]})
        routes.append({"truck_id": tid, "stops": frozen})
    return {"routes": routes}


def _verify_frozen_replay(automatic, explicit):
    # Auto reroute events disappear when the roads already reflect the detour.
    header = {k: v for k, v in automatic.items() if k not in {"routes", "reroute_count"}}
    if (header != {k: v for k, v in explicit.items() if k not in {"routes", "reroute_count"}}
            or explicit["reroute_count"]):
        raise ValueError("frozen greedy replay changed scores or final stock")
    for auto_route, explicit_route in zip(automatic["routes"], explicit["routes"], strict=True):
        if explicit_route != {**auto_route, "reroutes": []}:
            raise ValueError("frozen greedy replay changed traversals or visits")


def _route_stop_plan(case, solution):
    router = Router(case)
    routes = []
    for route in solution["routes"]:
        tid = route["truck_id"]
        node, minute = case.trucks[tid].start, 0.0
        stops = []
        for stop in route["stops"]:
            target = case.stations[stop["station_id"]].node
            path = router.find_path(node, target, minute, case.closures)
            if path is None:
                raise ValueError(f"{tid}: no path to {stop['station_id']} at minute {minute:g}")
            stops.append({**stop, "edge_ids": list(path.edge_ids)})
            node, minute = target, path.arrival
        routes.append({"truck_id": tid, "stops": stops})
    return {"routes": routes}


def _route_sheets(case, method, report):
    distances = {road["id"]: road["distance_km"] for road in case["edges"]}
    lines = [
        "# Van route sheets", "", method, "",
        f"Case `{case['id']}` · {case['period']} · deadline {case['deadline_minutes']:g} min",
        "", (f"Completion {'yes' if report['complete'] else 'no'} · "
             f"{report['distance_km']:.2f} km · {report['makespan_minutes']:.2f} min · "
             f"remaining deficit {report['unmet_target']}"),
    ]
    for route in report["routes"]:
        lines += ["", f"## {route['truck_id']}", "",
                  f"{route['distance_km']:.2f} km · finishes at minute {route['minutes']:.2f}"]
        if not route["visits"]:
            lines += ["", "No completed stops."]
        else:
            lines += ["", ("| Stop | Station | Pickup | Drop | Load after stop | Incoming roads | "
                           "Travel (min) | Arrival (min) | Leg (km) |"),
                      "| ---: | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |"]
            for index, (visit, traversals) in enumerate(_evaluated_legs(route), 1):
                edges = [edge["edge_id"] for edge in traversals]
                roads = ", ".join(f"`{edge}`" for edge in edges) or "Same node"
                travel = sum(edge["arrive_minute"] - edge["depart_minute"] for edge in traversals)
                km = sum(distances[edge] for edge in edges)
                lines.append(f"| {index} | `{visit['station_id']}` | {visit['pickup']} | {visit['drop']} | "
                             f"{visit['load_after']} | {roads} | {travel:.2f} | {visit['at_minute']:.2f} | {km:.2f} |")
        if route["unserved_stops"]:
            lines += ["", "Unserved stops " + ", ".join(f"`{sid}`" for sid in route["unserved_stops"])]
    return "\n".join(lines) + "\n"


def _score_method(row, case, case_root, greedy_path, budget):
    started = perf_counter()
    output = case_root / ("team" if row["method"] == TEAM else "greedy")
    try:
        output.mkdir(parents=True, exist_ok=True)
        if row["method"] == TEAM:
            solution = solve(parse_case(case), improve_budget=budget)
        else:
            solution = _read_json(greedy_path)
            automatic = evaluate(case, solution)
            row["automatic_reroutes"] = automatic["reroute_count"]
            if automatic["complete"]:
                solution = freeze_paths(solution, automatic)
            else:
                return _save_result(row, case, output, solution, automatic, started)
        _write_json(output / "solution.json", solution)
        _require_explicit(solution)
        report = evaluate(case, solution)
        if row["method"] == GREEDY:
            _verify_frozen_replay(automatic, report)
            row["explicit_replay_verified"] = True
        return _save_result(row, case, output, solution, report, started, solution_saved=True)
    except CASE_ERRORS as error:
        row.update(status="error", runtime_ms=round((perf_counter() - started) * 1000, 3),
                   error=f"{type(error).__name__}: {error}")
        return row


def _save_result(row, case, output, solution, report, started, *, solution_saved=False):
    row["runtime_ms"] = round((perf_counter() - started) * 1000, 3)
    if not solution_saved:
        _write_json(output / "solution.json", solution)
    _write_json(output / "evaluation.json", report)
    (output / "route_sheets.md").write_text(_route_sheets(case, row["method"], report), encoding="utf-8")
    row.update(status="complete" if report["complete"] else "incomplete",
               complete=report["complete"], **{key: report[key] for key in SCORES})
    return row


def _reference_check(case, source, output):
    try:
        reference = _read_json(source)
        evaluation = evaluate(case, reference["solution"])
        for key, expected in reference["expected"].items():
            actual = evaluation[key]
            matches = isclose(actual, expected) if type(expected) is float else actual == expected
            if not matches:
                raise ValueError(f"{key}: expected {expected!r}, got {actual!r}")
        _write_json(output / "reference_evaluation.json", evaluation)
        return {"case": case["id"], "status": "verified", "expected": reference["expected"]}
    except CASE_ERRORS as error:
        return {"case": case["id"], "status": "error", "error": f"{type(error).__name__}: {error}"}


def _run_case(arguments):
    entry, benchmark_root, output, budget, compare_team_routing = arguments
    cid = entry["id"]
    methods = [TEAM, GREEDY]
    if compare_team_routing:
        methods += [TEAM_SAME_ROUTER, GREEDY_SAME_ROUTER]
    rows = [dict(case=cid, difficulty=entry["difficulty"], period=entry["period"],
                 method=method, complete=False, case_sha256_verified=False) for method in methods]
    try:
        raw = (benchmark_root / entry["file"]).read_bytes()
        if sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("case SHA-256 differs from manifest")
        for row in rows:
            row["case_sha256_verified"] = True
        case = json.loads(raw)
        if case["id"] != cid or case["period"] != entry["period"]:
            raise ValueError("case ID or period differs from manifest")
    except CASE_ERRORS as error:
        for row in rows:
            row.update(status="error", error=f"{type(error).__name__}: {error}")
        return rows, None

    case_root = output / "cases" / cid
    greedy_path = benchmark_root / "results" / "solutions" / (cid + ".greedy.json")
    for row in rows[:2]:
        _score_method(row, case, case_root, greedy_path, budget)
    if compare_team_routing:
        for row, source in zip(rows[2:], (case_root / "team" / "solution.json", greedy_path), strict=True):
            started = perf_counter()
            try:
                if row["method"] == TEAM_SAME_ROUTER and rows[0]["status"] == "error":
                    raise ValueError("team stop plan unavailable because the main run failed")
                report = evaluate(case, _route_stop_plan(parse_case(case), _read_json(source)))
                row.update(status="complete" if report["complete"] else "incomplete",
                           complete=report["complete"], **{key: report[key] for key in SCORES})
            except CASE_ERRORS as error:
                row.update(status="error", error=f"{type(error).__name__}: {error}")
            row["runtime_ms"] = round((perf_counter() - started) * 1000, 3)
    reference = None
    if entry["difficulty"] == "edge":
        reference = _reference_check(case, benchmark_root / "reference" / (cid + ".json"), case_root)
    return rows, reference


def _group_summary(rows, team_method, greedy_method):
    team = {row["case"]: row for row in rows if row["method"] == team_method and row["complete"]}
    greedy = {row["case"]: row for row in rows if row["method"] == greedy_method and row["complete"]}
    paired = sorted(team.keys() & greedy.keys())
    team_km = sum(team[cid]["distance_km"] for cid in paired)
    greedy_km = sum(greedy[cid]["distance_km"] for cid in paired)
    team_minutes = [team[cid]["makespan_minutes"] for cid in paired]
    greedy_minutes = [greedy[cid]["makespan_minutes"] for cid in paired]
    return {
        "cases": len({row["case"] for row in rows}),
        "team_complete": len(team), "greedy_complete": len(greedy), "paired_complete": len(paired),
        "paired_team_distance_km": team_km, "paired_greedy_distance_km": greedy_km,
        "paired_distance_change_km": team_km - greedy_km if paired else None,
        "paired_distance_change_pct": 100 * (team_km - greedy_km) / greedy_km if greedy_km else None,
        "paired_team_median_makespan_minutes": median(team_minutes) if paired else None,
        "paired_greedy_median_makespan_minutes": median(greedy_minutes) if paired else None,
        "median_paired_makespan_change_minutes": (
            median(team - greedy for team, greedy in zip(team_minutes, greedy_minutes)) if paired else None
        ),
    }


def summarize(rows, team_method=TEAM, greedy_method=GREEDY):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["difficulty"]].append(row)
    return {
        "all": _group_summary(rows, team_method, greedy_method),
        **{name: _group_summary(group, team_method, greedy_method) for name, group in grouped.items()},
    }


def _summary_markdown(summary):
    def number(value, suffix="", signed=False):
        if value is None:
            return "—"
        return f"{value:+.2f}{suffix}" if signed else f"{value:.2f}{suffix}"

    lines = [
        "# Benchmark v2 results", "", f"Team method · {TEAM}", f"Greedy method · {GREEDY}", "",
        (f"Verified manifest SHA-256 hashes for {summary['verified_case_hashes']} cases. "
         f"Verified {summary['verified_greedy_replays']} explicit replays of the bundled greedy routes. "
         f"Verified {summary['verified_reference_controls']} supplied reference controls."), "",
        ("| Difficulty | Team complete | Greedy complete | Complete pairs | Team km | Greedy km | Δ km | Δ km (%) | "
         "Team median (min) | Greedy median (min) | Median paired Δ (min) |"),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    groups = summary["groups"]
    for key in ("all", "easy", "medium", "hard", "edge"):
        if key not in groups:
            continue
        data = groups[key]
        total = data["cases"]
        cells = [
            "Controls" if key == "edge" else key.title(),
            f"{data['team_complete']}/{total}", f"{data['greedy_complete']}/{total}",
            str(data["paired_complete"]), number(data["paired_team_distance_km"]),
            number(data["paired_greedy_distance_km"]), number(data["paired_distance_change_km"], signed=True),
            number(data["paired_distance_change_pct"], "%", signed=True),
            number(data["paired_team_median_makespan_minutes"]),
            number(data["paired_greedy_median_makespan_minutes"]),
            number(data["median_paired_makespan_change_minutes"], signed=True),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", ("Mileage and makespan use only cases completed by both methods. Mileage change divides the "
                   "difference in paired distance totals by the greedy total. Paired makespan change is the "
                   "median of the per-case differences in minutes (team minus greedy)."), ""]
    return "\n".join(lines)


def _write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("benchmark", type=Path, nargs="?", default=BUNDLED_BENCHMARK,
                        help="benchmark v2 directory (default: bundled data/benchmarks_v2)")
    parser.add_argument("--output", type=Path, default=Path("benchmark-output"),
                        help="directory for CSV, summary and case files (default: %(default)s)")
    parser.add_argument("--jobs", type=int, default=1, help="number of worker processes (default: %(default)s)")
    parser.add_argument("--case", action="append", default=[], help="manifest case ID, repeat to select multiple")
    parser.add_argument("--improve-budget", type=int, default=DEFAULT_IMPROVE_BUDGET,
                        help="maximum team improvement attempts per case (default: %(default)s)")
    parser.add_argument("--compare-team-routing", action="store_true",
                        help="also score both stop plans with the same team earliest-arrival router")
    args = parser.parse_args(argv)
    if args.jobs < 1 or args.improve_budget < 0:
        parser.error("--jobs must be positive and --improve-budget must be nonnegative")

    root = args.benchmark.resolve()
    output = args.output.resolve()
    evaluator = root / "benchmark.py"
    try:
        if output.is_relative_to(root):
            raise ValueError("choose an output directory outside the benchmark inputs")
        raw_manifest = (root / "manifest.json").read_bytes()
        cases = _manifest_cases(json.loads(raw_manifest), args.case)
        evaluator_digest = sha256(evaluator.read_bytes()).hexdigest()
        output.mkdir(parents=True, exist_ok=True)
        tasks = ((case, root, output, args.improve_budget, args.compare_team_routing) for case in cases)
        if args.jobs == 1:
            _init_worker(evaluator, evaluator_digest)
            results = list(map(_run_case, tasks))
        else:
            with ProcessPoolExecutor(max_workers=args.jobs, initializer=_init_worker,
                                     initargs=(evaluator, evaluator_digest)) as executor:
                results = list(executor.map(_run_case, tasks))
        if sha256(evaluator.read_bytes()).hexdigest() != evaluator_digest:
            raise ValueError("the official evaluator changed during the benchmark")

        rows = [row for methods, _ in results for row in methods[:2]]
        references = [reference for _, reference in results if reference is not None]
        _write_csv(output / "benchmark.csv", rows)
        summary = {
            "evaluator_sha256": evaluator_digest,
            "manifest_sha256": sha256(raw_manifest).hexdigest(),
            "improve_budget": args.improve_budget,
            "verified_case_hashes": sum(pair[0]["case_sha256_verified"] for pair, _ in results),
            "verified_greedy_replays": sum(row.get("explicit_replay_verified", False) for row in rows),
            "verified_reference_controls": sum(ref["status"] == "verified" for ref in references),
            "reference_controls": references,
            "groups": summarize(rows),
        }
        _write_json(output / "summary.json", summary)
        (output / "summary.md").write_text(_summary_markdown(summary), encoding="utf-8")
        diagnostic = [row for methods, _ in results for row in methods[2:]]
        if args.compare_team_routing:
            _write_csv(output / "same-router.csv", diagnostic)
            _write_json(output / "same-router-summary.json", {
                "evaluator_sha256": evaluator_digest,
                "manifest_sha256": summary["manifest_sha256"],
                "improve_budget": args.improve_budget,
                "team_method": TEAM_SAME_ROUTER,
                "greedy_method": GREEDY_SAME_ROUTER,
                "groups": summarize(diagnostic, TEAM_SAME_ROUTER, GREEDY_SAME_ROUTER),
            })
    except CASE_ERRORS as error:
        print(f"Benchmark error: {error}", file=sys.stderr)
        return 2

    print(f"Wrote {len(rows)} method runs across {len(cases)} manifest cases to {output}")
    if args.compare_team_routing:
        print(f"Wrote {len(diagnostic)} extra scores using the same router for both stop plans")
    return int(any(row["status"] != "complete" for row in rows + diagnostic)
               or any(ref["status"] != "verified" for ref in references))


if __name__ == "__main__":
    raise SystemExit(main())
