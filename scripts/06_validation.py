"""Step 6: robustness sweeps and validation against model wind.

A. Wind estimation on synthetic flights: error vs GPS noise, sampling interval,
   number of circles and airspeed variation.
B. Anomaly detection: detection rate vs fault size (injected into test flights).
C. Real thermals vs ECMWF IFS 0.25 deg analysed wind (Open-Meteo Historical
   Forecast API), interpolated to each thermal's time and altitude
   (data/external/model_wind_thermals.csv, see scripts/06a_fetch_model_wind.py).

Usage: python 06_validation.py <processed_dir> <clean_dir> <results_dir> <model_wind_csv>
"""
import ast
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anomaly import features, rules, mad_score, slow_score, event_recall, R_EARTH  # noqa: E402
from circling import segments, threshold_rule, pelt_rule, tidy  # noqa: E402
from preprocess import process, clean  # noqa: E402
from synth import simulate, downsample  # noqa: E402
from wind import estimate_thermal, to_vector  # noqa: E402

METHODS = "ABCD"


def consensus(g, dt, best):
    p1 = ast.literal_eval(best["v1 threshold"]); p3 = ast.literal_eval(best["v3 PELT"])
    return tidy(threshold_rule(g, dt, **p1) & pelt_rule(g, dt, **p3), dt)


def run_synth(seed, step, sigma, best):
    fixes, truth = simulate(seed, gps_sigma_m=sigma)
    g, _ = process(downsample(fixes, step), None)
    rows = [estimate_thermal(g.iloc[a:b], float(step)) for a, b in segments(consensus(g, float(step), best))]
    th = pd.DataFrame([r for r in rows if r])
    if th.empty:
        return th
    tE, tN = to_vector(truth["wind_ms"], truth["wind_from_deg"])
    for m in METHODS:
        if f"{m}_wE" in th:
            th[f"{m}_err"] = np.hypot(th[f"{m}_wE"] - tE, th[f"{m}_wN"] - tN)
    th["seed"], th["dt"], th["gps_sigma_m"] = seed, step, sigma
    return th


# ------------------------------------------------------------------ B helpers
def inject_one(d, typ, size, seed, n=8):
    """Inject n faults of one type and one size; returns (df, labels)."""
    rng = np.random.default_rng(seed)
    d = d.copy().reset_index(drop=True)
    for c in ("alt_press_m", "tas_kmh"):
        if c in d:
            d[c] = d[c].astype(float)
    lab = np.zeros(len(d), object); lab[:] = ""
    dt = float(np.median(np.diff(d.t)))
    starts = np.linspace(0.1, 0.9, n) * len(d)
    for s in starts.astype(int):
        if typ == "pos_spike":
            ang = rng.uniform(0, 2 * np.pi)
            d.loc[s, "lat"] += np.degrees(size * np.cos(ang) / R_EARTH)
            d.loc[s, "lon"] += np.degrees(size * np.sin(ang) / (R_EARTH * np.cos(np.radians(d.lat.iloc[s]))))
            lab[s] = typ
        elif typ == "alt_drift":
            L = int(120 / dt); idx = np.arange(s, s + L)
            d.loc[idx, "alt_press_m"] += rng.choice([-1, 1]) * size * np.linspace(0, 1, L)
            lab[idx] = typ
        elif typ == "tas_bias":
            L = int(120 / dt); idx = np.arange(s, s + L)
            d.loc[idx, "tas_kmh"] *= 1 + size / 100
            lab[idx] = typ
    d["alt_press_m"] = d.alt_press_m.round()
    return d, lab


def main(proc_dir, clean_dir, res_dir, model_csv):
    res = Path(res_dir); out = res / "step6"; out.mkdir(parents=True, exist_ok=True)
    best = pd.read_csv(res / "step3" / "best_params.csv", index_col=0).iloc[:, 0].to_dict()

    # ---------------------------------------------------------- A. wind sweeps
    runs = []
    for sigma in (0.5, 1.5, 3.0, 5.0):
        for seed in range(600, 610):
            runs.append(run_synth(seed, 1, sigma, best))
    for step in (1, 2, 4, 8):
        for seed in range(600, 610):
            if step == 1:
                continue                                   # already in the sigma=1.5 runs
            runs.append(run_synth(seed, step, 1.5, best))
    sw = pd.concat(runs, ignore_index=True); sw.to_csv(out / "synthetic_sweeps.csv", index=False)
    cols = [f"{m}_err" for m in METHODS]
    noise = sw[sw.dt == 1].groupby("gps_sigma_m")[cols].median().round(2)
    samp = sw[sw.gps_sigma_m == 1.5].groupby("dt")[cols].median().round(2)
    base = sw[(sw.gps_sigma_m == 1.5)].copy()
    base["circles"] = pd.cut(base.turn_deg / 360, [1, 2, 3, 5, 8, 50], right=False, labels=["1-2", "2-3", "3-5", "5-8", "8+"])
    circ = base.groupby("circles", observed=True)[cols].median().round(2)
    circ["n"] = base.groupby("circles", observed=True).size()
    base["tas_var"] = pd.cut(base.tas_std_kmh, [0, 3, 5, 7, 10, 30], labels=["<3", "3-5", "5-7", "7-10", ">10"])
    tasv = base.groupby("tas_var", observed=True)[cols].median().round(2)
    for nm, t in [("noise", noise), ("sampling", samp), ("circles", circ), ("airspeed_variation", tasv)]:
        t.to_csv(out / f"sweep_{nm}.csv")
        print(f"\nWIND ERROR (median, m/s) by {nm}\n{t.to_string()}")

    # ---------------------------------------------------------- B. fault-size sweep
    thr = pd.read_csv(res / "step5" / "thresholds.csv", index_col=0).iloc[:, 0]
    t_m2 = thr["M2 MAD per flight phase | budget"]; t_s = thr["S slow-fault detector | budget"]
    test_flights = sorted(p.stem for p in Path(clean_dir).glob("*.parquet"))[1::2]       # same split as step 5
    sizes = {"pos_spike": [10, 25, 50, 100, 200], "alt_drift": [10, 25, 50, 100, 200], "tas_bias": [3, 5, 10, 20, 30]}
    rows = []
    for name in test_flights:
        fixes = pd.read_parquet(Path(proc_dir) / "fixes" / f"{name}.parquet")
        grid = pd.read_parquet(Path(clean_dir) / f"{name}.parquet")
        circm = pd.read_parquet(res / "step3" / f"circling_{name}.parquet")["v4"].to_numpy()
        d0, _ = clean(fixes); d0 = d0[d0.lat.notna() & ~d0.engine]
        tu = grid.t[grid.usable]; d0 = d0[(d0.t >= tu.min()) & (d0.t <= tu.max())].reset_index(drop=True)
        dt = float(np.median(np.diff(d0.t)))
        ph = pd.merge_asof(d0[["t"]].astype(float), pd.DataFrame({"t": grid.t.astype(float), "c": circm}),
                           on="t", direction="nearest").c.fillna(False).to_numpy(bool)
        for typ, ss in sizes.items():
            if typ == "tas_bias" and not ("tas_kmh" in d0 and d0.tas_kmh.gt(20).mean() > 0.5):
                continue
            for k, size in enumerate(ss):
                d, lab = inject_one(d0, typ, size, seed=zlib.crc32(f"{name.split('_')[0]}|{typ}|{k}".encode()))   # stable across runs
                f = features(d)
                pred = rules(f) | (mad_score(f, dt=dt, phase=ph) >= t_m2) | (slow_score(f, dt=dt, phase=ph) >= t_s)
                rows.append({"flight": name, "fault": typ, "size": size,
                             "recall": event_recall(pred, lab, typ, 0.5 if typ != "pos_spike" else 0.0)})
    fs = pd.DataFrame(rows); fs.to_csv(out / "fault_size_sweep.csv", index=False)
    print("\nENSEMBLE DETECTION RATE BY FAULT SIZE\n", fs.groupby(["fault", "size"]).recall.mean().round(2).unstack(0).to_string())

    # ---------------------------------------------------------- C. model wind
    th = pd.read_csv(res / "step4" / "real_thermals.csv")
    mw = pd.read_csv(model_csv).set_index("i")
    th = th.join(mw); th["model_speed"] = np.hypot(th.model_wE, th.model_wN)
    th.to_csv(out / "real_thermals_with_model.csv", index=False)
    rows = []
    for m in list(METHODS) + ["FC"]:
        ok = th[f"{m}_wE"].notna()
        d = th[ok]
        vec = np.hypot(d[f"{m}_wE"] - d.model_wE, d[f"{m}_wN"] - d.model_wN)
        spd = np.hypot(d[f"{m}_wE"], d[f"{m}_wN"]) - d.model_speed
        rows.append({"source": m, "n": int(ok.sum()), "vec_diff_med": vec.median(), "vec_diff_p90": vec.quantile(0.9),
                     "speed_bias_med": spd.median(),
                     **{f"vec_diff_med_{day}": vec[d.date == day].median() for day in sorted(th.date.unique())}})
    mt = pd.DataFrame(rows).round(2); mt.to_csv(out / "real_vs_model.csv", index=False)
    print("\nREAL THERMALS VS ECMWF MODEL WIND\n", mt.to_string(index=False))


if __name__ == "__main__":
    main(*sys.argv[1:5])
