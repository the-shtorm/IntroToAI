---
marp: true
theme: default
size: 16:9
---

# Rebalancing shared scooters

**Легендарная Пыль**

Move scooters from surplus zones to deficit zones before the next traffic period.

- 150–200 scooters, 2–5 vans, capacity 10 per van
- A directed road graph with time-of-day travel times and closures
- Match every station target, minimize van kilometers, and report the last van's finish time (makespan)

---

# Team responsibilities

| Participant | Status | Role | Actual contributions |
| --- | --- | --- | --- |
| Ilia Kazantcev | Active | Architect | Created general architecture of solution |
| Evgenii Savelev | Active | Architect | Helped with refining and improving general idea of solution |
| Artemii Gorelov | Active | Backend | Implemented solution into code |
| Egor Grishin | Active | Frontend | Refactored and improved visualization |
| Roman Mamonov | Active | Backend | Fixed solution according to benchmarks |

<!-- Add or remove rows to match the roster. Include every member and mark inactive members explicitly. -->

---

# Course algorithms in the solver

1. **Feasible seed** · Match surpluses to deficits in capacity-limited batches. Assign the initial transfers greedily.
2. **Uniform-cost search** · Find the earliest feasible route for each leg using traffic weights and known closures. Rerun after a closure.
3. **Hill climbing** · Exchange equal-sized deliveries between donors, reassign vans, reorder stops, and try shorter legs. Take the first feasible improvement.

Replay checks stock, van load, road entry times, the deadline, and completion.

---

# Allocation and route sheets

Official control `edge_closure_detour` · morning traffic · X–D closes at minute 1

| Van | Initial pickup at minute 0 | Delivery path and road times | Drop and finish |
| --- | --- | --- | --- |
| `v0` | 6 at A | A → X → C → D · 2 + 3 + 3 min | 6 at D · 8 min |
| `v1` | 6 at B | B → D · 3 min | 6 at D · 3 min |

**4.90 km total** · **8 min makespan** · **0 remaining deficit**

<!-- Play the official benchmark control in its browser tab and show these verified results. -->

---

# Benchmark results

| Group | Complete pairs | Van-km change | Median paired makespan change |
| --- | ---: | ---: | ---: |
| All | **1,000 / 1,000** | **−24.31%** | **−8.47 min** |
| Easy | 331 / 331 | −19.36% | −2.79 min |
| Medium | 330 / 330 | −21.29% | −8.90 min |
| Hard | 330 / 330 | −25.74% | −21.06 min |
| Controls | 9 / 9 | −5.26% | 0.00 min |

Team explicit paths versus bundled greedy with evaluator routing. Both completed every case.

---

# Live rerouting in Riverside District

**Evening traffic** · 4 vans · 12 stations · 58 scooters to move

![w:680 Riverside District after the Market–Quay closure, with the replacement route highlighted](assets/riverside-reroute.png)

<!-- Switch to the live browser. Use this recorded image as backup. -->

---

# Live scorecard

Both runs use evening traffic, the same two closures, and a 120-minute deadline.

| Metric | Team | Greedy with evaluator routing | Team saving |
| --- | ---: | ---: | ---: |
| Total distance | **97.20 km** | 128.30 km | **31.10 km** |
| Last van finish | **73.7 min** | 96.3 min | **22.6 min** |
| Remaining deficit | 0 | 0 | — |

Both runs delivered 58 scooters and finished with empty vans.

---

# Pros & cons

**Pros**

- The official evaluator checks the actual roads, loads, and completion.
- In-motion closures produce a visible detour and a replayable event log.

**Cons**

- Hill climbing has a fixed budget and can stop at a local optimum.
- Live replanning preserves the assigned stops. A disconnected destination can block a van.

---

# Future work

- **Measure the optimality gap.** Solve small cases exactly and report how far the heuristic's mileage is from the optimum.
- **Reassign unfinished deliveries.** Share tasks across vans when a closure blocks a destination or threatens the deadline.
- **Stress-test disruptions.** Vary closure times, locations, and deadlines to measure completion under tighter conditions.

---

# Source and credits

**GitHub source** · https://github.com/the-shtorm/IntroToAI/tree/main

**Extra functionality used from other teams** · Team "SOS" - backbone of visualizer. Team "Всеmogущие" Bencharks with baseline

