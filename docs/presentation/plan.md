# Hackathon defense plan

Use the [editable slide draft](slides.md) for slide copy, [presentation evidence](evidence.md) for exact numbers and supporting files, and [the README](../../README.md#live-road-closure) to launch the prototype. Replace bracketed fields on slides 1, 2, and 10. Slide 2 has editable rows for each participant, their status, role, and verified work. Add one row per team member and identify inactive members explicitly.

The draft is plain Markdown, with one section per slide and Marp front matter for optional preview. Edit it directly or copy the text and tables into the team's slide editor.

## Run of show

| Slide | Time | Elapsed | Speaker cue |
| --- | ---: | ---: | --- |
| 1. Problem and goal | 0:35 | 0:35 | Set up the scooter imbalance, van constraints, and two evaluation metrics. |
| 2. Team responsibilities | 0:45 | 1:20 | Name each member and their actual contribution. Identify any inactive members. |
| 3. Course algorithms in the solver | 1:15 | 2:35 | Explain first-improvement hill climbing for allocation, uniform-cost search for routing, and the greedy starting plan. |
| 4. Allocation and route sheets | 0:45 | 3:20 | Show the two-van route sheet and run the official detour control in the benchmark tab. |
| 5. Benchmark results | 1:05 | 4:25 | Emphasize 1,000 complete pairs, 24.31% lower total distance, and the paired makespan result. Name the baseline. |
| 6. Live prototype | 2:20 | 6:45 | Play Riverside District. Pause at a reroute, explain the replacement, and finish the run. |
| 7. Live scorecard | 0:30 | 7:15 | Compare the two verified runs under identical conditions. |
| 8. Pros & cons | 0:30 | 7:45 | Name concrete strengths and the heuristic and live-planning limitations. |
| 9. Future work | 0:25 | 8:10 | Explain how exact small-case comparisons and dynamic reassignment would improve the prototype. |
| 10. Source and credits | 0:20 | 8:30 | Show the GitLab link and confirmed external functionality used. |

The rehearsed sequence takes **8:30**, leaving **1:30** within the 10-minute cap. The defense is followed by **5 minutes of questions**. [Official slides 17–19](../../data/HackatonSlides.pdf)

## Requirements and grading

| Official requirement | Where to show it |
| --- | --- |
| Explain the course algorithms used in the core solver. | Slide 3 covers first-improvement hill climbing for allocation and uniform-cost search for routing. Slides 4 and 6 show routing in the benchmark control and live demo. [Code and evidence](../../README.md#course-algorithm-compliance) |
| List each member's responsibilities and identify inactive members. | Slide 2 |
| Include benchmark results and show allocation, per-van paths, travel times, makespan, and total distance. | Slides 4 and 5 |
| Demonstrate the prototype using the benchmark and show replanning during motion. | Official control on slide 4 and live Riverside run on slides 6 and 7 |
| Include separate **Pros & Cons** and **Future Work** slides. | Slides 8 and 9 |
| Include the GitLab source link and disclose extra functionality from other teams if used. | Slide 10 |

The published rubric awards **3 percentage points** for the benchmark prototype demonstration, **2** for methodology and algorithms, **2** for individual impact, and **1 each** for presentation quality, pros and cons, and future work. The separate problem-related extra-functionality bonus is **1 point**. Judges' scores are averaged. [Official slides 17–20 and 23–24](../../data/HackatonSlides.pdf)

## Live demo cues

Before the defense, run these commands from the repository root in separate terminals. Open each printed address in its own browser tab.

```powershell
py -m scooter_solver.live_demo data/benchmarks_v2/cases/edge_closure_detour.json --port 0 --output live-output/defense-control
py -m scooter_solver.live_demo --port 0 --output hackathon-output/riverside-hill-climbing
```

On slide 4, play the official detour control at 1× and press **Resume** at the reroute pause. Show the final evaluator metrics of **4.90 km**, **8 minutes**, and **zero deficit**. Return to the slides, then use the Riverside tab on slide 6.

1. Open the printed address. Show **Evening traffic**, then press **Play test day**. Explain that four vans are moving 58 of 190 scooters to meet station targets.
2. At the first pause, point out that West–East closed at minute **2.5**, while `v0` was still approaching West. At minute **4**, the team router chose `West → Park → North → East → Central`.
3. Press **Resume**. Market–Quay closes at **32.8**. At the second pause at **50.4**, `v2` takes `Harbor → Market → South → Arena → Terminal`. If time is tight, uncheck **Pause on reroute** after showing the first replacement and let the run finish.
4. Show the final scorecard and switch to slide 7. Both plans satisfy the same deadline. The team drives **31.10 km less** and finishes **22.6 minutes earlier** on this scenario.

Use **Previous event** to revisit the closure and **Return to live** before resuming. Use **F** to enter or exit fullscreen. Prepare the [reroute screenshot](assets/riverside-reroute.png) and [scorecard screenshot](assets/riverside-scorecard.png) as recorded backup evidence. For recorded playback, open the supplied visualizer and load the saved case, solution, and reroute log. [Replay instructions and files](evidence.md#live-scenario)

## Submission and attendance checklist

| Moscow time | Requirement |
| --- | --- |
| December 2, 2026 at 19:00 | Submit a single PDF with all team allocations in the Telegram chat. Confirm the sender with the team. |
| December 3, 2026 at 08:50 | One member submits `TeamName.PDF` to Moodle. Include the verified GitLab source link. Keep it private through the deadline, then make it public as instructed. |
| December 3, 2026 by 10:30 | Check the instructors' announcement for the queue and auditorium. |
| December 3, 2026 from 11:00 | Two defense queues begin. All members attend in person unless formally excused with proof from DoE. |

- [ ] Fill the team name and every member's actual role, status, and contributions.
- [ ] Replace the GitLab placeholder with the team repository and verify the link and visibility.
- [ ] Check the credits with the team and record any confirmed extra functionality from other teams.
- [ ] Rehearse the live demo and all handoffs on the presentation machine. Keep the backup open locally.
- [ ] When ready to submit, export the final deck to `TeamName.PDF` and check its required slides and link.

[Official slides 15 and 17–19](../../data/HackatonSlides.pdf)

## Questions to rehearse

- **Why can the fastest road path be longer?** Travel times and distances are independent edge weights. Dijkstra first finds the earliest feasible arrival. The distance-improvement step evaluates shorter candidates against the deadline.
- **How do you enforce van capacity and shared station stock?** Transfer batches fit the assigned van. Replay processes stops from all vans in timestamp order, unloads before loading, and checks stock and load at every stop.
- **What does 24.31% measure?** The reduction in total kilometers over the same 1,000 completed cases relative to the supplied greedy baseline. Global optimality remains unproven.
- **Where does hill climbing affect the live demo?** Before dispatch, it reassigns the 10-scooter Harbor → Arena transfer from `v0` to `v2`. After a closure, uniform-cost search finds new roads to the existing stop.
- **What makes the rerouting live?** Python receives the closure at the event minute. It preserves the van's load and the current traversal, then calls the router from the next junction.
- **Why are there two sets of scores?** The suite uses each published case's scheduled closures for static planning. Riverside shows one open-network plan adapting to timed announcements during motion.
- **What happens when the pending stop cannot be reached?** The live simulation reports a blocked run. Reallocation across vans is a proposed extension.

