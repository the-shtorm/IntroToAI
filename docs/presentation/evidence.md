# Presentation evidence

The [slide draft](slides.md) uses the official benchmark results and a separate team-authored live scenario. The figures below identify the source and scoring conditions for each.

## Course algorithm evidence

| Course algorithm | What the checker can verify |
| --- | --- |
| First-improvement hill climbing | The allocation regression changes which donors supply the destinations and reduces the test plan from 16 km to 4 km. The same optimizer changes the assigned van for the 10-scooter Harbor → Arena transfer in the live demo. [Allocation regression](../../tests/test_solver.py) · [Live scenario](#live-scenario) |
| Uniform-cost search | In the official detour control and the live demo, the router checks road availability at entry and produces explicit detours to the assigned stations. [Worked benchmark route](#worked-benchmark-route) · [Recorded live reroutes](../../hackathon-output/riverside-hill-climbing/reroutes.json) |

[Course requirement and code links](../../README.md#course-algorithm-compliance)

## Official benchmark v2

The full run covers 331 easy, 330 medium, 330 hard, and 9 control cases. Both methods completed all **1,000 cases**, reached every target, and met every deadline. The team planner used its default improvement budget of 160 and submitted explicit paths. The benchmark archive supplies the greedy stop plan, whose roads come from evaluator routing. [Dated benchmark report and raw data](../../hackathon-output/benchmark-summary.md) · [Official case manifest](../../data/benchmarks_v2/manifest.json)

| Metric | Team | Bundled greedy | Paired result |
| --- | ---: | ---: | ---: |
| Total mileage | 76,625.23 km | 101,239.60 km | 24,614.37 km lower (24.31%) |
| Median makespan | 50.00 min | 58.10 min | Median per-case difference −8.47 min |
| Completed and met targets | 1,000 | 1,000 | 1,000 complete pairs |

Distance fell on 929 cases, and both distance and makespan fell on 789. The mileage percentage uses the two mileage totals. The median paired time change uses the median of the 1,000 per-case differences. With the same router for both stop plans, the team drove 24.12% less. The team's budget-0 plans covered 78,131.49 km, so the hill climber saved 1,506.26 km over its starting plans. Donor–destination pairings changed in 304 cases compared with the previous solver. [Complete tables and methods](../../hackathon-output/benchmark-summary.md)

## Worked benchmark route

Case `edge_closure_detour` uses morning traffic. Both vans start at a pickup station. Road X–D closes at minute 1. The published instance requires 12 scooters delivered to station `d` at node D. [Input](../../data/benchmarks_v2/cases/edge_closure_detour.json) · [Full team route sheets](../../hackathon-output/benchmark-2026-12-03-hill-climbing/cases/edge_closure_detour/team/route_sheets.md)

| Van | Minute | Node | Task | Incoming road travel | Load after stop |
| --- | ---: | --- | --- | --- | ---: |
| `v0` | 0 | A | Pick up 6 at `a` | Already at A | 6 |
| `v0` | 8 | D | Drop 6 at `d` | A → X (2 min), X → C (3 min), C → D (3 min) | 0 |
| `v1` | 0 | B | Pick up 6 at `b` | Already at B | 6 |
| `v1` | 3 | D | Drop 6 at `d` | B → D (3 min) | 0 |

`v0` drives 3.40 km and `v1` drives 1.50 km. The case totals **4.90 km**, an **8-minute makespan**, and **zero deficit**. [Official evaluation](../../hackathon-output/benchmark-2026-12-03-hill-climbing/cases/edge_closure_detour/team/evaluation.json)

## Live scenario

Riverside District contains **16 junctions, 48 directed roads, 12 stations, 190 scooters, and 4 vans**. It moves **58 scooters** in evening traffic before a **120-minute** deadline. Hill climbing moves a 10-scooter Harbor → Arena transfer from `v0` to `v2` before dispatch. Both methods plan on the open graph, then face the same scheduled closures. [Scenario JSON](../../examples/riverside_district.json) · [Full comparison and greedy plan](../../hackathon-output/riverside-hill-climbing/comparison.json)

| Simulated minute | Evidence to show |
| ---: | --- |
| 2.5 | West–East closes while `v0` is on Depot → West. |
| 4.0 | At West, `v0` replaces `West → East → Central` with `West → Park → North → East → Central`. |
| 32.8 | Market–Quay closes. |
| 50.4 | At Harbor, `v2` replaces the route through Quay and Lock with `Harbor → Market → South → Arena → Terminal`. |
| 73.7 | The last team van finishes. All target stocks are met and all vans are empty. |

| Final metric | Team | Greedy | Team saving |
| --- | ---: | ---: | ---: |
| Distance | 97.20 km | 128.30 km | 31.10 km (24.24%) |
| Makespan | 73.7 min | 96.3 min | 22.6 min (23.47%) |
| Scooter deficit | 0 | 0 | — |

For backup, use the [reroute screenshot](assets/riverside-reroute.png), [final scorecard screenshot](assets/riverside-scorecard.png), or [confirmed event log](../../hackathon-output/riverside-hill-climbing/live_trace.json). To play the recorded roads, load the [case](../../hackathon-output/riverside-hill-climbing/case.json), [solution](../../hackathon-output/riverside-hill-climbing/solution.json), and [reroutes](../../hackathon-output/riverside-hill-climbing/reroutes.json) into the [supplied visualizer](../../data/vizualizator.html).

## Regenerate the underlying files

Install the organizer inputs according to the README, then run the following commands at the repository root. [Local setup](../../README.md#local-setup)

```powershell
py -m scooter_solver.benchmark_suite --jobs 6 --compare-team-routing --output hackathon-output/benchmark-2026-12-03-hill-climbing
py -m scooter_solver.live_demo --record --output hackathon-output/riverside-hill-climbing
```

The first command writes fresh benchmark metrics and route sheets. The second writes the Riverside replay and `comparison.json` to the paths used here. The selected screenshots and the presentation's core tables are kept with the editable slide draft for offline reference.
