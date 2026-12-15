"""Flight identifiers. Files are named <code>_<date>_<WeGlide flight id>.igc, e.g. F10_2026-12-15_1270568.igc."""
from pathlib import Path

import pandas as pd

_TABLE = Path(__file__).resolve().parents[1] / "data" / "flights.csv"


def code(stem: str) -> str:
    return stem.split("_")[0]


def date(stem: str) -> str:
    return stem.split("_")[1]


def weglide_id(stem: str) -> str:
    return stem.split("_")[2]


def label(stem: str, site: bool = True) -> str:
    """'F10 Bitterwasser (15/12)'; site taken from data/flights.csv when available."""
    d = date(stem)
    s = ""
    if site and _TABLE.exists():
        t = pd.read_csv(_TABLE).set_index("code")
        if code(stem) in t.index:
            s = " " + t.loc[code(stem), "site"]
    return f"{code(stem)}{s} ({d[8:10]}/{d[5:7]})"


def stem_for(c: str, folder) -> str:
    """Full file stem for a flight code, found in `folder`."""
    return next(p.stem for p in Path(folder).glob(f"{c}_*"))
