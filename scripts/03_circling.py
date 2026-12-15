"""Step 3: circling detection. Tune on synthetic flights, test on held-out
synthetic flights, then apply to the real flights.

Usage: python 03_circling.py <clean_dir> <out_dir>
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from circling import (threshold_rule, window_rule, pelt_rule, sample_scores,  # noqa: E402
                      event_scores, iou, segments, tidy)


def consensus_rule(d, dt, p1=None, p3=None):
    """v4: circling only where v1 and v3 agree (conservative segments for wind fits)."""
    return tidy(threshold_rule(d, dt, **(p1 or {})) & pelt_rule(d, dt, **(p3 or {})), dt)
from preprocess import process  # noqa: E402
from synth import simulate, downsample  # noqa: E402

GRIDS = {
    "v1 threshold": (threshold_rule, {"thr_dps": [2, 3, 4, 5, 6, 8], "win_s": [15, 25, 35]}),
    "v2 window (Weinzierl)": (window_rule, {"half_s": [10, 12, 15, 20, 25], "min_turn_deg": [60, 90, 120, 150, 180]}),
    "v3 PELT": (pelt_rule, {"beta": [20, 40, 80, 160, 320, 640], "label_dps": [2, 3, 4, 5]}),
}
STEPS = [1, 2, 4]     # sampling intervals (s)


def synth_set(seeds):
    out = []
    for s in seeds:
        fixes, truth = simulate(s)
        for step in STEPS:
            g, _ = process(downsample(fixes, step), None)
            lab = pd.Series(truth["circling"], index=truth["t"]).reindex(g.t.round().astype(int)).fillna(False).to_numpy(bool)
            out.append((s, step, g, lab))
    return out


def score(fn, params, data):
    rows = []
    for s, step, g, lab in data:
        pred = fn(g, float(step), **params)
        rows.append({"seed": s, "dt": step, **sample_scores(pred, lab), **event_scores(pred, lab, step)})
    return pd.DataFrame(rows)


def main(clean_dir, out_dir):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    train, test = synth_set(range(100, 110)), synth_set(range(200, 210))

    # ---- tune on train (objective: mean of sample F1 and event F1, all sampling rates)
    best, tuning = {}, []
    for name, (fn, grid) in GRIDS.items():
        for vals in itertools.product(*grid.values()):
            p = dict(zip(grid.keys(), vals))
            r = score(fn, p, train)
            ev_f1 = 2 * r.event_recall * r.event_precision / (r.event_recall + r.event_precision).clip(lower=1e-9)
            obj = float((r.f1 + ev_f1).mean() / 2)
            tuning.append({"method": name, **p, "objective": round(obj, 4)})
            if obj > best.get(name, (None, -1))[1]:
                best[name] = (p, obj)
    pd.DataFrame(tuning).to_csv(out / "tuning.csv", index=False)
    GRIDS["v4 consensus (v1 and v3)"] = (consensus_rule, {})
    best["v4 consensus (v1 and v3)"] = ({"p1": best["v1 threshold"][0], "p3": best["v3 PELT"][0]}, None)

    # ---- test on held-out synthetic flights
    res = []
    for name, (fn, _) in GRIDS.items():
        r = score(fn, best[name][0], test); r.insert(0, "method", name); res.append(r)
    res = pd.concat(res)
    summ = (res.groupby(["method", "dt"])[["precision", "recall", "f1", "event_recall", "event_precision",
                                           "start_err_med_s", "end_err_med_s"]].mean().round(3))
    summ.to_csv(out / "synthetic_test.csv")
    print("Best parameters:", {k: v[0] for k, v in best.items()})
    print(summ.to_string())

    # ---- real flights
    rows, masks = [], {}
    for p in sorted(Path(clean_dir).glob("*.parquet")):
        g = pd.read_parquet(p); dt = float(np.median(np.diff(g.t)))
        ms = {name: fn(g, dt, **best[name][0]) for name, (fn, _) in GRIDS.items()}
        masks[p.stem] = ms
        u = g.usable.sum()
        row = {"flight": p.stem, "dt": dt}
        for name, m in ms.items():
            row[f"{name.split()[0]}_thermals"] = len(segments(m))
            row[f"{name.split()[0]}_pct"] = round(100 * m.sum() / u, 1)
        names = list(ms)
        row["iou_v1_v2"] = round(iou(ms[names[0]], ms[names[1]]), 3)
        row["iou_v1_v4"] = round(iou(ms[names[0]], ms[names[3]]), 3)
        row["iou_v1_v3"] = round(iou(ms[names[0]], ms[names[2]]), 3)
        row["iou_v2_v3"] = round(iou(ms[names[1]], ms[names[2]]), 3)
        # sampling-rate robustness: re-detect on 2 s / 4 s copies of 1 s flights
        if dt == 1.0:
            for step in (2, 4):
                gs = g.iloc[::step].reset_index(drop=True)
                for name, (fn, _) in GRIDS.items():
                    m2 = fn(gs, float(step), **best[name][0])
                    ref = ms[name][::step]
                    row[f"{name.split()[0]}_f1_vs1s_{step}s"] = round(sample_scores(m2, ref)["f1"], 3)
        rows.append(row)
        pd.DataFrame({k.split()[0]: v for k, v in ms.items()} | {"t": g.t}).to_parquet(out / f"circling_{p.stem}.parquet")
    real = pd.DataFrame(rows); real.to_csv(out / "real_flights.csv", index=False)
    print(real.to_string(index=False))
    pd.Series({k: str(v[0]) for k, v in best.items()}).to_csv(out / "best_params.csv")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
