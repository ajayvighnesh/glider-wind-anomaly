/* Thermal Wind – analysis core (browser + node).
   Port of the Python pipeline: IGC parsing, cleaning, kinematics, circling detection,
   wind per thermal (methods A and D) and rule-based sensor checks. */
(function (root) {
  'use strict';
  const R_EARTH = 6371000;
  const B_EXT = { FXA: ['fxa', 1], SIU: ['sat', 1], ENL: ['enl', 1], MOP: ['mop', 1], TAS: ['tas_kmh', 100], GSP: ['gsp_kmh', 100] };

  // ------------------------------------------------------------ parsing
  function extSpec(line) {
    const n = parseInt(line.slice(1, 3), 10), body = line.slice(3), out = [];
    for (let i = 0; i < 7 * n; i += 7) out.push([parseInt(body.slice(i, i + 2), 10), parseInt(body.slice(i + 2, i + 4), 10), body.slice(i + 4, i + 7)]);
    return out;
  }
  const secs = (s) => +s.slice(0, 2) * 3600 + +s.slice(2, 4) * 60 + +s.slice(4, 6);
  function latlon(s, dl) {
    const v = +s.slice(0, dl) + +s.slice(dl, dl + 5) / 1000 / 60;
    return 'SW'.includes(s[s.length - 1]) ? -v : v;
  }
  const num = (s) => { s = s.trim(); return /^-?\d+$/.test(s) ? parseInt(s, 10) : NaN; };

  function parseIGC(text) {
    const H = {}, B = [], K = [];
    let bSpec = [], kSpec = [];
    for (const raw of text.split(/\r?\n/)) {
      const line = raw.replace(/\s+$/, '');
      if (!line) continue;
      const c = line[0];
      if (c === 'B' && line.length >= 35) {
        const r = { t: secs(line.slice(1, 7)), lat: latlon(line.slice(7, 15), 2), lon: latlon(line.slice(15, 24), 3),
          valid: line[24] === 'A', altP: num(line.slice(25, 30)), altG: num(line.slice(30, 35)) };
        for (const [s, e, code] of bSpec) if (e <= line.length && B_EXT[code]) { const [k, d] = B_EXT[code]; r[k] = num(line.slice(s - 1, e)) / d; }
        B.push(r);
      } else if (c === 'K' && line.length >= 7) {
        const r = { t: secs(line.slice(1, 7)) };
        for (const [s, e, code] of kSpec) if (e <= line.length) r[code] = line.slice(s - 1, e);
        K.push(r);
      } else if (c === 'H') {
        const m = line.match(/^H[FOP]([A-Z]{3})[^:]*:?(.*)$/);
        if (m && !(m[1] in H)) H[m[1]] = m[2].trim();
      } else if (c === 'I') bSpec = extSpec(line);
      else if (c === 'J') kSpec = extSpec(line);
    }
    // UTC midnight roll-over
    let add = 0;
    for (let i = 1; i < B.length; i++) { if (B[i].t + add - B[i - 1].t < -43200) add += 86400; B[i].t += add; }
    const notes = [];
    const kw = {};
    for (const [s, e, code] of kSpec) kw[code] = e - s + 1;
    let kwind = [];
    if (K.length && 'WDI' in kw) {
      let spd = null, div = 1;
      if ('WSP' in kw) { spd = 'WSP'; div = kw.WSP === 5 ? 100 : 1; }
      else if ('WVE' in kw && (kw.WVE === 3 || kw.WVE === 5)) { spd = 'WVE'; div = kw.WVE === 5 ? 100 : 1; }
      else if ('WVE' in kw) notes.push('Flight-computer wind is in a format this app cannot read yet.');
      if (spd) {
        let a2 = 0;
        for (let i = 0; i < K.length; i++) {
          if (i && K[i].t + a2 - K[i - 1].t < -43200) a2 += 86400;
          K[i].t += a2;
          const d = num(K[i].WDI || ''), v = num(K[i][spd] || '') / div / 3.6;
          if (isFinite(d) && isFinite(v)) kwind.push({ t: K[i].t, from: d, speed: v });
        }
      }
    }
    const hasTAS = B.length > 0 && B.filter((b) => b.tas_kmh > 20).length > 0.5 * B.length;
    const date = H.DTE ? H.DTE.replace(/^DATE:/, '').replace(/\D/g, '').slice(0, 6) : '';
    return {
      fixes: B, kwind, notes, hasTAS, hasFC: kwind.length > 0,
      header: { date: date.length === 6 ? `${date.slice(0, 2)}.${date.slice(2, 4)}.20${date.slice(4, 6)}` : '',
        glider: H.GTY || '', reg: H.GID || '', logger: H.FTY || H.RFW || '' }
    };
  }

  // ------------------------------------------------------------ helpers
  const median = (a) => { const b = a.filter(Number.isFinite).sort((x, y) => x - y); if (!b.length) return NaN; const m = b.length >> 1; return b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2; };
  function rollMedian(a, w) {
    const h = w >> 1, out = new Array(a.length);
    for (let i = 0; i < a.length; i++) out[i] = median(a.slice(Math.max(0, i - h), Math.min(a.length, i + h + 1)));
    return out;
  }
  function segments(mask) {
    const s = []; let st = -1;
    for (let i = 0; i <= mask.length; i++) {
      const v = i < mask.length && mask[i];
      if (v && st < 0) st = i; else if (!v && st >= 0) { s.push([st, i]); st = -1; }
    }
    return s;
  }
  function tidy(mask, dt, minS = 30, gapS = 10) {
    const m = mask.slice();
    for (const [a, b] of segments(m.map((v) => !v))) if (a > 0 && b < m.length && (b - a) * dt <= gapS) for (let i = a; i < b; i++) m[i] = true;
    for (const [a, b] of segments(m)) if ((b - a) * dt < minS) for (let i = a; i < b; i++) m[i] = false;
    return m;
  }
  // Savitzky-Golay coefficients (least squares), window 2m+1, polynomial order p, derivative d
  function sgCoef(m, p, d) {
    const n = 2 * m + 1, A = [];
    for (let k = -m; k <= m; k++) { const row = []; for (let j = 0; j <= p; j++) row.push(Math.pow(k, j)); A.push(row); }
    const AtA = [];
    for (let i = 0; i <= p; i++) { AtA.push([]); for (let j = 0; j <= p; j++) { let s = 0; for (let r = 0; r < n; r++) s += A[r][i] * A[r][j]; AtA[i].push(s); } }
    const inv = invert(AtA), fact = [1, 1, 2, 6][d], c = [];
    for (let r = 0; r < n; r++) { let s = 0; for (let j = 0; j <= p; j++) s += inv[d][j] * A[r][j]; c.push(s * fact); }
    return c;
  }
  function invert(M) {
    const n = M.length, A = M.map((r, i) => r.concat(Array.from({ length: n }, (_, j) => (i === j ? 1 : 0))));
    for (let i = 0; i < n; i++) {
      let p = i; for (let r = i + 1; r < n; r++) if (Math.abs(A[r][i]) > Math.abs(A[p][i])) p = r;
      [A[i], A[p]] = [A[p], A[i]];
      const d = A[i][i]; for (let j = 0; j < 2 * n; j++) A[i][j] /= d;
      for (let r = 0; r < n; r++) if (r !== i) { const f = A[r][i]; for (let j = 0; j < 2 * n; j++) A[r][j] -= f * A[i][j]; }
    }
    return A.map((r) => r.slice(n));
  }
  function solve3(AtA, Atb) { const inv = invert(AtA); return [0, 1, 2].map((i) => inv[i][0] * Atb[0] + inv[i][1] * Atb[1] + inv[i][2] * Atb[2]); }
  const windFrom = (wE, wN) => ((Math.atan2(-wE, -wN) * 180 / Math.PI) + 360) % 360;

  // ------------------------------------------------------------ cleaning + grid + kinematics
  function prepare(fl) {
    let f = fl.fixes.filter((b) => b.valid !== false && isFinite(b.lat) && isFinite(b.lon) && !(b.lat === 0 && b.lon === 0));
    // duplicates / backwards time
    const g = [];
    for (const b of f) if (!g.length || b.t > g[g.length - 1].t) g.push(b);
    f = g;
    if (f.length < 100) throw new Error('This file has too few valid GPS fixes to analyse.');
    const dts = []; for (let i = 1; i < f.length; i++) dts.push(f[i].t - f[i - 1].t);
    const dt = Math.max(1, Math.round(median(dts)));
    // engine: ENL or MOP > 500 for >= 10 s, padded 60 s
    const engRaw = f.map((b) => (b.enl > 500) || (b.mop > 500));
    const eng = new Array(f.length).fill(false);
    for (const [a, b] of segments(engRaw)) if (f[b - 1].t - f[a].t >= 10) {
      const t0 = f[a].t - 60, t1 = f[b - 1].t + 60;
      for (let i = 0; i < f.length; i++) if (f[i].t >= t0 && f[i].t <= t1) eng[i] = true;
    }
    // uniform grid aligned to the first fix
    const t0 = f[0].t, n = Math.floor((f[f.length - 1].t - t0) / dt) + 1;
    const grid = []; let j = 0;
    const lat0 = median(f.map((b) => b.lat)), lon0 = median(f.map((b) => b.lon));
    for (let i = 0; i < n; i++) {
      const t = t0 + i * dt;
      while (j < f.length - 2 && f[j + 1].t <= t) j++;
      const a = f[j], b = f[j + 1];
      const gapBig = b.t - a.t > Math.max(10, 5 * dt);
      const w = (t - a.t) / (b.t - a.t);
      const L = (k) => (isFinite(a[k]) && isFinite(b[k]) ? a[k] + (b[k] - a[k]) * Math.min(Math.max(w, 0), 1) : NaN);
      grid.push({ t, lat: gapBig ? NaN : L('lat'), lon: gapBig ? NaN : L('lon'), altP: L('altP'), altG: L('altG'),
        tas: fl.hasTAS ? L('tas_kmh') / 3.6 : NaN, engine: eng[j] || eng[j + 1] });
    }
    // kinematics: SG derivatives, window ~9 s
    const m = Math.max(2, Math.round(9 / dt) >> 1), p = (2 * m + 1 > 5 || dt <= 2) ? 2 : 3;
    const c1 = sgCoef(m, p, 1), c2 = sgCoef(m, p, 2);
    const latR = grid.map((r) => r.lat * Math.PI / 180), lonR = grid.map((r) => r.lon * Math.PI / 180);
    const ap = grid.map((r) => r.altP);
    for (let i = 0; i < n; i++) {
      const r = grid[i];
      r.x = (r.lon - lon0) * Math.PI / 180 * R_EARTH * Math.cos(lat0 * Math.PI / 180);
      r.y = (r.lat - lat0) * Math.PI / 180 * R_EARTH;
      if (i < m || i >= n - m) { r.vE = r.vN = r.turn = r.climb = NaN; continue; }
      let dLon = 0, dLat = 0, ddLon = 0, ddLat = 0, dA = 0;
      for (let k = -m; k <= m; k++) {
        dLon += c1[k + m] * lonR[i + k]; dLat += c1[k + m] * latR[i + k];
        ddLon += c2[k + m] * lonR[i + k]; ddLat += c2[k + m] * latR[i + k]; dA += c1[k + m] * ap[i + k];
      }
      const kE = R_EARTH * Math.cos(latR[i]);
      r.vE = kE * dLon / dt; r.vN = R_EARTH * dLat / dt;
      const aE = kE * ddLon / (dt * dt), aN = R_EARTH * ddLat / (dt * dt);
      r.gs = Math.hypot(r.vE, r.vN);
      r.turn = (r.vN * aE - r.vE * aN) / (r.gs * r.gs) * 180 / Math.PI;
      r.climb = dA / dt;
    }
    // flying: rolling median ground speed > 30 km/h, not engine
    const gsMed = rollMedian(grid.map((r) => (isFinite(r.gs) ? r.gs * 3.6 : NaN)), (Math.round(30 / dt) | 1));
    grid.forEach((r, i) => { r.usable = gsMed[i] > 30 && !r.engine && isFinite(r.vE); });
    // flight-computer wind on the grid (nearest K record within 60 s)
    if (fl.kwind.length) {
      let k = 0;
      for (const r of grid) {
        while (k < fl.kwind.length - 1 && Math.abs(fl.kwind[k + 1].t - r.t) <= Math.abs(fl.kwind[k].t - r.t)) k++;
        const kk = fl.kwind[k];
        if (Math.abs(kk.t - r.t) <= 60) { r.fcFrom = kk.from; r.fcSpeed = kk.speed; }
      }
    }
    return { grid, dt, fixes: f, lat0, lon0 };
  }

  // ------------------------------------------------------------ circling (tuned threshold rule)
  function circling(P, thr = 4, winS = 15) {
    const { grid, dt } = P;
    const w = Math.max(3, Math.round(winS / dt) | 1);
    const r = rollMedian(grid.map((g) => (isFinite(g.turn) ? Math.min(Math.abs(g.turn), 60) : 0)), w);
    return tidy(r.map((v, i) => v > thr && grid[i].usable), dt);
  }

  // ------------------------------------------------------------ wind
  function fitSine(vE, vN) {
    const AtA = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], Atb = [0, 0, 0];
    for (let i = 0; i < vE.length; i++) {
      const gs = Math.hypot(vE[i], vN[i]), trk = Math.atan2(vE[i], vN[i]), row = [1, Math.cos(trk), Math.sin(trk)];
      for (let a = 0; a < 3; a++) { Atb[a] += row[a] * gs; for (let b = 0; b < 3; b++) AtA[a][b] += row[a] * row[b]; }
    }
    const [V, a, b] = solve3(AtA, Atb);
    return { wE: b, wN: a, V };
  }
  function fitTAS(vE, vN, tas, start) {
    let p = [start[0], start[1], 1.0];
    for (let it = 0; it < 30; it++) {
      const AtA = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], Atb = [0, 0, 0];
      for (let i = 0; i < vE.length; i++) {
        const dx = vE[i] - p[0], dy = vN[i] - p[1], d = Math.hypot(dx, dy) || 1e-6;
        const r = d - p[2] * tas[i];
        const wgt = 1 / Math.sqrt(1 + r * r);                      // soft_l1
        const J = [-dx / d, -dy / d, -tas[i]];
        for (let a = 0; a < 3; a++) { Atb[a] -= wgt * J[a] * r; for (let b = 0; b < 3; b++) AtA[a][b] += wgt * J[a] * J[b]; }
      }
      const step = solve3(AtA, Atb);
      p = p.map((v, i) => v + step[i]);
      if (Math.hypot(step[0], step[1]) < 1e-4) break;
    }
    return { wE: p[0], wN: p[1], k: p[2] };
  }
  function thermals(P, mask) {
    const { grid, dt } = P, out = [];
    for (const [a, b] of segments(mask)) {
      const s = grid.slice(a, b).filter((g) => isFinite(g.vE) && isFinite(g.vN));
      if (s.length < 10) continue;
      const turnDeg = Math.abs(s.reduce((acc, g) => acc + (isFinite(g.turn) ? g.turn * dt : 0), 0));
      if (turnDeg < 360) continue;
      const vE = s.map((g) => g.vE), vN = s.map((g) => g.vN);
      const A = fitSine(vE, vN);
      const th = { i0: a, i1: b, t0: grid[a].t, t1: grid[b - 1].t, tMid: (grid[a].t + grid[b - 1].t) / 2, duration: (b - a) * dt,
        turns: turnDeg / 360, lat: mean(s.map((g) => g.lat)), lon: mean(s.map((g) => g.lon)),
        alt: mean(s.map((g) => (isFinite(g.altG) ? g.altG : g.altP))), climb: mean(s.map((g) => g.climb).filter(isFinite)),
        A: { speed: Math.hypot(A.wE, A.wN), from: windFrom(A.wE, A.wN), wE: A.wE, wN: A.wN } };
      const tas = s.map((g) => g.tas);
      if (tas.filter((v) => v > 10).length > 0.9 * tas.length) {
        const D = fitTAS(vE, vN, tas, [A.wE, A.wN]);
        th.D = { speed: Math.hypot(D.wE, D.wN), from: windFrom(D.wE, D.wN), wE: D.wE, wN: D.wN, k: D.k };
        th.tasStd = std(tas) * 3.6;
      }
      const fc = s.filter((g) => isFinite(g.fcSpeed));
      if (fc.length > 0.5 * s.length) {
        let e = 0, nn = 0;
        for (const g of fc) { const r = g.fcFrom * Math.PI / 180; e += -g.fcSpeed * Math.sin(r); nn += -g.fcSpeed * Math.cos(r); }
        e /= fc.length; nn /= fc.length;
        th.FC = { speed: Math.hypot(e, nn), from: windFrom(e, nn), wE: e, wN: nn };
      }
      th.best = th.D || th.A; th.method = th.D ? 'D' : 'A';
      if (th.FC) th.diffFC = Math.hypot(th.best.wE - th.FC.wE, th.best.wN - th.FC.wN);
      out.push(th);
    }
    return out;
  }
  const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length;
  const std = (a) => { const m = mean(a); return Math.sqrt(mean(a.map((v) => (v - m) * (v - m)))); };

  // ------------------------------------------------------------ sensor checks (physical rules)
  function sensorChecks(P, hasTAS) {
    // only fixes inside the airborne, engine-off part of the flight (as in the Python pipeline)
    const ok = new Set(P.grid.filter((g) => g.usable).map((g) => g.t));
    const f = P.fixes.filter((b) => ok.has(b.t)), n = f.length, issues = [];
    if (n < 10) return [];
    const t = f.map((b) => b.t), dts = []; for (let i = 1; i < n; i++) dts.push(t[i] - t[i - 1]);
    const mdt = median(dts) || 1;
    const lat0 = P.lat0 * Math.PI / 180;
    const x = f.map((b) => (b.lon - P.lon0) * Math.PI / 180 * R_EARTH * Math.cos(lat0)), y = f.map((b) => (b.lat - P.lat0) * Math.PI / 180 * R_EARTH);
    const flag = (i, type, detail) => issues.push({ i, t: t[i], type, detail });
    for (let i = 1; i < n - 1; i++) {
      const dt = t[i] - t[i - 1];
      if (dt / mdt > 3) flag(i, 'Missing fixes', `${Math.round(dt)} s without a GPS fix`);
      const sp = Math.hypot(x[i] - x[i - 1], y[i] - y[i - 1]) / Math.max(dt, 0.5);
      if (sp > 120) flag(i, 'Impossible speed', `${Math.round(sp * 3.6)} km/h between two fixes`);
      const w = (t[i] - t[i - 1]) / (t[i + 1] - t[i - 1]);
      const ix = x[i - 1] + (x[i + 1] - x[i - 1]) * w, iy = y[i - 1] + (y[i + 1] - y[i - 1]) * w;
      const off = Math.hypot(x[i] - ix, y[i] - iy);
      if (off / (mdt * mdt) > 40 && sp <= 120) flag(i, 'Position jump', `${Math.round(off)} m off the track`);
      const a0 = f[i - 1].altP, a1 = f[i].altP, a2 = f[i + 1].altP;
      if ([a0, a1, a2].every(isFinite)) {
        const ia = a0 + (a2 - a0) * w;
        if (Math.abs(a1 - ia) > 25) flag(i, 'Altitude jump', `pressure altitude ${Math.round(Math.abs(a1 - ia))} m off its neighbours`);
        else if (Math.abs(a2 - a0) / (t[i + 1] - t[i - 1]) > 30) flag(i, 'Impossible climb', `${Math.round(Math.abs(a2 - a0) / (t[i + 1] - t[i - 1]))} m/s vertical speed`);
      }
    }
    // run length of unchanged values (seconds), for every sample of the run
    const runLen = (key) => {
      const out = new Array(n).fill(0); let st = 0;
      for (let i = 1; i <= n; i++) {
        if (i < n && f[i][key] === f[i - 1][key]) continue;
        for (let k = st; k < i; k++) out[k] = t[i - 1] - t[st];
        st = i;
      }
      return out;
    };
    const frozenP = runLen('altP'), w20 = Math.max(1, Math.round(20 / mdt));
    const dG = f.map((b, i) => (i ? Math.abs(b.altG - f[i - 1].altG) || 0 : 0));
    let roll = 0;
    for (let i = 0; i < n; i++) {
      roll += dG[i]; if (i >= w20) roll -= dG[i - w20];
      if (frozenP[i] >= 10 && roll > 10) flag(i, 'Pressure height stuck', `unchanged for ${Math.round(frozenP[i])} s while GPS height moved`);
    }
    if (hasTAS) { const fr = runLen('tas_kmh'); for (let i = 0; i < n; i++) if (fr[i] >= 5) flag(i, 'Airspeed stuck', `unchanged for ${Math.round(fr[i])} s`); }
    // merge flags of the same type closer than 10 s into one event
    issues.sort((a, b) => a.t - b.t);
    const ev = [], last = {};
    for (const is of issues) {
      const l = last[is.type];
      if (l && is.t - l.tEnd <= 10) { l.tEnd = is.t; l.n++; } else { const e = { ...is, tEnd: is.t, n: 1 }; ev.push(e); last[is.type] = e; }
    }
    return ev;
  }

  function analyse(text) {
    const fl = parseIGC(text);
    if (!fl.fixes.length) throw new Error('No GPS fixes (B records) found. Is this an IGC flight log?');
    const P = prepare(fl);
    const mask = circling(P);
    const th = thermals(P, mask);
    const issues = sensorChecks(P, fl.hasTAS);
    const g = P.grid, fixes = P.fixes;
    return { header: fl.header, notes: fl.notes, hasTAS: fl.hasTAS, hasFC: fl.hasFC, dt: P.dt, grid: g, mask, thermals: th, issues,
      nFixes: fixes.length, t0: fixes[0].t, t1: fixes[fixes.length - 1].t,
      engineMin: g.filter((r) => r.engine).length * P.dt / 60 };
  }

  const api = { parseIGC, prepare, circling, thermals, sensorChecks, analyse, windFrom, median };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.TW = api;
})(typeof window !== 'undefined' ? window : globalThis);
