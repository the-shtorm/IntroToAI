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

# Planning and routing

1. **Greedy allocation** · Match surpluses and deficits in capacity-limited batches. Assign each batch to a van that can finish it early.
2. **Dijkstra** · Find the earliest feasible road path for each leg using its traffic weights and known closures.
3. **Local search** · Reorder, move, or swap transfers and try shorter legs. Retain feasible plans with lower total mileage.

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
| All | **1,000 / 1,000** | **−24.26%** | **−8.00 min** |
| Easy | 331 / 331 | −19.04% | −2.70 min |
| Medium | 330 / 330 | −21.13% | −8.13 min |
| Hard | 330 / 330 | −25.75% | −20.80 min |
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
| Total distance | **104.50 km** | 128.30 km | **23.80 km** |
| Last van finish | **65.3 min** | 96.3 min | **31.0 min** |
| Remaining deficit | 0 | 0 | — |

Both runs delivered 58 scooters and finished with empty vans.

---

# Pros & cons

**Pros**

- The official evaluator checks the actual roads, loads, and completion.
- In-motion closures produce a visible detour and a replayable event log.

**Cons**

- Global optimality remains unproven. Local search has a fixed budget.
- Live replanning preserves the assigned stops. A disconnected destination can block a van.

---

# Future work

- **Measure the optimality gap.** Solve small cases exactly and report how far the heuristic's mileage is from the optimum.
- **Reassign unfinished deliveries.** Share tasks across vans when a closure blocks a destination or threatens the deadline.
- **Stress-test disruptions.** Vary closure times, locations, and deadlines to measure completion under tighter conditions.

---

# Source and credits

**GitHub source** · https://github.com/the-shtorm/IntroToAI/tree/main

Course-supplied materials · Benchmark v2, official evaluator, and browser visualizer

**Extra functionality used from other teams** · Team "SOS" - backbone of visualizer. Team "Всеmogущие" Bencharks with baseline

