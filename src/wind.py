"""Wind estimation from circling flight (one estimate per thermal).

Convention: the wind vector (wE, wN) points where the air moves TO (m/s).
`wind_from_deg` is the meteorological direction the wind comes FROM.

A  ground-speed fit      |vg|(track) = V + W cos(track - theta_w)              (sine fit)
B  circle drift          drift of fitted circle centres between turns           (positions only)
C  airspeed variance     w minimising the variance of |vg - w|                  (Weinzierl et al., 2016)
D  airspeed-aided fit    |vg - w| = k * TAS, solved for w and a scale factor k  (uses logged airspeed)

IGC files log the magnitude of the true airspeed but not the heading, so the full
wind triangle vg = va + w cannot be solved per sample. Method D uses the airspeed
magnitude as a constraint over the whole thermal instead; k absorbs a constant
airspeed calibration error (as in the EKF of Cho et al., 2011).
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares, minimize

MIN_TURN_DEG = 360.0     # at least one full circle, otherwise wind is not observable


def wind_from(wE, wN):
    return (np.degrees(np.arctan2(wE, wN)) + 180) % 360


def to_vector(speed, from_deg):
    to = np.radians((from_deg + 180) % 360)
    return speed * np.sin(to), speed * np.cos(to)


# ------------------------------------------------------------------ A
def fit_sine(vE, vN):
    """Linear least squares: gs = V + a cos(trk) + b sin(trk); wind = (b, a)."""
    gs = np.hypot(vE, vN); trk = np.arctan2(vE, vN)
    A = np.c_[np.ones_like(gs), np.cos(trk), np.sin(trk)]
    (V, a, b), *_ = np.linalg.lstsq(A, gs, rcond=None)
    res = gs - A @ np.array([V, a, b])
    return {"wE": b, "wN": a, "V": V, "rmse": float(np.sqrt(np.mean(res ** 2)))}


# ------------------------------------------------------------------ B
def _kasa(x, y):
    A = np.c_[2 * x, 2 * y, np.ones_like(x)]
    sol, *_ = np.linalg.lstsq(A, x ** 2 + y ** 2, rcond=None)
    return sol[0], sol[1], np.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2)


def fit_drift(x, y, t, turn_deg_step):
    """Split the thermal into full turns, fit a circle to each, regress centres on time."""
    cum = np.abs(np.cumsum(turn_deg_step))
    k = (cum // 360).astype(int)
    cx, cy, ct = [], [], []
    for i in range(k.max()):
        m = k == i
        if m.sum() >= 6:
            a, b, _ = _kasa(x[m], y[m]); cx.append(a); cy.append(b); ct.append(t[m].mean())
    if len(ct) < 2:
        return {"wE": np.nan, "wN": np.nan, "n_circles": len(ct)}
    ct = np.array(ct)
    return {"wE": np.polyfit(ct, cx, 1)[0], "wN": np.polyfit(ct, cy, 1)[0], "n_circles": len(ct)}


# ------------------------------------------------------------------ C
def fit_variance(vE, vN, start):
    f = lambda w: np.var(np.hypot(vE - w[0], vN - w[1]))
    r = minimize(f, start, method="Nelder-Mead", options={"xatol": 1e-3, "fatol": 1e-6})
    return {"wE": r.x[0], "wN": r.x[1], "airspeed_std": float(np.sqrt(r.fun))}


# ------------------------------------------------------------------ D
def fit_tas(vE, vN, tas, start):
    def res(p):
        return np.hypot(vE - p[0], vN - p[1]) - p[2] * tas
    r = least_squares(res, [start[0], start[1], 1.0], loss="soft_l1", f_scale=1.0)
    return {"wE": r.x[0], "wN": r.x[1], "k_tas": r.x[2], "rmse": float(np.sqrt(np.mean(r.fun ** 2)))}


# ------------------------------------------------------------------ per thermal
def estimate_thermal(seg, dt):
    """seg: DataFrame slice of one thermal (cleaned grid). Returns dict of estimates."""
    ok = seg[["vE", "vN"]].notna().all(axis=1).to_numpy()
    s = seg[ok]
    vE, vN = s.vE.to_numpy(), s.vN.to_numpy()
    turn = s.turn_rate_dps.fillna(0).to_numpy() * dt
    out = {"t_mid": float(s.t.mean()), "duration_s": float(len(s) * dt),
           "turn_deg": float(abs(turn.sum())), "lat": float(s.lat.mean()), "lon": float(s.lon.mean()),
           "alt_m": float(s.alt_gps_m.mean()), "climb_ms": float(s.climb_ms.mean())}
    if out["turn_deg"] < MIN_TURN_DEG or len(s) < 10:
        return None
    A = fit_sine(vE, vN)
    B = fit_drift(s.x_m.to_numpy(), s.y_m.to_numpy(), s.t.to_numpy(float), turn)
    C = fit_variance(vE, vN, [A["wE"], A["wN"]])
    est = {"A": A, "B": B, "C": C}
    if "tas_ms" in s and s.tas_ms.gt(10).mean() > 0.9:
        est["D"] = fit_tas(vE, vN, s.tas_ms.to_numpy(), [A["wE"], A["wN"]])
        out["tas_std_kmh"] = float(s.tas_ms.std() * 3.6)
    for m, e in est.items():
        out[f"{m}_wE"], out[f"{m}_wN"] = e["wE"], e["wN"]
        out[f"{m}_speed"] = float(np.hypot(e["wE"], e["wN"]))
        out[f"{m}_from"] = float(wind_from(e["wE"], e["wN"]))
    out["A_rmse"] = A["rmse"]; out["n_circles"] = B["n_circles"]
    if "D" in est:
        out["D_k_tas"] = est["D"]["k_tas"]; out["D_rmse"] = est["D"]["rmse"]
    # flight-computer reference: vector mean over the thermal
    if "fc_wind_ms" in s and s.fc_wind_ms.notna().mean() > 0.5:
        e, n = to_vector(s.fc_wind_ms.to_numpy(), s.fc_wind_dir_deg.to_numpy())
        out["FC_wE"], out["FC_wN"] = float(np.nanmean(e)), float(np.nanmean(n))
        out["FC_speed"] = float(np.hypot(out["FC_wE"], out["FC_wN"]))
        out["FC_from"] = float(wind_from(out["FC_wE"], out["FC_wN"]))
    return out
