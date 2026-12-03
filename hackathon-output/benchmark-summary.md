# Scooter rebalancing benchmark results

## Latest run · Hill-climbing allocation

Both methods completed **1,000 of 1,000 cases**. The team used two Introduction to AI course algorithms. **First-improvement hill climbing** optimized allocation starting from a greedy seed, and **uniform-cost search** found routes between stops. The comparison used the bundled greedy plan scored with evaluator routing. [Course requirement and implementation](../README.md#course-algorithm-compliance)

| Group | Complete pairs | Team km | Greedy km | Van-km change | Median paired makespan change |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 1,000 / 1,000 | 76,625.23 | 101,239.60 | −24.31% | −8.47 min |
| Easy | 331 / 331 | 4,908.44 | 6,087.01 | −19.36% | −2.79 min |
| Medium | 330 / 330 | 18,650.43 | 23,694.93 | −21.29% | −8.90 min |
| Hard | 330 / 330 | 53,041.16 | 71,431.06 | −25.74% | −21.06 min |
| Controls | 9 / 9 | 25.20 | 26.60 | −5.26% | 0.00 min |

The team saved **24,614.37 km** overall. The two median makespans were **50.00 min** and **58.10 min**. With the same router for both stop plans, the team's distance was **24.12% lower**. [Latest report](benchmark-2026-12-03-hill-climbing/summary.md) · [Per-case CSV](benchmark-2026-12-03-hill-climbing/benchmark.csv) · [Shared-router results](benchmark-2026-12-03-hill-climbing/same-router-summary.json)

Riverside finishes with **97.20 km, 73.7 min, and zero deficit**, compared with **128.30 km, 96.3 min, and zero deficit** for greedy. [Official replay comparison](riverside-hill-climbing/comparison.json)

## Archived run · Before destination exchanges

Full benchmark v2 run completed **2026-12-03 01:01 MSK** on `interface_v2` at `83bb010`.

### Archived headline results

**1,000/1,000 cases complete. 24.26% fewer van kilometers. Median paired makespan 8.00 minutes lower.**

The primary comparison uses the team solver with explicit paths and the **bundled greedy baseline with evaluator routing**.

| Metric | Team | Bundled greedy | Team − greedy |
| --- | ---: | ---: | ---: |
| Complete cases | 1,000 / 1,000 | 1,000 / 1,000 | 0 |
| Total distance, km | 76,681.59 | 101,239.60 | -24,558.01 (-24.26%) |
| Mean distance per case, km | 76.68 | 101.24 | -24.56 |
| Median makespan, min | 50.22 | 58.10 | -7.88 |
| 95th-percentile makespan, min | 116.22 | 142.74 | -26.52 |
| Total van travel time, van-min | 179,791.27 | 234,958.17 | -55,166.90 |
| Cases with zero deficit and exact target stocks | 1,000 | 1,000 | 0 |
| Deadline misses | 0 | 0 | 0 |

The **median paired change** is the median of 1,000 individual differences. The headline mileage percentage uses the sum of kilometers across all matched cases.

## Results by difficulty and time of day


| Group | Complete pairs | Team km | Greedy km | Change | Team median min | Greedy median min | Paired median Δ min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Easy | 331 | 4,928.18 | 6,087.01 | -19.04% | 21.56 | 23.59 | -2.70 |
| Medium | 330 | 18,689.12 | 23,694.93 | -21.13% | 51.26 | 59.57 | -8.13 |
| Hard | 330 | 53,039.09 | 71,431.06 | -25.75% | 89.05 | 110.36 | -20.80 |
| Controls | 9 | 25.20 | 26.60 | -5.26% | 4.00 | 4.00 | +0.00 |

Time-of-day totals include the control cases in their listed periods.

| Group | Complete pairs | Team km | Greedy km | Change | Team median min | Greedy median min | Paired median Δ min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Morning | 257 | 19,078.66 | 25,264.02 | -24.48% | 57.26 | 68.02 | -8.80 |
| Daytime | 249 | 19,050.58 | 25,114.87 | -24.15% | 44.51 | 50.58 | -6.90 |
| Evening | 248 | 19,475.39 | 25,443.40 | -23.46% | 66.77 | 76.19 | -8.99 |
| Night | 246 | 19,076.96 | 25,417.31 | -24.95% | 38.73 | 46.85 | -6.89 |

<details><summary>Difficulty × time of day for the 991 generated cases</summary>

| Group | Complete pairs | Team km | Greedy km | Change | Team median min | Greedy median min | Paired median Δ min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Easy · morning | 83 | 1,232.98 | 1,539.35 | -19.90% | 24.92 | 29.18 | -3.80 |
| Easy · daytime | 83 | 1,278.27 | 1,540.89 | -17.04% | 20.14 | 21.71 | -2.30 |
| Easy · evening | 83 | 1,226.53 | 1,528.27 | -19.74% | 29.05 | 29.79 | -1.58 |
| Easy · night | 82 | 1,190.40 | 1,478.50 | -19.49% | 15.34 | 18.19 | -2.66 |
| Medium · morning | 83 | 4,609.19 | 5,827.91 | -20.91% | 57.55 | 69.57 | -8.54 |
| Medium · daytime | 83 | 4,597.03 | 5,817.10 | -20.97% | 42.77 | 50.58 | -5.92 |
| Medium · evening | 82 | 4,824.26 | 5,991.55 | -19.48% | 67.24 | 76.38 | -8.99 |
| Medium · night | 82 | 4,658.64 | 6,058.37 | -23.10% | 38.73 | 46.85 | -8.10 |
| Hard · morning | 83 | 13,213.29 | 17,873.56 | -26.07% | 102.27 | 124.99 | -23.61 |
| Hard · daytime | 83 | 13,175.28 | 17,756.88 | -25.80% | 77.25 | 94.09 | -18.69 |
| Hard · evening | 82 | 13,422.60 | 17,920.18 | -25.10% | 113.29 | 141.87 | -26.73 |
| Hard · night | 82 | 13,227.92 | 17,880.44 | -26.02% | 66.22 | 84.47 | -17.04 |

</details>

## How often did the team improve?


| Measure | Lower | Equal | Higher | Lower share |
| --- | ---: | ---: | ---: | ---: |
| Distance | 922 | 11 | 67 | 92.2% |
| Makespan | 788 | 11 | 201 | 78.8% |
| Combined time across vans | 914 | 11 | 75 | 91.4% |


| Distance versus greedy | Lower makespan | Equal makespan | Higher makespan |
| --- | ---: | ---: | ---: |
| Lower distance | 772 | 1 | 149 |
| Equal distance | 0 | 10 | 1 |
| Higher distance | 16 | 0 | 51 |

Both metrics improved in **772** cases. Distance fell while makespan rose in **149** cases. The solver prioritizes distance among feasible plans.

## Distribution and deadline margins


| Measure | Min | P25 | Median | Mean | P75 | P95 | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Team distance, km | 0.00 | 17.05 | 55.91 | 76.68 | 142.79 | 187.13 | 257.96 |
| Greedy distance, km | 0.00 | 21.16 | 70.32 | 101.24 | 191.75 | 249.56 | 338.54 |
| Paired distance change, km | -128.05 | -40.08 | -12.72 | -24.56 | -4.05 | 0.64 | 12.11 |
| Team makespan, min | 0.00 | 27.41 | 50.22 | 55.21 | 77.47 | 116.22 | 154.26 |
| Greedy makespan, min | 0.00 | 29.49 | 58.10 | 65.71 | 91.45 | 142.74 | 203.35 |
| Paired makespan change, min | -70.19 | -18.38 | -8.00 | -10.50 | -1.36 | 8.76 | 32.48 |
| Team slack before deadline, min | 37.35 | 163.95 | 284.51 | 302.87 | 408.25 | 523.00 | 533.04 |
| Greedy slack before deadline, min | 4.38 | 154.69 | 280.46 | 292.37 | 406.42 | 520.20 | 530.05 |
| Team deadline used, % | 0.00 | 7.65 | 13.24 | 19.29 | 26.70 | 54.37 | 79.25 |
| Greedy deadline used, % | 0.00 | 8.73 | 16.01 | 22.92 | 31.35 | 67.74 | 97.57 |


## Van activity, payload and runtime

The inputs contain **174,050 scooters summed across cases** (150–200 per case), **44,952 scooters of initial deficit**, and **1,325 scheduled closure events** covering **2,650 directed-road closures**. Each case is an independent scenario.

| Measure across 1,000 cases | Team | Bundled greedy |
| --- | ---: | ---: |
| Available van assignments | 3,320 | 3,320 |
| Active van assignments | 3,297 | 3,313 |
| Stops served | 40,800 | 40,112 |
| Road traversals | 93,538 | 123,348 |
| Scooter pickups | 44,952 | 44,952 |
| Scooter drop-offs | 44,952 | 44,952 |
| Pickup events | 20,400 | 20,056 |
| Pickup events leaving a full van | 6 | 10 |
| Distance with scooters, km | 39,766.68 | 50,444.73 |
| Distance with an empty van, km | 36,914.91 | 50,794.87 |
| Payload transported, scooter-km | 80,195.60 | 99,732.66 |
| Empty van distance share | 48.14% | 50.17% |
| Distance-weighted load on loaded roads, scooters | 2.02 | 1.98 |
| Largest observed van load, scooters | 10 | 10 |

An active van has at least one completed stop. A scooter-kilometer is one scooter carried for one kilometer.
Empty-van mileage fell by **13,879.96 km** (**27.33%**).

| Runtime group, ms | Team P50 | Team P95 | Team max | Greedy P50 | Greedy P95 | Greedy max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 99.749 | 688.229 | 821.453 | 5.080 | 26.074 | 50.490 |
| Easy | 16.829 | 30.867 | 40.820 | 1.671 | 2.175 | 7.284 |
| Medium | 100.303 | 129.909 | 178.734 | 5.109 | 7.593 | 9.504 |
| Hard | 605.748 | 726.548 | 821.453 | 20.549 | 32.241 | 50.490 |
| Controls | 1.418 | 1.752 | 1.832 | 1.116 | 1.203 | 1.247 |

The main suite took **44.715 seconds** wall time with six workers on Windows, Python 3.13.7 and 16 logical CPUs. The per-case times cover the runner’s measured work through scoring. Team time includes solving. Greedy time covers loading its saved plan and evaluator replay. These are timings of the benchmark workflow.

## What contributed to the mileage gain?

**Shared router.** Both stop plans were rerouted using the team’s earliest-arrival router. All 1,000 pairs remained complete.

| Group | Complete pairs | Team km | Greedy km | Change | Team median min | Greedy median min | Paired median Δ min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 1000 | 76,847.14 | 101,157.47 | -24.03% | 50.10 | 58.10 | -8.01 |
| Easy | 331 | 4,948.08 | 6,048.03 | -18.19% | 21.34 | 23.43 | -2.64 |
| Medium | 330 | 18,745.81 | 23,668.00 | -20.80% | 51.02 | 59.57 | -8.19 |
| Hard | 330 | 53,126.65 | 71,414.84 | -25.61% | 89.02 | 110.36 | -20.96 |
| Controls | 9 | 26.60 | 26.60 | +0.00% | 4.00 | 4.00 | +0.00 |

**Local-search contribution.** Rerunning the team planner at budget 0 returns its first complete greedy plan. The comparison below uses the same team solver and evaluator in both columns.

| Group | Pairs | Budget 0 km | Budget 160 km | Distance change | Lower km | Equal km | Higher km | Paired median Δ min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 1000 | 78,131.49 | 76,681.59 | -1.86% | 946 | 54 | 0 | +0.00 |
| Easy | 331 | 5,445.76 | 4,928.18 | -9.50% | 285 | 46 | 0 | +0.00 |
| Medium | 330 | 19,248.93 | 18,689.12 | -2.91% | 330 | 0 | 0 | +0.00 |
| Hard | 330 | 53,410.20 | 53,039.09 | -0.69% | 330 | 0 | 0 | +0.00 |
| Controls | 9 | 26.60 | 25.20 | -5.26% | 1 | 8 | 0 | +0.00 |

Local search saved **1,449.90 km**. Compared with budget 0, makespan was lower in **300** cases, equal in **387**, and higher in **313**.

## All nine reference controls


| Control case | Team km | Greedy km | Reference km | Team min | Greedy min | Reference min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [`edge_balanced`](benchmark-2026-12-03-83bb010/cases/edge_balanced/team/route_sheets.md) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| [`edge_capacity_multiple_trips`](benchmark-2026-12-03-83bb010/cases/edge_capacity_multiple_trips/team/route_sheets.md) | 4.00 | 4.00 | 6.00 | 4.00 | 4.00 | 12.00 |
| [`edge_closure_at_junction`](benchmark-2026-12-03-83bb010/cases/edge_closure_at_junction/team/route_sheets.md) | 3.40 | 3.40 | 3.40 | 8.00 | 8.00 | 8.00 |
| [`edge_closure_detour`](benchmark-2026-12-03-83bb010/cases/edge_closure_detour/team/route_sheets.md) | 4.90 | 4.90 | 4.90 | 8.00 | 8.00 | 8.00 |
| [`edge_closure_during_traversal`](benchmark-2026-12-03-83bb010/cases/edge_closure_during_traversal/team/route_sheets.md) | 2.00 | 2.00 | 2.00 | 4.00 | 4.00 | 4.00 |
| [`edge_parallel_vans`](benchmark-2026-12-03-83bb010/cases/edge_parallel_vans/team/route_sheets.md) | 3.50 | 3.50 | 3.50 | 4.00 | 4.00 | 4.00 |
| [`edge_single_transfer`](benchmark-2026-12-03-83bb010/cases/edge_single_transfer/team/route_sheets.md) | 2.00 | 2.00 | 2.00 | 4.00 | 4.00 | 4.00 |
| [`edge_submitted_detour`](benchmark-2026-12-03-83bb010/cases/edge_submitted_detour/team/route_sheets.md) | 3.40 | 3.40 | 3.40 | 8.00 | 8.00 | 8.00 |
| [`edge_traffic_changes_path`](benchmark-2026-12-03-83bb010/cases/edge_traffic_changes_path/team/route_sheets.md) | 2.00 | 3.40 | 3.40 | 12.00 | 8.00 | 8.00 |

**Live control for the demo.** `edge_closure_detour` revealed a closure at minute **1** and replanned at minute **2**. The two vans delivered six scooters each and finished at minutes **8** and **3**. The official replay measured **4.90 km**, **8.00 min** makespan, **11.00 van-min**, and **zero deficit**. [Live trace](benchmark-2026-12-03-83bb010/live-control/live_trace.json) · [Official replay](benchmark-2026-12-03-83bb010/live-control/evaluation.json)

The reference answers verify evaluator behavior on known inputs. Distances and times are compared separately. The static batch receives scheduled closures up front. The demo supplies the closure during motion and logs the team reroute.
The bundled greedy baseline’s evaluator router logged **115 reroutes across 103 cases** before its final paths were frozen. The largest count was **3** in one case. Explicit-path replay validates the chosen roads directly.

## Notable individual cases


| Reason | Case and team route sheet | Team km | Greedy km | Δ km | Team min | Greedy min | Δ min | Deadline min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Largest absolute mileage saving | [`hard_night_s44`](benchmark-2026-12-03-83bb010/cases/hard_night_s44/team/route_sheets.md) | 210.49 | 338.54 | -128.05 | 79.88 | 128.78 | -48.90 | 540.00 |
| Largest mileage increase | [`hard_morning_s109`](benchmark-2026-12-03-83bb010/cases/hard_morning_s109/team/route_sheets.md) | 177.78 | 165.67 | +12.11 | 111.85 | 97.47 | +14.38 | 180.00 |
| Largest makespan saving | [`hard_evening_s84`](benchmark-2026-12-03-83bb010/cases/hard_evening_s84/team/route_sheets.md) | 203.83 | 291.74 | -87.91 | 133.16 | 203.35 | -70.19 | 300.00 |
| Largest makespan increase | [`medium_morning_s103`](benchmark-2026-12-03-83bb010/cases/medium_morning_s103/team/route_sheets.md) | 64.02 | 84.91 | -20.89 | 108.49 | 76.01 | +32.48 | 180.00 |
| Tightest team deadline margin | [`hard_morning_s108`](benchmark-2026-12-03-83bb010/cases/hard_morning_s108/team/route_sheets.md) | 231.58 | 276.97 | -45.39 | 142.65 | 160.46 | -17.81 | 180.00 |


## Verification and source files

- Verified **1,000 case hashes**, **1,000 explicit replays of the bundled greedy routes**, and **9 reference controls**. Checked **2,000 primary case evaluations** against their CSV rows and route plans, including exact target counts, empty final loads, deadlines, and road entries. All **2,000 shared-router scores** and **2,000 budget-0 comparison scores** were complete.
- A pair uses the same case for both methods. A negative change favors the first method named. Equal case results use a `1e-8` comparison tolerance. Percentiles use linear interpolation and values are rounded only for display.
- Distances show improvements over the listed baselines. Global optimality remains unproven.
- [Primary CSV](benchmark-2026-12-03-83bb010/benchmark.csv) · [Per-case solution JSON, evaluations and route sheets](benchmark-2026-12-03-83bb010/cases/) · [Runner summary](benchmark-2026-12-03-83bb010/summary.json)
- [Shared-router scores](benchmark-2026-12-03-83bb010/same-router.csv) · [Shared-router summary](benchmark-2026-12-03-83bb010/same-router-summary.json) · [Budget-0 scores](benchmark-2026-12-03-83bb010/budget-0.csv)
- [Benchmark manifest](../data/benchmarks_v2/manifest.json) · [Official evaluator](../data/benchmarks_v2/benchmark.py)

Run from `IntroToAI`:

```powershell
py -m scooter_solver.benchmark_suite --jobs 6 --compare-team-routing --output hackathon-output/benchmark-2026-12-03-83bb010
py -m scooter_solver.benchmark_suite --jobs 6 --improve-budget 0 --output benchmark-output/budget-0
py -m scooter_solver.live_demo data/benchmarks_v2/cases/edge_closure_detour.json --record --output hackathon-output/benchmark-2026-12-03-83bb010/live-control
```

- Manifest SHA-256 `2d565e01863157d43734cd97a441672a9371c2cdd3b79d333221d0c687b72db6`
- Evaluator SHA-256 `20aafab6e95d3930856facebdc01c571ba0c60bfcc03573743e2cca2ec432e09`
