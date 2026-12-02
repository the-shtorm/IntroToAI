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

Run commands from the Git repository root. The solver uses Python 3.10+ and the standard library. The examples assume the unpacked benchmark v2 is in the sibling directory `../benchmarks_v2`.

```text
python -m scooter_solver solve ../benchmarks_v2/cases/edge_closure_detour.json --output ../solution.json
python ../benchmarks_v2/benchmark.py evaluate ../benchmarks_v2/cases/edge_closure_detour.json ../solution.json
python -m unittest discover -s tests -v
```

The solution JSON contains only `routes`. Each route contains `truck_id` and ordered `stops`. Each stop has `station_id`, one action (`pickup` or `drop`), and explicit `edge_ids` for the preceding leg, including the first leg from the van's starting node. Use `[]` when the van is already at the required node. Check that the evaluator returns `"complete": true`. It also reports distance, travel time, and stop history.

To find the first plan, the greedy pass considers reachable pickup and delivery pairs and eligible vans. It ranks assignments by earliest transfer completion, then lowest added distance. If it gets stuck, it tries three additional selection orders. Dijkstra's algorithm finds paths by travel time on the directed graph. A road closure applies at edge entry, including equality within a tolerance of `1e-9` minutes. A van already on the edge finishes crossing it. `Router.find_path(start_node, goal_node, depart_minute, closure_state)` takes the current time and a mapping from each known closed edge ID to its closure minute.

With `--improve-budget 0`, the solver returns the first complete plan. By default, it tries up to 160 changes. It reorders paired pickups and deliveries, moves and swaps them between vans, and tries shorter roads. It recalculates changed legs and replays all stops chronologically. It compares complete plans by total distance and uses makespan to break ties. Local search and the search for shorter legs under closures are heuristic.

The solver reads each empty van's capacity and starting node from the case. In balanced cases, final inventories match the targets exactly. In synthetic cases with an overall surplus, extra scooters can remain at stations. The official evaluator uses the published format with balanced inventory and its own corpus limits. The CLI uses distinct exit codes for invalid input (2), overall scooter shortage (3), and heuristic failure (4).

### Full benchmark v2

```text
python -m scooter_solver.benchmark_suite ../benchmarks_v2 --output ../hackathon-output/benchmark --jobs 6 --compare-team-routing
```

The command checks input hashes against the manifest, verifies solutions with the official evaluator, and writes every run to `benchmark.csv`. The `cases/<id>/team/` and `cases/<id>/greedy/` folders contain explicit solutions, evaluations, and `route_sheets.md` files showing van assignments, stop actions, roads, and timing for each leg. `summary.md` breaks down results by difficulty. Use `--case <id>` to run a single case or `--compare-team-routing` to add a comparison with the same router for both stop plans.

Both methods completed **1,000 of 1,000 cases**. The team solver drove **76,681.59 km** compared with **101,239.60 km** for bundled greedy with evaluator routing, a **24.26%** reduction. Median makespan was 50.22 versus 58.10 minutes, and the median paired change was −8.00 minutes. With the same router for both stop plans, the team plan reduced distance by 24.03%. These comparisons measure heuristic performance on the published corpus.

### Live road closure

`--benchmark` and `--visualizer` point to the supplied materials. If they are unpacked in a sibling `data` folder, run this from the repository root.

```text
python -m scooter_solver.live_demo --benchmark ../data/benchmarks_v2 --visualizer ../data/vizualizator.html --output ../hackathon-output/live-replay
```

Open the URL printed in the terminal, usually [the local visualizer on port 8765](http://127.0.0.1:8765). Leave the terminal running during the demo. If the port is occupied, add `--port 8768`. The default case is `edge_closure_detour`. The local server works offline.

1. Press **Play test day**. The first van picks up six scooters at A. At minute 1, watch the road between X and D turn into a red dashed line while the van continues toward X.
2. The run pauses at the reroute on minute 2. Point out the original path `X → D` and the highlighted detour `X → C → D`. Select a previous event to review its map position and transfer details, then press **Return to live**.
3. Use **Next event** to advance to the next dispatch event, or **Resume** to finish the run. The official evaluator verifies the actual roads traveled and the results show **4.9 km, 8 minutes, and zero scooter deficit**.

Use **Pause** to stop between events. **Pause on reroute** is enabled at startup. **Map only** expands the map while keeping playback controls and results visible. Expand **Allocation, legend and route sheets** under the timeline for the per-van details.

The initial plan starts with the roads open. The simulator announces closures to the team router at their scheduled times. A van already traveling on a road finishes that leg. The router replans from its next junction.

For a regular daytime case with more stops, pass `../data/benchmarks_v2/cases/easy_daytime_s100.json` as the positional argument. Its closure arrives at minute 2, the router replans at minute 7.09, and the verified run finishes at **14.92 km in 18.95 minutes**.

Add `--record` to run and export the same scenario from the terminal. The export contains `case.json` with the actual closures, `solution.json` with the roads traveled, `evaluation.json`, `live_trace.json`, and `reroutes.json`. To replay the recording, open the supplied visualizer file directly and load `case.json`, `solution.json`, and `reroutes.json` into the corresponding fields.

## Materials

The benchmark (`benchmarks_v2`), course slides, supplied visualizer (`vizualizator.html`), and visualizer guide live outside the Git repository.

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
