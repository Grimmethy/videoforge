'use strict';
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const $ = id => document.getElementById(id);
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function api(path, body, method) {
  const init = {};
  if (body !== undefined) { init.method = method || 'POST'; init.headers = {'Content-Type': 'application/json'}; init.body = JSON.stringify(body); }
  else if (method) init.method = method;
  const r = await fetch(path, init);
  let j = null; try { j = await r.json(); } catch (e) { /* not JSON */ }
  if (!r.ok) throw new Error((j && j.error) || r.statusText || 'HTTP ' + r.status);
  return j;
}
const say = t => { $('msg').textContent = t || ''; };
const fail = e => { say(''); alert(e.message || e); };
const ETA = {fun13b: '~3 min', ti2v5b: '~10 min', i2v14b: '~15 min', i2v14b_fast: '~9 min per clip, mostly model loading'};

const {newlyDone, visibleJobs, stillUrl} = window.VFLogic;
const S = {opts: null, shots: [], id: null, shot: null, clips: [], dirty: false, shownClips: '', seenDone: new Set(), stillVer: 0, jobsHtml: ''};

// ---- shot list ---------------------------------------------------------------------------------------
function renderShotList(pick) {
  $('shotList').innerHTML = S.shots.map(s => `<div class="shotitem ${s.id === (pick || S.id) ? 'on' : ''}" data-id="${esc(s.id)}">
    <img src="${s.still ? `/api/shots/${esc(s.id)}/still` : ''}" alt=""><div><b>${esc(s.title)}</b><div class="muted">${s.clips} take${s.clips === 1 ? '' : 's'}</div></div></div>`).join('');
  document.querySelectorAll('.shotitem').forEach(el => el.onclick = () => openShot(el.dataset.id));
}
// Re-read the list (counts, thumbnails) WITHOUT reopening the open shot: reopening rebuilds the whole editor.
async function refreshList() { S.shots = await api('/api/shots'); renderShotList(); }
async function loadShots(pick) {
  S.shots = await api('/api/shots');
  renderShotList(pick);
  if (pick) await openShot(pick);
  else if (!S.id && S.shots.length) await openShot(S.shots[0].id);
}
$('newShot').onclick = async () => {
  const t = prompt('Name for the new shot', 'New shot'); if (!t) return;
  try { const s = await api('/api/shots', {title: t}); await loadShots(s.id); } catch (e) { fail(e); }
};

// ---- editor ------------------------------------------------------------------------------------------
async function openShot(id) {
  if (S.dirty && id !== S.id && !confirm('Discard unsaved edits to this shot?')) return;
  const s = await api('/api/shots/' + id);
  S.id = id; S.shot = s; S.clips = s.clips; S.dirty = false; S.shownClips = ''; S.seenDone = new Set(); S.seeded = false;
  document.querySelectorAll('.shotitem').forEach(el => el.classList.toggle('on', el.dataset.id === id));
  renderEditor(); renderTakes(); pollJobs();
}
function renderEditor() {
  const s = S.shot, o = S.opts;
  S.jobsHtml = '';                                  // #jobs is rebuilt empty below; make the next poll repaint it
  $('editor').innerHTML = `<div class="editor">
    <div>
      <img class="still" id="stillImg" src="${esc(stillUrl(s, S.stillVer))}" alt="(no still yet)">
      <div class="bar"><button id="pickStill">${s.still ? 'Change still…' : 'Choose a still…'}</button></div>
      <div class="muted" style="word-break:break-all">${esc(s.still || 'No still yet: pick one from StoryForge or SceneForge.')}</div>
      <label class="f" style="margin-top:10px">Notes<textarea id="fNotes" style="min-height:60px" placeholder="Anything to remember about this shot">${esc(s.notes)}</textarea></label>
    </div>
    <div>
      <label class="f">Title<input id="fTitle" value="${esc(s.title)}"></label>
      <label class="f">Prompt: what should move, and how <span id="pcount"></span>
        <textarea id="fPrompt" placeholder="Describe the motion: who does what. Mention camera: 'static locked-off camera'.">${esc(s.prompt)}</textarea></label>
      <details ${s.negative ? 'open' : ''}><summary class="muted">Negative prompt (blank = the default)</summary>
        <textarea id="fNeg" class="neg" placeholder="${esc(o.negative)}">${esc(s.negative)}</textarea></details>
      <div class="row" style="margin-top:8px">
        <label class="f">Model<select id="fBackend">${Object.entries(o.backends).map(([k, v]) => `<option value="${k}" ${k === s.backend ? 'selected' : ''}>${esc(v.label)}  (${ETA[k] || ''})</option>`).join('')}</select></label>
        <label class="f">Orientation <span id="fSize" class="muted"></span><select id="fOrientation">${(o.orientations || ['landscape']).map(x => `<option value="${x}" ${x === (s.orientation || 'landscape') ? 'selected' : ''}>${x === 'portrait' ? 'Portrait' : 'Landscape'}</option>`).join('')}</select></label>
        <label class="f">Seconds<input id="fSeconds" type="number" min="1" max="8" step="0.5" value="${s.seconds}"></label>
        <label class="f">Seed (blank = random) <span><input id="fSeed" type="number" value="${s.seed ?? ''}" style="width:100%"></span></label>
      </div>
      <div class="bar"><button id="save">Save</button><button id="render" class="primary">Render clip</button>
        <button id="delShot" class="small">Delete shot</button><span id="saveMsg" class="muted"></span></div>
      <div class="muted">Render uses what is in the boxes right now, saved or not. Every take keeps the exact prompt it was made with.</div>
      <div id="jobs"></div>
    </div></div>
    <h2>Takes</h2><div id="takes" class="takes"></div>`;
  ['fTitle', 'fPrompt', 'fNeg', 'fBackend', 'fOrientation', 'fSeconds', 'fSeed', 'fNotes'].forEach(i => $(i).oninput = () => { S.dirty = true; $('saveMsg').textContent = 'unsaved'; count(); showSize(); });
  count(); showSize();
  $('save').onclick = save; $('render').onclick = render; $('pickStill').onclick = openPicker; $('delShot').onclick = delShot;
}
const count = () => { const n = $('fPrompt').value.length; $('pcount').textContent = n + ' chars'; };
// the pixel size the chosen model renders at in the chosen orientation (from /api/options), shown next to the Orientation box
const showSize = () => { const z = ((S.opts.backends[$('fBackend').value] || {}).sizes || {})[$('fOrientation').value]; $('fSize').textContent = z ? `${z[0]}×${z[1]}` : ''; };
const form = () => ({title: $('fTitle').value, prompt: $('fPrompt').value, negative: $('fNeg').value, backend: $('fBackend').value,
  orientation: $('fOrientation').value, seconds: $('fSeconds').value, seed: $('fSeed').value, notes: $('fNotes').value});
async function save() {
  try { S.shot = {...S.shot, ...await api('/api/shots/' + S.id, form(), 'PUT')}; S.dirty = false; $('saveMsg').textContent = 'saved'; await loadShotsList(); }
  catch (e) { fail(e); }
}
async function loadShotsList() { const keep = S.id; const dirty = S.dirty; S.shots = await api('/api/shots'); S.id = keep; S.dirty = dirty;
  document.querySelectorAll('.shotitem b').forEach(b => { const s = S.shots.find(x => x.id === b.closest('.shotitem').dataset.id); if (s) b.textContent = s.title; }); }
async function render() {
  $('render').disabled = true;
  try { await api(`/api/shots/${S.id}/render`, form()); say(''); pollJobs(); } catch (e) { fail(e); }
  $('render').disabled = false;
}
async function delShot() {
  const n = S.clips.length;
  if (!confirm(`Delete shot "${S.shot.title}"${n ? ` and its ${n} take${n === 1 ? '' : 's'}` : ''}? This cannot be undone.`)) return;
  try { await api(`/api/shots/${S.id}?clips=1`, undefined, 'DELETE'); S.id = null; S.dirty = false; $('editor').innerHTML = ''; await loadShots(); } catch (e) { fail(e); }
}

// ---- takes -------------------------------------------------------------------------------------------
function renderTakes() {
  const sig = JSON.stringify(S.clips.map(c => c.id));
  if (sig === S.shownClips) return;            // only rebuild when the set of takes changed (keeps a playing video playing)
  S.shownClips = sig;
  const be = k => (S.opts.backends[k] || {label: k}).label;
  $('takes').innerHTML = S.clips.map(c => `<div class="take"><video src="/api/shots/${esc(S.id)}/clips/${esc(c.id)}" controls preload="none" loop muted playsinline></video>
    <div class="meta"><b>${esc(be(c.backend))}</b> · seed ${esc(c.seed)} · ${esc(c.seconds)}s${c.width && c.height ? ` · ${esc(c.width)}×${esc(c.height)}` : ''}${c.orientation ? ` · ${esc(c.orientation)}` : ''}<div class="muted">${c.render_s ? 'rendered in ' + Math.round(c.render_s / 60) + ' min · ' : ''}${new Date(c.mtime * 1000).toLocaleString()}</div>
      <details><summary class="muted">Prompt used</summary><pre>${esc(c.prompt)}</pre></details>
      <div class="bar"><button class="small" data-use="${esc(c.id)}" title="Copy this take's prompt, model and seed into the boxes">Use this prompt</button><button class="small" data-del="${esc(c.id)}">Delete</button></div></div></div>`).join('') || '<span class="muted">No takes yet.</span>';
  document.querySelectorAll('[data-use]').forEach(b => b.onclick = () => {
    const c = S.clips.find(x => x.id === b.dataset.use);
    $('fPrompt').value = c.prompt; $('fNeg').value = c.negative === S.opts.negative ? '' : (c.negative || ''); $('fBackend').value = c.backend; $('fOrientation').value = c.orientation || S.opts.default_orientation || 'landscape'; $('fSeconds').value = c.seconds; $('fSeed').value = c.seed;
    S.dirty = true; $('saveMsg').textContent = 'unsaved'; count(); showSize();
  });
  document.querySelectorAll('[data-del]').forEach(b => b.onclick = async () => {
    if (!confirm('Delete this take? This cannot be undone.')) return;
    try { await api(`/api/shots/${S.id}/clips/${b.dataset.del}`, undefined, 'DELETE'); await refreshClips(); pollJobs(); } catch (e) { fail(e); }
  });
  // one video at a time
  document.querySelectorAll('.take video').forEach(v => v.onplay = () => document.querySelectorAll('.take video').forEach(o => { if (o !== v) o.pause(); }));
}
async function refreshClips() { const s = await api('/api/shots/' + S.id); S.clips = s.clips; renderTakes(); refreshList().catch(() => {}); }

// ---- jobs --------------------------------------------------------------------------------------------
let polling = false;
async function pollJobs() {
  if (polling) return; polling = true;
  try {
    for (;;) {
      if (!S.id) break;
      const jobs = await api('/api/jobs?shot=' + encodeURIComponent(S.id));
      const el = $('jobs'); if (!el) break;
      if (!S.seeded) { jobs.forEach(j => { if (j.status === 'done') S.seenDone.add(j.id); }); S.seeded = true; }   // finished before we looked: not news
      const fresh = newlyDone(jobs, S.seenDone);
      if (fresh.length) { fresh.forEach(j => S.seenDone.add(j.id)); await refreshClips(); }
      const html = visibleJobs(jobs, S.clips.map(c => c.id)).slice(0, 4).map(j => `<div class="job ${j.status}">${j.status === 'done' ? '✓ done' : j.status === 'error' ? '✗ failed' : j.status === 'queued' ? '… queued' : '▶ running'}
        · ${esc(j.params.backend)} · ${esc(j.step)}${j.status === 'running' ? ` · ${Math.floor(j.elapsed_s / 60)}m ${j.elapsed_s % 60}s` : ''}${j.error ? `<div class="err">${esc(j.error)}</div>` : ''}</div>`).join('');
      if (html !== S.jobsHtml) { S.jobsHtml = html; el.innerHTML = html; }
      if (!jobs.some(j => j.status === 'queued' || j.status === 'running')) break;
      await sleep(4000);
    }
  } finally { polling = false; }
}

// ---- still picker ----------------------------------------------------------------------------------------
let pickSel = {story: '', cast: ''};   // the story and cast chosen in the picker this session
async function openPicker() {
  $('picker').hidden = false; $('pickGrid').innerHTML = '<span class="muted">Loading…</span>';
  const srcs = await api('/api/story-sources').catch(() => []);        // [] when StoryForge is down: then only SceneForge's stills are offered
  $('pickSel').hidden = !srcs.length;
  $('pickStory').innerHTML = srcs.map(s => `<option value="${esc(s.id)}">${esc(s.title)}</option>`).join('');
  const castsOf = id => (srcs.find(s => s.id === id) || {casts: []}).casts;
  const fillCasts = keep => { const cs = castsOf($('pickStory').value); $('pickCast').innerHTML = cs.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join(''); if (cs.includes(keep)) $('pickCast').value = keep; };
  if (srcs.length) { $('pickStory').value = srcs.some(s => s.id === pickSel.story) ? pickSel.story : srcs[0].id; fillCasts(pickSel.cast); }
  $('pickStory').onchange = () => { fillCasts(''); loadStills(); };
  $('pickCast').onchange = () => loadStills();
  await loadStills();
}
async function loadStills() {
  $('pickGrid').innerHTML = '<span class="muted">Loading…</span>';
  const chosen = !$('pickSel').hidden && $('pickStory').value && $('pickCast').value;
  if (chosen) pickSel = {story: $('pickStory').value, cast: $('pickCast').value};
  const list = await api('/api/stills' + (chosen ? `?story=${encodeURIComponent(pickSel.story)}&cast=${encodeURIComponent(pickSel.cast)}` : ''));
  const none = chosen && !list.some(x => x.source === 'StoryForge');
  const note = none ? `<div class="muted" style="grid-column:1/-1">No stills for ${esc(pickSel.story)} / ${esc(pickSel.cast)} yet: render or approve its shots in StoryForge first.</div>` : '';
  $('pickGrid').innerHTML = note + list.map((x, i) => `<div data-i="${i}"><img loading="lazy" src="/api/stills/file?path=${encodeURIComponent(x.path)}">${esc(x.source)}: ${esc(x.name)}</div>`).join('') || '<span class="muted">No stills found (is StoryForge running?).</span>';
  document.querySelectorAll('#pickGrid [data-i]').forEach(el => el.onclick = async () => {
    try {
      S.shot = {...S.shot, ...await api('/api/shots/' + S.id, {still: list[+el.dataset.i].path}, 'PUT')};
      $('picker').hidden = true; const keep = form(); S.stillVer++; renderEditor();
      Object.entries({fTitle: keep.title, fPrompt: keep.prompt, fNeg: keep.negative, fBackend: keep.backend, fOrientation: keep.orientation, fSeconds: keep.seconds, fSeed: keep.seed, fNotes: keep.notes}).forEach(([k, v]) => { $(k).value = v; });
      S.shownClips = ''; renderTakes(); refreshList().catch(() => {}); pollJobs();
    } catch (e) { fail(e); }
  });
}
$('pickClose').onclick = () => { $('picker').hidden = true; };
window.addEventListener('beforeunload', e => { if (S.dirty) { e.preventDefault(); e.returnValue = ''; } });

// ---- GPU badge + about -------------------------------------------------------------------------------------
async function gpu() {
  try {
    const g = await api('/api/gpu'), el = $('gpu');
    if (!g.reachable) { el.textContent = 'GPU: PromptForge unreachable'; el.className = 'pill warn'; return; }
    if (g.forge_session) { el.textContent = 'GPU: Forge session active'; el.className = 'pill ok'; }
    else if (g.pipeline_model.length) { el.textContent = 'GPU: pipeline model loaded (a render will clear it)'; el.className = 'pill warn'; }
    else { el.textContent = 'GPU: idle'; el.className = 'pill'; }
  } catch (e) { /* ignore */ }
}
async function about() {
  const [cfg, backlog] = await Promise.all([api('/api/videoforge/config'), api('/api/backlog')]);
  $('tagline').textContent = cfg.tagline; $('role').textContent = cfg.role; $('phase').textContent = cfg.phase; $('port').textContent = cfg.port;
  $('consumes').textContent = cfg.consumes; $('consumed_by').textContent = cfg.consumed_by;
  $('routes').innerHTML = (cfg.routes || []).map(r => `<tr><td><code>${esc(r.method)} ${esc(r.path)}</code></td><td>${esc(r.desc)}</td></tr>`).join('');
  $('deps').innerHTML = (cfg.deps || []).map(d => `<li>${esc(d)}</li>`).join(''); $('risks').innerHTML = (cfg.risks || []).map(d => `<li>${esc(d)}</li>`).join('');
  $('backlog').innerHTML = backlog.map(s => `<h3>${esc(s.section)}</h3><ul>${s.items.map(i => `<li class="${i.done ? 'done' : ''}">${i.done ? '&#9745;' : '&#9744;'} ${esc(i.text)}</li>`).join('')}</ul>`).join('');
}
(async () => {
  try { S.opts = await api('/api/options'); await loadShots(); } catch (e) { say(e.message); }
  gpu(); setInterval(gpu, 15000); about().catch(() => {});
})();
