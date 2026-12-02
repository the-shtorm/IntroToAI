# IntroToAI scooter dispatch hackathon

A team prototype for the Introduction to AI hackathon in Lecture 14. It uses vans to rebalance shared scooters across a city.

## Problem

Given a city map and the current and target scooter counts in every zone, the prototype determines:

- How many scooters each van picks up or drops off at each stop.
- The order in which the vans visit zones.
- The directed roads each van takes, represented by `edge_ids`.

Each benchmark v2 case has 150–200 scooters and 2–5 vans with capacity for 10 scooters each. Vans start and finish empty and can finish anywhere on the map. All target inventories must be met by `deadline_minutes`. Travel time depends on the time of day.

The solver minimizes total van distance in kilometers among the complete plans it finds. It also reports makespan, the time the last van finishes. Demand forecasting and charging management are outside the project scope.

For benchmark runs, the solver knows the published closure schedule in advance. During the live demo, the simulation passes each closure to the router at its scheduled time. An affected van finishes its current road and reroutes at the next junction.

## Approach

1. **Find a feasible plan.** Calculate surplus and deficit at each station, split transfers into batches of up to 10 scooters, assign them greedily to vans, and find paths with Dijkstra's algorithm (uniform-cost search) using departure times and road closures.
2. **Reduce distance.** Use bounded deterministic local search to move or swap transfers across vans, reorder stops, and try shorter legs. Retain feasible plans and return the best one found within the search budget.
3. **Simulate the test day.** Run the team solver in a local Python process and follow the vans and road closures on the supplied browser visualizer.

## Run and verify

Use Python 3.10+ and run the commands from the repository root. The checkout includes the benchmark, evaluator, saved baselines, and browser visualizer. The Python tools use the standard library.

```bash
git clone --branch interface_v2 https://github.com/the-shtorm/IntroToAI.git
cd IntroToAI
python3 -m scooter_solver.live_demo
```

For static planning and verification, or to run the project and evaluator tests:

```bash
python3 -m scooter_solver solve data/benchmarks_v2/cases/edge_closure_detour.json --output solution.json
python3 data/benchmarks_v2/benchmark.py evaluate data/benchmarks_v2/cases/edge_closure_detour.json solution.json
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s data/benchmarks_v2 -p 'test_*.py' -v
```

The solution JSON contains only `routes`. Each route contains `truck_id` and ordered `stops`. Each stop has `station_id`, one action (`pickup` or `drop`), and explicit `edge_ids` for the preceding leg, including the first leg from the van's starting node. Use `[]` when the van is already at the required node. Check that the evaluator returns `"complete": true`. It also reports distance, travel time, and stop history.

To find the first plan, the greedy pass considers reachable pickup and delivery pairs and eligible vans. It ranks assignments by earliest transfer completion, then lowest added distance. If it gets stuck, it tries three additional selection orders. Dijkstra's algorithm finds paths by travel time on the directed graph. A road closure applies at edge entry, including equality within a tolerance of `1e-9` minutes. A van already on the edge finishes crossing it. `Router.find_path(start_node, goal_node, depart_minute, closure_state)` takes the current time and a mapping from each known closed edge ID to its closure minute.

With `--improve-budget 0`, the solver returns the first complete plan. By default, it tries up to 160 changes. It reorders paired pickups and deliveries, moves and swaps them between vans, and tries shorter roads. It recalculates changed legs and replays all stops chronologically. It compares complete plans by total distance and uses makespan to break ties. Local search and the search for shorter legs under closures are heuristic.

The solver reads each empty van's capacity and starting node from the case. In balanced cases, final inventories match the targets exactly. In synthetic cases with an overall surplus, extra scooters can remain at stations. The official evaluator uses the published format with balanced inventory and its own corpus limits. The CLI uses distinct exit codes for invalid input (2), overall scooter shortage (3), and heuristic failure (4).

### Full benchmark v2

```bash
python3 -m scooter_solver.benchmark_suite
```

The runner reads the bundled manifest and creates `benchmark-output/` automatically. To run one manifest case or speed up a full run:

```bash
python3 -m scooter_solver.benchmark_suite --case edge_closure_detour --output benchmark-output/control
python3 -m scooter_solver.benchmark_suite --jobs 6 --compare-team-routing
```

The runner checks input hashes against the manifest, verifies solutions with the official evaluator, and writes every run to `benchmark.csv`. The `cases/<id>/team/` and `cases/<id>/greedy/` folders contain explicit solutions, evaluations, and `route_sheets.md` files. `summary.md` breaks down results by difficulty. Repeat `--case ID` to select several manifest cases. `--compare-team-routing` adds a comparison that uses the team router for both stop plans. For an alternate benchmark bundle, pass its directory as the first argument.

Both methods completed **1,000 of 1,000 cases**. The team solver drove **76,681.59 km** compared with **101,239.60 km** for bundled greedy with evaluator routing, a **24.26%** reduction. Median makespan was 50.22 versus 58.10 minutes, and the median paired change was −8.00 minutes. With the same router for both stop plans, the team plan reduced distance by 24.03%. These comparisons measure heuristic performance on the published corpus.

### Live road closure

```bash
python3 -m scooter_solver.live_demo
```

Open the address printed in the terminal, usually [the local visualizer on port 8765](http://127.0.0.1:8765). Leave the terminal running during the demo and use **Ctrl+C** there to stop the server. If the port is occupied, add `--port 8768`. The default case is `edge_closure_detour`. The local server works offline.

1. Press **Play test day**. The first van picks up six scooters at A. At minute 1, watch the road between X and D turn into a red dashed line while the van continues toward X.
2. The run pauses at the reroute on minute 2. Point out the original path `X → D` and the highlighted detour `X → C → D`. Press **Previous event** to review the closure and **Return to live** to restore the paused run.
3. Use **Next event** to advance to the next dispatch event, or **Resume** to finish the run. The official evaluator verifies the actual roads traveled and the results show **4.9 km, 8 minutes, and zero scooter deficit**.

Use **Pause** to stop between events. **Pause on reroute** is enabled at startup. **Map only** expands the map while keeping playback controls and results visible. Expand **Allocation, legend and route sheets** under the timeline for the per-van details.

On the map, **Fit** recenters the whole road network after panning or zooming. Press **F** on the keyboard or use the **Full screen** button to switch between the fullscreen map and the dashboard. **Esc** also returns to the dashboard. In fullscreen, the playback controls are in the toolbar above the map.

While paused or after completion, use **Previous event** to enter the recorded history. **Previous event** and **Next event** move through confirmed events in order. **Return to live** restores the current simulation position. Press **Resume** to continue a paused run.

The initial plan starts with the roads open. The simulator announces closures to the team router at their scheduled times. A van already traveling on a road finishes that leg. The router replans from its next junction.

#### Launch options

| Argument | Meaning |
|---|---|
| `[CASE.json]` | Path to one v2 input case. By default the runner uses `cases/edge_closure_detour.json` from the selected benchmark directory. |
| `--benchmark DIR` | Select another v2 benchmark directory containing `benchmark.py` and the default case under `cases/`. The checkout supplies `data/benchmarks_v2/`. |
| `--visualizer FILE.html` | Select a compatible supplied visualizer HTML file. The runner looks beside the selected benchmark directory for `vizualizator (2).html` or `vizualizator.html`, then falls back to the bundled HTML. |
| `--output DIR` | Directory for verified replay files. The runner creates it automatically on successful completion. The default is `live-output/`. Use a separate directory for each run you want to keep. |
| `--port N` | Browser server port on `127.0.0.1`. The default is `8765`. Pass `0` to let the OS choose a free port. |
| `--record` | Run to completion in the terminal, print the official metrics as JSON, and export the same files. Browser port and visualizer options are unused in this mode. |
| `-h`, `--help` | Display CLI usage and argument descriptions. |

For a bundled daytime case with more stops:

```bash
python3 -m scooter_solver.live_demo data/benchmarks_v2/cases/easy_daytime_s100.json --port 0 --output live-output/daytime
```

On verified completion, the export contains `case.json` with the actual closures, `solution.json` with the roads traveled, `evaluation.json` with official metrics, `live_trace.json` with the event history, and `reroutes.json` with path changes. To replay the recording, open `data/vizualizator.html` directly and load `case.json`, `solution.json`, and `reroutes.json` into the corresponding fields. A blocked or incomplete run shows its state in the browser. In terminal mode it exits with an error.

#### Run your own cases

Start with [the editable custom case](examples/custom_case.json). It closes `J → B` and `B → J` at minute 1. The van reroutes via `K` at minute 2, and the official result is **3.8 km, 8 minutes, and zero deficit**. The positional argument accepts a JSON file in any folder.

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

Each custom JSON is checked by the bundled evaluator. The benchmark report command selects cases by the official manifest, while the live launch command selects cases by file path.

## Materials

The supplied [benchmark v2](data/benchmarks_v2/README.md) contains 1,000 scenarios, the evaluator, nine control answers, and saved baselines. The supplied [visualizer](data/vizualizator.html) and its [guide](data/VIZUALIZATOR_GUIDE.md) are in the same `data/` directory.

## Documents

- [Implementation and defense plan](HACKATHON_IMPLEMENTATION_PLAN.md)
- [Repository instructions for agents](AGENTS.md)
- [Agent work log](docs/agent-work-log.md)

## Deadlines

- December 2, 2026, 19:00 — One shared PDF with team assignments in Telegram.
- December 3, 2026, 08:50 — `TeamName.PDF` with a GitLab link in Moodle.
- December 3, 2026, from 11:00 — Defenses with up to 10 minutes for the presentation and 5 minutes for questions.

## Status

The solver, batch report, and simulation are ready for a local demonstration. The official evaluator confirmed all benchmark cases and the live run. Submission requires the actual team contributions, a PDF that follows the course rules, and a GitLab repository link.
