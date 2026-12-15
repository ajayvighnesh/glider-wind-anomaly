"""Sensor-anomaly detection on glider flight logs.

Faults are injected into real (cleaned) flights so that their positions are known.
Three detector families are compared (Blazquez-Garcia et al., 2021; Liu et al., 2008):

R   physical rules            impossible speeds/accelerations, gaps, frozen sensors
M   rolling median + MAD      robust z-scores of residual features (Leys et al., 2013)
I   Isolation Forest          on time-aware engineered features

Fault types (Chandola et al., 2009 vocabulary):
  pos_spike   point        horizontal position jump of 50-300 m on 1-2 fixes
  alt_spike   point        pressure-altitude jump of 30-150 m on 1-2 fixes
  dropout     point        15-120 s of missing fixes (flagged on the fix after the gap)
  alt_freeze  subsequence  pressure altitude stuck for 20-120 s
  alt_drift   subsequence  pressure altitude drifts by 30-100 m over 60-300 s, then recovers
  tas_freeze  subsequence  airspeed stuck for 20-120 s
  tas_bias    subsequence  airspeed reads 10-25 % high for 60-300 s (partly blocked pitot)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

R_EARTH = 6371000.0
FAULTS = ["pos_spike", "alt_spike", "dropout", "alt_freeze", "alt_drift", "tas_freeze", "tas_bias"]


# ------------------------------------------------------------------ injection
def inject(df: pd.DataFrame, seed: int, per_hour: float = 0.5):
    """Return (faulty df, fault table). df: cleaned fixes with t, lat, lon, alt_press_m, alt_gps_m, tas_kmh."""
    rng = np.random.default_rng(seed)
    d = df.copy().reset_index(drop=True)
    d["fault"] = ""
    for c in ("alt_press_m", "alt_gps_m", "tas_kmh"):
        if c in d:
            d[c] = d[c].astype(float)
    has_tas = "tas_kmh" in d and d.tas_kmh.gt(20).mean() > 0.5
    types = [f for f in FAULTS if has_tas or not f.startswith("tas")]
    dt = float(np.median(np.diff(d.t)))
    n = len(d)
    n_per_type = max(2, int(round(per_hour * (d.t.iloc[-1] - d.t.iloc[0]) / 3600)))
    busy = np.zeros(n, bool)
    busy[: int(300 / dt)] = busy[-int(300 / dt):] = True        # keep away from the edges
    table, drop = [], np.zeros(n, bool)
    for typ in types:
        for _ in range(n_per_type):
            for _try in range(50):
                if typ in ("pos_spike", "alt_spike"):
                    L = int(rng.integers(1, 3))
                elif typ == "dropout":
                    L = max(2, int(rng.uniform(15, 120) / dt))
                elif typ.endswith("freeze"):
                    L = max(3, int(rng.uniform(20, 120) / dt))
                else:
                    L = max(5, int(rng.uniform(60, 300) / dt))
                a = int(rng.integers(0, n - L)); b = a + L
                pad = int(60 / dt)
                if not busy[max(0, a - pad):b + pad].any():
                    break
            else:
                continue
            busy[a:b] = True
            idx = np.arange(a, b)
            if typ == "pos_spike":
                off = rng.uniform(50, 300); ang = rng.uniform(0, 2 * np.pi)
                d.loc[idx, "lat"] += np.degrees(off * np.cos(ang) / R_EARTH)
                d.loc[idx, "lon"] += np.degrees(off * np.sin(ang) / (R_EARTH * np.cos(np.radians(d.lat.iloc[a]))))
            elif typ == "alt_spike":
                d.loc[idx, "alt_press_m"] += rng.choice([-1, 1]) * rng.uniform(30, 150)
            elif typ == "dropout":
                drop[idx] = True
                if b < n:
                    d.loc[b, "fault"] = "dropout"          # the fix after the gap carries the label
            elif typ == "alt_freeze":
                d.loc[idx, "alt_press_m"] = d.alt_press_m.iloc[a]
            elif typ == "alt_drift":
                d.loc[idx, "alt_press_m"] += rng.choice([-1, 1]) * rng.uniform(30, 100) * np.linspace(0, 1, L)
            elif typ == "tas_freeze":
                d.loc[idx, "tas_kmh"] = d.tas_kmh.iloc[a]
            elif typ == "tas_bias":
                d.loc[idx, "tas_kmh"] *= 1 + rng.uniform(0.10, 0.25)
            if typ != "dropout":
                d.loc[idx, "fault"] = typ
            table.append({"type": typ, "t_start": d.t.iloc[a], "t_end": d.t.iloc[min(b, n - 1)]})
    d["alt_press_m"] = d.alt_press_m.round()          # loggers record whole metres
    if "tas_kmh" in d:
        d["tas_kmh"] = d.tas_kmh.round(2)              # and 0.01 km/h
    d = d[~drop].reset_index(drop=True)
    return d, pd.DataFrame(table)


# ------------------------------------------------------------------ features
def _robust_z(x: pd.Series, w: int, floor: float) -> pd.Series:
    med = x.rolling(w, center=True, min_periods=3).median()
    mad = (x - med).abs().rolling(w, center=True, min_periods=3).median()
    return 0.6745 * (x - med) / mad.clip(lower=floor)


def _run_length_unchanged(x: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Seconds for which the value has not changed, for every sample of the run."""
    same = np.r_[False, np.diff(x) == 0]
    out = np.zeros(len(x)); start = 0
    for i in range(1, len(x) + 1):
        if i == len(x) or not same[i]:
            out[start:i] = t[i - 1] - t[start]
            start = i
    return out


def _neighbour_weight(t):
    """Weight of the next fix when interpolating sample i from fixes i-1 and i+1."""
    tp, tn = np.r_[t[0], t[:-2], t[-1]], np.r_[t[0], t[2:], t[-1]]
    span = tn - tp
    return np.where(span > 0, (t - tp) / np.where(span > 0, span, 1), 0.5)


def _interp_nb(v, w):
    vp, vn = np.r_[v[0], v[:-2], v[-1]], np.r_[v[0], v[2:], v[-1]]
    return vp + w * (vn - vp)


def features(d: pd.DataFrame, phase: np.ndarray | None = None) -> pd.DataFrame:
    t = d.t.to_numpy(float); dt = np.diff(t, prepend=t[0] - 1).clip(min=0.5)
    lat, lon = np.radians(d.lat.to_numpy()), np.radians(d.lon.to_numpy())
    y = R_EARTH * lat; x = R_EARTH * np.cos(lat.mean()) * lon
    vx, vy = np.gradient(x, t), np.gradient(y, t)
    f = pd.DataFrame(index=d.index)
    f["gap_ratio"] = dt / np.median(dt)
    # position: distance from the midpoint of the neighbours, scaled to an acceleration
    # residual from the time-weighted interpolation between the two neighbours
    # (handles irregular sampling: a 2 s step between 1 s steps is not an anomaly)
    w = _neighbour_weight(t)
    f["pos_jerk"] = np.hypot(x - _interp_nb(x, w), y - _interp_nb(y, w)) / np.median(dt) ** 2
    f["step_speed"] = np.r_[0, np.hypot(np.diff(x), np.diff(y)) / dt[1:]]
    # altitude: second difference, vertical speed, GPS-baro consistency
    alt = d.alt_press_m.to_numpy(float)
    f["alt_jerk"] = np.abs(alt - _interp_nb(alt, w))
    f["vz_press"] = np.gradient(alt, t)
    gb = pd.Series(d.alt_gps_m.to_numpy(float) - alt)
    f["gps_baro_dev"] = gb - gb.rolling(int(900 / np.median(dt)) | 1, center=True, min_periods=10).median()
    f["vz_gps_minus_press"] = np.gradient(d.alt_gps_m.to_numpy(float), t) - f.vz_press
    f["alt_frozen_s"] = _run_length_unchanged(alt, t)
    gps_change = pd.Series(d.alt_gps_m).diff().abs().rolling(int(20 / np.median(dt)) | 1, min_periods=1).sum()
    f["alt_frozen_while_gps_moves"] = f.alt_frozen_s * (gps_change.to_numpy() > 10)
    # airspeed
    if "tas_kmh" in d and d.tas_kmh.gt(20).mean() > 0.5:
        tas = d.tas_kmh.to_numpy(float) / 3.6
        gs = np.hypot(vx, vy)
        f["tas_frozen_s"] = _run_length_unchanged(tas, t)
        f["tas_jerk"] = np.abs(tas - _interp_nb(tas, w))
        ag = pd.Series(tas - gs)
        f["tas_gs_dev"] = ag.rolling(int(60 / np.median(dt)) | 1, center=True, min_periods=3).median() \
            - ag.rolling(int(1200 / np.median(dt)) | 1, center=True, min_periods=10).median()
    else:
        f["tas_frozen_s"] = 0.0; f["tas_jerk"] = 0.0; f["tas_gs_dev"] = 0.0
    if phase is not None:
        f["circling"] = phase.astype(float)
    return f.fillna(0.0)


# ------------------------------------------------------------------ detectors
def rules(f: pd.DataFrame) -> np.ndarray:
    """Physical rules (no training)."""
    return ((f.gap_ratio > 3)                              # missing fixes
            | (f.step_speed > 120)                         # faster than 432 km/h
            | (f.pos_jerk > 40)                            # > 4 g of horizontal acceleration
            | (f.alt_jerk > 25)                            # altitude jump between neighbours
            | (f.vz_press.abs() > 30)                      # vertical speed impossible for a glider
            | (f.alt_frozen_while_gps_moves >= 10)         # baro stuck while GPS altitude changes
            | (f.tas_frozen_s >= 5)).to_numpy()            # airspeed stuck (0.01 km/h resolution)


# feature -> MAD floor (sensor resolution / noise level), so that a locally constant
# signal (e.g. whole-metre altitude in level flight) does not give infinite z-scores
MAD_COLS = {"pos_jerk": 1.0, "alt_jerk": 1.0, "vz_gps_minus_press": 0.5, "gps_baro_dev": 2.0,
            "tas_jerk": 0.3, "tas_gs_dev": 0.5}


def mad_score(f: pd.DataFrame, window_s=31, dt=1.0, phase: np.ndarray | None = None) -> np.ndarray:
    """Max robust |z| over residual features. With `phase`, the scale (MAD) is computed per
    flight phase (circling / cruise): contextual detection."""
    w = max(5, int(window_s / dt) | 1)
    zs = []
    for c, floor in MAD_COLS.items():
        x = f[c]
        if phase is None:
            z = _robust_z(x, w, floor)
        else:
            z = pd.Series(0.0, index=x.index)
            for ph in (True, False):
                m = phase == ph
                if m.sum() > 10:
                    xm = x[m]; med = xm.median(); mad = (xm - med).abs().median()
                    z[m] = 0.6745 * (xm - med) / max(mad, floor)
        zs.append(z.abs().fillna(0).to_numpy())
    return np.max(zs, axis=0)


IF_COLS = ["gap_ratio", "pos_jerk", "step_speed", "alt_jerk", "vz_press", "gps_baro_dev",
           "vz_gps_minus_press", "alt_frozen_s", "alt_frozen_while_gps_moves", "tas_frozen_s", "tas_jerk", "tas_gs_dev"]


def iforest_score(f: pd.DataFrame, seed=0) -> np.ndarray:
    X = f[IF_COLS].to_numpy()
    X = np.sign(X) * np.log1p(np.abs(X))                  # tame heavy tails
    m = IsolationForest(n_estimators=200, max_samples=4096, random_state=seed).fit(X)
    return -m.score_samples(X)                            # higher = more anomalous


# ------------------------------------------------------------------ evaluation
def point_scores(pred, true):
    tp = np.sum(pred & true); fp = np.sum(pred & ~true); fn = np.sum(~pred & true)
    p = tp / max(tp + fp, 1); r = tp / max(tp + fn, 1)
    return p, r, 2 * p * r / max(p + r, 1e-12)


def event_recall(pred, labels: np.ndarray, typ: str, k_frac=0.0, tol=1):
    """Share of injected faults of one type detected. A fault counts if more than k_frac of its
    samples are flagged (k_frac=0: any sample, i.e. point-adjust; Kim et al., 2022).
    `tol` samples of slack on both sides for point faults."""
    m = labels == typ
    dm = np.diff(np.r_[0, m.astype(int), 0]); st, en = np.flatnonzero(dm == 1), np.flatnonzero(dm == -1)
    if len(st) == 0:
        return np.nan
    hit = []
    for a, b in zip(st, en):
        if b - a <= 2:
            hit.append(pred[max(0, a - tol):b + tol].any())
        else:
            frac = pred[a:b].mean()
            hit.append(frac > k_frac if k_frac > 0 else pred[a:b].any())
    return float(np.mean(hit))


def slow_score(f: pd.DataFrame, dt=1.0, phase: np.ndarray | None = None) -> np.ndarray:
    """S: detector for slow faults (drift, bias). Smooths the cross-sensor residuals over
    60 s and scales them with a per-flight (and per-phase) robust spread, so a sustained
    offset stands out even when each single sample looks normal."""
    w = max(5, int(60 / dt) | 1)
    zs = []
    for c, floor in {"gps_baro_dev": 2.0, "tas_gs_dev": 0.5}.items():
        x = f[c].rolling(w, center=True, min_periods=3).median()
        groups = [np.ones(len(x), bool)] if phase is None else [phase, ~phase]
        z = np.zeros(len(x))
        for m in groups:
            if m.sum() > 10:
                xm = x[m]; med = xm.median(); mad = max((xm - med).abs().median(), floor)
                z[m] = np.abs(0.6745 * (xm - med) / mad)
        zs.append(z)
    return np.max(zs, axis=0)


def alarm_events(pred: np.ndarray, t: np.ndarray, merge_s=10.0) -> int:
    """Number of alarms, merging flags closer than merge_s seconds."""
    tt = t[pred]
    if len(tt) == 0:
        return 0
    return int(1 + np.sum(np.diff(tt) > merge_s))
