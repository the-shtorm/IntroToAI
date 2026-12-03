# Agent work log

Append new entries at the end. Start an entry before editing files and add the results before finishing. Preserve earlier entries.

## Entry template

```markdown
## YYYY-MM-DD — Task title

- **Status** — In progress / Complete / Blocked
- **Goal**
- **Files changed**
- **Decisions and work performed**
- **Checks (command → observed result)**
- **Blockers and next step**
```

## 2026-12-02 — Repository instructions for agents

- **Status** — Complete.
- **Goal** — Agree where to find instructions and how to carry context across sessions.
- **Files changed** — `AGENTS.md` and `docs/agent-work-log.md`.
- **Decisions** — Store the instructions in `AGENTS.md`.
- **Checks** — The change was limited to documentation. Project tests were skipped.
- **Next step** — Implement the solver using the hackathon plan and record the benchmark v2 verification results.

## 2026-12-02 — README and removal of AGENT.md

- **Status** — Complete.
- **Goal** — Remove the redundant `AGENT.md` and describe the project in the README.
- **Files changed** — Removed `AGENT.md` and updated `README.md` and `docs/agent-work-log.md`.
- **Checks** — The change was limited to documentation. Project tests were skipped.
- **Next step** — Implement the solver as planned.

## 2026-12-02 — Generalize AGENTS.md

- **Status** — Complete.
- **Goal** — Make `AGENTS.md` apply to every checkout by removing references to one participant's directory layout.
- **Files changed** — `AGENTS.md` and `docs/agent-work-log.md`.
- **Checks** — The change was limited to documentation. Project tests were skipped.

## 2026-12-02 — Scooter rebalancing solver v2

The solver was implemented on branch `solver_v1`, created at `79a6636` after running `git fetch origin main codex/hackathon-implementation-plan`. That commit includes `origin/main` (`063ef77`). The reproduction commands below use the current repository layout.

Reviewed slides 21–25, the team plan, the common evaluation rules, the visualizer guide, benchmark v2, the reference cases, and the saved greedy baseline. The evaluator requires zero deficit. Since it accepts balanced cases, empty vans at the end imply exact targets at all stations. The solver allows residual surplus for synthetic inputs. Stops with identical timestamps are ordered by van ID and then by stop order within each van's route. A tolerance of `1e-9` applies to edge entry and the deadline. The solver compares stop times at full precision.

Added the `scooter_solver/` package (model, routing, planning, validation, and CLI), `tests/test_solver.py`, and `.gitignore` for Python caches. Updated `README.md` and this entry. The greedy pass, the three retry orders, and the neighborhood search are deterministic. The closure scenario passed the official evaluator before local search was added.

### Checks

```bash
python3 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s data/benchmarks_v2 -p 'test_benchmark.py' -v
```

All 21 solver tests and 12 benchmark tests passed on Python 3.15.2. The vendor tests checked reference metrics, corpus checksums, and expected evaluator errors. Two CLI runs on `hard_morning_s11` with budget 160 and `PYTHONHASHSEED` values of 5 and 17 produced byte-identical JSON.

The solver CLI and the `evaluate` command were also run with each of the two budgets. These commands ran from the Git root.

```bash
BENCHMARK=data/benchmarks_v2
OUT=hackathon-output/solver-v1-verification
mkdir -p "$OUT"
for CASE in "$BENCHMARK"/cases/{easy,medium,hard}_morning_s11.json "$BENCHMARK"/cases/edge_*.json; do
  ID=$(basename "$CASE" .json)
  for BUDGET in 0 160; do
    SOLUTION="$OUT/$ID.$BUDGET.solution.json"
    EVAL="$OUT/$ID.$BUDGET.evaluation.json"
    python3 -m scooter_solver solve "$CASE" --output "$SOLUTION" --improve-budget "$BUDGET" || exit 1
    python3 "$BENCHMARK/benchmark.py" evaluate "$CASE" "$SOLUTION" --output "$EVAL" || exit 1
    python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); assert r["complete"]; print(r["complete"], r["distance_km"], r["makespan_minutes"])' "$EVAL" || exit 1
  done
done
```

The metric columns show kilometers and minutes, respectively, rounded to two decimal places.

| Case | `complete` (0 / 160) | Budget 0 (km / min) | Budget 160 (km / min) | Reference (km / min) |
| --- | --- | ---: | ---: | ---: |
| `easy_morning_s11` | true / true | 19.39 / 30.26 | 13.36 / 21.17 | — |
| `medium_morning_s11` | true / true | 55.31 / 54.18 | 51.78 / 71.10 | — |
| `hard_morning_s11` | true / true | 142.25 / 85.78 | 141.93 / 85.78 | — |
| `edge_balanced` | true / true | 0 / 0 | 0 / 0 | 0 / 0 |
| `edge_capacity_multiple_trips` | true / true | 4 / 4 | 4 / 4 | 6 / 12 |
| `edge_closure_at_junction` | true / true | 3.40 / 8 | 3.40 / 8 | 3.40 / 8 |
| `edge_closure_detour` | true / true | 4.90 / 8 | 4.90 / 8 | 4.90 / 8 |
| `edge_closure_during_traversal` | true / true | 2 / 4 | 2 / 4 | 2 / 4 |
| `edge_parallel_vans` | true / true | 3.50 / 4 | 3.50 / 4 | 3.50 / 4 |
| `edge_single_transfer` | true / true | 2 / 4 | 2 / 4 | 2 / 4 |
| `edge_submitted_detour` | true / true | 3.40 / 8 | 3.40 / 8 | 3.40 / 8 |
| `edge_traffic_changes_path` | true / true | 3.40 / 8 | 2 / 12 | 3.40 / 8 |

The evaluator CLI also replayed all nine published references with `complete: true`, and the metrics matched each `expected` field. The reference answers check the replay of specified routes. In `edge_capacity_multiple_trips`, for example, the team solver used two vans in parallel.

```bash
for REFERENCE in "$BENCHMARK"/reference/edge_*.json; do
  ID=$(basename "$REFERENCE" .json)
  python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); print(json.dumps(r["solution"]))' "$REFERENCE" > "$OUT/$ID.reference.solution.json"
  python3 "$BENCHMARK/benchmark.py" evaluate "$BENCHMARK/cases/$ID.json" "$OUT/$ID.reference.solution.json" --output "$OUT/$ID.reference.evaluation.json" || exit 1
  python3 -c 'import json,sys; ref=json.load(open(sys.argv[1])); r=json.load(open(sys.argv[2])); assert r["complete"]; assert all(abs(r[k]-v)<1e-9 if isinstance(v,float) else r[k]==v for k,v in ref["expected"].items())' "$REFERENCE" "$OUT/$ID.reference.evaluation.json" || exit 1
done
```

The negative check returned exit code 1 and `Error: v0: invalid or closed edge X_D at minute 2`.

```bash
cat > "$OUT/negative.solution.json" <<'JSON'
{"routes":[{"truck_id":"v0","stops":[{"station_id":"a","pickup":6,"edge_ids":[]},{"station_id":"d","drop":6,"edge_ids":["A_X","X_D"]}]}]}
JSON
python3 "$BENCHMARK/benchmark.py" evaluate "$BENCHMARK/cases/edge_closure_at_junction.json" "$OUT/negative.solution.json"
```

The tests had zero skips and zero unexpected errors. This task covered a sample of the corpus and compared the solver against its own greedy plan. The full benchmark run, comparison to saved greedy solutions, and live event injection were scheduled for later stages.

## 2026-12-02 — Prepare the prototype for the defense

- **Status** — Prototype and local verification complete. Submission materials were deferred at the user's request.
- **Goal** — Complete the full benchmark run and route export, the live closure demo, and defense materials.
- **Starting point** — Clean branch `solver_v1` at `94f60ec`. The original 21 solver tests and 12 vendor tests passed on Python 3.13.7.
- **Files changed** — `scooter_solver/benchmark_suite.py`, `scooter_solver/live.py`, `scooter_solver/live_demo.py`, `scooter_solver/demo_ui/{index.html,demo.css,demo.js}`, `tests/test_benchmark_suite.py`, `tests/test_live.py`, `README.md`, and `docs/agent-work-log.md`.
- **Decisions** — The requirements were checked against official slides 15 and 17–25. The main table used the actual roads traveled by bundled greedy with evaluator routing. A separate table used the team router for both stop plans. The live run starts with an open map and preserves completed actions and in-progress traversals when a road closes. An operator can inject an event before departure, with the evaluator's time tolerance applied. Events are confined to the interval from start to deadline. The export compares the official traversal history to the live run.
- **Benchmark check** — `python -m scooter_solver.benchmark_suite data/benchmarks_v2 --output hackathon-output/benchmark --jobs 6 --compare-team-routing` produced 1,000 complete solutions for each method, verified 1,000 case hashes, explicitly replayed 1,000 greedy routes, and checked nine reference answers. Distance fell by 24.26%, the median paired change in makespan was −8.00 min, and distance fell by 24.03% when both stop plans used the same router. Verified 4,000 CSV rows and the presence of 2,000 route sheets.
- **Live run check** — `python -m scooter_solver.live_demo data/benchmarks_v2/cases/edge_closure_detour.json --benchmark data/benchmarks_v2 --output hackathon-output/live-replay --record` returned `complete: true`, 4.9 km, 8 minutes, and zero deficit. Chromium checks covered starting the run, closing the road at minute 1, rerouting at minute 2, finishing, exporting, and resetting. The supplied visualizer checks covered loading all three files, metrics, the reroute marker, and playback.
- **Code checks** — `python -m unittest discover -s tests -q` ran 32 tests. `python -m unittest discover -s data/benchmarks_v2 -p test_benchmark.py -q` ran 12 tests. `git diff --check` passed. A review reproduced two closure timing edge cases. New regression tests confirmed the fixes.
- The saved artifacts are now in `hackathon-output/`. `defense-notes.md` includes the rules, walkthrough, and links to verified results. The configured `origin` points to GitHub. Course submission requires GitLab.

## 2026-12-02 — English materials and one-button live demo

- **Status** — Complete.
- **Goal** — Translate project materials and run the live scenario through the supplied visualizer. Keep the official input files available in their published form.
- **Files** — Translated `AGENTS.md`, `README.md`, this journal, and `hackathon-output/defense-notes.md`. Updated `HACKATHON_IMPLEMENTATION_PLAN.md`. The English copies of the evaluation rules and benchmark guide are now in `data/`. Implemented the player in `scooter_solver/live.py`, `scooter_solver/live_demo.py`, and `scooter_solver/play_test_day.js`. Retired the previous team canvas and added timing and playback regression coverage in `tests/test_live.py`.
- **Playback** — The local server reads the supplied HTML. **Play test day** starts with an open-graph plan, applies the benchmark's closures at their published times, and animates the simulator's actual traversals. The final run is verified and exported automatically. The CLI accepts another benchmark case or `--record` for terminal playback.
- **Checks** — 36 project tests and 12 official evaluator tests passed. Official replay matched all nine published controls and two daytime cases. Chromium verified one-button playback, preserved the pickup and drop-off highlights, checked the closure and reroute times, validated the automatic export, and ran the test a second time. The default finished at 4.9 km and 8 minutes. The `easy_daytime_s100` example finished at 14.92 km and 18.95 minutes. Both had zero deficit. The supplied visualizer's SHA-256 stayed unchanged, and the project documents and English translations contain no Cyrillic text.

## 2026-12-02 — Visualizer loading hang

- **Status** — Complete.
- **Goal** — Make the live visualizer load reliably when a browser opens idle connections or another demo process already uses the port.
- **Reproduction** — Port 8765 accepted TCP connections with no HTTP response and showed two Python listeners. A single idle socket also blocked an independent HTTP request on a fresh instance of the original server.
- **Changes** — `scooter_solver/live_demo.py` now handles browser connections on separate threads, expires idle request sockets, serializes simulation updates and exports, and uses an exclusive socket bind on Windows. The CLI reports when a port is unavailable. Updated the launch instructions in `README.md` and added two regressions in `tests/test_live.py`.
- **Checks** — All 38 project tests and 12 official evaluator tests passed. A second CLI process received a port-unavailable error. Chromium loaded the supplied visualizer while another socket stayed idle and completed the one-button run at 4.9 km and 8 minutes with zero deficit. A fresh copy of the demo was started on port 8768.

## 2026-12-02 — Presentation and event-by-event playback

- **Goal** — On `interface_v2` from `4c1145c`, make the live closure legible on a projector and add controls for inspecting the simulation during the defense.
- **Status** — Started. The supplied visualizer remains an external input. The live adapter is the integration point for playback controls and the presentation layer.
- **Playback** — Added pause/resume, stepping to the next dispatch event, pause on reroute, and review of confirmed events without advancing the Python session. Stop details use ordered visit records to show the load and station stock before and after each transfer. Reviewed map positions use the selected simulation minute.
- **Presentation** — Reworked the live page into a map and results board with a separate timeline and expandable route sheets. The server serves `scooter_solver/live_presentation.css` together with the adapter. The canvas draws confirmed closures and reveals the detour on a reroute, while reduced-motion playback advances the map at event boundaries. Verified results carry across a browser refresh for the lifetime of the running server.
- **Verification** — Chromium at 1440 × 900 checked manual pause and resume, automatic pause at minute 2, review of the minute-1 closure and pickup, Next event, map-only mode, final export and reload. A 390 px viewport checked horizontal fit and a replay with reduced motion and auto-pause disabled. The official result was 4.9 km, 8 minutes and zero deficit. The daytime case also verified with 14.92 km, 18.95 minutes and zero deficit. All 38 project tests and 12 official evaluator tests passed. `node --check scooter_solver/play_test_day.js` and `git diff --check` passed.
- **Documentation** — Updated the README and defense walkthrough with the actual sibling-data launch command, the reroute pause, timeline inspection and official results. The supplied HTML and both benchmark inputs are still loaded from their existing local paths.
- **Status** — Implementation, documentation and verification complete.

## 2026-12-02 — Self-contained checkout and custom test cases

- **Goal** — Bundle the benchmark and visualizer in `interface_v2` so a new checkout runs without a sibling data directory. Document the launch options and provide a standalone example of a custom case.
- **Status** — Started from `f3a6c9c`. Keep source benchmark files byte-for-byte, including the case hashes recorded in the manifest.
- **Bundled inputs** — Added the 1,000-case manifest, evaluator, generator, tests, nine reference answers, baseline CSV and saved solutions under `data/benchmarks_v2/`. Added the supplied visualizer and its guide under `data/`. Marked the shipped files in `.gitattributes` to preserve their bytes across Git line-ending settings.
- **Launch defaults** — `python3 -m scooter_solver.live_demo` selects the bundled control case and visualizer. `python3 -m scooter_solver.benchmark_suite` selects the bundled manifest and creates `benchmark-output/`. Existing explicit input, evaluator, HTML and output paths still work.
- **Custom cases** — Added `examples/custom_case.json` and documented case schema, interactive and terminal playback, and recording a directory of independent input files. Custom inputs run through the same official evaluator. Added regressions for resolving the bundled case and guarding custom inputs against replay output collisions.
- **Clean checkout verification** — Cloned the branch with `core.autocrlf=true` into a temporary directory. The bundled evaluator, cases, saved baselines and visualizer matched the supplied bytes. `python3 -m scooter_solver.benchmark_suite` created its output automatically, scored 2,000 method runs, verified 1,000 case hashes, 1,000 greedy replays and all nine controls. Both methods completed 1,000 of 1,000 cases.
- **Demo verification** — Ran `python3 -m scooter_solver.live_demo` in Chromium with the bundled HTML, and `--record` with the default output. Two JSON files in an external directory recorded successfully with separate outputs. The example detour returned 3.8 km in 8 minutes. The variant without a closure returned 3.0 km in 4 minutes. Both reached zero deficit. All 40 project tests and 12 official evaluator tests passed.
- **Status** — Implementation and clean-checkout verification complete.

## 2026-12-02 — Map fit and fullscreen controls

- **Goal** — Make the corner control open a fullscreen map and keep a separate way to fit the graph after panning or zooming.
- **Cause** — The supplied corner control looked like fullscreen but only called `resetView()`. Clicking it at the default zoom and position produced no visible change.
- **Changes** — The live controls now offer **Fit** for centering the whole graph and a separate **Full screen** button. Fullscreen updates the canvas dimensions. When browser fullscreen is unavailable or denied, a viewport-sized dialog handles expansion and closes with Escape or the same button. The README documents both controls.
- **Checks** — In Chromium, the Fit button restored zoom and pan. The corner button opened native fullscreen at 1440 × 900 and returned to the dashboard. The dialog filled the viewport when the browser denied fullscreen, and Escape closed it when the API was disabled. The live playback and export smoke checks, 40 project tests, and 12 official evaluator tests passed. `node --check scooter_solver/play_test_day.js` and `git diff --check` passed.

## 2026-12-02 — Playback controls on the fullscreen map

- **Goal** — Start, pause, resume and step through a test day from the expanded map. Keep the resume action visible when the simulation pauses at a reroute.
- **Starting point** — `interface_v2` at `c26263e`. Only the map and its view controls were in the fullscreen layer.
- **Changes** — The active playback buttons and status move into a panel on the expanded map. Pausing highlights the panel, including the automatic reroute pause. Exiting fullscreen returns the same controls to the dashboard. The compact layout keeps the panel above the map legend.
- **Checks** — Chromium verified start, automatic pause at minute 2, next event, resume through official verification, and exit from native fullscreen. A 390 px window verified the expanded-page fallback, manual pause, clear space above the legend, and Escape. All 40 project tests and 12 official evaluator tests passed. `node --check scooter_solver/play_test_day.js` and `git diff --check` passed.

## 2026-12-02 — Reserve space for fullscreen controls

- **Goal** — Put the fullscreen playback controls in a top row above the graph so they cannot cover a road or station. Preserve the controls and resize the canvas to the remaining space.
- **Starting point** — `interface_v2` at `48e40cd`. The control panel was drawn over the bottom of the map and could cover a vertex.
- **Changes** — The playback toolbar and map occupy separate rows in fullscreen. The renderer measures the dedicated map viewport so wrapping the toolbar also resizes the canvas. Updated the README with the toolbar location.
- **Checks** — Chromium verified all vertices in the default case fit below the toolbar on the desktop fullscreen view and in the 390 px fallback. Start, automatic pause, next event, resume, playback completion, and exit all worked. All 40 project tests and 12 official evaluator tests passed. `node --check scooter_solver/play_test_day.js` and `git diff --check` passed.

## 2026-12-02 — Fullscreen shortcut and previous event

- **Goal** — Toggle fullscreen with the physical F key and add backward event navigation on the dashboard and the fullscreen map.
- **Starting point** — `interface_v2` at `6f20da9`. The timeline supported direct selection and the live runner could step forward.
- **Changes** — Bound the physical F key to the fullscreen toggle and documented it on the button and in the README. Added **Previous event** to both toolbars. While reviewing history, the event buttons navigate in both directions and **Return to live** restores the latest playback position. The review map uses the recorded trace order to distinguish events at the same minute.
- **Checks** — Chromium verified F in native fullscreen and the viewport fallback, including Russian layout, modifier keys, auto-repeat and focused form controls. Verified stepping back from the reroute to the closure, traversing two pickups at minute 0 with distinct station stocks, the first and last history boundaries, unchanged server time during review, and review after a verified completion. The fullscreen layout checks, 40 project tests and 12 official evaluator tests passed. `node --check scooter_solver/play_test_day.js` and `git diff --check` passed.

## 2026-12-03 — Presentation benchmark report

- **Status** — Complete.
- **Goal** — Rerun the bundled benchmark at `83bb010` and turn the evaluated results into a presentation-ready Markdown report with per-case evidence.
- **Run** — `py -m scooter_solver.benchmark_suite --jobs 6 --compare-team-routing --output hackathon-output/benchmark-2026-12-03-83bb010` completed in 44.715 seconds. Also ran the full suite with `--improve-budget 0` and recorded the live detour with `py -m scooter_solver.live_demo --record`.
- **Results** — Both primary methods completed 1,000 cases. The team drove 76,681.59 km versus 101,239.60 km for bundled greedy with evaluator routing. Median paired makespan fell by 8.00 minutes, and both metrics improved in 772 cases. The shared-router comparison showed 24.03% lower mileage. The budget-160 plan saved 1,449.90 km compared with the same planner at budget 0.
- **Deliverables and checks** — `hackathon-output/benchmark-summary.md` includes presentation figures, difficulty and time-of-day breakdowns, paired outcomes, deadlines, van workloads, runtimes, controls, and source links. Checked 2,000 detailed route evaluations, headline totals from CSV, and all 24 report links. The dated run directory retains raw outputs and the live trace.

## 2026-12-03 — Bring inputs and outputs into the project

- **Status** — Complete.
- **Goal** — Keep project-owned reports and outputs inside `IntroToAI`, keep organizer assets in ignored storage, and remove references to sibling paths.
- **Starting point** — The output folder was already inside `IntroToAI`. All 3,018 published benchmark files and both visualizer files matched the sibling copies byte-for-byte.
- **Changes** — Moved official slides and rules into `data/`, put their English copies there, and preserved the separately supplied benchmark and visualizer copies under `data/supplied-originals/`. Moved the debug log into `hackathon-output/logs/`. Staged removal of 3,020 organizer files from Git while retaining their working copies. Ignored `data/` and bulk output files. Kept the benchmark report and defense notes eligible for Git. Updated documentation, CLI help, and the optional official-replay test for the local-data layout.
- **Checks** — All 3,020 previously tracked asset files matched their original Git blob hashes. Resolved 59 local links within the repository and confirmed the expected ignore rules. All 40 project tests and 12 official evaluator tests passed. A project-only copy ran the same suite with one official-asset test skipped. The default benchmark and live recording both returned 4.9 km, 8 minutes, and zero deficit. The browser endpoint served the supplied visualizer and default case from the new layout.

## 2026-12-03 — Riverside District defense scenario

- **Status** — Complete.
- **Goal** — Replace the short default demo with a team-authored city case that shows parallel dispatch and a readable mid-trip detour. Keep the published control available by its case path.
- **Changes** — Added `examples/riverside_district.json` and made it the default with the local benchmark. The graph has 12 named junctions, 34 directed roads, 8 stations, 180 scooters, and 3 vans. The West–East crossing closes at minute 2. Playback pauses at minute 3.5 to show West → Park → North → East → Central. Updated the CLI test, README, and defense notes. The dated benchmark report now specifies the short control path explicitly.
- **Checks** — All 40 project and 12 official evaluator tests passed. Chromium verified the automatic pause, the highlighted detour, resume, and official export. Independently replayed the exported roads with the official evaluator. Three vans made five deliveries, moved 42 scooters, finished empty, and met the 90-minute deadline in 43.5 minutes over 57.90 km. The explicit control and alternate benchmark defaults still gave 4.9 km and 8 minutes. The screenshot and replay are in `hackathon-output/riverside-demo/`.

## 2026-12-03 — Evening dispatch and baseline comparison

- **Status** — Complete.
- **Goal** — Expand the Riverside demo, show its traffic period throughout playback, and verify team and greedy results for the same case and closure schedule.
- **Changes** — Expanded `examples/riverside_district.json` to 16 junctions, 48 directed roads, 12 stations, four vans, and 190 scooters. The evening scenario moves 58 scooters after two closures and three reroutes. `live_demo.py` scores the organizer's greedy plan under the same traffic, deadline, and full schedule. Both planners start from the open network. The browser displays the period and adds the final comparison in the dashboard and fullscreen. The export includes `comparison.json` with the full baseline evidence. Updated the README, defense notes, and tests.
- **Checks** — All 41 project tests and 12 official evaluator tests passed. Chromium verified the period label, all three reroute pauses, the scorecard in both views, and the mobile layout. Independent official replay confirmed 104.50 km and 65.3 minutes for the team versus 128.30 km and 96.3 minutes for greedy. Both moved 58 scooters and finished empty with zero deficit. Screenshots, traces, and evaluations are in `hackathon-output/riverside-evening/`.

## 2026-12-03 — Project documentation and defense package

- **Status** — Complete.
- **Goal** — Audit the documentation, match the defense plan to official slides 15 and 17–25, and prepare local editable slide content and evidence. Leave team identity and actual contributions for the user to enter.
- **Changes** — Updated `README.md` with setup, entry points, document links, and troubleshooting. Added `docs/architecture.md`. Created `docs/presentation/plan.md`, `slides.md`, `evidence.md`, and two portable Riverside screenshots. Linked the plan from `HACKATHON_IMPLEMENTATION_PLAN.md` and `hackathon-output/defense-notes.md`. The plan calls for a short live run of the official detour control and the Riverside demonstration. The Markdown draft leaves editable team, contribution, GitLab, and credit fields.
- **Checks** — Checked the 10 slides and 8:30 timing against the official brief. Validated the recorded figures, two screenshot files, and 88 local links. All 41 project tests and 12 official evaluator tests passed. Fresh CLI recordings verified 4.90 km and 8 minutes for the official control and 104.50 km and 65.3 minutes for Riverside, both with zero deficit. The team details, verified GitLab URL, and final submission export are pending.

## 2026-12-03 — Render the filled defense slides

- **Status** — Complete.
- **Goal** — Produce a local 16:9 presentation from the filled Markdown source, preserving the supplied roster, credits, and source link.
- **Outputs** — Browser presentation and a matching slide PDF in `hackathon-output/presentation/`. The HTML embeds its image, styles, and controls and runs offline. The Markdown remains the editable source under `docs/presentation/`.
- **Checks** — Verified 10 slides, the five roster rows, the original source URL as a clickable PDF link, the benchmark and demo figures, and Cyrillic text. Checked browser navigation, mobile scaling, and slide bounds, then reviewed the rendered PDF pages. The supplied deck uses GitHub. Official slide 17 lists GitLab for the Moodle submission.

## 2026-12-03 — Redesign the defense slides

- **Status** — Complete.
- **Goal** — Improve the deck’s visual hierarchy and remove the course-supplied materials line from the credits in the Markdown source and both local exports.
- **Changes** — Updated `docs/presentation/slides.md` and rebuilt the offline HTML and PDF in `hackathon-output/presentation/`. The cover map uses the Riverside scenario's roads and highlights the recorded Market–Terminal detour. The benchmark slide emphasizes the overall results, and the live scorecard compares team and greedy values with proportional bars. Retained the supplied GitHub link and both named team credits.
- **Checks** — Playwright verified navigation, desktop and print layout bounds, phone scaling, and the absence of the removed line. Rendered all 10 PDF pages with `pdftoppm -r 28 -png` for visual review. Verified the 16:9 page sizes, roster and benchmark figures, named credits, and clickable source link with `pypdf`. The final exports matched the reviewed files by SHA-256.

## 2026-12-03 — Put hill climbing in charge of final allocation

- **Status** — Complete.
- **Goal** — Use course algorithms for allocation and routing in both the benchmark and the live demo.
- **Changes** — `planner.py` adds equal-quantity destination swaps to first-improvement hill climbing. Matching batch sizes preserve stock and load. `live.py` uses the full default search budget before dispatch. Greedy builds the starting plan. The router continues to use uniform-cost search for paths and detours. Updated the defense slides, archived and latest benchmark figures, demo screenshots, project documentation, local HTML deck, and PDF.
- **Checks** — The new regression exercised a donor–destination change from 16 km to 4 km and verified the demo uses the same optimized allocation. All 42 project tests and 12 official evaluator tests passed. `py -m scooter_solver.benchmark_suite --jobs 6 --compare-team-routing --output hackathon-output/benchmark-2026-12-03-hill-climbing` completed all 1,000 cases at 24.31% lower mileage and −8.47 minutes median paired makespan. Final donor–destination pairings differ from the prior solver in 304 cases.
- **Live replay** — `py -m scooter_solver.live_demo --record --output hackathon-output/riverside-hill-climbing` confirmed a 10-scooter transfer moved from `v0` to `v2`, two successful detours, and zero deficit. The team drove 97.20 km in 73.7 minutes versus 128.30 km in 96.3 minutes for greedy. Chromium verified the two reroute pauses and final comparison. Reviewed the refreshed deck and verified 10 PDF pages and the source link.

## 2026-12-03 — Document course algorithm compliance

- **Status** — Complete.
- **Goal** — Make it easy for a checker to match the course requirement to the algorithms running in the solver, benchmark, and live demo.
- **Changes** — Added the main compliance map to `README.md`. Linked the allocation and routing implementations, the official brief, the allocation regression, and Riverside evidence. Aligned the implementation plan, architecture, benchmark report, defense notes, presentation evidence, and slide plan. Updated slide 3 in the Markdown, HTML, and PDF.
- **Checks** — Verified 140 repository-local links and the course algorithm headings across eight Markdown files. The focused hill-climbing regression passed. Playwright checked slide 3 navigation and layout. PDF extraction confirmed 10 pages, the two algorithm labels, current benchmark and demo figures, and the clickable source link.
