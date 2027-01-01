"use strict";

// Playback is driven by actual ordered events. A fixed pace makes very short
// calls visible. Only the horizontal axis and duration labels encode real time.
const players = new Map();
function clearActivity(target = $("activity")) {
  players.get(target)?.();
  players.delete(target);
  target.replaceChildren();
}
function duration(us) {
  const scale = us < 1000 ? 1 : us < 1000000 ? 1000 : 1000000;
  const unit = scale === 1 ? t.us : scale === 1000 ? t.ms : t.seconds;
  return (us / scale).toLocaleString(language, {maximumFractionDigits:2}) + " " + unit;
}
function parseRun(data) {
  const {trace, checks} = data;
  if (data.schema_version !== 1 || !Array.isArray(checks) || !checks.length ||
      checks.length > 32 || !Array.isArray(trace) || !trace.length || trace.length > 64)
    throw new Error("invalid run");
  const steps = new Map();
  const validId = id => typeof id === "string" && /^[a-z][a-z0-9_-]{0,47}$/.test(id);
  for (const row of checks) {
    const name = row.name ?? row.reviewer;
    const needs = row.needs ?? [];
    if (!validId(name) || !validId(row.reviewer) || steps.has(name) ||
        !Array.isArray(needs) || needs.length > 31 || !needs.every(validId) ||
        !validId(row.status)) throw new Error("invalid step");
    const ids = row.blocked_by;
    const blockers = Array.isArray(ids) && ids.length <= needs.length &&
      ids.every(id => needs.includes(id)) && new Set(ids).size === ids.length ? ids : [];
    steps.set(name, {name, blockers, reviewer:row.reviewer, needs, status:row.status, verdict:row.report?.verdict});
  }
  let end = 0;
  for (const [index, e] of trace.entries()) {
    const step = steps.get(e.step);
    if (!step || !Number.isSafeInteger(e.at_us) || e.at_us < end || step.finish ||
        step.needs.some(n => !steps.get(n)?.finish)) throw new Error("invalid trace");
    end = e.at_us;
    if (e.event === "start" && !step.start && step.status !== "blocked") {
      step.start = index + 1;
      step.begin = end;
    } else if ((e.event === "finish" && step.start) ||
               (e.event === "blocked" && step.status === "blocked")) {
      step.finish = index + 1;
      step.end = end;
    } else throw new Error("invalid event");
  }
  if ([...steps.values()].some(s => !s.finish)) throw new Error("missing event");
  return {steps, trace, end};
}
function showActivity(target, data) {
  const {steps, trace, end} = parseRun(data);
  clearActivity(target);
  const local = target === $("activity");
  const nameOf = s => local ? t[s.reviewer] : s.name;
  const scale = el("div", "", "lane scale");
  const ticks = el("div", "", "ticks");
  ticks.append(el("span","0"), el("span",duration(Math.floor(end / 2))), el("span",duration(end)));
  scale.append(el("span", t.calls + " · " + [...steps.values()].filter(s => s.start).length), ticks);
  target.append(scale);
  const rows = el("div", "", "lanes");
  for (const step of steps.values()) {
    const lane = el("div", "", "lane");
    const label = el("div", nameOf(step), "lane-name");
    if (step.needs.length) {
      const after = step.needs.map(n => nameOf(steps.get(n))).join(", ");
      label.append(el("small", t.after + " · " + after));
    }
    const cause = el("small", "");
    if (step.blockers.length) label.append(cause);
    const rail = el("div", "", "rail");
    rail.setAttribute("aria-hidden", "true");
    const span = el("div", "", "interval");
    const ratio = value => 100 * value / Math.max(1, end) + "%";
    span.style.left = ratio(step.begin ?? step.end);
    span.style.width = ratio(step.end - (step.begin ?? step.end));
    const time = el("span", "", "timing");
    const status = el("span", "", "state");
    rail.append(span);
    lane.append(label, rail, time, status);
    rows.append(lane);
    Object.assign(step, {lane, cause, time, statusText:status});
  }
  const controls = el("div", "", "controls");
  const toggle = el("button", "");
  function stepButton(label, arrow) {
    const button = el("button", "", "step");
    button.setAttribute("aria-label", label);
    button.title = label;
    button.append(el("span", arrow, "arrow"), el("span", label, "step-name"));
    return button;
  }
  const previous = stepButton(t.previous, "←");
  const next = stepButton(t.next, "→");
  const slider = el("input", "");
  slider.type = "range";
  slider.min = "0";
  slider.max = String(trace.length);
  slider.setAttribute("aria-label", t.event);
  const counter = el("span", "", "counter");
  controls.append(toggle, previous, slider, next, counter);
  target.append(rows, controls);
  let frame = trace.length, timer;
  function paint() {
    toggle.textContent = timer ? t.pause : frame > 0 && frame < trace.length ? t.resume : "▶  " + t.replay;
    slider.value = String(frame);
    previous.disabled = frame === 0;
    next.disabled = frame === trace.length;
    const now = trace[frame - 1]?.at_us ?? 0;
    counter.textContent = t.event + " " + frame + " / " + trace.length + " · " + duration(now);
    slider.setAttribute("aria-valuetext", counter.textContent);
    for (const s of steps.values()) {
      let state = "idle";
      if (frame >= s.finish) {
        if (s.status === "accepted") {
          state = s.verdict === "attention" ? "attention" : s.verdict === "pass" ? "pass" : "accepted";
        } else state = ["blocked", "timeout", "refused"].includes(s.status) ? s.status : "failed";
      } else if (frame >= s.start) state = "active";
      s.lane.dataset.state = state;
      s.statusText.textContent = t[state];
      s.cause.textContent = state === "blocked" && s.blockers.length
        ? t.blockedBy + " · " + s.blockers.join(", ") : "";
      s.time.textContent = frame >= s.finish && s.start ? duration(s.end - s.begin) : "—";
      s.lane.title = s.name + " · " + s.reviewer + (frame >= s.finish ? " · " + s.status : "");
    }
  }
  function stop() {
    clearInterval(timer);
    timer = undefined;
  }
  players.set(target, stop);
  slider.oninput = () => { stop(); frame = Number(slider.value); paint(); };
  previous.onclick = () => { stop(); if (frame > 0) frame--; paint(); };
  next.onclick = () => { stop(); if (frame < trace.length) frame++; paint(); };
  toggle.onclick = () => {
    if (timer) stop();
    else {
      if (frame === trace.length) frame = 0;
      timer = setInterval(() => {
        if (++frame === trace.length) stop();
        paint();
      }, 520);
    }
    paint();
  };
  paint();
}

$("importRun").onclick = () => $("runFile").click();
$("runFile").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  $("fileError").textContent = "";
  try {
    if (file.size > 8000000) throw new Error("large file");
    const bytes = new Uint8Array(await file.arrayBuffer());
    // Windows PowerShell 5 redirects command output as UTF-16LE with a BOM.
    const encoding = bytes[0] === 255 && bytes[1] === 254 ? "utf-16le" : "utf-8";
    const data = JSON.parse(new TextDecoder(encoding, {fatal:true}).decode(bytes));
    if (data && Array.isArray(data.steps) && !data.checks && !data.trace) {
      $("fileError").textContent = t.planFile;
      return;
    }
    showActivity($("imported"), data);
    $("external").showModal();
  } catch { $("fileError").textContent = t.badFile; }
};
$("closeRun").onclick = () => $("external").close();
$("external").onclose = () => clearActivity($("imported"));

async function compare() {
  $("measure").disabled = $("exportBench").disabled = true;
  $("bars").replaceChildren();
  $("benchStatus").textContent = t.loading;
  try {
    const data = await request("benchmark", {});
    for (const row of data.scenarios) {
      const group = el("div", "", "comparison");
      const heading = el("div", "", "heading");
      const saved = row.saved_calls + " " + t.saved + " (" + row.saved_percent + "%)";
      heading.append(el("strong", t[row.scenario]), el("span", saved, "tag"));
      group.append(heading);
      for (const [key, count] of [["direct", row.baseline_calls], ["via", row.coordinated_calls]]) {
        const bar = el("div", "", "bar-pair");
        const gauge = el("div", "", "gauge");
        const fill = el("div", "", key);
        fill.style.width = 100 * count / row.baseline_calls + "%";
        gauge.append(fill);
        bar.append(el("span", t[key]), gauge, el("strong", count));
        group.append(bar);
      }
      $("bars").append(group);
    }
    $("benchStatus").textContent = data.rounds + " " + t.rounds + " · " + t.equal;
    $("exportBench").disabled = false;
    $("exportBench").onclick = () => downloadJSON(data, "call-benchmark.json");
  } catch { $("benchStatus").textContent = t.error; }
  finally { $("measure").disabled = false; }
}
$("measure").onclick = compare;
$("compare").onclick = () => { $("bench").showModal(); if (!$("measure").disabled) compare(); };
$("closeBench").onclick = () => $("bench").close();
