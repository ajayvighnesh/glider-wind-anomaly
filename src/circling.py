"""Circling (thermalling) detection: three versions and evaluation helpers.

v1  threshold rule    rolling median |turn rate| above a threshold
v2  window rule       adapted from Weinzierl et al. (2016): consistent turn
                      direction and > 180 deg of turn on each side of the centre
v3  PELT              optimal change points in the signed turn rate
                      (Killick et al., 2012), segments labelled by mean turn rate
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_CIRCLING_S = 30      # shorter segments are not thermals (course changes, S-turns)
MERGE_GAP_S = 10         # gaps shorter than this inside a thermal are bridged


# ------------------------------------------------------------------ helpers
def segments(mask: np.ndarray) -> list[tuple[int, int]]:
    """Boolean mask -> list of (start, end) index pairs, end exclusive."""
    d = np.diff(np.r_[0, mask.astype(np.int8), 0])
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def tidy(mask: np.ndarray, dt: float, min_s=MIN_CIRCLING_S, gap_s=MERGE_GAP_S) -> np.ndarray:
    """Bridge short gaps, then drop short segments."""
    m = mask.copy()
    for a, b in segments(~m):
        if a > 0 and b < len(m) and (b - a) * dt <= gap_s:
            m[a:b] = True
    for a, b in segments(m):
        if (b - a) * dt < min_s:
            m[a:b] = False
    return m


def _turn(d: pd.DataFrame) -> np.ndarray:
    return d.turn_rate_dps.clip(-60, 60).fillna(0).to_numpy()


# ------------------------------------------------------------------ v1
def threshold_rule(d, dt, thr_dps=8.0, win_s=25):
    w = max(3, int(round(win_s / dt)) | 1)
    r = pd.Series(np.abs(_turn(d))).rolling(w, center=True, min_periods=w // 2 + 1).median()
    return tidy((r > thr_dps).to_numpy() & d.usable.to_numpy(), dt)


# ------------------------------------------------------------------ v2
def window_rule(d, dt, half_s=15, min_turn_deg=180, same_sign=0.9, need_climb=False):
    """Adapted from Weinzierl et al. (2016).

    Storks were logged at 1 Hz with 19-fix windows; gliders turn more slowly
    (about 13 deg/s, ~28 s per circle), so the half-window is set in seconds
    (15 s each side), long enough to contain 180 deg of turn.
    """
    h = max(2, int(round(half_s / dt)))
    da = _turn(d) * dt                                  # turn angle per step (deg)
    c = np.r_[0, np.cumsum(da)]
    sgn = np.r_[0, np.cumsum(np.sign(da))]
    n = len(da)
    i = np.arange(n)
    lo, hi = np.clip(i - h, 0, n), np.clip(i + h + 1, 0, n)
    before, after = c[i] - c[lo], c[hi] - c[i + 1]
    frac = np.abs(sgn[hi] - sgn[lo]) / np.maximum(hi - lo, 1)    # share of steps turning the same way
    ok = ((np.abs(before) > min_turn_deg) & (np.abs(after) > min_turn_deg)
          & (np.sign(before) == np.sign(after)) & (frac >= 2 * same_sign - 1))
    if need_climb:
        cl = pd.Series(d.climb_ms.fillna(0)).rolling(2 * h + 1, center=True, min_periods=1).mean()
        ok &= cl.to_numpy() > 0
    # a centre that passes marks its whole window as circling
    m = np.zeros(n, bool)
    for a, b in segments(ok):
        m[max(0, a - h):min(n, b + h)] = True
    return tidy(m & d.usable.to_numpy(), dt)


# ------------------------------------------------------------------ v3
def pelt_l2(x: np.ndarray, pen: float, min_size: int = 2) -> np.ndarray:
    """PELT with a squared-error (piecewise-constant mean) cost.

    Returns change-point indices (end-exclusive segment ends, last = len(x)).
    Vectorised over the candidate set; pruning keeps that set small.
    """
    n = len(x)
    s1, s2 = np.r_[0, np.cumsum(x)], np.r_[0, np.cumsum(x * x)]

    def cost(a, b):   # a: array of starts, b: scalar end
        m = b - a
        return s2[b] - s2[a] - (s1[b] - s1[a]) ** 2 / m

    F = np.full(n + 1, np.inf); F[0] = -pen
    last = np.zeros(n + 1, int)
    cand = np.array([0])
    for t in range(min_size, n + 1):
        ok = cand[t - cand >= min_size]
        if ok.size == 0:
            continue
        vals = F[ok] + cost(ok, t) + pen
        j = np.argmin(vals); F[t] = vals[j]; last[t] = ok[j]
        # prune: keep candidates that could still be optimal
        keep = (F[cand] + np.where(t - cand >= min_size, cost(cand, t), 0)) <= F[t] + 1e-9
        cand = np.r_[cand[keep | (t - cand < min_size)], t - min_size + 1]
    cps, t = [], n
    while t > 0:
        cps.append(t); t = last[t]
    return np.array(sorted(cps))


def noise_var(x: np.ndarray) -> float:
    """Robust noise variance from first differences (MAD)."""
    dx = np.diff(x)
    return float((1.4826 * np.median(np.abs(dx - np.median(dx)))) ** 2 / 2)


def pelt_rule(d, dt, beta=40.0, min_seg_s=10, label_dps=6.0, smooth_s=5):
    """Change points in the (lightly smoothed) signed turn rate; a segment is
    circling if its mean |turn rate| is at least `label_dps`."""
    x = pd.Series(_turn(d)).rolling(max(1, int(round(smooth_s / dt))), center=True, min_periods=1).mean().to_numpy()
    pen = beta * max(noise_var(x), 1e-3) * np.log(len(x))
    cps = pelt_l2(x, pen, min_size=max(2, int(round(min_seg_s / dt))))
    m = np.zeros(len(x), bool); a = 0
    for b in cps:
        if abs(x[a:b].mean()) >= label_dps:
            m[a:b] = True
        a = b
    return tidy(m & d.usable.to_numpy(), dt)


METHODS = {"v1 threshold": threshold_rule, "v2 window (Weinzierl)": window_rule, "v3 PELT": pelt_rule}


# ------------------------------------------------------------------ evaluation
def sample_scores(pred: np.ndarray, true: np.ndarray) -> dict:
    tp = np.sum(pred & true); fp = np.sum(pred & ~true); fn = np.sum(~pred & true)
    p = tp / max(tp + fp, 1); r = tp / max(tp + fn, 1)
    return {"precision": p, "recall": r, "f1": 2 * p * r / max(p + r, 1e-12)}


def event_scores(pred: np.ndarray, true: np.ndarray, dt: float, iou_min=0.5) -> dict:
    """A true thermal counts as found if one predicted segment overlaps it with IoU >= iou_min."""
    ps, ts = segments(pred), segments(true)
    found, start_err, end_err, used = 0, [], [], set()
    for a, b in ts:
        best, bj = 0, None
        for j, (c, e) in enumerate(ps):
            inter = max(0, min(b, e) - max(a, c))
            if inter:
                iou = inter / (max(b, e) - min(a, c))
                if iou > best:
                    best, bj = iou, j
        if best >= iou_min:
            found += 1; used.add(bj)
            start_err.append((ps[bj][0] - a) * dt); end_err.append((ps[bj][1] - b) * dt)
    return {"events_true": len(ts), "events_pred": len(ps), "event_recall": found / max(len(ts), 1),
            "event_precision": len(used) / max(len(ps), 1),
            "start_err_med_s": float(np.median(np.abs(start_err))) if start_err else np.nan,
            "end_err_med_s": float(np.median(np.abs(end_err))) if end_err else np.nan}


def iou(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.sum(a & b) / max(np.sum(a | b), 1))
