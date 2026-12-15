"""Step 1: parse every IGC file and build a data-quality table.

Usage: python 01_inspect.py <raw_dir> <out_dir>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from igc_parser import parse_igc  # noqa: E402

R_EARTH = 6371000.0


def step_speed(df):
    lat, lon = np.radians(df.lat.to_numpy()), np.radians(df.lon.to_numpy())
    dlat, dlon = np.diff(lat), np.diff(lon)
    a = np.sin(dlat / 2) ** 2 + np.cos(lat[:-1]) * np.cos(lat[1:]) * np.sin(dlon / 2) ** 2
    d = 2 * R_EARTH * np.arcsin(np.sqrt(a))
    dt = np.diff(df.t.to_numpy()).astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return d / dt, dt


def inspect(path):
    f = parse_igc(path)
    df = f.fixes
    v, dt = step_speed(df)
    dt_med = float(np.median(dt))
    alt_diff = (df.alt_gps_m - df.alt_press_m).to_numpy(float)
    hrs = (df.t.iloc[-1] - df.t.iloc[0]) / 3600
    slope = np.polyfit((df.t - df.t.iloc[0]) / 3600, alt_diff, 1)[0] if len(df) > 10 else np.nan

    row = {
        "flight": f.name,
        "date": f.header.get("DTE", "")[:6],
        "glider": f.header.get("GTY", ""),
        "logger": f.header.get("FTY", ""),
        "n_fixes": len(df),
        "duration_h": round(hrs, 2),
        "dt_median_s": dt_med,
        "pct_dt_irregular": round(100 * np.mean(dt != dt_med), 2),
        "n_gaps_gt10s": int(np.sum(dt > 10)),
        "max_gap_s": float(dt.max()),
        "n_dup_or_back": int(np.sum(dt <= 0)),
        "pct_invalid_fix": round(100 * (~df.valid).mean(), 2),
        "n_speed_spikes": int(np.sum(v[np.isfinite(v)] > 120)),   # > 432 km/h
        "gps_minus_press_med_m": round(float(np.nanmedian(alt_diff)), 1),
        "gps_press_drift_m_per_h": round(float(slope), 1),
        "has_tas": "tas_kmh" in df and df.tas_kmh.gt(0).mean() > 0.5,
        "has_enl": "enl" in df,
        "engine_min": round(float(((df.get("enl", pd.Series(0)) > 500) | (df.get("mop", pd.Series(0)) > 500)).sum()
                                  * dt_med / 60), 1),
        "k_wind_n": len(f.kdata) if "wind_speed_kmh" in f.kdata else 0,
        "k_wind_med_kmh": round(float(f.kdata.wind_speed_kmh.median()), 1) if "wind_speed_kmh" in f.kdata else np.nan,
        "channels": ",".join(f.b_fields),
        "notes": "; ".join(f.notes),
    }
    return f, row


def main(raw_dir, out_dir):
    out = Path(out_dir); (out / "fixes").mkdir(parents=True, exist_ok=True); (out / "kwind").mkdir(exist_ok=True)
    rows = []
    for p in sorted(Path(raw_dir).glob("*.igc")):
        f, row = inspect(p)
        f.fixes.to_parquet(out / "fixes" / f"{f.name}.parquet", index=False)
        if not f.kdata.empty:
            f.kdata.to_parquet(out / "kwind" / f"{f.name}.parquet", index=False)
        rows.append(row)
    tab = pd.DataFrame(rows)
    tab.to_csv(out / "data_quality.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(tab.drop(columns=["channels", "logger"]).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
