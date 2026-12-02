/* Feed Python's live timeline to the supplied visualizer's existing renderer. */
(() => {
  "use strict";

  const element = id => document.getElementById(id);
  const play = element("btn-play");
  const clock = element("lbl-time");
  const pace = element("sel-speed");
  const inputCard = element("err-box").parentElement;
  const status = document.createElement("p");
  const activeRoutes = document.createElement("p");
  const events = document.createElement("ul");
  let latestFrame, renderedTraceLength = 0;

  inputCard.querySelector("h3").textContent = "Live test day";
  inputCard.querySelectorAll(".file-row").forEach(row => { row.style.display = "none"; });
  status.id = "live-status";
  status.setAttribute("role", "status");
  activeRoutes.id = "live-paths";
  activeRoutes.style.overflowWrap = "anywhere";
  events.id = "live-events";
  events.style.paddingInlineStart = "1.25em";
  inputCard.append(status, activeRoutes, events);
  element("btn-reset").style.display = "none";
  element("btn-reset").disabled = true;
  // The standalone tool treats map clicks as edits to a recorded scenario.
  canvas.addEventListener("click", event => event.stopImmediatePropagation(), true);
  play.textContent = "Play test day";
  play.disabled = true;

  async function request(url, method = "GET") {
    const response = await fetch(url, { method, headers: { "Content-Type": "application/json" } });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    return body;
  }

  function eventText(event) {
    const minute = fmt(event.at_minute, 1);
    switch (event.type) {
      case "closure":
        return `Minute ${minute} · Road closed: ${event.edge_ids.join(", ")}`;
      case "reroute": {
        const path = event.new_edge_ids?.join(" → ") || "no open route";
        return `Minute ${minute} · ${event.truck_id} at ${event.node_id}: ${event.old_edge_ids.join(" → ")} replaced with ${path}`;
      }
      case "blocked":
        return `Minute ${minute} · ${event.truck_id} blocked. ${event.reason}`;
      default:
        return "";
    }
  }

  function applyFrame(frame) {
    latestFrame = frame;
    const state = frame.state;
    // Keep the stock history and in-flight geometry in the supplied renderer's format.
    const states = {};
    for (const van of state.vans) {
      const completed = van.traversals.filter(leg => leg.arrive_minute <= state.minute);
      const visits = state.trace.filter(item => item.type === "visit" && item.truck_id === van.truck_id)
        .map(item => ({ ...item, load_after: item.load,
          edges_traversed: completed.filter(leg => leg.arrive_minute <= item.at_minute).length }));
      const plan = solutionData.routes.find(route => route.truck_id === van.truck_id);
      states[van.truck_id] = {
        node: van.node, traversals: van.traversals, visits,
        reroutes: state.reroutes.filter(item => item.truck_id === van.truck_id),
        unserved_stops: van.error ? plan.stops.slice(visits.length).map(stop => stop.station_id) : [],
        minutes: completed.at(-1)?.arrive_minute ?? 0,
        distance_km: completed.reduce((km, leg) => km + EDGES[leg.edge_id].distance_km, 0),
      };
    }
    const target = caseData.stations.reduce((count, station) => count + station.target, 0);
    const minutes = Math.max(0, ...Object.values(states).map(van => van.minutes));
    simResult = { ok: true, states, stations: idx(caseData.stations), metrics: {
      complete: state.status === "complete", distance_km: state.distance_km, makespan_minutes: minutes,
      unmet_target: state.deficit, target_coverage: target ? 1 - state.deficit / target : 1,
      reroute_count: state.reroutes.length, ...frame.official,
    } };
    effectiveEvents = frame.events;
    simTime = state.minute;
    // The animation can reach a stop before its response arrives from Python.
    // Trigger highlights from newly confirmed visits, once per visit.
    for (const visit of state.trace.slice(renderedTraceLength).filter(item => item.type === "visit")) {
      const i = caseData.trucks.findIndex(truck => truck.id === visit.truck_id);
      activeActions.push({ i, station_id: visit.station_id, pickup: visit.pickup,
        drop: visit.drop, start: performance.now() });
    }
    renderedTraceLength = state.trace.length;
    prevSimTime = simTime;
    buildTimelines();
    updateUI();
    updateMetricLabels(frame);
    const info = {
      ready: "Press Play test day to start the vans.", running: "The Python solver is running this case live.",
      complete: frame.official ? "Official evaluator verified the run and saved the replay." : "Run complete.",
      incomplete: "Run incomplete. See the dispatch events below.",
    };
    status.textContent = info[state.status];
    activeRoutes.textContent = state.vans.filter(van => van.in_flight).map(van =>
      `${van.truck_id}: ${[van.in_flight.edge_id, ...van.path].join(" → ")}`).join(" · ");
    const labels = state.trace.map(eventText).filter(Boolean).slice(-5);
    events.replaceChildren(...labels.map(text => {
      const entry = document.createElement("li");
      entry.textContent = text;
      return entry;
    }));
  }

  function updateMetricLabels(frame) {
    const { state } = frame;
    element("m-makespan-sub").textContent = frame.official ? "Verified by the official evaluator" : "Last completed arrival";
    if (state.status === "ready" || state.status === "running") {
      const label = element("m-complete");
      label.textContent = state.status === "ready" ? "Ready" : "Running";
      label.style.color = "var(--text)";
      element("m-complete-sub").textContent = "Official verification at the end";
    }
  }

  function animateUntil(target) {
    return new Promise(resolve => {
      let last = performance.now();
      function move(now) {
        simTime = Math.min(target, simTime + Math.max(0, Math.min(0.1, (now - last) / 1000)) * Number(pace.value));
        clock.textContent = fmt(simTime, 1);
        last = now;
        if (simTime < target) requestAnimationFrame(move);
        else resolve();
      }
      requestAnimationFrame(move);
    });
  }

  async function runDay() {
    play.disabled = true;
    try {
      activeActions = [];
      renderedTraceLength = 0;
      let frame = await request("/api/start", "POST");
      applyFrame(frame);
      while (frame.next_minute !== null) {
        await animateUntil(frame.next_minute);
        frame = await request("/api/step", "POST");
        applyFrame(frame);
      }
    } catch (error) {
      status.textContent = "Test day stopped. Press Play test day to try again.";
      showError(error.message);
    } finally {
      play.disabled = false;
    }
  }

  async function connect() {
    try {
      const initial = await request("/api/session");
      caseData = initial.case;
      solutionData = initial.plan;
      ensureCoords(caseData);
      buildGraph(caseData);
      const planMinutes = Math.max(0, ...solutionData.routes.map(route => route.stops.reduce(
        (total, stop) => total + stop.edge_ids.reduce(
          (minutes, id) => minutes + EDGES[id].travel_minutes[caseData.period], 0), 0)));
      const auto = new Option("Demo pace", Math.max(0.5, planMinutes / 24));
      pace.prepend(auto);
      auto.selected = true;
      element("lbl-case").textContent = caseData.id;
      element("lbl-solution").textContent = "Team router · live";
      element("lbl-reroutes").textContent = "Live events";
      element("lbl-period").textContent = caseData.period;
      element("lbl-deadline").textContent = caseData.deadline_minutes;
      play.onclick = runDay;
      applyTheme();
      element("sel-theme").onchange = event => {
        themeMode = event.target.value;
        applyTheme();
        updateMetricLabels(latestFrame);
      };
      applyFrame(initial);
      resetView();
      play.disabled = false;
    } catch (error) {
      status.textContent = "The live test day could not load.";
      showError(error.message);
    }
  }

  connect();
})();
