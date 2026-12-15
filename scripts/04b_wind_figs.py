"""Figures for step 4. Usage: python 04b_wind_figs.py <clean_dir> <step3_dir> <step4_dir> <fig_dir>"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from circling import segments  # noqa: E402
from wind import fit_sine, fit_variance, fit_tas  # noqa: E402

BLUE, ORANGE, AQUA, VIOLET = "#257de0", "#f47230", "#00b894", "#6a4ce2"
TXT, TXT2, GRID, GRAY = "#191919", "#666666", "#e6e6e6", "#9a9a9a"
COL = {"A": BLUE, "B": ORANGE, "C": AQUA, "D": VIOLET}
NAMES = {"A": "A ground-speed fit", "B": "B circle drift", "C": "C airspeed variance", "D": "D airspeed-aided fit"}
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TXT,
                     "xtick.color": TXT2, "ytick.color": TXT2, "axes.grid": True, "grid.color": GRID,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                     "legend.fontsize": 7.5, "savefig.bbox": "tight", "savefig.dpi": 160})


def main(clean_dir, s3, s4, fig_dir):
    fig_dir = Path(fig_dir); s4 = Path(s4)
    real = pd.read_csv(s4 / "real_thermals.csv"); syn = pd.read_csv(s4 / "synthetic_thermals.csv")

    # ------------------------------------------------ 1. one thermal, three views
    name = next(p.stem for p in Path(clean_dir).glob("F10_*.parquet"))
    g = pd.read_parquet(Path(clean_dir) / f"{name}.parquet")
    mask = pd.read_parquet(Path(s3) / f"circling_{name}.parquet")["v4"].to_numpy()
    segs = [(a, b) for a, b in segments(mask) if b - a > 200]
    a, b = segs[1]; s = g.iloc[a:b]; vE, vN = s.vE.to_numpy(), s.vN.to_numpy()
    A = fit_sine(vE, vN); C = fit_variance(vE, vN, [A["wE"], A["wN"]]); D = fit_tas(vE, vN, s.tas_ms.to_numpy(), [A["wE"], A["wN"]])
    fig, axs = plt.subplots(1, 3, figsize=(10, 3.3))
    axs[0].plot(s.x_m - s.x_m.iloc[0], s.y_m - s.y_m.iloc[0], color=BLUE, lw=0.9)
    axs[0].set_aspect("equal", "datalim"); axs[0].set_xlabel("East (m)"); axs[0].set_ylabel("North (m)")
    axs[0].set_title(f"(a) Track: {int((b - a))} s, drifting with the wind")
    axs[1].plot(vE, vN, ".", ms=2.5, color=GRAY, label="ground velocity samples")
    th = np.linspace(0, 2 * np.pi, 200)
    for k, e, r in [("C", C, np.mean(np.hypot(vE - C["wE"], vN - C["wN"]))), ("D", D, None)]:
        axs[1].plot(e["wE"], e["wN"], "o", color=COL[k], ms=7, mec="white", label=f"wind, {NAMES[k]}")
        if r:
            axs[1].plot(e["wE"] + r * np.sin(th), e["wN"] + r * np.cos(th), color=COL[k], lw=1)
    axs[1].plot(0, 0, "+", color=TXT, ms=8)
    axs[1].set_aspect("equal", "datalim"); axs[1].set_xlabel("vE (m/s)"); axs[1].set_ylabel("vN (m/s)")
    axs[1].set_title("(b) Velocity space: circle centre = wind"); axs[1].legend(loc="center", fontsize=6.5, bbox_to_anchor=(0.5, 0.6))
    trk = np.degrees(np.arctan2(vE, vN)) % 360; gs = np.hypot(vE, vN)
    xx = np.radians(np.linspace(0, 360, 361))
    axs[2].plot(trk, gs * 3.6, ".", ms=2.5, color=GRAY)
    axs[2].plot(np.degrees(xx), (A["V"] + A["wN"] * np.cos(xx) + A["wE"] * np.sin(xx)) * 3.6, color=COL["A"], lw=1.6, label="A sine fit")
    axs[2].plot(trk, s.tas_kmh, ".", ms=1.5, color=ORANGE, alpha=0.5, label="logged airspeed")
    axs[2].set_xlim(0, 360); axs[2].set_xticks(range(0, 361, 90)); axs[2].set_xlabel("Track (°)"); axs[2].set_ylabel("Speed (km/h)")
    axs[2].set_ylim(95, 185); axs[2].set_title("(c) Ground speed vs track"); axs[2].legend(loc="upper left", fontsize=6.5)
    fig.tight_layout(); fig.savefig(fig_dir / "wind_one_thermal.png"); plt.close(fig)

    # ------------------------------------------------ 2. synthetic errors
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    pos = 0; ticks = []
    for dt in (1, 2, 4):
        sd = syn[syn.dt == dt]
        for i, m in enumerate("ABCD"):
            e = np.hypot(sd[f"{m}_wE"] - sd.TRUE_wE, sd[f"{m}_wN"] - sd.TRUE_wN).dropna()
            bp = ax.boxplot([e], positions=[pos + i], widths=0.7, showfliers=False, patch_artist=True,
                            medianprops=dict(color="white", lw=1.5), boxprops=dict(facecolor=COL[m], edgecolor=COL[m]),
                            whiskerprops=dict(color=COL[m]), capprops=dict(color=COL[m]))
        ticks.append(pos + 1.5); pos += 5.5
    ax.set_xticks(ticks); ax.set_xticklabels([f"{d} s logging" for d in (1, 2, 4)])
    ax.set_ylabel("Wind vector error (m/s)"); ax.set_ylim(0, 3.5)
    for m in "ABCD":
        ax.plot([], [], "s", color=COL[m], label=NAMES[m])
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.15))
    ax.text(0.99, 0.97, "synthetic flights, known wind", transform=ax.transAxes, ha="right", va="top", fontsize=7, style="italic", color=TXT2)
    fig.tight_layout(); fig.savefig(fig_dir / "wind_synthetic_errors.png"); plt.close(fig)

    # ------------------------------------------------ 3. real vs flight computer
    fc = real[real.FC_wE.notna()]
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.2))
    for m in "AD":
        axs[0].plot(fc.FC_speed, fc[f"{m}_speed"], "o", ms=3, alpha=0.6, color=COL[m], mec="none", label=NAMES[m])
    lim = [0, max(fc.FC_speed.max(), fc.D_speed.max()) * 1.05]
    axs[0].plot(lim, lim, color=TXT2, lw=0.8); axs[0].set_xlim(lim); axs[0].set_ylim(lim)
    axs[0].set_xlabel("Flight-computer wind speed (m/s)"); axs[0].set_ylabel("Estimated wind speed (m/s)")
    axs[0].set_title(f"(a) Speed, {len(fc)} thermals"); axs[0].legend(loc="upper left")
    for m in "ABCD":
        e = np.sort(np.hypot(fc[f"{m}_wE"] - fc.FC_wE, fc[f"{m}_wN"] - fc.FC_wN).dropna())
        axs[1].plot(e, np.arange(1, len(e) + 1) / len(e), color=COL[m], lw=1.6, label=NAMES[m])
    axs[1].set_xlim(0, 5); axs[1].set_xlabel("Vector difference to flight computer (m/s)")
    axs[1].set_ylabel("Share of thermals"); axs[1].set_title("(b) Cumulative distribution"); axs[1].legend(loc="lower right")
    fig.tight_layout(); fig.savefig(fig_dir / "wind_real_vs_fc.png"); plt.close(fig)

    # ------------------------------------------------ 4. A vs D disagreement grows with airspeed variation
    r = real[real.D_wE.notna()].copy()
    r["AD"] = np.hypot(r.A_wE - r.D_wE, r.A_wN - r.D_wN)
    bins = [0, 3, 5, 7, 10, 30]
    med = r.groupby(pd.cut(r.tas_std_kmh, bins), observed=True).AD.median()
    fig, ax = plt.subplots(figsize=(4.8, 3.0))
    ax.plot(r.tas_std_kmh, r.AD, "o", ms=3, color=BLUE, alpha=0.35, mec="none", label="one thermal")
    ax.plot([(i.left + min(i.right, 15)) / 2 for i in med.index], med.values, "o-", color=ORANGE, ms=6, mec="white", lw=2, label="median per bin")
    ax.set_xlim(0, 15); ax.set_ylim(0, 4)
    ax.set_xlabel("Airspeed standard deviation in the thermal (km/h)"); ax.set_ylabel("|wind A − wind D| (m/s)")
    ax.set_title("Constant-airspeed methods drift from D\nwhen airspeed varies", fontsize=9); ax.legend(loc="upper left")
    fig.tight_layout(); fig.savefig(fig_dir / "wind_vs_airspeed_variation.png"); plt.close(fig)

    # ------------------------------------------------ 5. one flight over time
    th = real[real.flight == name]
    fig, axs = plt.subplots(2, 1, figsize=(7.2, 4.0), sharex=True)
    ok = g.usable & g.fc_wind_ms.notna(); tl = (g.t[ok] / 3600 + 2)
    axs[0].plot(tl, g.fc_wind_ms[ok].rolling(120, min_periods=30).median(), color=GRAY, lw=1, label="flight computer (2-min median)")
    axs[1].plot(tl, g.fc_wind_dir_deg[ok], ".", ms=0.5, color=GRAY, alpha=0.4)
    for m, mk in [("A", "s"), ("D", "o")]:
        axs[0].plot(th.t_mid / 3600 + 2, th[f"{m}_speed"], mk, color=COL[m], ms=5, mec="white", label=f"{NAMES[m]} (per thermal)")
        axs[1].plot(th.t_mid / 3600 + 2, th[f"{m}_from"], mk, color=COL[m], ms=5, mec="white")
    axs[0].set_ylabel("Wind speed (m/s)"); axs[0].legend(loc="upper left", ncol=3, fontsize=6.5)
    axs[1].set_ylabel("Wind from (°)"); axs[1].set_ylim(0, 360); axs[1].set_yticks([0, 90, 180, 270, 360]); axs[1].set_xlabel("Local time (h), Namibia")
    axs[0].set_title("Flight F10 (Bitterwasser, 15/12): wind per thermal vs flight computer")
    fig.tight_layout(); fig.savefig(fig_dir / "wind_timeseries_F10.png"); plt.close(fig)


if __name__ == "__main__":
    main(*sys.argv[1:5])
