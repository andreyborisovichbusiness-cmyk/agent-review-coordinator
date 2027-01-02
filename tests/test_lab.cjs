"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const run = require("../docs/lab/engine.js");
const defaults = { readers: 2, newHour: "10:00", delay: 2, editAt: 2000 };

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
