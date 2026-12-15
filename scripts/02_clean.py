"""Step 2a: clean, resample, compute kinematics, sync flight-computer wind.

Usage: python 02_clean.py <processed_dir> <clean_dir>
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from preprocess import process  # noqa: E402


def main(proc_dir, out_dir):
    proc, out = Path(proc_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    logs = []
    for p in sorted((proc / "fixes").glob("*.parquet")):
        fixes = pd.read_parquet(p)
        kp = proc / "kwind" / p.name
        k = pd.read_parquet(kp) if kp.exists() else None
        g, log = process(fixes, k)
        g.to_parquet(out / p.name, index=False)
        logs.append({"flight": p.stem, **log})
    tab = pd.DataFrame(logs)
    tab.to_csv(out / "cleaning_log.csv", index=False)
    print(tab.to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
