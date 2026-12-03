# IntroToAI defense rehearsal

The [timed defense plan](../docs/presentation/plan.md) is the slide-by-slide checklist. Edit the [slide draft](../docs/presentation/slides.md) and use the [evidence file](../docs/presentation/evidence.md) for sources and backup visuals.

## Requirements and deadlines

- By **December 2 at 19:00**, share one PDF with the team assignments in Telegram. Confirm who will send it.
- By **December 3 at 08:50**, one team member uploads `TeamName.PDF` to Moodle. Include a GitLab link in the presentation. Keep the repository private until the deadline, then make it public.
- By **December 3 at 10:30**, check the queue and room. Both queues start at 11:00. Allow up to 10 minutes for the defense and 5 minutes for questions. All team members must attend in person. Exceptions require DoE approval.
- Include each member's actual contribution and identify inactive members. Cover the algorithms and benchmark results, with separate **Pros & Cons** and **Future Work** slides. Credit any extra functionality borrowed from other teams.
- For the benchmark, show van assignments, route sheets with road segments and travel times, makespan, and total distance. During the required live prototype demo, introduce a new closure after a van has departed and show the resulting reroute.

All dates are in 2026. See slides 15 and 17–25 by printed slide number. [Official brief](../data/HackatonSlides.pdf)

## Course algorithm compliance

On slide 3, name **first-improvement hill climbing** as the allocation optimizer and **uniform-cost search** as the road router. The greedy pass provides the starting schedule. In Riverside, point out that hill climbing moved the 10-scooter Harbor → Arena transfer from `v0` to `v2` before dispatch. At the two pauses, show the replacement roads found by uniform-cost search. [Course requirement and code](../README.md#course-algorithm-compliance) · [Walkthrough evidence](../docs/presentation/evidence.md#course-algorithm-evidence)

## Live demo · Riverside District

Run this command from the repository root, then open the local visualizer. [Local visualizer](http://127.0.0.1:8765)

```text
python -m scooter_solver.live_demo --output hackathon-output/riverside-hill-climbing
```

1. Press **Play test day**. Point out the **Evening traffic** label, 190 scooters, 12 stations, four vans, and the 58-scooter starting deficit.
2. At minute 2.5, while `v0` is on Depot → West, the West–East crossing closes in both directions. Playback pauses at minute 4 to show the detour from West through Park, North, and East to Central.
3. Resume. Market–Quay closes at minute 32.8. At the second pause at minute 50.4, show the new route `Harbor → Market → South → Arena → Terminal` and resume.
4. The team delivers all **58 scooters** over **97.20 km** in **73.7 minutes**. The greedy baseline delivers all 58 over **128.30 km** in **96.3 minutes**, with the same traffic, closures, and deadline. The team saved **31.10 km** and **22.6 minutes**. [Final scorecard](riverside-hill-climbing/final-scorecard.png) · [Screenshot at the reroute](riverside-hill-climbing/reroute.png) · [Live trace](riverside-hill-climbing/live_trace.json) · [Official comparison](riverside-hill-climbing/comparison.json)

For backup playback, open the supplied visualizer file directly and load the saved inputs into its upload fields. Add `--record` to the command to generate them from the terminal. [README demo instructions](../README.md#live-road-closure) · [Case](riverside-hill-climbing/case.json) · [Solution](riverside-hill-climbing/solution.json) · [Reroute log](riverside-hill-climbing/reroutes.json)

## Results to present

- Both methods completed 1,000 of 1,000 cases. The team solver drove 76,625.23 km compared with 101,239.60 km for bundled greedy with evaluator routing, a 24.31% reduction. Median makespan was 50.00 versus 58.10 minutes, and the median paired change was −8.47 minutes. [Report and difficulty breakdown](benchmark-summary.md)
- With the same router for both stop plans, the team plan reduced distance by 24.12%. [Same-router comparison](benchmark-2026-12-03-hill-climbing/same-router-summary.json)
- Use the `edge_closure_detour` route sheet to show van assignments and the roads they take. [Routes for both vans](benchmark-2026-12-03-hill-climbing/cases/edge_closure_detour/team/route_sheets.md)

## Questions from the jury

- **Can hill climbing change which stations are paired?** It can swap the destinations of two equal-sized transfers. A regression verifies the swap changes both donor–destination pairings and cuts the test route from 16 km to 4 km. [Allocation regression](../tests/test_solver.py)
- **Why can the shortest path take longer?** Each directed road has a time weight for the current period and a length in kilometers. Closures change which roads are available.
- **Where is capacity checked?** The solver replays stops chronologically and unloads before loading at each stop. It checks station inventory, onboard cargo, capacity, and that every van finishes empty.
- **What makes the rerouting live?** A closure reaches the solver after a van is already moving. The simulation preserves roads already traveled and stops already completed. At the junction, it calls the team router for the remaining path.
- **What does comparison with greedy show?** It measures differences in kilometers and minutes on the same completed cases with the same evaluator and deadlines. Establishing optimality would require a proof or an exact reference solution.
