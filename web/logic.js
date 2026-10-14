'use strict';
// Pure decisions for the shot editor, kept free of DOM code so node --test can cover them.
// Loaded as a plain <script> in the page (attaches to window.VFLogic) and with require() in the tests.
(function (root) {
  // Finished jobs we have not handled yet. `seen` is a Set of job ids. A job whose clip was later deleted
  // is still "done", so it must be remembered by id, never re-detected by "its clip is missing".
  function newlyDone(jobs, seen) {
    return jobs.filter(j => j.status === 'done' && !seen.has(j.id));
  }
  // Jobs worth showing: queued/running/failed always; a finished job only while its clip still exists.
  function visibleJobs(jobs, clipIds) {
    const have = new Set(clipIds);
    return jobs.filter(j => j.status !== 'done' || (j.clip && have.has(j.clip)));
  }
  // The still's address changes only when `version` changes (a different still was picked), so the
  // browser keeps the cached image across re-renders instead of reloading it every time.
  function stillUrl(shot, version) {
    return shot.still ? `/api/shots/${encodeURIComponent(shot.id)}/still?v=${version}` : '';
  }
  const api = {newlyDone, visibleJobs, stillUrl};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.VFLogic = api;
})(typeof window !== 'undefined' ? window : globalThis);
