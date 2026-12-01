# Scooter rebalancing hackathon implementation and defense plan

## 1. Scope and success criteria

Build a Python prototype that decides how many scooters each van should move between zones, in what order to visit the zones, and which directed roads to take. For each case, finish by `deadline_minutes`, reach every zone’s target inventory, and leave all vans empty. Minimize total van kilometers among complete plans and report makespan, the time the last van finishes, as a separate metric.

Benchmark v2 supplies current and target inventories, 150–200 scooters, 2–5 initially empty vans with capacity 10, and road travel times for morning, daytime, evening, and night. Use the case’s period for travel times and its deadline for all vans. Pickup and drop-off are instantaneous, charging is automatic, and routes can end at their last stop. Demand forecasting and charging control are outside the prototype scope.

Deliver three pieces of evidence for the defense:

1. A team-generated allocation and per-van route sheets with pickup and drop-off counts, road sequences, travel times, and distances.
2. An official evaluator report for all 1,000 manifest cases, with completion counts, distance, makespan, and a paired comparison against greedy.
3. A live simulation in which the presenter injects a road closure after the vans start. Show the team router updating the affected path and completing the deliveries.

## 2. Supplied visualizer review

**Decision.** Use `vizualizator.html` for offline replay and route-sheet inspection. Build a small team-owned live view for the closure demo. Generate the benchmark comparison table from Python and use it in the slides.

| Capability | Supplied visualizer | Plan |
|---|---|---|
| Import a benchmark and team solution | Loads case and solution JSON. Accepts explicit `edge_ids`. | Reuse with the team’s evaluator-checked files. |
| Show allocation, inventory and van movement | Shows van-to-zone assignment, scooter inventory and targets, animated trips, and van loads. | Reuse for replay and show these values in the live demo for the selected case. |
| Show route sheets and per-case metrics | Lists stops, paths, times, distance, completion and remaining deficit. A stop with both a pickup and drop-off displays only the pickup. | Keep one action per stop for replay or use the team-generated route sheet when a stop has both actions. |
| Show a planned closure | Displays closures from case events. The browser’s automatic router can display a reroute when paths are omitted. | Use explicit paths for the full-solution comparison. |
| Inject an unexpected closure and call the team router | A road click stops playback, resets the clock to zero, and rebuilds the replay with the closure at minute 0.001. Start only advances the playback clock. Explicit paths through closed roads are rejected. | Implement a live session that accepts the event at the current clock and updates outstanding paths. |
| Compare the whole suite | Displays one case at a time. | Aggregate the evaluator output into a benchmark table for the deck. |

I checked the JS evaluator and road-click handler directly. The built-in detour scenario reproduced **4.9 km and 8 minutes** in both path modes. The automatic path showed one reroute and the explicit detour showed zero. An explicit path entering the closed road was rejected. The HTML has its own JavaScript replay implementation, so use the unmodified official Python evaluator for scoring and the live session event log for team replans.

Source pointers in `vizualizator.html`: `buildEvents` and `rebuild` at lines 561–608, `evaluateV2` at 426–516, playback at 980–993, and road clicks at 1019–1037. See also §§ 3, 5–7 of `VIZUALIZATOR_GUIDE.md`.

## 3. Solver and benchmark implementation

| Stage | Implementation | Acceptance |
|---|---|---|
| **Case and solution contracts** | Parse station, road, and van IDs separately. Build directed adjacency lists and index road closure times. Export exactly `{"routes": [...]}` with `truck_id` and ordered `stops`. A stop has `station_id`, integer pickup or drop-off counts, and explicit `edge_ids` for the preceding leg. Use `[]` for a same-node stop. | All nine control results reproduce via the official evaluator. A team check rejects missing or malformed explicit paths. |
| **First feasible plan** | Compute each station’s surplus or deficit. Pair pickups and deliveries in jobs of up to 10 scooters. Assign jobs greedily using estimated completion time and travel distance. Use earliest-arrival Dijkstra, equivalent to uniform-cost search on these road costs, for the paths. Include the travel from each van’s actual start or most recent stop. | The team planner produces complete explicit solutions on the control cases and sampled easy, medium and hard cases, then on the manifest. |
| **Distance improvement** | Keep the feasible plan as the incumbent. Try moving pickup–delivery pairs between vans, changing job order, swapping full routes, and replacing legs with shorter paths. Recompute timed paths from the first changed stop and validate each accepted candidate. Bound search per case and use deterministic ties. | Compare paired complete cases in both km and minutes. Use makespan as an internal tie-breaker, and describe the result as the best plan found by the heuristic. |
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

Official verification command from the project root after unpacking the benchmark:

```text
python benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/edge_closure_detour.json solution.json
```

## 4. Team live visualizer

**MVP.** A browser page backed by a local Python process. The page renders the directed city graph on a canvas and sends controls to the Python simulation. Python owns the clock, planning, and event history, so the demo runs the same router as the batch tool and works offline.

| Component | Implementation |
|---|---|
| **Simulation state** | Store current minute, station stock, active closures, and each van’s load, next stop and completed visits. For an in-flight van retain the edge and its entry and exit time. Keep actual traversal history and the current route suffix. |
| **Controls** | Start demo, advance to a chosen minute or next event, close the selected road now, continue to completion, and reset. Apply one command at a time. Bind the server to loopback and use the case’s road IDs for selection. |
| **Closure handling** | Timestamp the transition at the current simulated minute. Mark both directions when closing a bidirectional road. Keep visits and traversals already executed. At the next junction, reroute the affected van to its pending stop through the open graph, then recompute later legs and ETAs. Report a blocked or deadline-infeasible route if the remaining plan cannot be completed. |
| **Map and evidence** | Distinguish traveled roads, the superseded path and the replacement path. Show the closure and replanning times, van load, station current/target counts, clock and completion status. Show final distance and makespan from official replay. |
| **Export** | Serialize actual driven edges per stop into explicit `edge_ids` and serialize the observed closures into a copy of the demo case. Replay those files with official Python. Keep the event log as evidence of when the team router was called. |

Build in this order: implement the event-driven state and trace in Python, validate the trace end to end, then wire up the canvas and controls. A deterministic step-through is sufficient for the first defense-ready version. Add smooth playback only after the closure flow is reliable.

### Demo and regression checks

1. Load `edge_closure_detour` with its reference stop allocation and start planning with future closures withheld. Show van `v0` picking up six scooters at A and its initial path via X to D.
2. Advance to minute 1 while the van travels A → X. Close X → D and D → X. Show the unchanged clock and load as the van continues to X.
3. At minute 2, show the team router replacing the remaining path with X → C → D. Continue until both vans deliver and empty their loads. The reference allocation gives **4.9 km, 8 minutes, and zero remaining deficit** with this closure. Show the measured replay result.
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

| Slide | What to show | Target time |
|---|---|---:|
| 1. Problem and goal | Inventory imbalance, van constraints, and the two metrics. | 40 s |
| 2. Responsibilities | Actual contributions for every member and any inactive members, as requested. | 30 s |
| 3. Method | Surplus and deficit allocation, uniform-cost search for roads, timed feasibility and mileage improvement. | 80 s |
| 4. Allocation and route sheet | One benchmark’s van assignments, stop actions, road segments and timestamps. | 50 s |
| 5. Benchmark results | Completion by difficulty, paired km and makespan against the labeled greedy baseline, and what the results support. | 70 s |
| 6. Live prototype | Start, advance, inject the closure, show the reroute and finish with official replay metrics. | 150 s |
| 7. Pros, cons and future work | Separate slides for pros and cons and for future work. Discuss feasibility checks, heuristic limits and one next improvement. | 65 s |
| 8. Source and credits | GitLab link and a slide identifying any extra functionality used from other teams. Credit the shared visualizer if it is used. | 25 s |

The grading allocates 3% to the benchmark prototype demo, 2% to methodology and algorithms, and 2% to individual impact. Presentation quality, pros and cons, and future work are worth 1% each. Problem-related extra functionality can earn a 1% bonus.

The suggested speaking time is **8 minutes 30 seconds**. The defense allows **at most 10 minutes plus 5 minutes of Q&A**. Prepare to explain why the fastest path can differ from the shortest path, how van capacity is checked, and what makes the replan live.

- **December 2, 2026 at 19:00** — Submit the single team-allocation PDF in the Telegram chat.
- **December 3, 2026 at 08:50** — One member submits `TeamName.PDF` to Moodle. Include the GitLab source link. Keep that repository private until the submission deadline, then make it public as instructed.
- **December 3, 2026 from 11:00** — Defenses begin. Check queue and auditorium by 10:30. The prototype demo is mandatory and team members must attend in person unless formally excused.

The algorithm choice, build sequence and slide timings above are implementation decisions. Use algorithms covered in Introduction to AI as the core of the defense and be prepared to explain each member’s contribution.

## Source materials

- `HackatonSlides.pdf`, slides 15 and 17–25 for submissions, grading, requirements and scope.
- `benchmarks_v2.zip`, especially `manifest.json`, `benchmark.py`, `README.md`, `reference/` and the saved greedy results.
- `uniform_rules_for_everyone.txt` for the proposed explicit-path comparison and limits of static closure checks.
- `vizualizator.html` and `VIZUALIZATOR_GUIDE.md` for replay behavior and integration.
