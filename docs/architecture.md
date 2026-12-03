# Solver and simulation architecture

## Processing paths

| Entry point | Inputs | Work | Outputs |
| --- | --- | --- | --- |
| `python -m scooter_solver solve` | One benchmark v2 case | Parse, build a feasible plan, and improve it within the search budget | Explicit route JSON |
| `python -m scooter_solver.benchmark_suite` | Official manifest and saved greedy plans | Evaluate both methods under the case conditions and aggregate paired scores | Per-case route sheets and evaluations, `benchmark.csv`, and `summary.md` |
| `python -m scooter_solver.live_demo` | Riverside District by default, plus the official evaluator and supplied visualizer | Build a starting plan on the open network, announce the scenario's road closures, and replan as vans reach junctions | Browser playback, event timeline, final comparison, and verified replay files |

## Case and solution contracts

A case identifies graph nodes, directed edges, stations, and trucks separately. An edge has a length in kilometers and a travel time for each of the four traffic periods. A station combines a graph node, starting stock, and target stock. A truck combines a starting node, capacity, and initial load. Published cases use balanced stock totals, start trucks empty, and supply a deadline in simulated minutes. Each run uses the travel-time weights for its selected period. [Case parser](../scooter_solver/model.py) · [Local benchmark guide](../data/benchmarks_v2/README.md)

The solution is a `routes` array. Every route supplies `truck_id` and ordered `stops`. A team-generated stop supplies `station_id`, a `pickup` or `drop` count, and explicit `edge_ids` for the preceding leg. The first leg starts at the truck's initial node. An empty path represents a stop at its current node.

```json
{
  "routes": [
    {
      "truck_id": "v0",
      "stops": [
        {"station_id": "a", "pickup": 6, "edge_ids": []},
        {"station_id": "d", "drop": 6, "edge_ids": ["A_X", "X_C", "C_D"]}
      ]
    }
  ]
}
```

The snippet shows one van from the two-van detour control. The full route sheets include both vans. [Published control input](../data/benchmarks_v2/cases/edge_closure_detour.json) · [Worked route example](presentation/evidence.md#worked-benchmark-route)

## Course algorithm implementation

The [course requirement](../README.md#course-algorithm-compliance) maps to `solve()` for first-improvement hill climbing and `Router._search()` for uniform-cost search. The static CLI, benchmark runner, and live simulation use the same solver by default. `Simulation.__init__()` optimizes the starting allocation on the open network. `Simulation._dispatch()` calls the router again when a closure blocks the road path to the next stop. [Planner](../scooter_solver/planner.py) · [Router](../scooter_solver/routing.py) · [Simulation](../scooter_solver/live.py)

The regression `test_hill_climbing_changes_which_donor_supplies_each_destination` verifies that the optimizer changes the donor–destination pairings and that the live simulator uses the improved plan. [Allocation regression](../tests/test_solver.py)

## Planner, router, and feasibility checks

1. **Compute imbalances.** A positive `available - target` gives a pickup source. A negative value gives a delivery destination. The initial solution is built from pickup–delivery pairs whose quantities respect the remaining surplus, deficit, and van capacity.
2. **Seed the schedule.** Consider each van's existing endpoint and finish time. Rank candidates by earliest delivery, then added distance. If that pass gets stuck, retry with constrained destinations, distance, or batch size as the first criterion.
3. **Route legs with uniform-cost search.** The Dijkstra-style search uses elapsed travel time, with distance as a tie-breaker. It checks each road at its predicted entry time. Under fixed positive travel times and permanent closures, reaching a junction earlier preserves the ability to take any edge available on a later arrival. One earliest-arrival label per node suffices for the fastest feasible leg.
4. **Optimize allocation with first-improvement hill climbing.** One state is a complete schedule with an ordered list of transfers for each van. The solver tries up to 160 candidates by default. A neighbor can exchange the destinations of equal-sized transfers, move or swap whole transfers between vans, change their order, or propose a shorter road leg. The solver recomputes affected legs and replays each candidate. The first feasible neighbor that uses fewer kilometers or ties on distance and finishes sooner becomes the next state.
5. **Validate the schedule.** Replay all stops in timestamp order. Van ID and then stop order resolve exact ties. Unload before loading. Check that stock stays nonnegative, each van stays within capacity and finishes empty, all stops fit the deadline, and the targets are met. Road entry and deadline checks use a `1e-9` minute tolerance.

[Planner](../scooter_solver/planner.py) · [Router](../scooter_solver/routing.py) · [Validation](../scooter_solver/validation.py)

## Live closure handling

The live simulator starts from a hill-climbed plan on the open network using the default search budget. It keeps each van's current road, expected arrival, load, and pending stops. When a closure arrives, it records the event at the scenario's scheduled minute. A moving van completes its current road. At a junction, the same team router recalculates the affected path to the pending stop and preserves the completed actions and carried scooters. Later affected legs are routed as they begin. A closure that makes the pending stop unreachable or late is reported as a blocked run. [Simulation state](../scooter_solver/live.py) · [Demo server and official export](../scooter_solver/live_demo.py)

The browser shows the confirmed Python state and animates between updates. The timeline allows review without advancing the simulation. The final scorecard uses the official evaluator for both plans. Team routes use the actual roads driven. The greedy plan is built on the open network and replayed with evaluator routing under the same period, deadline, and scheduled closures. [Browser playback](../scooter_solver/play_test_day.js) · [Riverside comparison](../hackathon-output/riverside-hill-climbing/comparison.json)

## Scope and limitations

- The search targets lower mileage among feasible plans it finds. Global optimality remains unproven.
- Live replanning keeps the pickup and delivery assignments and changes the roads. Reallocating remaining work across vans is a future extension.
- A case uses one traffic period and a defined starting and target inventory. Target forecasting, charging control, and other vehicle simulation are outside this prototype's scope.

