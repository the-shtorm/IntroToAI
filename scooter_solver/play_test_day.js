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
  const mapColors = { closure: "#fb7185", original: "#a9b8cb", detour: "#5eead4", visit: "#fbbf83" };
  const animationDuration = 240;

  function make(tag, id, text) {
    const node = document.createElement(tag);
    if (id) node.id = id;
    if (text) node.textContent = text;
    return node;
  }

  const previous = make("button", "live-previous", "Previous event");
  const next = make("button", "live-next", "Next event");
  const pauseOnReroute = make("input", "live-pause-on-reroute");
  const pauseLabel = make("label", "live-auto-pause");
  const status = make("p", "live-status");
  const events = make("ol", "live-events");
  const detail = make("div", "live-event-detail");
  const returnToLive = make("button", "live-return", "Return to live");

  const mapStage = make("section", "live-map");
  const trafficPeriod = make("p", "live-traffic-period");
  const comparison = make("section", "live-comparison");
  const mapMode = element("btn-focus");
  const eventHistory = [];
  let latestFrame, currentEvent, reviewedEvent, selectedEvent, stock;
  let mapEffect;
  let traceLength = 0, playbackMinute = 0;
  let playing = false, busy = false, failed = false;
  let animationId = 0, lastTick = null;
  let comparedResult;

  previous.className = next.className = returnToLive.className = "secondary";
  pauseOnReroute.type = "checkbox";
  pauseOnReroute.checked = true;
  pauseLabel.append(pauseOnReroute, " Pause on reroute");
  status.setAttribute("role", "status");
  detail.setAttribute("aria-live", "polite");
  element("btn-reset").disabled = true;
  mountPresentation();
  // The standalone tool treats map clicks as edits to a recorded scenario.
  canvas.addEventListener("click", event => event.stopImmediatePropagation(), true);
  // Let focused controls handle Space, including the checkbox and event buttons.
  document.addEventListener("keydown", event => {
    if (event.code === "Space" && event.target instanceof HTMLElement &&
        event.target.closest("button, input, select, summary")) event.stopPropagation();
  }, true);
  updateControls();

  const drawBase = drawInner;
  const noClosures = [];
  drawInner = () => {
    // Let the live overlay own closure styling so the supplied renderer's
    // continuous pulse does not compete with the dispatch event.
    const announced = effectiveEvents;
    effectiveEvents = noClosures;
    try {
      drawBase();
    } finally {
      effectiveEvents = announced;
    }
    drawDispatchLayers();
  };

  function mountPresentation() {
    const workspace = element("canvas-wrap");
    const topbar = element("topbar");
    const sidebar = element("sidebar");
    const title = make("h1", null, "Scooter dispatch");
    const brand = make("div", "live-brand");
    const playback = make("div", "live-controls");
    const hiddenControls = make("div");
    const caseLabel = element("lbl-case");
    hiddenControls.hidden = true;
    hiddenControls.append(...topbar.children);
    const speed = make("label", "live-speed", "Speed");
    speed.append(pace);
    brand.append(title, caseLabel);
    mapMode.textContent = "Map only";
    mapMode.title = "Toggle map-only view (H)";
    mapMode.setAttribute("aria-controls", "sidebar");
    mapMode.setAttribute("aria-pressed", "false");
    playback.append(play, previous, next, pauseLabel, speed, mapMode);
    topbar.replaceChildren(brand, playback, hiddenControls);
    workspace.before(topbar);

    const mapHeader = make("header", "live-map-header");
    const mapTitle = make("h2", "live-map-title", "Dispatch map");
    const mapHeading = make("div");
    mapHeading.append(mapTitle, trafficPeriod);
    const mapTime = make("div", "live-map-time");
    mapTime.append(make("span", null, "Simulation time"), clock, " min");
    mapHeader.append(mapHeading, mapTime);
    mapStage.setAttribute("aria-labelledby", mapTitle.id);
    const mapKey = make("ul", "live-map-key");
    for (const [kind, label] of [["closure", "Closed"], ["old", "Original path"], ["new", "Detour"]]) {
      const item = make("li", null, label);
      item.dataset.kind = kind;
      mapKey.append(item);
    }
    const mapViewport = make("div", "live-map-viewport");
    mapViewport.append(mapHeader, canvas, element("viewctl"), mapKey);
    mapStage.append(mapViewport);
    workspace.prepend(mapStage);

    const metrics = element("m-complete").closest(".card");
    metrics.id = "live-metrics";
    metrics.querySelector("h3").textContent = "Run results";
    element("m-complete").nextElementSibling.textContent = "Completion";
    element("m-makespan").nextElementSibling.textContent = "Last van finish";
    element("m-dist").nextElementSibling.textContent = "Distance";
    element("m-unmet").nextElementSibling.textContent = "Scooter deficit";
    comparison.setAttribute("aria-labelledby", "live-comparison-title");
    comparison.hidden = true;
    metrics.append(comparison);
    workspace.append(metrics);
    workspace.setAttribute("role", "main");

    const technical = make("details", "live-technical");
    technical.append(make("summary", null, "Allocation, legend and route sheets"));
    for (const card of [...sidebar.children]) {
      if (card !== inputCard) technical.append(card);
    }
    const timelineHeading = make("h2", "live-timeline-title", "Event timeline");
    const timelineBar = make("div", "live-timeline-bar");
    timelineBar.append(timelineHeading, returnToLive);
    const empty = make("p", "live-empty", "Events appear as the simulation advances.");
    sidebar.replaceChildren(status, element("err-box"), detail, timelineBar, events, empty, technical);
    sidebar.setAttribute("role", "complementary");
    sidebar.setAttribute("aria-label", "Simulation events and route details");
    events.setAttribute("aria-labelledby", timelineHeading.id);

    document.documentElement.lang = "en";
    document.title = "Scooter dispatch";
    document.body.classList.add("live-demo");
    themeMode = "dark";
    toggleFocus = () => {
      const mapOnly = document.body.classList.toggle("live-map-only");
      sidebar.hidden = mapOnly;
      mapMode.setAttribute("aria-pressed", String(mapOnly));
      mapMode.textContent = mapOnly ? "Show events" : "Map only";
    };
    mapMode.onclick = toggleFocus;
    bindMapViewControls(playback, sidebar, timelineBar, metrics);
    new ResizeObserver(() => { resizeCanvas(); draw(); }).observe(mapViewport);
  }

  function bindMapViewControls(playback, sidebar, timelineBar, metrics) {
    const fit = element("vc-fit");
    const fullscreen = make("button", "vc-fullscreen");
    const expandedMap = make("dialog", "live-expanded-map");
    const fullscreenPlayback = make("section", "live-fullscreen-playback");
    expandedMap.setAttribute("aria-label", "Dispatch map in full screen");
    fullscreenPlayback.setAttribute("aria-label", "Playback controls");
    fullscreenPlayback.hidden = true;
    mapStage.prepend(fullscreenPlayback);
    mapStage.after(expandedMap);
    fit.after(fullscreen);
    fullscreen.setAttribute("aria-keyshortcuts", "F");

    function fitMap() {
      resizeCanvas();
      resetView();
    }

    function updateFullscreen() {
      const expanded = document.fullscreenElement === mapStage || expandedMap.open;
      const label = expanded ? "Exit full screen" : "Full screen";
      fullscreen.textContent = expanded ? "⤡" : "⤢";
      fullscreen.title = `${label} (F)`;
      fullscreen.setAttribute("aria-label", label);
      if (expanded && fullscreenPlayback.hidden) {
        fullscreenPlayback.append(status, play, previous, next, returnToLive);
        fullscreenPlayback.hidden = false;
        mapStage.append(comparison);
      } else if (!expanded && !fullscreenPlayback.hidden) {
        const restoreFocus = fullscreenPlayback.contains(document.activeElement);
        fullscreenPlayback.hidden = true;
        sidebar.prepend(status);
        playback.prepend(play, previous, next);
        timelineBar.append(returnToLive);
        metrics.append(comparison);
        if (restoreFocus) fullscreen.focus({ preventScroll: true });
      }
      fitMap();
    }

    fit.textContent = "Fit";
    fit.title = "Fit all roads in view";
    fit.setAttribute("aria-label", "Fit all roads in view");
    fit.onclick = fitMap;
    async function toggleFullscreen() {
      if (expandedMap.open) {
        expandedMap.close();
        return;
      }
      if (document.fullscreenElement === mapStage) {
        await document.exitFullscreen();
        return;
      }
      if (document.fullscreenEnabled) {
        try {
          await mapStage.requestFullscreen();
          return;
        } catch {
          // A browser or embed can block fullscreen. Expand within the page.
        }
      }
      expandedMap.append(mapStage);
      expandedMap.showModal();
      updateFullscreen();
      fullscreen.focus({ preventScroll: true });
    }

    fullscreen.onclick = toggleFullscreen;
    document.addEventListener("keydown", event => {
      if (event.code !== "KeyF" || event.defaultPrevented || event.repeat || event.isComposing ||
          event.ctrlKey || event.metaKey || event.altKey) return;
      const target = event.target;
      if (target instanceof HTMLElement &&
          (target.isContentEditable || target.closest("input, textarea, select"))) return;
      event.preventDefault();
      toggleFullscreen();
    });
    document.addEventListener("fullscreenchange", updateFullscreen);
    expandedMap.addEventListener("close", () => {
      expandedMap.before(mapStage);
      updateFullscreen();
      fullscreen.focus({ preventScroll: true });
    });
    updateFullscreen();
  }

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

  function drawPath(ids, toPx, color, width, dash = [], progress = 1) {
    if (!ids?.length || progress <= 0) return;
    const segments = ids.map(id => {
      const { from, to } = EDGES[id];
      const a = toPx(NODES[from].x_km, NODES[from].y_km);
      const b = toPx(NODES[to].x_km, NODES[to].y_km);
      return { a, b, length: Math.hypot(b.x - a.x, b.y - a.y) };
    });
    let remaining = segments.reduce((total, segment) => total + segment.length, 0) * progress;
    ctx.beginPath();
    for (const { a, b, length } of segments) {
      if (remaining <= 0) break;
      if (!length) continue;
      const fraction = Math.min(1, remaining / length);
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(a.x + (b.x - a.x) * fraction, a.y + (b.y - a.y) * fraction);
      remaining -= length;
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.setLineDash(dash);
    ctx.stroke();
  }

  function drawDispatchLayers() {
    if (!latestFrame) return;
    const { toPx } = getTransform();
    const event = selectedEvent;
    const closed = closedAt(simTime);
    const closedPairs = closed.size ? ROADPAIRS.flatMap(pair => {
      const id = pair.ids.find(edge => closed.has(edge));
      return id ? [id] : [];
    }) : [];
    const progress = mapEffect && mapEffect.event === event && !reducedMotion.matches
      ? Math.min(1, (performance.now() - mapEffect.start) / animationDuration) : 1;
    const radius = baseRadius() * view.scale;

    ctx.save();
    ctx.lineCap = "round";
    ctx.globalCompositeOperation = "destination-over";
    if (event?.type === "reroute") {
      drawPath(event.new_edge_ids, toPx, mapColors.detour, 8, [], progress);
    }
    drawPath(closedPairs, toPx, mapColors.closure, 6, [8, 6]);
    if (event?.type === "closure" && progress < 1) {
      ctx.globalAlpha = 0.6 * (1 - progress);
      drawPath(event.edge_ids, toPx, mapColors.closure, 14);
      ctx.globalAlpha = 1;
    }
    if (event?.type === "reroute") {
      ctx.globalAlpha = 1 - 0.55 * progress;
      drawPath(event.old_edge_ids, toPx, mapColors.original, 4, [3, 5]);
      ctx.globalAlpha = 1;
    }
    ctx.globalCompositeOperation = "source-over";

    if (event?.type === "visit") {
      const node = NODES[simResult.stations[event.station_id].node_id];
      const point = toPx(node.x_km, node.y_km);
      const vanWidth = Math.max(48 * view.scale, radius * 4.5);
      ctx.strokeStyle = mapColors.visit;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(point.x, point.y, vanWidth * 0.65, 0, Math.PI * 2);
      ctx.stroke();
    }

    const nodes = Object.values(NODES);
    if (nodes.length <= 12 || (nodes.length <= 16 && canvas.clientWidth >= 700)) {
      ctx.font = "700 13px system-ui";
      ctx.textAlign = "center";
      ctx.textBaseline = "bottom";
      ctx.lineWidth = 5;
      ctx.strokeStyle = "#0e1928";
      ctx.fillStyle = "#dbe6f5";
      for (const node of nodes) {
        const point = toPx(node.x_km, node.y_km);
        const labelY = point.y - Math.max(radius + 14, 33 * view.scale);
        ctx.strokeText(node.id, point.x, labelY);
        ctx.fillText(node.id, point.x, labelY);
      }
    }
    ctx.restore();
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
    detail.dataset.kind = selectedEvent?.type ?? "ready";
    if (!selectedEvent) {
      detail.replaceChildren(make("h3", null, "Ready to dispatch"),
        make("p", null, "Play the test day or advance one event at a time."));
      return;
    }
    const time = make("p", null, `${fmt(selectedEvent.at_minute, 2)} min`);
    time.className = "live-event-minute";
    const heading = make("h3", null, eventTitle(selectedEvent));
    const facts = make("dl");
    for (const [label, value] of eventFacts(selectedEvent)) {
      facts.append(make("dt", null, label), make("dd", null, value));
    }
    detail.replaceChildren(time, heading, facts);
  }

  function appendEvents(trace) {
    const added = [];
    for (const [offset, item] of trace.slice(traceLength).entries()) {
      if (!eventTypes.has(item.type)) continue;
      const event = { ...item, index: eventHistory.length, traceIndex: traceLength + offset };
      if (event.type === "visit") {
        event.stockBefore = stock[event.station_id];
        event.stockAfter = stock[event.station_id] += event.drop - event.pickup;
      }
      const row = make("li");
      event.button = make("button");
      event.button.className = "secondary";
      event.button.dataset.kind = event.type;
      event.button.append(make("span", null, `${fmt(event.at_minute, 2)} min`),
        make("strong", null, eventTitle(event)));
      event.button.addEventListener("click", () => inspectEvent(event));
      row.append(event.button);
      events.append(row);
      eventHistory.push(event);
      added.push(event);
    }
    traceLength = trace.length;
    return added;
  }

  function renderMap(frame, minute) {
    const state = frame.state;
    // Trace order distinguishes dispatch events at the same simulated minute.
    const trace = reviewedEvent ? state.trace.slice(0, reviewedEvent.traceIndex + 1) : state.trace;
    const states = {};
    for (const van of state.vans) {
      const vanTrace = trace.filter(item => item.truck_id === van.truck_id);
      const traversals = reviewedEvent ? vanTrace.filter(item => item.type === "departure") : van.traversals;
      const completed = traversals.filter(leg => leg.arrive_minute <= (reviewedEvent ? minute : state.minute));
      const visits = vanTrace.filter(item => item.type === "visit")
        .map(item => ({ ...item, load_after: item.load,
          edges_traversed: completed.filter(leg => leg.arrive_minute <= item.at_minute).length }));
      const plan = solutionData.routes.find(route => route.truck_id === van.truck_id);
      states[van.truck_id] = {
        node: reviewedEvent ? caseData.trucks.find(truck => truck.id === van.truck_id).start_node_id : van.node,
        traversals,
        visits,
        reroutes: vanTrace.filter(item => item.type === "reroute"),
        unserved_stops: vanTrace.some(item => item.type === "blocked") ?
          plan.stops.slice(visits.length).map(stop => stop.station_id) : [],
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
    effectiveEvents = reviewedEvent ? trace.filter(item => item.type === "closure") : frame.events;
    simTime = prevSimTime = minute;
    buildTimelines();
    updateUI();
  }

  function updateMetricLabels(frame) {
    const { state } = frame;
    const label = element("m-complete");
    label.textContent = {
      ready: "Ready", running: playing ? "Running" : "Paused",
      complete: frame.official ? "Verified" : "Complete", incomplete: "Incomplete",
    }[state.status];
    if (state.status !== "complete" && state.status !== "incomplete") label.style.color = "var(--text)";
    if (state.status !== "complete") element("m-makespan").textContent = "—";
  }

  function showComparison(official) {
    const baseline = official?.baseline;
    comparison.hidden = !baseline || Boolean(reviewedEvent);
    if (comparison.hidden || comparedResult === official) return;
    comparedResult = official;

    const title = make("h3", "live-comparison-title", "Team vs. greedy baseline");
    const note = make("p", null, baseline.error ||
      "Both runs use the same traffic period, closures, and deadline. Greedy uses evaluator routing.");
    const table = make("table");
    const header = table.createTHead().insertRow();
    for (const label of ["Metric", "Team", "Greedy", "Team change"]) {
      const cell = make("th", null, label);
      cell.scope = "col";
      header.append(cell);
    }
    const body = table.createTBody();
    function row(label, team, greedy, change, direction) {
      const tr = body.insertRow();
      const heading = make("th", null, label);
      heading.scope = "row";
      tr.append(heading, make("td", null, team), make("td", null, greedy));
      const delta = make("td", null, change);
      if (direction) delta.dataset.change = direction;
      tr.append(delta);
    }
    row("Completion", "Verified", baseline.error ? "Unavailable" : baseline.complete ? "Complete" : "Incomplete", "—");
    for (const [label, key, unit, decimals] of [
      ["Distance", "distance_km", " km", 2],
      ["Makespan", "makespan_minutes", " min", 2],
      ["Scooter deficit", "unmet_target", "", 0],
    ]) {
      const delta = official[key] - baseline[key];
      const direction = Math.abs(delta) < 1e-8 ? null : delta < 0 ? "lower" : "higher";
      const change = !baseline.complete ? "—" : direction === null ? "Equal" :
        `${delta < 0 ? "−" : "+"}${fmt(Math.abs(delta), decimals)}${unit}`;
      row(label, `${fmt(official[key], decimals)}${unit}`,
        baseline.error ? "—" : `${fmt(baseline[key], decimals)}${unit}`, change,
        baseline.complete ? direction : null);
    }
    comparison.replaceChildren(title, table, note);
  }

  function updateControls() {
    const state = latestFrame?.state.status;
    const canStep = Boolean(state && !playing && !busy);
    const pausedAtReroute = currentEvent?.type === "reroute" &&
      Math.abs(currentEvent.at_minute - playbackMinute) <= 1e-9;
    play.disabled = !state || (busy && !playing);
    previous.disabled = !canStep || !previousRecordedEvent();
    next.disabled = !canStep || (reviewedEvent ? reviewedEvent.index === eventHistory.length - 1 :
      failed || state === "complete" || state === "incomplete");
    returnToLive.hidden = !reviewedEvent;
    status.dataset.mode = reviewedEvent ? "review" : failed ? "incomplete" : playing ? "playing" :
      state === "running" ? "paused" : state ?? "loading";
    play.textContent = playing ? "Pause" : failed ? "Restart test day" : state === "running" ? "Resume" :
      state === "ready" || !state ? "Play test day" : "Replay test day";
    const messages = {
      ready: "Ready to start.",
      running: playing ? "Simulation running." : pausedAtReroute ? "Paused at reroute." : "Simulation paused.",
      complete: latestFrame?.official ? "Official evaluator verified the run and saved the replay." : "Run complete.",
      incomplete: "Run incomplete. See the dispatch events.",
    };
    const message = reviewedEvent ? `Reviewing minute ${fmt(reviewedEvent.at_minute, 2)} · ${eventTitle(reviewedEvent)}` :
      failed ? "Test day stopped. Restart to try again." : messages[state] ?? "Connecting to the simulator…";
    if (status.textContent !== message) status.textContent = message;
    if (latestFrame) updateMetricLabels(latestFrame);
    showComparison(latestFrame?.official);
  }

  function stopPlayback() {
    playing = false;
    cancelAnimationFrame(animationId);
    animationId = 0;
    lastTick = null;
  }

  function inspectEvent(event) {
    if (!event || busy) return;
    stopPlayback();
    mapEffect = null;
    reviewedEvent = event;
    renderMap(latestFrame, event.at_minute);
    clock.textContent = fmt(event.at_minute, 2);
    renderSelection();
    revealEvent(event);
    updateControls();
  }

  function leaveReview() {
    if (!reviewedEvent) return;
    reviewedEvent = null;
    renderMap(latestFrame, playbackMinute);
    renderSelection();
    if (currentEvent) revealEvent(currentEvent);
    updateControls();
  }

  function resetTimeline() {
    traceLength = 0;
    eventHistory.length = 0;
    currentEvent = reviewedEvent = null;
    mapEffect = null;
    stock = Object.fromEntries(caseData.stations.map(station => [station.id, station.available]));
    events.replaceChildren();
    activeActions = [];
  }

  function revealEvent(event) {
    const row = event.button.parentElement;
    if (!events.clientHeight) return;
    if (row.offsetTop < events.scrollTop) events.scrollTop = row.offsetTop;
    if (row.offsetTop + row.offsetHeight > events.scrollTop + events.clientHeight) {
      events.scrollTop = row.offsetTop + row.offsetHeight - events.clientHeight;
    }
  }

  function previousRecordedEvent() {
    const last = eventHistory.at(-1);
    if (!last) return;
    if (!reviewedEvent && last.at_minute < playbackMinute - 1e-9) return last;
    return eventHistory[(reviewedEvent ?? currentEvent).index - 1];
  }

  function applyFrame(frame) {
    latestFrame = frame;
    playbackMinute = frame.state.minute;
    const added = appendEvents(frame.state.trace);
    const reroute = added.find(event => event.type === "reroute");
    const closure = added.find(event => event.type === "closure");
    currentEvent = reroute || closure || added.at(-1) || currentEvent;
    if (added.length && playing && !reducedMotion.matches &&
        ["closure", "reroute"].includes(currentEvent.type)) {
      mapEffect = { event: currentEvent, start: performance.now() };
    }
    if ((reroute && pauseOnReroute.checked) || frame.next_minute === null) stopPlayback();
    renderMap(frame, playbackMinute);
    if (added.length) {
      renderSelection();
      revealEvent(currentEvent);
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
    if (reviewedEvent) {
      inspectEvent(eventHistory[reviewedEvent.index + 1]);
      return;
    }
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
      element("lbl-case").textContent = caseData.title || caseData.id;
      const period = caseData.period;
      trafficPeriod.textContent = `${period[0].toUpperCase()}${period.slice(1)} traffic`;
      element("lbl-solution").textContent = "Team router · live";
      element("lbl-reroutes").textContent = "Live events";
      element("lbl-period").textContent = caseData.period;
      element("lbl-deadline").textContent = caseData.deadline_minutes;
      play.onclick = togglePlayback;
      previous.onclick = () => inspectEvent(previousRecordedEvent());
      next.onclick = stepToEvent;
      returnToLive.onclick = leaveReview;
      applyTheme();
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
