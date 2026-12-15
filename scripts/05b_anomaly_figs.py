"""Figures for step 5. Usage: python 05b_anomaly_figs.py <step5_dir> <fig_dir>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, AQUA, VIOLET, RED = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#ec4647"
TXT, TXT2, GRID, GRAY = "#191919", "#666666", "#e6e6e6", "#9a9a9a"
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TXT,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.grid": True, "grid.color": GRID,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                     "legend.fontsize": 7.5, "savefig.bbox": "tight", "savefig.dpi": 160})
FAULT_NAMES = {"pos_spike": "position spike", "alt_spike": "altitude spike", "dropout": "dropout",
               "alt_freeze": "altitude frozen", "alt_drift": "altitude drift",
               "tas_freeze": "airspeed frozen", "tas_bias": "airspeed bias"}


def segs(m):
    d = np.diff(np.r_[0, m.astype(int), 0]); return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def main(s5, fig_dir):
    s5, fig_dir = Path(s5), Path(fig_dir)
    # ---------------------------------------------- 1. example timeline
    ex = pd.read_parquet(next(s5.glob("example_*.parquet")))
    name = next(s5.glob("example_*.parquet")).stem.replace("example_", "")
    lab = ex.fault.to_numpy()
    # 40-minute window with the most different fault types
    t = ex.t.to_numpy(); best, a0 = -1, 0
    for a in range(0, len(t) - 2400, 300):
        k = len(set(lab[a:a + 2400]) - {""})
        if k > best:
            best, a0 = k, a
    w = slice(a0, a0 + 2400); tm = (t[w] - t[a0]) / 60
    fig, axs = plt.subplots(3, 1, figsize=(7.2, 5.6), sharex=True, gridspec_kw={"height_ratios": [2, 2, 1]})
    cols = {"pos_spike": RED, "alt_spike": RED, "dropout": GRAY, "alt_freeze": ORANGE, "alt_drift": VIOLET,
            "tas_freeze": ORANGE, "tas_bias": VIOLET}
    for ax in axs[:2]:
        for typ, c in cols.items():
            for s, e in segs(lab[w] == typ):
                ax.axvspan(tm[s], tm[max(s, e - 1)] + 0.05, color=c, alpha=0.18, lw=0)
    axs[0].plot(tm, ex.alt_press_m.to_numpy()[w], color=BLUE, lw=0.9, label="pressure altitude (with faults)")
    axs[0].plot(tm, ex.alt_gps_m.to_numpy()[w], color=GRAY, lw=0.7, label="GPS altitude")
    axs[0].set_ylabel("Altitude (m)"); axs[0].legend(loc="upper left", ncol=2)
    axs[1].plot(tm, ex.tas_kmh.to_numpy()[w], color=BLUE, lw=0.7)
    axs[1].set_ylabel("Airspeed (km/h)")
    shown = sorted(set(lab[w]) - {""})
    axs[1].text(0.99, 0.95, "shaded: injected " + ", ".join(FAULT_NAMES[s] for s in shown), transform=axs[1].transAxes,
                ha="right", va="top", fontsize=7, color=TXT2)
    for i, (k, nm, c) in enumerate([("pred_rules", "R rules", BLUE), ("pred_ensemble", "E ensemble", VIOLET)]):
        for s, e in segs(ex[k].to_numpy()[w]):
            axs[2].fill_between([tm[s], tm[max(s, e - 1)] + 0.15], 1 - i + 0.15, 1 - i + 0.85, color=c, lw=0)
    for s, e in segs(lab[w] != ""):
        axs[2].plot([tm[s], tm[max(s, e - 1)] + 0.15], [-0.3, -0.3], color=RED, lw=3, solid_capstyle="butt")
    axs[2].set_yticks([1.5, 0.5, -0.3]); axs[2].set_yticklabels(["R rules", "E ensemble", "true faults"], fontsize=8)
    axs[2].set_ylim(-0.7, 2); axs[2].grid(False); axs[2].set_xlabel("Minutes")
    d_ = name.split("_")[1]
    axs[0].set_title(f"Injected faults and detections: flight {name.split('_')[0]} ({d_[8:10]}/{d_[5:7]}), test flight")
    fig.tight_layout(); fig.savefig(fig_dir / "anomaly_example.png"); plt.close(fig)

    # ---------------------------------------------- 2. scores per method
    res = pd.read_csv(s5 / "test_scores.csv")
    keep = [("R rules", "fixed"), ("M rolling median + MAD", "budget"), ("M2 MAD per flight phase", "budget"),
            ("I Isolation Forest", "budget"), ("S slow-fault detector", "budget"), ("E ensemble (R + M2 + S)", "fixed"),
            ("random baseline", "f1")]
    r = pd.concat([res[(res.method == m) & (res.threshold == th)] for m, th in keep])
    labels = ["R rules", "M MAD", "M2 MAD per phase", "I Isolation Forest", "S slow faults", "E ensemble", "random"]
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.0), sharey=True)
    y = np.arange(len(r))[::-1]
    axs[0].barh(y, r.f1, color=[VIOLET if l == "E ensemble" else GRAY if l == "random" else BLUE for l in labels], height=0.6)
    for yi, v in zip(y, r.f1):
        axs[0].text(v + 0.01, yi, f"{v:.2f}", va="center", fontsize=7.5)
    axs[0].set_yticks(y); axs[0].set_yticklabels(labels); axs[0].set_xlim(0, 0.75); axs[0].set_xlabel("Point-wise F1 (test flights)")
    axs[1].barh(y, r.false_alarms_per_hour, color=[VIOLET if l == "E ensemble" else GRAY if l == "random" else BLUE for l in labels], height=0.6)
    for yi, v in zip(y, r.false_alarms_per_hour):
        axs[1].text(v * 1.08 + 0.05, yi, f"{v:.1f}", va="center", fontsize=7.5)
    axs[1].set_xscale("log"); axs[1].set_xlim(0.3, 300); axs[1].set_xlabel("Alarms per hour, flights without faults")
    fig.tight_layout(); fig.savefig(fig_dir / "anomaly_scores.png"); plt.close(fig)

    # ---------------------------------------------- 3. event recall heatmap + point-adjust effect
    ev = pd.read_csv(s5 / "test_event_recall.csv")
    cols = [("R rules", "fixed", "R"), ("M2 MAD per flight phase", "budget", "M2"), ("I Isolation Forest", "budget", "I"),
            ("S slow-fault detector", "budget", "S"), ("E ensemble (R + M2 + S)", "fixed", "E"), ("random baseline", "f1", "random")]
    faults = list(FAULT_NAMES)
    fig, axs = plt.subplots(1, 2, figsize=(7.4, 3.2), gridspec_kw={"width_ratios": [1.6, 1]})
    M = np.array([[ev[(ev.method == m) & (ev.threshold == th) & (ev.fault == f)].recall_half_of_fault.iloc[0] for m, th, _ in cols] for f in faults])
    im = axs[0].imshow(np.nan_to_num(M), cmap="Blues", vmin=0, vmax=1, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            axs[0].text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=7, color="white" if M[i, j] > 0.6 else TXT)
    axs[0].set_xticks(range(len(cols))); axs[0].set_xticklabels([c[2] for c in cols])
    axs[0].set_yticks(range(len(faults))); axs[0].set_yticklabels([FAULT_NAMES[f] for f in faults])
    axs[0].grid(False); axs[0].set_title("(a) Share of faults detected\n(at least half of each fault flagged)", fontsize=8.5)
    rnd = ev[(ev.method == "random baseline") & (ev.threshold == "f1")].set_index("fault").loc[faults]
    yy = np.arange(len(faults))
    axs[1].barh(yy + 0.18, rnd.recall_any_point, height=0.36, color=ORANGE, label="any point flagged\n(point-adjust)")
    axs[1].barh(yy - 0.18, rnd.recall_half_of_fault, height=0.36, color=BLUE, label="half of fault flagged")
    axs[1].set_yticks(yy); axs[1].set_yticklabels([]); axs[1].invert_yaxis(); axs[1].set_xlim(0, 1)
    axs[1].set_title("(b) Random detector: how\npoint-adjust inflates recall", fontsize=8.5)
    axs[1].legend(loc="lower right", fontsize=6.5); axs[1].set_xlabel("Recall")
    fig.tight_layout(); fig.savefig(fig_dir / "anomaly_event_recall.png"); plt.close(fig)


if __name__ == "__main__":
    main(*sys.argv[1:3])
