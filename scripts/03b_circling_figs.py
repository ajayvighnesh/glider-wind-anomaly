"""Figures for step 3. Usage: python 03b_circling_figs.py <clean_dir> <step3_dir> <fig_dir>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, AQUA, VIOLET = "#257de0", "#f47230", "#00b894", "#6a4ce2"
TXT, TXT2, GRID, GRAY = "#191919", "#666666", "#e6e6e6", "#9a9a9a"
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TXT,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.grid": True, "grid.color": GRID,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                     "savefig.bbox": "tight", "savefig.dpi": 160})
COLS = {"v1": BLUE, "v2": ORANGE, "v3": AQUA, "v4": VIOLET}
NAMES = {"v1": "v1 threshold", "v2": "v2 window (Weinzierl)", "v3": "v3 PELT", "v4": "v4 consensus"}


def segs(m):
    d = np.diff(np.r_[0, m.astype(int), 0]); return zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1))


def main(clean_dir, s3, fig_dir):
    fig_dir = Path(fig_dir); fig_dir.mkdir(parents=True, exist_ok=True)
    name = next(p.stem for p in Path(clean_dir).glob("F10_*.parquet"))
    g = pd.read_parquet(Path(clean_dir) / f"{name}.parquet")
    c = pd.read_parquet(Path(s3) / f"circling_{name}.parquet")
    # window with most v1/v2 disagreement
    dis = pd.Series((c.v1 != c.v2).astype(int)).rolling(2400, center=True).sum()
    mid = int(dis.idxmax()); a, b = max(0, mid - 1200), min(len(g), mid + 1200)
    tm = (g.t.iloc[a:b] - g.t.iloc[a]) / 60
    fig, (ax, axb) = plt.subplots(2, 1, figsize=(7.2, 4.2), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    ax.plot(tm, g.turn_rate_dps.iloc[a:b], color=GRAY, lw=0.6)
    ax.axhline(4, color=TXT2, ls=":", lw=0.8); ax.axhline(-4, color=TXT2, ls=":", lw=0.8)
    ax.text(tm.iloc[-1], 4.6, "v1 threshold ±4 °/s", ha="right", fontsize=7, color=TXT2)
    ax.set_ylim(-30, 30); ax.set_ylabel("Turn rate (°/s)")
    ax.set_title("Flight F10 (Bitterwasser, 15/12): the 40 minutes where v1 and v2 disagree most")
    for i, k in enumerate(["v1", "v2", "v3", "v4"]):
        m = c[k].to_numpy()[a:b]
        for s, e in segs(m):
            axb.fill_between([tm.iloc[s], tm.iloc[e - 1]], 3 - i + 0.15, 3 - i + 0.85, color=COLS[k], lw=0)
    axb.set_yticks([3.5, 2.5, 1.5, 0.5]); axb.set_yticklabels([NAMES[k] for k in ["v1", "v2", "v3", "v4"]], fontsize=8)
    axb.set_ylim(0, 4); axb.grid(False); axb.set_xlabel("Minutes")
    fig.tight_layout(); fig.savefig(fig_dir / "circling_example.png"); plt.close(fig)

    # synthetic + robustness summary figure
    syn = pd.read_csv(Path(s3) / "synthetic_test.csv")
    real = pd.read_csv(Path(s3) / "real_flights.csv")
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.8))
    x = np.arange(3)
    for i, k in enumerate(["v1", "v2", "v3", "v4"]):
        sub = syn[syn.method.str.startswith(k)]
        axs[0].plot(sub.dt.astype(str), sub.f1, "o-", color=COLS[k], label=NAMES[k], ms=5, mec="white")
        rob = [1.0, real[f"{k}_f1_vs1s_2s"].mean(), real[f"{k}_f1_vs1s_4s"].mean()]
        axs[1].plot(["1", "2", "4"], rob, "o-", color=COLS[k], ms=5, mec="white")
    axs[0].set_title("(a) Synthetic test flights: F1 vs truth"); axs[0].set_xlabel("Sampling interval (s)")
    axs[0].set_ylim(0.9, 1.0); axs[0].set_ylabel("Sample-wise F1")
    axs[1].set_title("(b) Real flights: F1 vs own 1 s result"); axs[1].set_xlabel("Sampling interval (s)")
    axs[1].set_ylim(0.9, 1.0)
    axs[0].legend(fontsize=7, loc="lower left")
    fig.tight_layout(); fig.savefig(fig_dir / "circling_scores.png"); plt.close(fig)


if __name__ == "__main__":
    main(*sys.argv[1:4])
