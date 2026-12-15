"""Cleaning, synchronisation and kinematics for parsed IGC flights."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

R_EARTH = 6371000.0
ENGINE_THRESHOLD = 500      # ENL / MOP above this = engine running (0-999 scale)
ENGINE_PAD_S = 60           # drop this long after the engine stops (retraction, climb-out)
ENGINE_MIN_RUN_S = 10       # shorter ENL/MOP bursts are cockpit noise, not engine runs
SPIKE_SPEED_MS = 120        # step speed above this between fixes = GPS spike (432 km/h)
MAX_INTERP_GAP_S = 10       # gaps up to this are interpolated on the uniform grid
FLYING_GS_KMH = 40          # rolling median ground speed above this = airborne


def _step_speed(lat, lon, t):
    la, lo = np.radians(lat), np.radians(lon)
    a = (np.sin(np.diff(la) / 2) ** 2
         + np.cos(la[:-1]) * np.cos(la[1:]) * np.sin(np.diff(lo) / 2) ** 2)
    d = 2 * R_EARTH * np.arcsin(np.sqrt(a))
    with np.errstate(divide="ignore", invalid="ignore"):
        return d / np.diff(t)


def clean(fixes: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Remove bad fixes and flag engine/ground phases. Returns (df, log)."""
    df = fixes.copy()
    log = {"n_raw": len(df)}

    # 1. duplicate / backward timestamps: keep the first fix of each second
    keep = np.r_[True, np.diff(df.t.to_numpy()) > 0]
    df = df[keep & df.valid].reset_index(drop=True)
    log["removed_dup_or_invalid"] = log["n_raw"] - len(df)

    # 2. GPS spikes: a fix whose in- and out-speeds are both impossible
    v = _step_speed(df.lat.to_numpy(), df.lon.to_numpy(), df.t.to_numpy().astype(float))
    v_in, v_out = np.r_[0, v], np.r_[v, 0]
    df["spike"] = (v_in > SPIKE_SPEED_MS) & (v_out > SPIKE_SPEED_MS)
    log["spikes"] = int(df.spike.sum())
    df.loc[df.spike, ["lat", "lon"]] = np.nan          # repaired by interpolation later

    # 3. engine running (ENL or MOP), padded after shutdown
    eng = np.zeros(len(df), bool)
    for c in ("enl", "mop"):
        if c in df:
            eng |= df[c].fillna(0).to_numpy() > ENGINE_THRESHOLD
    t = df.t.to_numpy()
    # keep only sustained runs (short bursts = noise from brakes, vents, etc.)
    d = np.diff(np.r_[0, eng.astype(int), 0]); st, en = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    eng = np.zeros(len(df), bool)
    for a, b in zip(st, en):
        if t[b - 1] - t[a] >= ENGINE_MIN_RUN_S:
            eng[a:b] = True
    if eng.any():
        last_on = pd.Series(np.where(eng, t, np.nan)).ffill().to_numpy()
        eng |= (t - last_on) <= ENGINE_PAD_S
    df["engine"] = eng
    log["engine_s"] = int(eng.sum() * np.median(np.diff(t)))
    return df, log


def to_uniform_grid(df: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Resample to the logger's median interval; interpolate short gaps only."""
    t = df.t.to_numpy()
    dt = float(np.median(np.diff(t)))
    phase = pd.Series(t % dt).mode().iloc[0]            # align grid with most fixes
    start = t[0] - ((t[0] - phase) % dt)
    grid = np.arange(start, t[-1] + dt / 2, dt)
    full = df.set_index("t")
    full = full.reindex(full.index.union(grid))
    # distance (in s) to the nearest real fix: interpolate only inside short gaps
    real_t = df.t[df.lat.notna()].to_numpy()
    idx = np.clip(np.searchsorted(real_t, grid), 1, len(real_t) - 1)
    gap = real_t[idx] - real_t[idx - 1]
    inside = (grid >= real_t[idx - 1]) & (grid <= real_t[idx])
    num = full.select_dtypes("number").columns
    full[num] = full[num].interpolate(method="index", limit_area="inside")
    g = full.loc[grid].copy()
    g.loc[~(inside & (gap <= MAX_INTERP_GAP_S)), ["lat", "lon"]] = np.nan
    for c in ("spike", "engine", "valid"):
        if c in g:
            g[c] = g[c].astype("boolean").fillna(False).astype(bool)
    g["interpolated"] = ~np.isin(grid, real_t)
    return g.reset_index().rename(columns={"index": "t"}), dt


def kinematics(g: pd.DataFrame, dt: float) -> pd.DataFrame:
    """Local metric coordinates and Savitzky-Golay derivatives."""
    g = g.copy()
    lat0, lon0 = np.nanmean(g.lat), np.nanmean(g.lon)
    # local x/y for plotting (equirectangular about the flight centre)
    g["x_m"] = np.radians(g.lon - lon0) * R_EARTH * np.cos(np.radians(lat0))
    g["y_m"] = np.radians(g.lat - lat0) * R_EARTH

    # SG window: about 9 s, at least 5 samples (coarse logs need order 3)
    win = max(5, int(round(9 / dt)) | 1)
    order = 2 if win > 5 or dt <= 2 else 3
    ok = g.lat.notna().to_numpy()
    for c in ("vE", "vN", "aE", "aN", "climb_ms"):
        g[c] = np.nan
    # derivatives per contiguous block of valid samples
    blocks = np.split(np.arange(len(g)), np.flatnonzero(np.diff(ok.astype(int))) + 1)
    for b in blocks:
        if not ok[b[0]] or len(b) < win:
            continue
        lat, lon = np.radians(g.lat.to_numpy()[b]), np.radians(g.lon.to_numpy()[b])
        sg = lambda y, d: savgol_filter(y, win, order, deriv=d, delta=dt)
        # differentiate the angles, then scale locally: east metres per radian = R cos(lat)
        kE = R_EARTH * np.cos(lat)
        g.loc[b, "vE"], g.loc[b, "vN"] = kE * sg(lon, 1), R_EARTH * sg(lat, 1)
        g.loc[b, "aE"], g.loc[b, "aN"] = kE * sg(lon, 2), R_EARTH * sg(lat, 2)
        g.loc[b, "climb_ms"] = sg(g.alt_press_m.to_numpy(float)[b], 1)

    g["gs_ms"] = np.hypot(g.vE, g.vN)
    g["track_deg"] = np.degrees(np.arctan2(g.vE, g.vN)) % 360
    with np.errstate(divide="ignore", invalid="ignore"):
        # positive = clockwise (right turn), compass convention
        g["turn_rate_dps"] = np.degrees((g.vN * g.aE - g.vE * g.aN) / g.gs_ms ** 2)
    if "tas_kmh" in g:
        g["tas_ms"] = g.tas_kmh / 3.6
    if "gsp_kmh" in g:
        g["gsp_ms"] = g.gsp_kmh / 3.6
    return g


def flying_mask(g: pd.DataFrame, dt: float) -> np.ndarray:
    gs = pd.Series(g.gs_ms * 3.6).rolling(int(30 / dt) | 1, center=True, min_periods=1).median()
    fly = gs.to_numpy() > FLYING_GS_KMH
    if not fly.any():
        return fly
    i0, i1 = np.flatnonzero(fly)[[0, -1]]
    m = np.zeros(len(g), bool); m[i0:i1 + 1] = True
    return m


def attach_k_wind(g: pd.DataFrame, k: pd.DataFrame | None, tol_s: float = 60) -> pd.DataFrame:
    """Synchronise the flight computer's lower-rate wind records to the fix grid."""
    g = g.copy()
    if k is None or k.empty or "wind_speed_kmh" not in k:
        g["fc_wind_dir_deg"] = np.nan; g["fc_wind_ms"] = np.nan
        return g
    kk = (k[["t", "wind_dir_deg", "wind_speed_kmh"]].dropna().sort_values("t")
          .drop_duplicates("t", keep="last"))
    kk["t"] = kk.t.astype(float)
    m = pd.merge_asof(g[["t"]].astype({"t": float}), kk, on="t", direction="backward", tolerance=tol_s)
    g["fc_wind_dir_deg"] = m.wind_dir_deg.to_numpy()
    g["fc_wind_ms"] = (m.wind_speed_kmh / 3.6).to_numpy()
    return g


def process(fixes: pd.DataFrame, kdata: pd.DataFrame | None):
    df, log = clean(fixes)
    g, dt = to_uniform_grid(df)
    g = kinematics(g, dt)
    g["flying"] = flying_mask(g, dt)
    g = attach_k_wind(g, kdata)
    g["usable"] = g.flying & ~g.engine & g.gs_ms.notna()
    log.update(dt_s=dt, n_grid=len(g), n_interpolated=int(g.interpolated.sum()),
               pct_usable=round(100 * g.usable.mean(), 1))
    return g, log
