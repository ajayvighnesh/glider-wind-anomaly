"""Step 5: anomaly detection with injected faults.

Train/test split by flight: thresholds are tuned on the training flights and
reported on the test flights. Scores follow Kim et al. (2022): point-wise F1,
event recall with and without the point-adjust shortcut, and a random baseline.

Usage: python 05_anomaly.py <processed_dir> <clean_dir> <step3_dir> <out_dir>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from anomaly import (FAULTS, inject, features, rules, mad_score, iforest_score,  # noqa: E402
                     point_scores, event_recall, slow_score, alarm_events)

ALARM_BUDGET = 2.0      # false alarms per flight hour allowed on fault-free data
from preprocess import clean  # noqa: E402


def flying_fixes(fixes, grid):
    """Cleaned fixes inside the usable (airborne, engine-off) part of the flight."""
    d, _ = clean(fixes)
    d = d[d.lat.notna() & ~d.engine].reset_index(drop=True)
    tu = grid.t[grid.usable].to_numpy()
    return d[(d.t >= tu.min()) & (d.t <= tu.max())].reset_index(drop=True)


def phase_for(d, grid, circ):
    m = pd.merge_asof(d[["t"]].astype(float), pd.DataFrame({"t": grid.t.astype(float), "c": circ}),
                      on="t", direction="nearest")
    return m.c.fillna(False).to_numpy(bool)


def best_threshold(scores, labels, q=np.linspace(0.80, 0.9995, 200)):
    thr = np.quantile(scores, q); f1 = [point_scores(scores >= t, labels)[2] for t in thr]
    return float(thr[int(np.argmax(f1))])


def events_per_hour(pred, t):
    return alarm_events(pred, t) / ((t[-1] - t[0]) / 3600)


def budget_threshold(xs, key, budget=ALARM_BUDGET):
    """Lowest threshold whose mean alarm rate on fault-free training flights is within budget."""
    allsc = np.concatenate([x["sc0"][key] for x in xs])
    for q in np.r_[np.linspace(0.90, 0.999, 100), np.linspace(0.999, 0.99999, 100)]:
        thr = np.quantile(allsc, q)
        if np.mean([events_per_hour(x["sc0"][key] >= thr, x["t0"]) for x in xs]) <= budget:
            return float(thr)
    return float(allsc.max())


def main(proc_dir, clean_dir, s3, out_dir):
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    flights = sorted(p.stem for p in Path(clean_dir).glob("*.parquet"))
    data = []
    for i, name in enumerate(flights):
        fixes = pd.read_parquet(Path(proc_dir) / "fixes" / f"{name}.parquet")
        grid = pd.read_parquet(Path(clean_dir) / f"{name}.parquet")
        circ = pd.read_parquet(Path(s3) / f"circling_{name}.parquet")["v4"].to_numpy()
        d0 = flying_fixes(fixes, grid)
        d, table = inject(d0, seed=500 + i)
        dt = float(np.median(np.diff(d.t)))
        f = features(d); f0 = features(d0)
        ph, ph0 = phase_for(d, grid, circ), phase_for(d0, grid, circ)
        lab = d.fault.to_numpy()
        sc = {"R rules": rules(f).astype(float),
              "M rolling median + MAD": mad_score(f, dt=dt),
              "M2 MAD per flight phase": mad_score(f, dt=dt, phase=ph),
              "I Isolation Forest": iforest_score(f, seed=i),
              "S slow-fault detector": slow_score(f, dt=dt, phase=ph),
              "random baseline": np.random.default_rng(i).random(len(d))}
        sc0 = {"R rules": rules(f0).astype(float), "M rolling median + MAD": mad_score(f0, dt=dt),
               "M2 MAD per flight phase": mad_score(f0, dt=dt, phase=ph0), "I Isolation Forest": iforest_score(f0, seed=i),
               "S slow-fault detector": slow_score(f0, dt=dt, phase=ph0),
               "random baseline": np.random.default_rng(i).random(len(d0))}
        data.append({"name": name, "split": "train" if i % 2 == 0 else "test", "dt": dt, "d": d, "lab": lab, "f0": f0,
                     "sc": sc, "sc0": sc0, "t0": d0.t.to_numpy(float), "n_faults": len(table)})
        print(f"{name}: {len(d)} fixes, {len(table)} injected faults ({100 * np.mean(lab != ''):.1f}% of fixes)")

    methods = list(data[0]["sc"])
    train = [x for x in data if x["split"] == "train"]; test = [x for x in data if x["split"] == "test"]
    # two ways to set each threshold on the TRAINING flights:
    #   f1     - best pooled point-wise F1 on the faulty flights
    #   budget - at most ALARM_BUDGET alarms per hour on the same flights without faults
    thr = {}
    for m in methods:
        if m == "R rules":
            thr[(m, "fixed")] = 0.5; continue
        thr[(m, "f1")] = best_threshold(np.concatenate([x["sc"][m] for x in train]),
                                        np.concatenate([x["lab"] != "" for x in train]))
        thr[(m, "budget")] = budget_threshold(train, m)

    # ensemble: rules OR phase-aware MAD OR slow-fault detector, budget thresholds
    for x in data:
        for key in ("sc", "sc0"):
            x[key]["E ensemble (R + M2 + S)"] = (
                (x[key]["R rules"] >= 0.5) | (x[key]["M2 MAD per flight phase"] >= thr[("M2 MAD per flight phase", "budget")])
                | (x[key]["S slow-fault detector"] >= thr[("S slow-fault detector", "budget")])).astype(float)
    thr[("E ensemble (R + M2 + S)", "fixed")] = 0.5
    pd.Series({f"{k[0]} | {k[1]}": v for k, v in thr.items()}).to_csv(out / "thresholds.csv")

    rows, ev_rows = [], []
    lab = np.concatenate([x["lab"] for x in test])
    for (m, mode), th in thr.items():
        pred = np.concatenate([x["sc"][m] >= th for x in test])
        p, r, f1 = point_scores(pred, lab != "")
        fa = np.mean([events_per_hour(x["sc0"][m] >= th, x["t0"]) for x in test])
        rows.append({"method": m, "threshold": mode, "precision": p, "recall": r, "f1": f1,
                     "false_alarms_per_hour": fa})
        for typ in FAULTS:
            ev_rows.append({"method": m, "threshold": mode, "fault": typ,
                            "recall_any_point": event_recall(pred, lab, typ, 0.0),
                            "recall_half_of_fault": event_recall(pred, lab, typ, 0.5)})
    res = pd.DataFrame(rows).round(3); ev = pd.DataFrame(ev_rows).round(2)
    res.to_csv(out / "test_scores.csv", index=False); ev.to_csv(out / "test_event_recall.csv", index=False)
    print("\nTEST FLIGHTS\n", res.to_string(index=False))
    ev["col"] = ev.method.str.split().str[0] + "|" + ev.threshold
    print("\nEVENT RECALL, at least half of each fault flagged\n",
          ev.pivot(index="fault", columns="col", values="recall_half_of_fault").to_string())
    print("\nEVENT RECALL, any point flagged (point-adjust)\n",
          ev.pivot(index="fault", columns="col", values="recall_any_point").to_string())
    thr_use = {"R rules": 0.5, "E ensemble (R + M2 + S)": 0.5}

    # per sampling interval (test + train, point-wise F1 of the best combined detector)
    per = []
    for x in data:
        for m, th in thr_use.items():
            pred = x["sc"][m] >= th
            per.append({"flight": x["name"], "split": x["split"], "dt": x["dt"], "method": m,
                        "f1": point_scores(pred, x["lab"] != "")[2],
                        "false_alarms_per_hour": events_per_hour(x["sc0"][m] >= th, x["t0"]),
                        **{f"{typ}_recall": event_recall(pred, x["lab"], typ, 0.5) for typ in FAULTS}})
    pd.DataFrame(per).round(3).to_csv(out / "per_flight.csv", index=False)
    # natural anomalies: what the rules flag in the original flights (no injected faults)
    nat = []
    for x in data:
        f0 = x["f0"]; t0 = x["t0"]
        checks = {"gap in fixes": f0.gap_ratio > 3, "impossible speed": f0.step_speed > 120,
                  "position jump": f0.pos_jerk > 40, "altitude jump": f0.alt_jerk > 25,
                  "impossible vertical speed": f0.vz_press.abs() > 30,
                  "baro stuck, GPS moving": f0.alt_frozen_while_gps_moves >= 10, "airspeed stuck": f0.tas_frozen_s >= 5}
        nat.append({"flight": x["name"], "hours": round((t0[-1] - t0[0]) / 3600, 2),
                    **{k: alarm_events(v.to_numpy(), t0) for k, v in checks.items()}})
    nat = pd.DataFrame(nat); nat.to_csv(out / "natural_anomalies.csv", index=False)
    print("\nNATURAL ANOMALIES (rules on the original flights)\n", nat.drop(columns="flight").sum().to_string())

    # save one test flight for plotting
    x = test[0]
    pd.DataFrame({"t": x["d"].t, "alt_press_m": x["d"].alt_press_m, "alt_gps_m": x["d"].alt_gps_m,
                  "tas_kmh": x["d"].get("tas_kmh", np.nan), "fault": x["lab"],
                  "pred_rules": x["sc"]["R rules"] >= 0.5,
                  "pred_ensemble": x["sc"]["E ensemble (R + M2 + S)"] >= 0.5,
                  "m2": x["sc"]["M2 MAD per flight phase"], "s": x["sc"]["S slow-fault detector"]}
                 ).to_parquet(out / f"example_{x['name']}.parquet")


if __name__ == "__main__":
    main(*sys.argv[1:5])
