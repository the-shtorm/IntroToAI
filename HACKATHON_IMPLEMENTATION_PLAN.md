# Scooter rebalancing hackathon implementation and defense plan

## 1. Scope and success criteria

Build a Python prototype that decides how many scooters each van should move between zones, in what order to visit the zones, and which directed roads to take. For each case, finish by `deadline_minutes`, reach every zone’s target inventory, and leave all vans empty. Minimize total van kilometers among complete plans and report makespan, the time the last van finishes, as a separate metric.

Benchmark v2 supplies current and target inventories, 150–200 scooters, 2–5 initially empty vans with capacity 10, and road travel times for morning, daytime, evening, and night. Use the case’s period for travel times and its deadline for all vans. Pickup and drop-off are instantaneous, charging is automatic, and routes can end at their last stop. Demand forecasting and charging control are outside the prototype scope.

Deliver three pieces of evidence for the defense:

1. A team-generated allocation and per-van route sheets with pickup and drop-off counts, road sequences, travel times, and distances.
2. An official evaluator report for all 1,000 manifest cases, with completion counts, distance, makespan, and a paired comparison against greedy.
3. A one-button live simulation that injects a road closure after the vans start. Show the team router updating the affected path and completing the deliveries.

## 2. Supplied visualizer review

**Decision.** Use the supplied visualizer in the ignored `data/` directory for the live demo, offline replay, and route-sheet inspection. A local Python process sends its live state to that visualizer. Generate the benchmark comparison table from Python and use it in the slides.

| Capability | Supplied visualizer | Plan |
|---|---|---|
| Import a benchmark and team solution | Loads case and solution JSON. Accepts explicit `edge_ids`. | Reuse with the team’s evaluator-checked files. |
| Show allocation, inventory and van movement | Shows van-to-zone assignment, scooter inventory and targets, animated trips, and van loads. | Reuse for replay and show these values in the live demo for the selected case. |
| Show route sheets and per-case metrics | Lists stops, paths, times, distance, completion and remaining deficit. A stop with both a pickup and drop-off displays only the pickup. | Keep one action per stop for replay or use the team-generated route sheet when a stop has both actions. |
| Show a planned closure | Displays closures from case events. The browser’s automatic router can display a reroute when paths are omitted. | Use explicit paths for the full-solution comparison. |
| Inject a closure during travel and call the team router | In the standalone file, a road click resets the replay and schedules a closure at minute 0.001. | The live adapter feeds announced events and actual traversals to the renderer as the Python test day advances. |
| Compare the whole suite | Displays one case at a time. | Aggregate the evaluator output into a benchmark table for the deck. |

I checked the JS evaluator and road-click handler directly. The built-in detour scenario reproduced **4.9 km and 8 minutes** in both path modes. The automatic path showed one reroute and the explicit detour showed zero. An explicit path entering the closed road was rejected. The HTML has its own JavaScript replay implementation, so use the unmodified official Python evaluator for scoring and the live session event log for team replans.

Source pointers in `vizualizator.html`: `buildEvents` and `rebuild` at lines 561–608, `evaluateV2` at 426–516, playback at 980–993, and road clicks at 1019–1037. See also §§ 3, 5–7 of `VIZUALIZATOR_GUIDE.md`.

## 3. Solver and benchmark implementation

### Course algorithm requirement

First-improvement hill climbing optimizes allocation and stop order. Uniform-cost search finds feasible roads for the planned stops and the live detours. The greedy assignment pass supplies the hill climber’s starting schedule. The benchmark and live demo both run the two course algorithms by default. [Official brief, slide 20](data/HackatonSlides.pdf) · [Implementation and regression](docs/architecture.md#course-algorithm-implementation)

| Stage | Implementation | Acceptance |
|---|---|---|
| **Case and solution contracts** | Parse station, road, and van IDs separately. Build directed adjacency lists and index road closure times. Export exactly `{"routes": [...]}` with `truck_id` and ordered `stops`. A stop has `station_id`, integer pickup or drop-off counts, and explicit `edge_ids` for the preceding leg. Use `[]` for a same-node stop. | All nine control results reproduce via the official evaluator. A team check rejects missing or malformed explicit paths. |
| **First feasible plan** | Compute each station’s surplus or deficit. Pair pickups and deliveries in jobs of up to 10 scooters. Assign jobs greedily using estimated completion time and travel distance. Use earliest-arrival Dijkstra, equivalent to uniform-cost search on these road costs, for the paths. Include the travel from each van’s actual start or most recent stop. | The team planner produces complete explicit solutions on the control cases and sampled easy, medium and hard cases, then on the manifest. |
| **Hill-climbing allocation** | Keep the feasible plan as the incumbent. Try exchanging destinations between equal-sized transfers, moving transfers across vans, changing stop order, and replacing legs with shorter paths. Recompute and replay changed schedules. Continue from the first feasible improvement within the fixed search budget. | Compare paired complete cases in both km and minutes. Use makespan as a tiebreaker. |
| **Suite runner and exports** | Iterate `manifest.json`, check the solution schema and call the official evaluator for each team output. Save all rows, including incomplete cases and errors. Export per-van sheets from the evaluated visits and traversals. | A teammate can reproduce the report with one documented command and inspect a case without rerunning the whole suite. |

### Routing and feasibility rules

- Allow entry onto a road only if it is open at the departure time. Apply closures before departures at the same simulated minute. A van already on a road can finish traversing it.
- Process stops in chronological order across vans. At each stop unload before loading. Keep station stock nonnegative and van load within `0..capacity`. Final station stock must equal the targets.
- Use the earliest feasible arrival to seed routes and meet deadlines. Try shorter-distance leg candidates as a separate search step and replay them with their actual traffic times and closures. If search runs out of time, keep the last valid incumbent.
- Static benchmark runs can use the provided closure schedule. Initialize the live router with the open graph and deliver events only when they occur.
- Compare complete runs before comparing mileage. The evaluator can return a successful process exit with `complete: false`; check the field explicitly.

### Benchmark evidence and files

| Output | Contents |
|---|---|
| `solution.json` | Official route format with explicit road IDs on every leg. |
| `evaluation.json` | Official evaluator output, including completion, remaining deficit, makespan, distance, traversals and visits. |
| `route_sheets.md` | Van, stop, pickup, drop-off, load after stop, incoming road IDs, leg travel time, arrival minute and distance. |
| `benchmark.csv` | Case, difficulty, period, method, status, complete, unmet target, distance, makespan, runtime and error, if any. |
| `live_trace.json` | Demo commands and timestamps, road closures, previous and replacement paths, van traversals and stops. |

Use the same manifest, evaluator version and deadlines for each method. The archive has **331 easy, 330 medium, 330 hard and 9 controls**. The supplied greedy baseline was verified complete on all 1,000 cases. Its routes can be saved as explicit legs without changing the scores by slicing the evaluator’s traversals at each visit’s cumulative `edges_traversed`. Label this baseline **bundled greedy with evaluator routing**. For a comparison that isolates allocation and stop-order gains, also run greedy’s stop plan through the team’s router if time permits.

In the deck report complete cases out of total cases, paired van-kilometer change, and median makespan per difficulty with the paired makespan change. Include the denominator for mileage comparisons and show a representative per-case result. Use measured team results when available. The archive’s reference routes validate replay, and the slides supply no combined score for km and minutes.

Official verification command from the repository root:

```text
python3 data/benchmarks_v2/benchmark.py evaluate data/benchmarks_v2/cases/edge_closure_detour.json solution.json
```

## 4. Live demo using the supplied visualizer

**Demo.** The local Python server reads the supplied HTML from disk and attaches a playback adapter when serving it. The supplied visualizer renders the city map, vans, inventory, and route sheets. Python owns the simulated events, routing, and official verification. The browser animates each van between server updates.

| Component | Implementation |
|---|---|
| **Simulation state** | Store current minute, station stock, active closures, and each van’s load, next stop and completed visits. For an in-flight van retain the edge and its entry and exit time. Keep actual traversal history and the current route suffix. |
| **Controls** | Start with **Play test day**. The presentation view pauses at reroutes by default. **Resume** continues playback, **Next event** advances by one dispatch event, and the timeline lets the presenter inspect earlier events. Press **Replay test day** after completion to start a new run. The server binds to loopback. |
| **Closure handling** | Hold case events outside the initial plan and apply their directed road IDs as the clock reaches each scheduled minute. Preserve visits and in-flight traversals. At the next junction, reroute the affected van to its pending stop. Report a blocked or deadline-infeasible route if the remaining plan cannot be completed. |
| **Map and evidence** | The map shows the traffic period, actual traversals, and closures. The live log records original and replacement paths. The final scorecard compares the verified team and greedy results under the same test-day conditions. |
| **Export** | Serialize actual driven edges per stop into explicit `edge_ids` and record observed closures in a copy of the demo case. Save verifier output, the event log and a `comparison.json` with the greedy plan, scores, and full schedule. |

### Demo and regression checks

1. Launch the default [Riverside District case](examples/riverside_district.json), point out **Evening traffic**, and press **Play test day**. At minute 2.5, the West–East crossing closes while `v0` is still on Depot → West.
2. Playback pauses on the reroutes at West (minute 4) and Harbor (50.4). The Harbor reroute avoids Market–Quay, which closes at minute 32.8. The event panel shows both original and replacement paths.
3. All 58 scooters reach their targets. The evaluator confirms **97.20 km, 73.7 minutes, and zero deficit**. Greedy covers **128.30 km in 96.3 minutes**, with zero deficit under the same conditions. The official `edge_closure_detour` benchmark control remains available as an explicit case and verifies at 4.9 km and 8 minutes.
4. Test a closure exactly at a departure, a closure on the edge a van has already entered, an alternate event time and a case with no remaining path. Confirm completed pickups are never repeated, van load is conserved, and rejected paths are labeled.
5. Keep a verified offline replay and a saved live trace for the defense backup. Label each as recorded evidence when presenting it.

## 5. Work split and milestones

| Owner to assign | Work and handoff |
|---|---|
| **Planning and routing** | Case data model, greedy feasibility, Dijkstra and distance search. Hand off an explicit single-case result and the reusable router. |
| **Evaluation and evidence** | Official evaluator integration, manifest runner, strict path checks, route sheets and benchmark table. Run control cases before the full suite. |
| **Simulation and demo** | Event-driven state, live view, deterministic closure fixture, screenshot or recording backup. Start against the supplied reference stop allocation while the planner is being built. |
| **Deck and release** | Collect names and actual contributions, integrate figures and results, confirm GitLab access, export the PDF and rehearse the demo. This owner can also cover another workstream. |

Set the contracts and assign owners first. Run the controls and sample cases next, and get the live closure calling the team router. Freeze a complete benchmark run and a working demo before mileage tuning or presentation polish. Before the Moodle deadline, run the demo on the presentation machine offline, verify the exported PDF and rehearse transitions between speakers.

## 6. Defense presentation

The [timed defense plan](docs/presentation/plan.md) maps the 10-slide sequence to the official requirements, grading, and submission schedule. It reserves 8:30 of the allowed 10 minutes and includes live demo cues and Q&A prompts. The [editable slide draft](docs/presentation/slides.md) and [evidence pack](docs/presentation/evidence.md) contain the slide text, a fill-in team slide, route sheets, benchmark figures, and recorded demo screenshots.

## Source materials

- [Official slides](data/HackatonSlides.pdf), slides 15 and 17–25 for submissions, grading, requirements and scope.
- [Benchmark v2](data/benchmarks_v2/), including `manifest.json`, `benchmark.py`, `README.md`, `reference/` and the saved greedy results.
- [Common evaluation rules](data/uniform_rules_for_everyone.txt) for the proposed explicit-path comparison and limits of static closure checks.
- [Supplied visualizer](data/vizualizator.html) and [guide](data/VIZUALIZATOR_GUIDE.md) for replay behavior and integration.
