"""Figures for step 6. Usage: python 06b_validation_figs.py <results_dir> <fig_dir>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, AQUA, VIOLET, RED = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#ec4647"
TXT, TXT2, GRID, GRAY = "#191919", "#666666", "#e6e6e6", "#9a9a9a"
COL = {"A": BLUE, "B": ORANGE, "C": AQUA, "D": VIOLET, "FC": GRAY}
NAMES = {"A": "A ground-speed fit", "B": "B circle drift", "C": "C airspeed variance", "D": "D airspeed-aided fit",
         "FC": "flight computer"}
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TXT,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.grid": True, "grid.color": GRID,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                     "legend.fontsize": 7.5, "savefig.bbox": "tight", "savefig.dpi": 160})


def main(res, fig_dir):
    s6, fig_dir = Path(res) / "step6", Path(fig_dir)

    # ------------------------------------------------ 1. wind sweeps
    fig, axs = plt.subplots(1, 4, figsize=(10, 2.9), sharey=True)
    for ax, (nm, xl, title) in zip(axs, [("noise", "GPS noise σ (m)", "(a) GPS noise"),
                                         ("sampling", "Logging interval (s)", "(b) Sampling"),
                                         ("circles", "Full circles in thermal", "(c) Thermal length"),
                                         ("airspeed_variation", "Airspeed std in thermal (km/h)", "(d) Airspeed variation")]):
        t = pd.read_csv(s6 / f"sweep_{nm}.csv", index_col=0)
        x = np.arange(len(t))
        for m in "ABCD":
            ax.plot(x, t[f"{m}_err"], "o-", color=COL[m], ms=4.5, mec="white", label=NAMES[m])
        ax.set_xticks(x); ax.set_xticklabels([str(i) for i in t.index]); ax.set_xlabel(xl); ax.set_title(title)
    axs[0].set_ylabel("Median wind error (m/s)"); axs[0].set_ylim(0, 2)
    axs[0].legend(loc="upper left", fontsize=6.5)
    axs[-1].text(0.98, 0.97, "synthetic flights", transform=axs[-1].transAxes, ha="right", va="top", fontsize=7, style="italic", color=TXT2)
    fig.tight_layout(); fig.savefig(fig_dir / "validation_wind_sweeps.png"); plt.close(fig)

    # ------------------------------------------------ 2. fault size
    fs = pd.read_csv(s6 / "fault_size_sweep.csv").groupby(["fault", "size"]).recall.mean().reset_index()
    fig, axs = plt.subplots(1, 3, figsize=(8.6, 2.7), sharey=True)
    for ax, (f, xl, title) in zip(axs, [("pos_spike", "Position jump (m)", "(a) Position spike"),
                                        ("alt_drift", "Altitude drift over 120 s (m)", "(b) Altitude drift"),
                                        ("tas_bias", "Airspeed bias (%)", "(c) Airspeed bias, 120 s")]):
        d = fs[fs.fault == f]
        ax.plot(d["size"], d.recall, "o-", color=VIOLET, ms=5, mec="white")
        ax.set_xscale("log"); ax.set_xticks(d["size"]); ax.set_xticklabels(d["size"]); ax.minorticks_off()
        ax.set_xlabel(xl); ax.set_title(title); ax.set_ylim(-0.03, 1.05)
    axs[0].set_ylabel("Share detected (ensemble)")
    fig.tight_layout(); fig.savefig(fig_dir / "validation_fault_size.png"); plt.close(fig)

    # ------------------------------------------------ 3. model wind
    th = pd.read_csv(s6 / "real_thermals_with_model.csv"); mt = pd.read_csv(s6 / "real_vs_model.csv")
    fig, axs = plt.subplots(1, 2, figsize=(7.4, 3.3), gridspec_kw={"width_ratios": [1, 1.1]})
    d = th[th.D_wE.notna()]
    axs[0].plot(d.model_wE, d.D_wE, "o", ms=2.8, alpha=0.5, color=BLUE, mec="none", label="east component")
    axs[0].plot(d.model_wN, d.D_wN, "o", ms=2.8, alpha=0.5, color=ORANGE, mec="none", label="north component")
    lim = [-12, 16]; axs[0].plot(lim, lim, color=TXT2, lw=0.8); axs[0].set_xlim(lim); axs[0].set_ylim(lim)
    axs[0].set_aspect("equal"); axs[0].set_xlabel("ECMWF model wind (m/s)"); axs[0].set_ylabel("Method D, per thermal (m/s)")
    axs[0].set_title(f"(a) Method D vs model, {len(d)} thermals"); axs[0].legend(loc="upper left")
    y = np.arange(len(mt))[::-1]
    axs[1].barh(y, mt.vec_diff_med, color=[COL[s] for s in mt.source], height=0.6)
    for yi, v in zip(y, mt.vec_diff_med):
        axs[1].text(v + 0.05, yi, f"{v:.2f}", va="center", fontsize=7.5)
    pairs = pd.read_csv(Path(res) / "step4" / "glider_pairs.csv")
    pair_med = float(np.nanmedian(pairs.D_diff))
    axs[1].axvline(pair_med, color=RED, ls="--", lw=1)
    axs[1].text(pair_med + 0.06, -0.85, f"nearby gliders disagree by {pair_med:.1f} m/s", fontsize=7, color=RED, va="center")
    axs[1].set_ylim(-1.2, len(mt) - 0.5)
    axs[1].set_yticks(y); axs[1].set_yticklabels([NAMES[s] for s in mt.source]); axs[1].set_xlim(0, 4.2)
    axs[1].set_xlabel("Median vector difference to model (m/s)"); axs[1].set_title("(b) All sources vs model")
    fig.tight_layout(); fig.savefig(fig_dir / "validation_model_wind.png"); plt.close(fig)


if __name__ == "__main__":
    main(*sys.argv[1:3])
