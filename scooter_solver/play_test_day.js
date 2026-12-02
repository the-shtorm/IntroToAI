/* Feed Python's live timeline to the supplied visualizer's existing renderer. */
(() => {
  "use strict";

  const element = id => document.getElementById(id);
  const play = element("btn-play");
  const clock = element("lbl-time");
  const pace = element("sel-speed");
  const inputCard = element("err-box").parentElement;
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const eventTypes = new Set(["closure", "reroute", "visit", "blocked"]);

  function make(tag, id, text) {
    const node = document.createElement(tag);
    if (id) node.id = id;
    if (text) node.textContent = text;
    return node;
  }

  const next = make("button", "live-next", "Next event");
  const pauseOnReroute = make("input", "live-pause-on-reroute");
  const pauseLabel = make("label", "live-auto-pause");
  const status = make("p", "live-status");
  const events = make("ol", "live-events");
  const detail = make("div", "live-event-detail");
  const returnToLive = make("button", "live-return", "Return to live");

  let latestFrame, currentEvent, reviewedEvent, selectedEvent, stock;
  let traceLength = 0, playbackMinute = 0;
  let playing = false, busy = false, failed = false;
  let animationId = 0, lastTick = null;

  next.className = returnToLive.className = "secondary";
  pauseOnReroute.type = "checkbox";
  pauseOnReroute.checked = true;
  pauseLabel.append(pauseOnReroute, " Pause on reroute");
  play.after(next, pauseLabel);
  inputCard.querySelector("h3").textContent = "Live test day";
  inputCard.querySelectorAll(".file-row").forEach(row => { row.style.display = "none"; });
  status.setAttribute("role", "status");
  events.setAttribute("aria-label", "Simulation events");
  detail.setAttribute("aria-live", "polite");
  inputCard.append(status, events, detail, returnToLive);
  element("btn-reset").hidden = element("btn-reset").disabled = true;
  // The standalone tool treats map clicks as edits to a recorded scenario.
  canvas.addEventListener("click", event => event.stopImmediatePropagation(), true);
  // Let focused controls handle Space, including the checkbox and event buttons.
  document.addEventListener("keydown", event => {
    if (event.code === "Space" && event.target instanceof HTMLElement &&
        event.target.closest("button, input, select, summary")) event.stopPropagation();
  }, true);
  updateControls();

  async function request(url, method = "GET") {
    const response = await fetch(url, { method, headers: { "Content-Type": "application/json" } });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    return body;
  }

  function roadLabel(id) {
    const edge = EDGES[id];
    return edge ? `${edge.from} → ${edge.to}` : id;
  }

  function pathLabel(ids) {
    if (!ids?.length) return "No open path";
    const edges = ids.map(id => EDGES[id]);
    return [edges[0].from, ...edges.map(edge => edge.to)].join(" → ");
  }

  function eventTitle(event) {
    switch (event.type) {
      case "closure": return event.edge_ids.length === 1 ? "Road closed" : "Road directions closed";
      case "reroute": return `${event.truck_id} rerouted at ${event.node_id}`;
      case "visit": return `${event.truck_id} served ${event.station_id}`;
      case "blocked": return `${event.truck_id} blocked`;
    }
  }

  function eventFacts(event) {
    switch (event.type) {
      case "closure":
        return [["Closed directions", event.edge_ids.map(roadLabel).join(" · ")]];
      case "reroute":
        return [["Original path", pathLabel(event.old_edge_ids)], ["New path", pathLabel(event.new_edge_ids)]];
      case "visit": {
        const action = [event.pickup && `Picked up ${event.pickup}`, event.drop && `Dropped off ${event.drop}`]
          .filter(Boolean).join(" · ");
        const capacity = caseData.trucks.find(van => van.id === event.truck_id).capacity;
        return [["Transfer", action], ["Van load", `${event.load - event.pickup + event.drop} → ${event.load} / ${capacity}`],
          ["Station stock", `${event.stockBefore} → ${event.stockAfter}`]];
      }
      case "blocked":
        return [["Dispatch stopped", event.reason]];
    }
  }

  function renderSelection() {
    selectedEvent?.button.removeAttribute("aria-current");
    selectedEvent = reviewedEvent ?? currentEvent;
    selectedEvent?.button.setAttribute("aria-current", "true");
    if (!selectedEvent) {
      detail.replaceChildren(make("p", null, "Start the test day to see dispatch events."));
      return;
    }
    const heading = make("h3", null, `${fmt(selectedEvent.at_minute, 2)} min · ${eventTitle(selectedEvent)}`);
    const facts = make("dl");
    for (const [label, value] of eventFacts(selectedEvent)) {
      facts.append(make("dt", null, label), make("dd", null, value));
    }
    detail.replaceChildren(heading, facts);
  }

  function appendEvents(trace) {
    const added = [];
    for (const item of trace.slice(traceLength)) {
      if (!eventTypes.has(item.type)) continue;
      const event = { ...item };
      if (event.type === "visit") {
        event.stockBefore = stock[event.station_id];
        event.stockAfter = stock[event.station_id] += event.drop - event.pickup;
      }
      const row = make("li");
      event.button = make("button", null, `${fmt(event.at_minute, 2)} min · ${eventTitle(event)}`);
      event.button.className = "secondary";
      event.button.addEventListener("click", () => inspectEvent(event));
      row.append(event.button);
      events.append(row);
      added.push(event);
    }
    traceLength = trace.length;
    return added;
  }

  function renderMap(frame, minute) {
    const state = frame.state;
    const states = {};
    for (const van of state.vans) {
      const completed = van.traversals.filter(leg => leg.arrive_minute <= state.minute);
      const visits = state.trace.filter(item => item.type === "visit" && item.truck_id === van.truck_id)
        .map(item => ({ ...item, load_after: item.load,
          edges_traversed: completed.filter(leg => leg.arrive_minute <= item.at_minute).length }));
      const plan = solutionData.routes.find(route => route.truck_id === van.truck_id);
      states[van.truck_id] = {
        node: reviewedEvent ? caseData.trucks.find(truck => truck.id === van.truck_id).start_node_id : van.node,
        traversals: reviewedEvent ? van.traversals.filter(leg => leg.depart_minute <= minute) : van.traversals,
        visits,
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
    simTime = prevSimTime = minute;
    buildTimelines();
    updateUI();
    updateMetricLabels(frame);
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

  function updateControls() {
    const state = latestFrame?.state.status;
    play.disabled = !state || (busy && !playing);
    next.disabled = !state || playing || busy || failed || state === "complete" || state === "incomplete";
    returnToLive.hidden = !reviewedEvent;
    play.textContent = playing ? "Pause" : failed ? "Restart test day" : state === "running" ? "Resume" :
      state === "ready" || !state ? "Play test day" : "Replay test day";
    const messages = {
      ready: "Ready to start.",
      running: playing ? "Simulation running." : currentEvent?.type === "reroute" ? "Paused at reroute." : "Simulation paused.",
      complete: latestFrame?.official ? "Official evaluator verified the run and saved the replay." : "Run complete.",
      incomplete: "Run incomplete. See the dispatch events.",
    };
    status.textContent = reviewedEvent ? `Reviewing minute ${fmt(reviewedEvent.at_minute, 2)}.` :
      failed ? "Test day stopped. Restart to try again." : messages[state] ?? "Connecting to the simulator…";
  }

  function stopPlayback() {
    playing = false;
    cancelAnimationFrame(animationId);
    animationId = 0;
    lastTick = null;
  }

  function inspectEvent(event) {
    if (busy) return;
    stopPlayback();
    reviewedEvent = event;
    renderMap(latestFrame, event.at_minute);
    renderSelection();
    updateControls();
  }

  function leaveReview() {
    if (!reviewedEvent) return;
    reviewedEvent = null;
    renderMap(latestFrame, playbackMinute);
    renderSelection();
    updateControls();
  }

  function resetTimeline() {
    traceLength = 0;
    currentEvent = reviewedEvent = null;
    stock = Object.fromEntries(caseData.stations.map(station => [station.id, station.available]));
    events.replaceChildren();
    activeActions = [];
  }

  function applyFrame(frame) {
    latestFrame = frame;
    playbackMinute = frame.state.minute;
    const added = appendEvents(frame.state.trace);
    const reroute = playing && pauseOnReroute.checked && added.find(event => event.type === "reroute");
    currentEvent = reroute || added.at(-1) || currentEvent;
    if (reroute || frame.next_minute === null) stopPlayback();
    renderMap(frame, playbackMinute);
    if (added.length) {
      renderSelection();
      currentEvent.button.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
    updateControls();
    return added.length > 0;
  }

  function scheduleTick() {
    if (playing && !busy && !animationId) animationId = requestAnimationFrame(tick);
  }

  function tick(now) {
    animationId = 0;
    const elapsed = lastTick === null ? 0 : Math.min(0.1, (now - lastTick) / 1000);
    lastTick = now;
    const target = latestFrame.next_minute;
    playbackMinute = Math.min(target, playbackMinute + elapsed * Number(pace.value));
    if (!reducedMotion.matches) simTime = playbackMinute;
    clock.textContent = fmt(playbackMinute, 1);
    if (playbackMinute >= target) {
      lastTick = null;
      runCommand(async () => applyFrame(await request("/api/step", "POST")));
    } else {
      scheduleTick();
    }
  }

  async function runCommand(command) {
    busy = true;
    updateControls();
    try {
      await command();
    } catch (error) {
      stopPlayback();
      failed = true;
      showError(error.message);
    } finally {
      busy = false;
      updateControls();
      scheduleTick();
    }
  }

  async function startDay() {
    const frame = await request("/api/start", "POST");
    resetTimeline();
    renderSelection();
    return applyFrame(frame);
  }

  function togglePlayback() {
    if (playing) {
      stopPlayback();
      updateControls();
      return;
    }
    if (busy) return;
    leaveReview();
    playing = true;
    if (failed || latestFrame.state.status !== "running") {
      failed = false;
      runCommand(startDay);
    } else {
      updateControls();
      scheduleTick();
    }
  }

  function stepToEvent() {
    leaveReview();
    runCommand(async () => {
      if (latestFrame.state.status === "ready" && await startDay()) return;
      while (latestFrame.next_minute !== null) {
        if (applyFrame(await request("/api/step", "POST"))) break;
      }
    });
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
      play.onclick = togglePlayback;
      next.onclick = stepToEvent;
      returnToLive.onclick = leaveReview;
      applyTheme();
      element("sel-theme").onchange = event => {
        themeMode = event.target.value;
        applyTheme();
        updateMetricLabels(latestFrame);
      };
      resetTimeline();
      renderSelection();
      applyFrame(initial);
      resetView();
    } catch (error) {
      status.textContent = "The live test day could not load.";
      showError(error.message);
    }
  }

  connect();
})();
