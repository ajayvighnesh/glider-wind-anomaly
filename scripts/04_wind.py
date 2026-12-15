"""Step 4: wind estimation per thermal.

1. Synthetic flights with known wind (full pipeline: cleaning -> circling v4 -> wind).
2. Real flights: compare with the flight computer's wind, between methods,
   and between gliders that thermalled close together.

Usage: python 04_wind.py <clean_dir> <step3_dir> <out_dir>
"""
import ast
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from circling import segments, threshold_rule, pelt_rule, tidy  # noqa: E402
from preprocess import process  # noqa: E402
from synth import simulate, downsample  # noqa: E402
from wind import estimate_thermal, to_vector  # noqa: E402

METHODS = ["A", "B", "C", "D"]
NAMES = {"A": "A ground-speed fit", "B": "B circle drift", "C": "C airspeed variance (Weinzierl)",
         "D": "D airspeed-aided fit"}
EXCLUDE = ["F13_"]               # ridge flight, no thermals


def consensus(g, dt, best):
    p1 = ast.literal_eval(best["v1 threshold"]); p3 = ast.literal_eval(best["v3 PELT"])
    return tidy(threshold_rule(g, dt, **p1) & pelt_rule(g, dt, **p3), dt)


def thermals(g, mask, dt):
    rows = [estimate_thermal(g.iloc[a:b], dt) for a, b in segments(mask)]
    return pd.DataFrame([r for r in rows if r])


def errors(df, ref_prefix, min_ref_speed=2.0):
    """Vector error, speed bias and direction error of each method against a reference."""
    rows = []
    for m in METHODS:
        if f"{m}_wE" not in df:
            continue
        ok = df[[f"{m}_wE", f"{ref_prefix}_wE"]].notna().all(axis=1)
        d = df[ok]
        vec = np.hypot(d[f"{m}_wE"] - d[f"{ref_prefix}_wE"], d[f"{m}_wN"] - d[f"{ref_prefix}_wN"])
        spd = d[f"{m}_speed"] - d[f"{ref_prefix}_speed"]
        strong = d[f"{ref_prefix}_speed"] >= min_ref_speed
        ang = ((d[f"{m}_from"] - d[f"{ref_prefix}_from"] + 180) % 360 - 180)[strong].abs()
        rows.append({"method": NAMES[m], "n": int(ok.sum()), "vec_err_med": vec.median(),
                     "vec_err_p90": vec.quantile(0.9), "speed_bias_med": spd.median(),
                     "dir_err_med_deg": ang.median(), "dir_err_p90_deg": ang.quantile(0.9)})
    return pd.DataFrame(rows).round(2)


def main(clean_dir, s3, out_dir):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    best = pd.read_csv(Path(s3) / "best_params.csv", index_col=0).iloc[:, 0].to_dict()

    # ---------------------------------------------------------- 1. synthetic
    syn = []
    for seed in range(300, 320):
        fixes, truth = simulate(seed)
        for step in (1, 2, 4):
            g, _ = process(downsample(fixes, step), None)
            th = thermals(g, consensus(g, float(step), best), float(step))
            if th.empty:
                continue
            th["seed"], th["dt"] = seed, step
            th["TRUE_speed"], th["TRUE_from"] = truth["wind_ms"], truth["wind_from_deg"]
            th["TRUE_wE"], th["TRUE_wN"] = to_vector(truth["wind_ms"], truth["wind_from_deg"])
            syn.append(th)
    syn = pd.concat(syn, ignore_index=True)
    syn.to_csv(out / "synthetic_thermals.csv", index=False)
    syn_err = pd.concat([errors(syn[syn.dt == s], "TRUE").assign(dt=s) for s in (1, 2, 4)])
    syn_err.to_csv(out / "synthetic_errors.csv", index=False)
    print("SYNTHETIC (truth known)\n", syn_err.to_string(index=False))

    # ---------------------------------------------------------- 2. real flights
    real = []
    for p in sorted(Path(clean_dir).glob("*.parquet")):
        if any(x in p.stem for x in EXCLUDE):
            continue
        g = pd.read_parquet(p); dt = float(np.median(np.diff(g.t)))
        mask = pd.read_parquet(Path(s3) / f"circling_{p.stem}.parquet")["v4"].to_numpy()
        th = thermals(g, mask, dt)
        th.insert(0, "flight", p.stem); th.insert(1, "date", p.stem.split("_")[1]); th["dt"] = dt
        real.append(th)
    real = pd.concat(real, ignore_index=True)
    real.to_csv(out / "real_thermals.csv", index=False)
    fc = real[real.FC_wE.notna()]
    fc_err = errors(fc, "FC")
    fc_err.to_csv(out / "real_vs_flight_computer.csv", index=False)
    print(f"\nREAL: {len(real)} thermals with >= 360 deg of turn, {len(fc)} with flight-computer wind")
    print(fc_err.to_string(index=False))

    # method agreement (all real thermals): each method vs D where available, else vs A
    agree = errors(real[real.D_wE.notna()].assign(**{f"REF_{k}": real[f"D_{k}"] for k in ["wE", "wN", "speed", "from"]}), "REF")
    agree.to_csv(out / "real_vs_methodD.csv", index=False)

    # ---------------------------------------------------------- 3. glider pairs
    R = 6371000.0
    pairs = []
    for date, d in real.groupby("date"):
        d = d.reset_index(drop=True)
        for i in range(len(d)):
            for j in range(i + 1, len(d)):
                a, b = d.iloc[i], d.iloc[j]
                if a.flight == b.flight or abs(a.t_mid - b.t_mid) > 900 or abs(a.alt_m - b.alt_m) > 500:
                    continue
                dist = R * np.hypot(np.radians(a.lat - b.lat), np.radians(a.lon - b.lon) * np.cos(np.radians(a.lat)))
                if dist > 20000:
                    continue
                row = {"date": date, "dist_km": dist / 1000, "dt_min": abs(a.t_mid - b.t_mid) / 60}
                for m in METHODS + ["FC"]:
                    if pd.notna(a.get(f"{m}_wE")) and pd.notna(b.get(f"{m}_wE")):
                        row[f"{m}_diff"] = np.hypot(a[f"{m}_wE"] - b[f"{m}_wE"], a[f"{m}_wN"] - b[f"{m}_wN"])
                pairs.append(row)
    pairs = pd.DataFrame(pairs)
    pairs.to_csv(out / "glider_pairs.csv", index=False)
    print(f"\nGLIDER PAIRS: {len(pairs)} thermal pairs (< 20 km, < 15 min, < 500 m apart)")
    print(pairs[[c for c in pairs if c.endswith('_diff')]].describe().loc[["count", "50%", "90%"] if False else ["count", "50%"]].round(2).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:4])
