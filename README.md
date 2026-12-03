# IntroToAI scooter dispatch hackathon

A team prototype for the Introduction to AI hackathon in Lecture 14. It uses vans to rebalance shared scooters across a city.

| To do | Start here |
| --- | --- |
| Check the course algorithm requirement | [Course algorithm compliance](#course-algorithm-compliance) |
| Run the presentation demo | [Local setup](#local-setup) and [live road closure](#live-road-closure) |
| Reproduce the results | [Full benchmark v2](#full-benchmark-v2) and the [benchmark report](hackathon-output/benchmark-summary.md) |
| Understand or extend the code | [Solver and simulation architecture](docs/architecture.md) |
| Prepare the defense | [Defense plan](docs/presentation/plan.md), [editable slide draft](docs/presentation/slides.md), and [presentation evidence](docs/presentation/evidence.md) |

## Course algorithm compliance

The two core steps use algorithms from the Introduction to AI course. Slide 20 of the official brief expects course algorithms and allows other algorithms in a limited role. [Official hackathon brief](data/HackatonSlides.pdf)

| Core decision | Course algorithm | Where to check |
| --- | --- | --- |
| Which stations supply each destination, which van handles each transfer, and in what order | **First-improvement hill climbing.** It tests allocation and ordering changes and accepts the first feasible improvement in total mileage. Makespan breaks ties. | `solve()` and `_destination_swaps()` in [planner.py](scooter_solver/planner.py) |
| Which directed roads a van takes, including after a closure | **Uniform-cost search.** The Dijkstra-style router expands the lowest accumulated travel time first and checks whether each road is open at entry. | `Router._search()` in [routing.py](scooter_solver/routing.py) and `Simulation._dispatch()` in [live.py](scooter_solver/live.py) |

A greedy heuristic builds the initial feasible schedule for hill climbing. The default benchmark and live demo both run hill climbing with a budget of 160 improvement attempts. In Riverside, hill climbing moves the 10-scooter Harbor → Arena transfer from `v0` to `v2` before dispatch. During the run, uniform-cost search finds the detours at West and Harbor. [Architecture](docs/architecture.md#course-algorithm-implementation) · [Benchmark and live evidence](docs/presentation/evidence.md#course-algorithm-evidence)

## Problem

Given a city map and the current and target scooter counts in every zone, the prototype determines:

- How many scooters each van picks up or drops off at each stop.
- The order in which the vans visit zones.
- The directed roads each van takes, represented by `edge_ids`.

Each benchmark v2 case has 150–200 scooters and 2–5 vans with capacity for 10 scooters each. Vans start and finish empty and can finish anywhere on the map. All target inventories must be met by `deadline_minutes`. Travel time depends on the time of day.

The solver minimizes total van distance in kilometers among the complete plans it finds. It also reports makespan, the time the last van finishes. Demand forecasting and charging management are outside the project scope.

For benchmark runs, the solver knows the published closure schedule in advance. During the live demo, the simulation passes each closure to the router at its scheduled time. An affected van finishes its current road and reroutes at the next junction.

## Approach

1. **Seed a feasible plan.** Calculate surplus and deficit at each station, split transfers into capacity-limited batches, and greedily build a starting schedule.
2. **Optimize allocation with first-improvement hill climbing.** Try changing which donor supplies each destination, which van handles each transfer, and the order of its stops. Accept the first feasible improvement in mileage, using makespan to break ties.
3. **Route legs with uniform-cost search.** The Dijkstra-style router finds earliest feasible arrivals using departure times, traffic weights, and known closures. The optimizer also tests shorter road legs.
4. **Simulate the test day.** Start from the hill-climbed plan on the open network and run uniform-cost search again when a new closure blocks a van's path.

## Local setup

Use Python 3.10+ and run the commands from the repository root. The Python tools use the standard library. After cloning, arrange the organizer-supplied files as shown below. Git ignores the local `data/` directory.

```text
data/
  benchmarks_v2/    # Contains manifest.json, benchmark.py, cases/, reference/, and results/.
  vizualizator.html # Supplied HTML, using this filename.
```

The following PowerShell command starts the default demo on Windows. Run it from the `IntroToAI` repository root.

```powershell
py -m scooter_solver.live_demo --port 0
```

On macOS or Linux, use `python3` in place of `py`. Open the address printed in the terminal and press **Play test day**. Leave the terminal open. Stop the server with **Ctrl+C**.

### Static planning and tests

The following checks use the short detour control to validate the CLI and local evaluator.

```bash
mkdir -p hackathon-output
python3 -m scooter_solver solve data/benchmarks_v2/cases/edge_closure_detour.json --output hackathon-output/control-solution.json
python3 data/benchmarks_v2/benchmark.py evaluate data/benchmarks_v2/cases/edge_closure_detour.json hackathon-output/control-solution.json
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s data/benchmarks_v2 -p 'test_*.py' -v
```

In PowerShell, create the output folder with `New-Item -ItemType Directory -Force hackathon-output` and use `py` for the Python commands. The control completes in **8 minutes** over **4.90 km**, with zero deficit. The project unittest suite skips its one official-replay integration test when the local evaluator is absent.

The solution JSON contains only `routes`. Each route contains `truck_id` and ordered `stops`. Each stop has `station_id`, one action (`pickup` or `drop`), and explicit `edge_ids` for the preceding leg, including the first leg from the van's starting node. Use `[]` when the van is already at the required node. Check that the evaluator returns `"complete": true`. It also reports distance, travel time, and stop history.

To find the first plan, the greedy pass considers reachable pickup and delivery pairs and eligible vans. It ranks assignments by earliest transfer completion, then lowest added distance. If it gets stuck, it tries three additional selection orders. Dijkstra's algorithm finds paths by travel time on the directed graph. A road closure applies at edge entry, including equality within a tolerance of `1e-9` minutes. A van already on the edge finishes crossing it. `Router.find_path(start_node, goal_node, depart_minute, closure_state)` takes the current time and a mapping from each known closed edge ID to its closure minute.

With `--improve-budget 0`, the solver returns the first complete seed plan for comparison. By default, hill climbing tries up to 160 changes. It can exchange the destinations of equal-sized transfers, which preserves donor and receiver totals. It can also reorder transfers, move or swap them between vans, and try shorter roads. It recalculates changed legs, replays all stops chronologically, and resumes the search from the first feasible improvement. It compares complete plans by total distance and uses makespan to break ties. Hill climbing and the search for shorter legs under closures are heuristic.

The solver reads each empty van's capacity and starting node from the case. In balanced cases, final inventories match the targets exactly. In synthetic cases with an overall surplus, extra scooters can remain at stations. The official evaluator uses the published format with balanced inventory and its own corpus limits. The CLI uses distinct exit codes for invalid input (2), overall scooter shortage (3), and heuristic failure (4).

### Full benchmark v2

```bash
python3 -m scooter_solver.benchmark_suite
```

The runner reads the local manifest in `data/benchmarks_v2/` and creates `benchmark-output/` automatically. To run one manifest case or speed up a full run:

```bash
python3 -m scooter_solver.benchmark_suite --case edge_closure_detour --output benchmark-output/control
python3 -m scooter_solver.benchmark_suite --jobs 6 --compare-team-routing
```

The runner checks input hashes against the manifest, verifies solutions with the official evaluator, and writes every run to `benchmark.csv`. The `cases/<id>/team/` and `cases/<id>/greedy/` folders contain explicit solutions, evaluations, and `route_sheets.md` files. `summary.md` breaks down results by difficulty. Repeat `--case ID` to select several manifest cases. `--compare-team-routing` adds a comparison that uses the team router for both stop plans. For an alternate benchmark bundle, pass its directory as the first argument.

Both methods completed **1,000 of 1,000 cases**. The team solver drove **76,625.23 km** compared with **101,239.60 km** for bundled greedy with evaluator routing, a **24.31%** reduction. Median makespan was 50.00 versus 58.10 minutes, and the median paired change was −8.47 minutes. With the same router for both stop plans, the team plan reduced distance by 24.12%. [Full benchmark report](hackathon-output/benchmark-summary.md)

### Live road closure

```bash
python3 -m scooter_solver.live_demo
```

Open the address printed in the terminal, usually [the local visualizer on port 8765](http://127.0.0.1:8765). Leave the terminal running during the demo and use **Ctrl+C** there to stop the server. If the port is occupied, add `--port 0` to choose a free port. The local server works offline.

The default case, [Riverside District](examples/riverside_district.json), has 16 junctions, 48 directed roads, 12 stations, and 4 vans. It starts with 190 scooters and moves 58 of them. The map shows **Evening traffic** throughout the run, including in fullscreen.

1. Press **Play test day**. At minute 2.5, the West–East crossing closes while `v0` is driving from Depot to West. The first pause at minute 4 shows `West → Park → North → East → Central` as the replacement for `West → East → Central`.
2. Press **Resume**. Market–Quay closes at minute 32.8. The second pause at minute 50.4 shows `v2` taking `Harbor → Market → South → Arena → Terminal`. Press **Resume** to finish.
3. The final scorecard shows **97.20 km and 73.7 minutes** for the team versus **128.30 km and 96.3 minutes** for greedy. Both runs meet the 120-minute deadline and finish with zero deficit.

Use **Pause** to stop between events. **Pause on reroute** is enabled at startup. **Map only** expands the map while keeping playback controls and results visible. Expand **Allocation, legend and route sheets** under the timeline for the per-van details.

On the map, **Fit** recenters the whole road network after panning or zooming. Press **F** on the keyboard or use the **Full screen** button to switch between the fullscreen map and the dashboard. **Esc** also returns to the dashboard. In fullscreen, the playback controls are in the toolbar above the map.

While paused or after completion, use **Previous event** to enter the recorded history. **Previous event** and **Next event** move through confirmed events in order. **Return to live** restores the current simulation position. Press **Resume** to continue a paused run.

Both initial plans use the open road network. The team plan uses the same hill-climbing budget as the default static solver. The simulator announces closures to the running team router. A van already traveling on a road finishes that leg, and the router replans from its next junction. The official evaluator checks the team's actual traversals. It also scores the organizer's greedy stop plan with evaluator routing under the same traffic, deadline, and scheduled closures.

#### Launch options

| Argument | Meaning |
|---|---|
| `[CASE.json]` | Path to one v2 input case. With the local benchmark the default is `examples/riverside_district.json`. |
| `--benchmark DIR` | Select another v2 evaluator. Defaults to local `data/benchmarks_v2/`. An alternate directory without a positional case uses its `cases/edge_closure_detour.json`. |
| `--visualizer FILE.html` | Select a compatible supplied visualizer HTML file. The runner looks beside the selected benchmark directory for `vizualizator (2).html` or `vizualizator.html`, then falls back to local `data/vizualizator.html`. |
| `--output DIR` | Directory for verified replay files. The runner creates it automatically on successful completion. The default is `live-output/`. Use a separate directory for each run you want to keep. |
| `--port N` | Browser server port on `127.0.0.1`. The default is `8765`. Pass `0` to let the OS choose a free port. |
| `--record` | Run to completion in the terminal, print the verified team and baseline results as JSON, and export the same files. Browser port and visualizer options are unused in this mode. |
| `-h`, `--help` | Display CLI usage and argument descriptions. |

The short official detour control and the daytime benchmark example also work as explicit case paths:

```bash
python3 -m scooter_solver.live_demo data/benchmarks_v2/cases/edge_closure_detour.json --port 0 --output live-output/control
python3 -m scooter_solver.live_demo data/benchmarks_v2/cases/easy_daytime_s100.json --port 0 --output live-output/daytime
```

On verified completion, the export contains `case.json` with observed closures, `solution.json` with the roads traveled, `evaluation.json` with official metrics, `live_trace.json` with the event history, `reroutes.json` with path changes, and `comparison.json` with the greedy plan, its evaluation, and the full closure schedule. To replay the recording, open `data/vizualizator.html` directly and load `case.json`, `solution.json`, and `reroutes.json` into the corresponding fields. A blocked or incomplete run shows its state in the browser. In terminal mode it exits with an error.

#### Run your own cases

Start with [the editable custom case](examples/custom_case.json). It closes `J → B` and `B → J` at minute 1. The van reroutes via `K` at minute 2, and the official result is **3.8 km, 8 minutes, and zero deficit**. Put additional cases under `my-cases/` and pass their relative JSON paths as the positional argument.

```bash
mkdir -p my-cases
cp examples/custom_case.json my-cases/my-test.json
python3 -m scooter_solver.live_demo my-cases/my-test.json --output live-output/my-test
python3 -m scooter_solver.live_demo my-cases/my-test.json --record --output live-output/my-test
```

The two launch commands show browser and terminal playback, respectively. Edit the copy to change the closure time, remove the closure with `"events": []`, or design your own map. The official v2 evaluator accepts custom cases that follow these rules:

- Set `version` to `2`, `distance_model` to `weighted_graph`, and `day_type` to `weekday`. Use a descriptive case `id`.
- Select a `period` of `morning`, `daytime`, `evening`, or `night`. Set `deadline_minutes` above zero and at or below 180, 420, 300, or 540 respectively.
- Give each node, directed edge, station, and truck a unique string ID within its list. Set each edge's `from` and `to` to different node IDs and give it a positive `distance_km` and positive `travel_minutes` for all four periods. The reverse direction is a separate edge. Node coordinates are optional.
- Connect stations to nodes with `node_id` and use nonnegative integers for `available` and `target`. Total stock must be 150–200 scooters and equal the sum of targets. Provide 2–5 trucks with valid `start_node_id`, `capacity: 10`, and `initial_load: 0`.
- For each road closure, set `at_minute` after zero and before the deadline, and list the directed roads to close in `edge_ids`.

To record every JSON file in your folder with a separate output directory, run this in Bash or Zsh:

```bash
for case_file in my-cases/*.json; do
  case_name=$(basename "$case_file" .json)
  python3 -m scooter_solver.live_demo "$case_file" --record --output "live-output/$case_name" || break
done
```

In PowerShell:

```powershell
Get-ChildItem my-cases -Filter *.json -File | ForEach-Object {
  py -3 -m scooter_solver.live_demo $_.FullName --record --output "live-output/$($_.BaseName)"
}
```

Each custom JSON is checked by the official evaluator in `data/benchmarks_v2/`. The benchmark report command selects cases by the official manifest, while the live launch command selects cases by file path.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Missing evaluator, case manifest, or HTML | Use the [local setup layout](#local-setup). Extract the archive so `benchmark.py` and `manifest.json` sit directly in `data/benchmarks_v2/`. The HTML belongs at `data/vizualizator.html`. |
| Port unavailable | Stop the old demo with **Ctrl+C** in its terminal, or launch with `--port 0` and open the new printed address. |
| The demo pauses with an original and replacement path | This is the reroute pause for the presentation. Press **Resume** to continue. |
| The live demo reports an incomplete plan | Inspect the dispatch event and the case's remaining stops or road closures. Use the published detour control to distinguish a case problem from a setup problem. |

## Materials

The local, ignored [benchmark v2](data/benchmarks_v2/README.md) contains 1,000 scenarios, the evaluator, nine control answers, and saved baselines. The supplied [visualizer](data/vizualizator.html), its [guide](data/VIZUALIZATOR_GUIDE.md), the [official slides](data/HackatonSlides.pdf), the [English benchmark guide](data/benchmark-readme.en.md), and the [evaluation rules](data/uniform-rules.en.md) are also in `data/`.

## Documents

- [Implementation and defense plan](HACKATHON_IMPLEMENTATION_PLAN.md)
- [Solver and simulation architecture](docs/architecture.md)
- [Repository instructions for agents](AGENTS.md)
- [Agent work log](docs/agent-work-log.md)
- [Presentation benchmark report](hackathon-output/benchmark-summary.md)
- [Timed defense plan and submission checklist](docs/presentation/plan.md)
- [Editable slide draft](docs/presentation/slides.md) and [supporting evidence](docs/presentation/evidence.md)

Generated run data in `hackathon-output/`, `benchmark-output/`, and `live-output/` stays local. Run the benchmark or record a replay to regenerate that evidence on another checkout.

## Deadlines

- December 2, 2026, 19:00 — One shared PDF with team assignments in Telegram.
- December 3, 2026, 08:50 — `TeamName.PDF` with a GitLab link in Moodle.
- December 3, 2026, from 11:00 — Defenses with up to 10 minutes for the presentation and 5 minutes for questions.

## Status

The solver, batch report, and simulation are ready for a local demonstration. The official evaluator confirmed all benchmark cases and the live run. Submission requires the actual team contributions, a PDF that follows the course rules, and a GitLab repository link.
