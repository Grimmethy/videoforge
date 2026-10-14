'use strict';
const test = require('node:test');
const assert = require('node:assert');
const {newlyDone, visibleJobs, stillUrl} = require('../web/logic.js');

const done = (id, clip) => ({id, status: 'done', clip});

test('newlyDone: a done job whose clip was deleted is reported once, not forever', () => {
  const seen = new Set();
  const jobs = [done('j1', 'gone-clip')];
  assert.deepStrictEqual(newlyDone(jobs, seen).map(j => j.id), ['j1']);
  seen.add('j1');
  assert.deepStrictEqual(newlyDone(jobs, seen), []);
});

test('newlyDone: ignores queued, running and failed jobs', () => {
  const jobs = [{id: 'a', status: 'queued'}, {id: 'b', status: 'running'}, {id: 'c', status: 'error'}];
  assert.deepStrictEqual(newlyDone(jobs, new Set()), []);
});

test('newlyDone: a job that finishes later is picked up', () => {
  const seen = new Set(['old']);
  const jobs = [done('old', 'c1'), done('new', 'c2')];
  assert.deepStrictEqual(newlyDone(jobs, seen).map(j => j.id), ['new']);
});

test('visibleJobs: done job with a deleted clip is hidden, others stay', () => {
  const jobs = [done('j1', 'gone'), done('j2', 'kept'), {id: 'j3', status: 'running'}, {id: 'j4', status: 'error'}];
  assert.deepStrictEqual(visibleJobs(jobs, ['kept']).map(j => j.id), ['j2', 'j3', 'j4']);
});

test('visibleJobs: done job with no clip id is hidden', () => {
  assert.deepStrictEqual(visibleJobs([{id: 'x', status: 'done', clip: null}], ['a']), []);
});

test('stillUrl: same inputs give the same url (no timestamp), version change gives a new one', () => {
  const s = {id: 'whip', still: '/a/b.png'};
  assert.strictEqual(stillUrl(s, 3), stillUrl(s, 3));
  assert.notStrictEqual(stillUrl(s, 3), stillUrl(s, 4));
});

test('stillUrl: no still gives an empty url', () => {
  assert.strictEqual(stillUrl({id: 'whip', still: ''}, 1), '');
});
