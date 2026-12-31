'use strict';
/**
 * Engaged-supermajority review gate. Pure: no I/O, no environment access.
 *
 * Config fields (validated by loadGateConfig):
 *  - minLength: integer >= 0. A reviewer's trimmed responseText must be non-empty
 *    and at least this many characters long to count as engaged.
 *  - qualityThreshold: number in [0, 1]. An engaged reviewer whose quality is at
 *    or above this value counts as qualified. Quality is assumed to be a score in [0, 1].
 *  - supermajority: number in (0, 1]. Passing requires qualified / engaged >= this
 *    (boundary inclusive).
 *
 * Reviewer results are objects of the form { responseText: string, quality: number }.
 */

function isFiniteNumber(v) {
  return typeof v === 'number' && Number.isFinite(v);
}

function loadGateConfig(raw) {
  if (raw === null || typeof raw !== 'object' || Array.isArray(raw)) {
    throw new TypeError('gate config must be an object');
  }
  const { minLength, qualityThreshold, supermajority } = raw;
  if (!isFiniteNumber(minLength) || !Number.isInteger(minLength) || minLength < 0) {
    throw new RangeError('minLength must be an integer >= 0');
  }
  if (!isFiniteNumber(qualityThreshold) || qualityThreshold < 0 || qualityThreshold > 1) {
    throw new RangeError('qualityThreshold must be a number in [0, 1]');
  }
  if (!isFiniteNumber(supermajority) || supermajority <= 0 || supermajority > 1) {
    throw new RangeError('supermajority must be a number in (0, 1]');
  }
  return Object.freeze({ minLength, qualityThreshold, supermajority });
}

function isEngaged(result, minLength) {
  if (result === null || typeof result !== 'object' || typeof result.responseText !== 'string') {
    return false;
  }
  const trimmed = result.responseText.trim();
  return trimmed.length > 0 && trimmed.length >= minLength;
}

function evaluateGate(results, config) {
  const cfg = loadGateConfig(config);
  if (!Array.isArray(results)) {
    throw new TypeError('results must be an array');
  }
  let engaged = 0;
  let qualified = 0;
  for (const result of results) {
    if (!isEngaged(result, cfg.minLength)) continue;
    engaged += 1;
    if (isFiniteNumber(result.quality) && result.quality >= cfg.qualityThreshold) {
      qualified += 1;
    }
  }
  if (engaged === 0) {
    return {
      passed: false,
      engaged,
      qualified,
      reason: 'no engaged reviewers; failing closed',
    };
  }
  // Compare by multiplication to keep the inclusive boundary free of division rounding.
  const passed = qualified >= cfg.supermajority * engaged;
  const verdict = passed ? 'meets' : 'below';
  return {
    passed,
    engaged,
    qualified,
    reason: `${qualified} of ${engaged} engaged reviewers qualified; ${verdict} supermajority ${cfg.supermajority}`,
  };
}

function buildDecisionRecord(decision) {
  if (decision === null || typeof decision !== 'object') {
    throw new TypeError('decision must be an object');
  }
  return {
    passed: decision.passed === true,
    engaged: decision.engaged,
    qualified: decision.qualified,
    reason: decision.reason,
  };
}

module.exports = { evaluateGate, loadGateConfig, buildDecisionRecord };
