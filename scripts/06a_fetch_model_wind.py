"""Download model wind for every thermal (needs internet access to Open-Meteo).

Source: Open-Meteo Historical Forecast API, model ECMWF IFS 0.25 deg, pressure
levels 850/700/600/500 hPa (wind speed, direction, geopotential height).
Open-Meteo's ERA5 archive has no pressure-level wind, so this archive is used.

For each thermal the wind is interpolated linearly in height (geopotential
height of the levels; clamped below 850 hPa / above 500 hPa) and in time
(between the two neighbouring hours), in u/v components.

In the project run this was executed in a browser (the build machine had no
access to open-meteo.com); this script gives the same result.

Usage: python 06a_fetch_model_wind.py results/step4/real_thermals.csv data/external/model_wind_thermals.csv
"""
import json
import sys
import urllib.request

import numpy as np
import pandas as pd

LEVELS = [850, 700, 600, 500]
VARS = [f"{v}_{l}hPa" for l in LEVELS for v in ("wind_speed", "wind_direction", "geopotential_height")]
URL = ("https://historical-forecast-api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
       "&start_date={d}&end_date={d}&hourly={v}&wind_speed_unit=ms&timezone=UTC&models=ecmwf_ifs025")


def uv_at(row, alt):
    lev = []
    for l in LEVELS:
        s, dr, z = row[f"wind_speed_{l}hPa"], np.radians(row[f"wind_direction_{l}hPa"]), row[f"geopotential_height_{l}hPa"]
        lev.append((z, -s * np.sin(dr), -s * np.cos(dr)))
    if alt <= lev[0][0]:
        return lev[0][1], lev[0][2], "below"
    if alt >= lev[-1][0]:
        return lev[-1][1], lev[-1][2], "above"
    for a, b in zip(lev[:-1], lev[1:]):
        if alt <= b[0]:
            f = (alt - a[0]) / (b[0] - a[0])
            return a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2]), "in"


def main(thermals_csv, out_csv):
    th = pd.read_csv(thermals_csv)
    th["glat"] = (th.lat / 0.25).round() * 0.25
    th["glon"] = (th.lon / 0.25).round() * 0.25 + 0.0
    data = {}
    for date, d in th.groupby("date"):
        cells = d[["glat", "glon"]].drop_duplicates().to_numpy()
        url = URL.format(lat=",".join(f"{x:g}" for x in cells[:, 0]), lon=",".join(f"{x:g}" for x in cells[:, 1]),
                         d=date, v=",".join(VARS))
        js = json.load(urllib.request.urlopen(url, timeout=60))
        js = js if isinstance(js, list) else [js]
        for (la, lo), loc in zip(cells, js):
            data[(date, la, lo)] = pd.DataFrame(loc["hourly"])
    rows = []
    for i, r in th.iterrows():
        hrs = data[(r.date, r.glat, r.glon)]
        h = int(r.t_mid // 3600); f = r.t_mid / 3600 - h
        p = uv_at(hrs.iloc[h], r.alt_m); q = uv_at(hrs.iloc[min(h + 1, 23)], r.alt_m)
        rows.append({"i": i, "model_wE": round(p[0] + f * (q[0] - p[0]), 2),
                     "model_wN": round(p[1] + f * (q[1] - p[1]), 2), "height_flag": p[2]})
    pd.DataFrame(rows).to_csv(out_csv, index=False)


if __name__ == "__main__":
    main(*sys.argv[1:3])
