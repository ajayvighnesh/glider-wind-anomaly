"""Parse IGC flight logs, including LXNAV/Naviter extension fields.

B records (fixes) and K records (lower-rate data, e.g. flight-computer wind)
are decoded using the byte positions declared in the I and J header records.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

# Scaling of known extension codes -> (column name, divisor, unit)
B_EXT = {
    "FXA": ("fix_accuracy_m", 1, "m"),
    "SIU": ("satellites", 1, "-"),
    "ENL": ("enl", 1, "0-999"),          # engine noise level
    "MOP": ("mop", 1, "0-999"),          # means of propulsion sensor
    "TAS": ("tas_kmh", 100, "km/h"),     # true airspeed
    "GSP": ("gsp_kmh", 100, "km/h"),     # ground speed (logger)
    "TRT": ("trt_deg", 1, "deg"),        # true track
    "VAT": ("vario_ms", 100, "m/s"),     # total-energy vario
    "VXA": ("vxa_m", 1, "m"),            # vertical fix accuracy
    "OAT": ("oat_c", 10, "degC"),        # outside air temperature
    "NET": ("netto_ms", 100, "m/s"),     # netto vario
    "ACZ": ("acz_g", 100, "g"),          # vertical acceleration
}
K_EXT = {"WDI": "wind_dir_deg", "WSP": "wind_speed_kmh", "WVE": "wind_raw"}


@dataclass
class Flight:
    name: str
    header: dict
    b_fields: list
    k_fields: list
    fixes: pd.DataFrame
    kdata: pd.DataFrame
    notes: list = field(default_factory=list)


def _ext_spec(line: str):
    """'I133638FXA3940SIU...' -> list of (start, end, code), 1-based inclusive."""
    n = int(line[1:3])
    body = line[3:]
    return [(int(body[i:i + 2]), int(body[i + 2:i + 4]), body[i + 4:i + 7])
            for i in range(0, 7 * n, 7)]


def _latlon(s: str, deg_len: int) -> float:
    deg = int(s[:deg_len]); mins = int(s[deg_len:deg_len + 5]) / 1000.0
    v = deg + mins / 60.0
    return -v if s[-1] in "SW" else v


def _secs(hhmmss: str) -> int:
    return int(hhmmss[:2]) * 3600 + int(hhmmss[2:4]) * 60 + int(hhmmss[4:6])


def _num(s: str):
    s = s.strip()
    try:
        return int(s)
    except ValueError:
        return np.nan


def parse_igc(path: str | Path) -> Flight:
    path = Path(path)
    header, b_spec, k_spec = {}, [], []
    brows, krows = [], []
    with open(path, encoding="latin-1") as fh:
        for raw in fh:
            line = raw.rstrip("\r\n")
            if not line:
                continue
            c = line[0]
            if c == "B" and len(line) >= 35:
                rec = {
                    "t_raw": _secs(line[1:7]),
                    "lat": _latlon(line[7:15], 2),
                    "lon": _latlon(line[15:24], 3),
                    "valid": line[24] == "A",
                    "alt_press_m": _num(line[25:30]),
                    "alt_gps_m": _num(line[30:35]),
                }
                for s, e, code in b_spec:
                    if e <= len(line) and code in B_EXT:
                        col, div, _ = B_EXT[code]
                        v = _num(line[s - 1:e])
                        rec[col] = v / div if div != 1 else v
                brows.append(rec)
            elif c == "K" and len(line) >= 7:
                rec = {"t_raw": _secs(line[1:7])}
                for s, e, code in k_spec:
                    if code in K_EXT and e <= len(line):
                        rec[code] = line[s - 1:e]
                krows.append(rec)
            elif c == "H":
                m = re.match(r"H[FOP]([A-Z]{3})[^:]*:?(.*)", line)
                if m:
                    header.setdefault(m.group(1), m.group(2).strip())
            elif c == "I":
                b_spec = _ext_spec(line)
            elif c == "J":
                k_spec = _ext_spec(line)

    fixes = pd.DataFrame(brows)
    notes = []
    # handle UTC midnight roll-over
    t = fixes["t_raw"].to_numpy()
    roll = np.cumsum(np.r_[0, np.diff(t) < -43200]) * 86400
    fixes["t"] = t + roll
    if (roll > 0).any():
        notes.append("time crosses UTC midnight")

    kdata = pd.DataFrame(krows)
    if not kdata.empty:
        kt = kdata["t_raw"].to_numpy()
        kdata["t"] = kt + np.cumsum(np.r_[0, np.diff(kt) < -43200]) * 86400
        widths = {code: e - s + 1 for s, e, code in k_spec}
        if "WDI" in kdata:
            kdata["wind_dir_deg"] = kdata["WDI"].map(_num)
        # LXNAV logs wind speed as WSP or WVE: 5 digits = 0.01 km/h, 3 digits = km/h
        spd = "WSP" if "WSP" in kdata else ("WVE" if "WVE" in kdata and widths["WVE"] in (3, 5) else None)
        if spd:
            div = 100 if widths[spd] == 5 else 1
            kdata["wind_speed_kmh"] = kdata[spd].map(_num) / div
        elif "WVE" in kdata:
            notes.append("wind in 7-digit WVE format (Naviter); not decoded")

    return Flight(path.stem, header, [c for _, _, c in b_spec],
                  [c for _, _, c in k_spec], fixes, kdata, notes)
