"use strict";

// Pure discrete-event model. Wall-clock animation can skip frames without
// changing the order of the replies or counting the same call twice.
function museumRun({ readers, newHour, delay, editAt }, at = Infinity) {
  const firstEnd = 6500;
  const edited = editAt !== null;
  const nextEnd = edited ? editAt + delay * 1000 : Infinity;
  const end = edited ? Math.max(firstEnd, nextEnd) : firstEnd;
  const now = Math.max(0, Math.min(end, at));
  // Stable sorting processes the old response first if both finish together.
  const events = [{ time: 0, type: "start" }, { time: firstEnd, type: "oldReply" }];
  if (edited) {
    events.push({ time: editAt, type: "edit" }, { time: nextEnd, type: "newReply" });
  }
  events.sort((a, b) => a.time - b.time);
  let current = "09:00", direct = null, protectedAnswer = null, stale = false;
  const history = events.filter(event => event.time <= now);
  for (const { type } of history) {
    if (type === "edit") current = newHour;
    if (type === "newReply") direct = protectedAnswer = newHour;
    if (type === "oldReply") {
      direct = "09:00";
      if (current === direct) protectedAnswer = direct;
      else stale = true;
    }
  }
  const changed = current !== "09:00";
  return {
    now, end, history, current, direct, protectedAnswer, stale, changed,
    directCalls: readers + Number(changed), sharedCalls: 1 + Number(changed),
    firstEnd, nextEnd
  };
}

// Final states match examples/replay_lab.py. The steps illustrate independent completions.
function editorRun({ timeout, corrected }, at = Infinity) {
  const end = timeout ? 3 : 4;
  const step = Math.max(0, Math.min(end, at));
  const dates = step < 1 ? "running" : corrected ? "pass" : "attention";
  const clarity = step < 2 ? "running" : "pass";
  const links = step < 3 ? "running" : timeout ? "timeout" : "pass";
  const editor = step < 3 ? "waiting" : timeout ? "blocked" : step < 4 ? "running" : dates;
  return {
    step, end, dates, links, clarity, editor,
    blockedBy: editor === "blocked" ? ["links"] : [],
    calls: step >= 3 && !timeout ? 4 : 3
  };
}

if (typeof module !== "undefined") {
  module.exports = museumRun;
  module.exports.editorRun = editorRun;
}
