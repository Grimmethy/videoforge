'use strict';
const { test } = require('node:test');
const assert = require('node:assert');
const {
  evaluateGate,
  loadGateConfig,
  buildDecisionRecord,
} = require('../../src/review/engaged-supermajority-gate.js');

const cfg = { minLength: 10, qualityThreshold: 0.5, supermajority: 0.75 };
const LONG = 'a sufficiently long review text';
const rev = (responseText, quality) => ({ responseText, quality });

test('all reviewers empty fails with a reason', () => {
  const results = [rev('', 0.9), rev('   ', 0.9), rev('\n\t', 0.9)];
  const out = evaluateGate(results, cfg);
  assert.strictEqual(out.passed, false);
  assert.strictEqual(out.engaged, 0);
  assert.ok(typeof out.reason === 'string' && out.reason.length > 0);
});

test('engaged but none qualified fails', () => {
  const results = [rev(LONG, 0.1), rev(LONG, 0.2)];
  const out = evaluateGate(results, cfg);
  assert.strictEqual(out.passed, false);
  assert.strictEqual(out.engaged, 2);
  assert.strictEqual(out.qualified, 0);
});

test('engaged set just under the supermajority boundary fails', () => {
  // 5 of 7 = 0.714..., below 0.75
  const results = [
    rev(LONG, 0.9), rev(LONG, 0.9), rev(LONG, 0.9), rev(LONG, 0.9), rev(LONG, 0.9),
    rev(LONG, 0.1), rev(LONG, 0.1),
  ];
  const out = evaluateGate(results, cfg);
  assert.strictEqual(out.passed, false);
  assert.strictEqual(out.engaged, 7);
  assert.strictEqual(out.qualified, 5);
});

test('engaged set exactly at the supermajority boundary passes', () => {
  // 3 of 4 = 0.75, inclusive
  const results = [rev(LONG, 0.9), rev(LONG, 0.9), rev(LONG, 0.9), rev(LONG, 0.1)];
  const out = evaluateGate(results, cfg);
  assert.strictEqual(out.passed, true);
  assert.strictEqual(out.engaged, 4);
  assert.strictEqual(out.qualified, 3);
});

test('a clearly passing set passes', () => {
  const results = Array.from({ length: 10 }, () => rev(LONG, 0.95));
  const out = evaluateGate(results, cfg);
  assert.strictEqual(out.passed, true);
  assert.strictEqual(out.engaged, 10);
  assert.strictEqual(out.qualified, 10);
});

test('text shorter than minLength is not engaged', () => {
  const results = [rev('short', 0.9), rev('tiny', 0.9)];
  const out = evaluateGate(results, cfg);
  assert.strictEqual(out.passed, false);
  assert.strictEqual(out.engaged, 0);
});

test('loadGateConfig rejects invalid values', () => {
  assert.throws(() => loadGateConfig({ minLength: 10, qualityThreshold: 0.5, supermajority: 1.5 }), RangeError);
  assert.throws(() => loadGateConfig({ minLength: 10, qualityThreshold: 0.5, supermajority: 0 }), RangeError);
  assert.throws(() => loadGateConfig({ minLength: NaN, qualityThreshold: 0.5, supermajority: 0.75 }), RangeError);
  assert.throws(() => loadGateConfig({ minLength: 10, qualityThreshold: 0.5 }), RangeError);
  assert.throws(() => loadGateConfig(null), TypeError);
});

test('buildDecisionRecord returns only the four allowed keys', () => {
  const decision = { passed: true, engaged: 1, qualified: 1, reason: 'ok', responseText: 'secret model output' };
  const record = buildDecisionRecord(decision);
  assert.deepStrictEqual(Object.keys(record).sort(), ['engaged', 'passed', 'qualified', 'reason']);
  assert.strictEqual('responseText' in record, false);
});

test('one decision completes well under 10 ms', () => {
  const results = Array.from({ length: 50 }, (_, i) => rev(LONG, i % 2 ? 0.9 : 0.1));
  const start = process.hrtime.bigint();
  const record = buildDecisionRecord(evaluateGate(results, cfg));
  const elapsedMs = Number(process.hrtime.bigint() - start) / 1e6;
  assert.ok(record.engaged === 50);
  assert.ok(elapsedMs < 10, `decision took ${elapsedMs} ms`);
});
