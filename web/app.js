const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const $ = id => document.getElementById(id);
async function load() {
  const [cfg, backlog] = await Promise.all([fetch('/api/videoforge/config').then(r => r.json()), fetch('/api/backlog').then(r => r.json())]);
  $('tagline').textContent = cfg.tagline; $('role').textContent = cfg.role; $('phase').textContent = cfg.phase;
  $('port').textContent = cfg.port; $('consumes').textContent = cfg.consumes; $('consumed_by').textContent = cfg.consumed_by;
  $('routes').innerHTML = (cfg.routes || []).map(r => `<tr><td><code>${esc(r.method)} ${esc(r.path)}</code></td><td>${esc(r.desc)}</td></tr>`).join('');
  $('deps').innerHTML = (cfg.deps || []).map(d => `<li>${esc(d)}</li>`).join('');
  $('risks').innerHTML = (cfg.risks || []).map(d => `<li>${esc(d)}</li>`).join('');
  $('backlog').innerHTML = backlog.map(s => `<h3>${esc(s.section)}</h3><ul>${s.items.map(i => `<li class="${i.done ? 'done' : ''}">${i.done ? '&#9745;' : '&#9744;'} ${esc(i.text)}</li>`).join('')}</ul>`).join('')
    || '<span class="muted">Docs/BACKLOG.md not found.</span>';
}
async function clips() {
  const j = await fetch('/api/clips').then(r => r.json());
  $('comfy').textContent = j.comfy_up ? '· ComfyUI is running' : '· ComfyUI is stopped';
  const bes = Object.keys(j.backends);
  $('clips').innerHTML = `<table style="width:100%"><tr><th></th><th>Still</th>${bes.map(b => `<th>${esc(j.backends[b])}</th>`).join('')}</tr>` + j.clips.map(c => `<tr><td><b>${esc(c.name)}</b></td>
    <td>${c.still ? `<img src="${esc(c.still)}" style="width:100%;border-radius:6px">` : ''}</td>` + bes.map(b => {
      const t = c.takes.find(x => x.backend === b);
      return `<td>${t ? `<video src="${esc(t.url)}" controls autoplay loop muted playsinline style="width:100%;border-radius:6px;background:#000"></video><div class="muted">${(t.bytes / 1048576).toFixed(1)} MB · ${new Date(t.mtime * 1000).toLocaleString()}</div>` : '<span class="muted">not rendered yet</span>'}</td>`;
    }).join('') + '</tr>').join('') + '</table>';
  $('findings').textContent = j.findings;
}
clips(); setInterval(clips, 30000);
load();
