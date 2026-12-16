{
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const hm = (t) => { t = Math.round(t) % 86400; return String(Math.floor(t / 3600)).padStart(2, '0') + ':' + String(Math.floor(t % 3600 / 60)).padStart(2, '0'); };
  const DIRS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
  const dirName = (deg) => DIRS[Math.round(deg / 45) % 8];
  const METHODS = { D: 'Airspeed (D)', A: 'GPS only (A)', FC: 'Computer' };
  const METHOD_NOTE = {
    D: 'Uses the logged airspeed: the most accurate method (about 0.5 m/s error in tests).',
    A: 'Fits the fast–slow wave of ground speed in each circle. Works for any log.',
    FC: 'The wind the glider’s own flight computer wrote into the log.'
  };
  const HELP = {
    'Missing fixes': ['The logger stopped writing positions for a while.', 'Usually harmless (weak GPS signal). Many long gaps can mean a loose antenna.'],
    'Impossible speed': ['Two positions are too far apart for a glider to fly between them.', 'A GPS glitch. These points are ignored for the wind.'],
    'Position jump': ['One position jumps off the track and back.', 'A GPS glitch. These points are ignored for the wind.'],
    'Altitude jump': ['The pressure height jumps away from its neighbours.', 'Check the static ports and pressure sensor if it happens often.'],
    'Impossible climb': ['The height changes faster than a glider can climb or sink.', 'Pressure sensor glitch: check the logger.'],
    'Pressure height stuck': ['Pressure height stayed frozen while the GPS height kept changing.', 'The pressure sensor may have frozen. Have the logger checked if it repeats.'],
    'Airspeed stuck': ['The airspeed reading did not change at all for several seconds.', 'Check the pitot tube and airspeed sensor before the next flight.']
  };
  let R = null, sel = 0, method = 'D';

  // ---------------------------------------------------------------- loading
  const status = (msg, err) => { $('status').textContent = msg; $('status').className = err ? 'err' : ''; };
  function run(text, name) {
    status('Analysing ' + name + '…');
    setTimeout(() => {
      try {
        const t0 = performance.now();
        R = TW.analyse(text);
        if (!R.thermals.length) {
          status('No thermals with a full circle were found in ' + name + '. The wind can only be worked out from circling flight (a ridge or wave flight has none).', true);
          return;
        }
        R.name = name;
        sel = R.thermals.reduce((b, th, i, a) => (th.duration > a[b].duration ? i : b), 0);
        method = R.thermals.some((t) => t.D) ? 'D' : 'A';
        render();
        status('Done in ' + Math.round(performance.now() - t0) + ' ms. Results below.');
        $('out').hidden = false;
        $('out').scrollIntoView({ behavior: 'smooth', block: 'start' });
      } catch (e) { status(e.message || 'This file could not be read as an IGC flight log.', true); }
    }, 30);
  }
  async function readFile(f) {
    if (!f) return;
    if (!/\.igc$/i.test(f.name)) { status('Please choose an .igc flight log.', true); return; }
    const buf = await f.arrayBuffer();
    run(new TextDecoder('latin1').decode(buf), f.name);
  }
  $('file').addEventListener('change', (e) => readFile(e.target.files[0]));
  const zone = $('zone');
  ['dragenter', 'dragover'].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add('over'); }));
  ['dragleave', 'drop'].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove('over'); }));
  zone.addEventListener('drop', (e) => readFile(e.dataTransfer.files[0]));
  $('demo').addEventListener('click', async () => {
    status('Loading the example flight…');
    try {
      const r = await fetch('examples/F10_Bitterwasser.igc');
      if (!r.ok) throw new Error();
      const buf = await r.arrayBuffer();
      run(new TextDecoder('latin1').decode(buf), 'example flight (Bitterwasser)');
    } catch (e) { status('The example flight could not be loaded here. Try one of your own files.', true); }
  });
  $('again').addEventListener('click', () => { window.scrollTo({ top: 0, behavior: 'smooth' }); $('file').value = ''; });

  // ---------------------------------------------------------------- helpers
  const best = (th) => (method === 'FC' ? th.FC : method === 'A' ? th.A : th.D || th.A);
  function typical() {
    const w = R.thermals.map((t) => t.D || t.A);
    const e = w.reduce((s, v) => s + v.wE, 0) / w.length, n = w.reduce((s, v) => s + v.wN, 0) / w.length;
    return { speed: TW.median(w.map((v) => v.speed)), from: TW.windFrom(e, n) };
  }
  const chip = (txt, cls) => `<span class="chip ${cls || ''}">${esc(txt)}</span>`;

  // ---------------------------------------------------------------- render
  function render() {
    const h = R.header, th = R.thermals;
    $('title').textContent = (h.glider ? h.glider + ' · ' : '') + R.name;
    $('meta').innerHTML = [h.date && chip(h.date), chip(hm(R.t0) + '–' + hm(R.t1) + ' UTC'), chip(((R.t1 - R.t0) / 3600).toFixed(1) + ' h'),
      chip(R.nFixes.toLocaleString('en') + ' GPS fixes'), h.logger && chip(h.logger),
      R.hasTAS ? chip('Airspeed logged', 'ok') : chip('No airspeed: GPS-only wind', 'warn'),
      R.hasFC ? chip('Flight-computer wind logged', 'ok') : chip('No flight-computer wind', ''),
      R.engineMin > 1 ? chip('Engine ' + Math.round(R.engineMin) + ' min (left out)', '') : ''].filter(Boolean).join('');
    $('notes').hidden = !R.notes.length; $('notes').textContent = R.notes.join(' ');
    const ty = typical();
    $('wSpeed').textContent = ty.speed.toFixed(1) + ' m/s';
    $('wDir').textContent = 'from the ' + dirName(ty.from) + ' (' + Math.round(ty.from) + '°) · ' + Math.round(ty.speed * 3.6) + ' km/h';
    $('nTh').textContent = th.length;
    $('nThSub').textContent = 'each with at least one full circle';
    const d = th.filter((t) => t.diffFC != null).map((t) => t.diffFC);
    if (d.length) {
      const m = TW.median(d);
      $('fc').textContent = m.toFixed(1) + ' m/s';
      $('fc').style.color = m < 1 ? 'var(--ok)' : 'var(--warn)';
      $('fcSub').textContent = 'typical difference over ' + d.length + ' thermals' + (m < 1 ? ': good agreement' : '');
    } else { $('fc').textContent = '—'; $('fc').style.color = ''; $('fcSub').textContent = 'this log has no flight-computer wind to compare with'; }
    const n = R.issues.length, serious = R.issues.filter((i) => i.type !== 'Missing fixes').length;
    $('sens').textContent = n === 0 ? 'All good' : (serious === 0 && n <= 5 ? 'Minor' : n + ' alarms');
    $('sens').style.color = n === 0 ? 'var(--ok)' : (serious === 0 && n <= 5 ? 'var(--ok)' : 'var(--warn)');
    $('sensSub').textContent = n === 0 ? 'no faulty sensor readings found' : (serious === 0 ? n + ' short GPS gap' + (n > 1 ? 's' : '') + ' only' : n + ' things to look at, listed below');
    $('seg').innerHTML = ['D', 'A', 'FC'].map((k) => {
      const has = k === 'A' || (k === 'D' && th.some((t) => t.D)) || (k === 'FC' && th.some((t) => t.FC));
      return `<button type="button" data-m="${k}" aria-pressed="${k === method}" ${has ? '' : 'disabled'}>${METHODS[k]}</button>`;
    }).join('');
    renderIssues(); renderTable(); renderSel(); drawMap(); drawAlt();
    $('tStart').textContent = hm(R.t0) + ' UTC'; $('tEnd').textContent = hm(R.t1) + ' UTC';
  }

  function renderSel() {
    const t = R.thermals[sel], w = best(t) || t.D || t.A;
    $('thH').textContent = 'Thermal ' + (sel + 1) + ' · ' + hm(t.tMid) + ' UTC';
    $('sAlt').textContent = Math.round(t.alt).toLocaleString('en') + ' m';
    $('sDur').textContent = Math.round(t.duration) + ' s · ' + t.turns.toFixed(1) + ' turns';
    $('sClimb').textContent = (isFinite(t.climb) ? t.climb.toFixed(1) : '–') + ' m/s';
    $('sWind').textContent = w ? w.speed.toFixed(1) + ' m/s' : '—';
    $('sFrom').textContent = w ? 'from the ' + dirName(w.from) + ' (' + Math.round(w.from) + '°)' : 'not available for this thermal';
    $('needle').setAttribute('transform', 'rotate(' + (w ? w.from : 0) + ')');
    $('sFC').textContent = t.FC ? t.FC.speed.toFixed(1) + ' m/s from ' + Math.round(t.FC.from) + '°' : 'not logged';
    $('sK').textContent = t.D ? t.D.k.toFixed(2) : 'needs airspeed';
    $('mName').textContent = METHOD_NOTE[method] + (method === 'FC' && !t.FC ? ' Not logged for this thermal.' : '');
    for (const b of $('seg').querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset.m === method);
    for (const r of $('tbody').rows) r.classList.toggle('sel', +r.dataset.i === sel);
    drawMap();
  }

  function renderIssues() {
    if (!R.issues.length) { $('issues').innerHTML = `<li>${chip('OK', 'ok')}<div><b>No faulty sensor readings found.</b><div class="note">Positions, heights${R.hasTAS ? ' and airspeed' : ''} all behaved like a real glider.</div></div></li>`; return; }
    const by = {};
    for (const i of R.issues) (by[i.type] = by[i.type] || []).push(i);
    $('issues').innerHTML = Object.entries(by).map(([type, list]) => {
      const [what, todo] = HELP[type] || ['', ''];
      const cls = type === 'Missing fixes' ? 'warn' : 'bad';
      const times = list.slice(0, 6).map((i) => hm(i.t) + ' (' + esc(i.detail) + ')').join(', ') + (list.length > 6 ? ', …' : '');
      return `<li>${chip(list.length + '×', cls)}<div><b>${esc(type)}</b> · ${esc(what)}<div class="note">${times}</div><div class="note"><b>What to do:</b> ${esc(todo)}</div></div></li>`;
    }).join('');
  }

  function renderTable() {
    $('tbody').innerHTML = R.thermals.map((t, i) => {
      const w = t.D || t.A;
      return `<tr data-i="${i}" tabindex="0"><td>${i + 1}</td><td>${hm(t.tMid)}</td><td>${Math.round(t.alt).toLocaleString('en')} m</td><td>${Math.round(t.duration)} s</td><td>${isFinite(t.climb) ? t.climb.toFixed(1) : '–'} m/s</td><td><b>${w.speed.toFixed(1)} m/s</b></td><td>${Math.round(w.from)}° ${dirName(w.from)}</td><td>${t.FC ? t.FC.speed.toFixed(1) + ' m/s · ' + Math.round(t.FC.from) + '°' : '–'}</td></tr>`;
    }).join('');
  }

  // ---------------------------------------------------------------- map
  function drawMap() {
    const svg = $('map'), W = svg.clientWidth || 700, H = Math.min(560, Math.max(300, W * 0.62));
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.style.height = H + 'px';
    const g = R.grid.filter((p) => isFinite(p.x) && isFinite(p.y));
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const p of g) { x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y); }
    const pad = 30, s = Math.min((W - 2 * pad) / (x1 - x0 || 1), (H - 2 * pad) / (y1 - y0 || 1));
    const ox = (W - (x1 - x0) * s) / 2, oy = (H - (y1 - y0) * s) / 2;
    const X = (x) => ox + (x - x0) * s, Y = (y) => H - oy - (y - y0) * s;
    const step = Math.max(1, Math.round(g.length / 2500));
    let d = '';
    for (let i = 0; i < g.length; i += step) d += (i ? 'L' : 'M') + X(g[i].x).toFixed(1) + ' ' + Y(g[i].y).toFixed(1);
    const maxS = Math.max(...R.thermals.map((t) => (t.D || t.A).speed)), L = Math.min(W, H) * 0.09 / (maxS || 1);
    const marks = R.thermals.map((t, i) => {
      const w = best(t) || t.D || t.A, p = R.grid[Math.round((t.i0 + t.i1) / 2)];
      const cx = X(p.x), cy = Y(p.y), a = (w.from + 180) * Math.PI / 180;
      const ex = cx + w.speed * L * Math.sin(a), ey = cy - w.speed * L * Math.cos(a), on = i === sel;
      return `<line x1="${cx.toFixed(1)}" y1="${cy.toFixed(1)}" x2="${ex.toFixed(1)}" y2="${ey.toFixed(1)}" stroke="var(--wind)" stroke-width="${on ? 4 : 2.5}" stroke-linecap="round"/>` +
        `<circle data-i="${i}" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${on ? 10 : 6}" fill="${on ? 'var(--blue)' : 'var(--card)'}" stroke="var(--blue)" stroke-width="2" style="cursor:pointer" tabindex="0" role="button" aria-label="Thermal ${i + 1}"/>`;
    }).join('');
    svg.innerHTML = `<path d="${d}" fill="none" stroke="#8FA6C8" stroke-width="1.5" stroke-linejoin="round"/>${marks}` +
      `<g transform="translate(${W - 36} 40)"><circle r="20" fill="var(--card)" stroke="var(--line)"/><path d="M0 -13 L5 2 L0 -2 L-5 2 Z" fill="currentColor"/><text y="-24" text-anchor="middle" font-size="11" fill="currentColor">N</text></g>`;
  }
  function drawAlt() {
    const svg = $('alt'), W = svg.clientWidth || 700, H = 180;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.style.height = H + 'px';
    const g = R.grid, t0 = g[0].t, t1 = g[g.length - 1].t;
    const al = g.map((p) => (isFinite(p.altP) ? p.altP : p.altG)).filter(isFinite);
    const a0 = Math.min(...al), a1 = Math.max(...al);
    const X = (t) => (t - t0) / (t1 - t0) * W, Y = (a) => H - 8 - (a - a0) / ((a1 - a0) || 1) * (H - 16);
    const step = Math.max(1, Math.round(g.length / 1500));
    let d = '', first = true;
    for (let i = 0; i < g.length; i += step) { const a = isFinite(g[i].altP) ? g[i].altP : g[i].altG; if (!isFinite(a)) continue; d += (first ? 'M' : 'L') + X(g[i].t).toFixed(1) + ' ' + Y(a).toFixed(1); first = false; }
    const bands = R.thermals.map((t, i) => `<rect x="${X(t.t0).toFixed(1)}" y="0" width="${Math.max(1.5, X(t.t1) - X(t.t0)).toFixed(1)}" height="${H}" fill="var(--blue)" opacity="${i === sel ? 0.5 : 0.16}"/>`).join('');
    const iss = R.issues.map((i) => `<line x1="${X(i.t).toFixed(1)}" x2="${X(i.t).toFixed(1)}" y1="0" y2="${H}" stroke="var(--bad)" stroke-width="2" stroke-dasharray="4 3"/>`).join('');
    svg.innerHTML = bands + iss + `<path d="${d}" fill="none" stroke="currentColor" stroke-width="1.5"/>` +
      `<text x="6" y="16" font-size="12" fill="currentColor">${Math.round(a1).toLocaleString('en')} m</text><text x="6" y="${H - 6}" font-size="12" fill="currentColor">${Math.round(a0).toLocaleString('en')} m</text>`;
  }

  // ---------------------------------------------------------------- interaction
  const pick = (i) => { sel = i; renderSel(); drawAlt(); };
  $('map').addEventListener('click', (e) => { const i = e.target.dataset && e.target.dataset.i; if (i != null) pick(+i); });
  $('map').addEventListener('keydown', (e) => { const i = e.target.dataset && e.target.dataset.i; if (i != null && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pick(+i); } });
  $('tbody').addEventListener('click', (e) => { const r = e.target.closest('tr'); if (r) pick(+r.dataset.i); });
  $('tbody').addEventListener('keydown', (e) => { const r = e.target.closest('tr'); if (r && e.key === 'Enter') pick(+r.dataset.i); });
  $('seg').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b && !b.disabled) { method = b.dataset.m; renderSel(); } });
  $('copy').addEventListener('click', async () => {
    const rows = [['thermal', 'time_utc', 'height_m', 'duration_s', 'climb_ms', 'wind_ms', 'wind_from_deg', 'method', 'fc_wind_ms', 'fc_from_deg']];
    R.thermals.forEach((t, i) => { const w = t.D || t.A; rows.push([i + 1, hm(t.tMid), Math.round(t.alt), Math.round(t.duration), isFinite(t.climb) ? t.climb.toFixed(2) : '', w.speed.toFixed(2), Math.round(w.from), t.D ? 'D' : 'A', t.FC ? t.FC.speed.toFixed(2) : '', t.FC ? Math.round(t.FC.from) : '']); });
    const csv = rows.map((r) => r.join(',')).join('\n');
    try { await navigator.clipboard.writeText(csv); $('copy').textContent = 'Copied ' + R.thermals.length + ' rows'; }
    catch (e) { $('copy').textContent = 'Copy not allowed here'; }
    setTimeout(() => { $('copy').textContent = 'Copy results (CSV)'; }, 2500);
  });
  const ro = new ResizeObserver(() => { if (R) { drawMap(); drawAlt(); } });
  ro.observe($('map'));
}
