"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const run = require("../docs/lab/engine.js");
const defaults = { readers: 2, newHour: "10:00", delay: 2, editAt: 2000 };

test("the four editor decisions match the Python package", () => {
  const cases = require("../docs/lab/outcomes.json");
  assert.equal(new Set(cases.map(c => [c.timeout, c.corrected].join())).size, 4);
  for (const example of cases) {
    const state = run.editorRun(example);
    assert.equal(state.calls, example.calls);
    for (const check of example.checks) {
      assert.equal(state[check.name], check.status === "accepted" ? check.verdict : check.status);
      if (check.name === "editor") assert.deepEqual(state.blockedBy, check.blocked_by);
    }
  }
});

test("the editor waits for every report and rewinding hides a future failure", () => {
  for (const timeout of [true, false]) {
    const opts = { timeout, corrected: false };
    const before = run.editorRun(opts, 2);
    assert.equal(before.editor, "waiting");
    assert.equal(before.dates, "attention");
    assert.equal(before.clarity, "pass");
    assert.equal(before.links, "running");
    assert.deepEqual(before.blockedBy, []);
    assert.equal(before.calls, 3);
    const after = run.editorRun(opts, 3);
    assert.equal(after.editor, timeout ? "blocked" : "running");
    assert.equal(after.calls, timeout ? 3 : 4);
    assert.deepEqual(run.editorRun(opts, -1), run.editorRun(opts, 0));
    assert.deepEqual(run.editorRun(opts, 50), run.editorRun(opts));
  }
});

test("the default race matches the offline museum example", () => {
  const end = run(defaults);
  assert.deepEqual(end.history.map(e => e.time), [0, 2000, 4000, 6500]);
  assert.equal(end.direct, "09:00");
  assert.equal(end.protectedAnswer, "10:00");
  assert.equal(end.stale, true);
  assert.deepEqual([end.directCalls, end.sharedCalls], [3, 2]);
});

test("revising a document rejects obsolete results before the new reply arrives", () => {
  const opts = {...defaults, delay: 7, newHour: "11:00"};
  const pending = run(opts, 6500);
  assert.equal(pending.direct, "09:00");
  assert.equal(pending.protectedAnswer, null);
  assert.equal(run(opts).protectedAnswer, "11:00");
  assert.equal(run(opts).direct, "11:00");
  const early = run(opts, 1999);
  assert.equal(early.current, "09:00");
  assert.equal(early.history.length, 1);
  assert.equal(early.sharedCalls, 1);
});

test("manual edits and equal timestamps give deterministic results", () => {
  const opts = {...defaults, editAt: 4500};
  assert.deepEqual(run(opts).history.map(e => e.type), ["start","edit","oldReply","newReply"]);
  assert.equal(run(opts).direct, "10:00");
  assert.equal(run(opts, -1).now, 0);
  assert.deepEqual(run(opts, 99999), run(opts));
});

test("only simultaneous original requests share a call", () => {
  for (const readers of [1, 2, 4, 8]) {
    for (const editAt of [null, 1, 2000, 6499]) {
      for (let delay = 1; delay <= 7; delay++) {
        const result = run({...defaults, readers, delay, editAt});
        assert.equal(result.directCalls - result.sharedCalls, readers - 1);
        assert.equal(result.sharedCalls, editAt === null ? 1 : 2);
        assert.equal(result.protectedAnswer, editAt === null ? "09:00" : "10:00");
        assert.equal(result.stale, editAt !== null);
      }
    }
  }
});
