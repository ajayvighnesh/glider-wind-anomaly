"""Synthetic glider flights with known circling phases and known wind.

Used to tune and evaluate circling detection (step 3) and, later, the wind
estimators (step 4). Ground truth: `circling` (bool per second) and the wind.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

R_EARTH = 6371000.0


def simulate(seed: int, duration_s: int = 7200, wind_ms: float | None = None,
             wind_from_deg: float | None = None, gps_sigma_m: float = 1.5) -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(seed)
    W = rng.uniform(0, 10) if wind_ms is None else wind_ms
    wfrom = rng.uniform(0, 360) if wind_from_deg is None else wind_from_deg
    wto = np.radians((wfrom + 180) % 360)
    wE, wN = W * np.sin(wto), W * np.cos(wto)

    n = duration_s
    turn = np.zeros(n); tas = np.zeros(n); climb = np.zeros(n); circ = np.zeros(n, bool)
    t = 0
    while t < n:
        # ---- cruise leg with course corrections and the odd S-turn
        L = int(rng.uniform(90, 600)); e = min(n, t + L)
        tas[t:e] = rng.uniform(150, 220) / 3.6 + rng.normal(0, 1.5, e - t).cumsum() * 0.02
        climb[t:e] = rng.uniform(-2.5, -0.5)
        turn[t:e] = rng.normal(0, 0.8, e - t)
        k = t + 20
        while k < e - 30:
            kind = rng.random()
            if kind < 0.5:            # course correction 20-90 deg
                ang, rate = rng.uniform(20, 90), rng.uniform(5, 12)
            elif kind < 0.8:          # S-turn: two opposite turns
                ang, rate = rng.uniform(30, 70), rng.uniform(8, 15)
            else:                     # look-around turn up to 270 deg (not a thermal)
                ang, rate = rng.uniform(150, 270), rng.uniform(10, 16)
            dur = int(ang / rate); s = rng.choice([-1, 1])
            turn[k:k + dur] += s * rate
            if 0.5 <= kind < 0.8:
                turn[k + dur:k + 2 * dur] -= s * rate
            k += int(rng.uniform(40, 200))
        t = e
        if t >= n:
            break
        # ---- thermal: entry, N circles with centring, exit
        rate = rng.uniform(6, 20) * rng.choice([-1, 1])   # real flights circle at 6-20 deg/s
        circles = rng.integers(1, 12)
        L = int(circles * 360 / abs(rate)); e = min(n, t + L)
        base = rng.uniform(95, 135) / 3.6
        ph = np.arange(e - t) * np.radians(abs(rate))
        tas[t:e] = base + rng.uniform(0.5, 2.5) * np.sin(ph + rng.uniform(0, 6.3)) + rng.normal(0, 0.4, e - t)
        turn[t:e] = rate + rng.normal(0, 1.2, e - t)
        for c in range(rng.integers(0, 3)):          # centring: briefly shallower turn
            k = t + int(rng.uniform(0.1, 0.9) * (e - t)); turn[k:k + int(rng.uniform(3, 7))] *= rng.uniform(0.2, 0.6)
        climb[t:e] = rng.uniform(0.5, 4)
        circ[t:e] = True
        t = e

    hdg = np.radians(np.cumsum(turn))                       # 1 s steps
    vE, vN = tas * np.sin(hdg) + wE, tas * np.cos(hdg) + wN
    x, y = np.cumsum(vE), np.cumsum(vN)
    x += rng.normal(0, gps_sigma_m, n); y += rng.normal(0, gps_sigma_m, n)
    alt = 1500 + np.cumsum(climb)
    lat0, lon0 = -24.0, 18.0
    lat = lat0 + np.degrees(y / R_EARTH)
    lon = lon0 + np.degrees(x / (R_EARTH * np.cos(np.radians(lat0))))
    # logged airspeed = true airspeed with sensor errors (separate RNG, so the flight
    # itself is identical to the one used in step 3): scale error, lag, noise
    rs = np.random.default_rng(seed + 10_000)
    k_true = rs.uniform(0.95, 1.05); lag = int(rs.integers(0, 3))
    tas_log = k_true * np.r_[np.full(lag, tas[0]), tas[:n - lag]] + rs.normal(0, 1.0 / 3.6, n)
    fixes = pd.DataFrame({"t": np.arange(n) + 36000, "lat": lat, "lon": lon, "valid": True,
                          "alt_press_m": np.round(alt), "alt_gps_m": np.round(alt + 150),
                          "tas_kmh": np.round(tas_log * 3.6, 2)})
    truth = {"circling": circ, "wind_ms": W, "wind_from_deg": wfrom, "t": fixes.t.to_numpy(),
             "tas_scale": k_true, "tas_lag_s": lag}
    return fixes, truth


def downsample(fixes: pd.DataFrame, step: int) -> pd.DataFrame:
    return fixes.iloc[::step].reset_index(drop=True)
