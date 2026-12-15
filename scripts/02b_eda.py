"""Step 2b: exploratory data analysis on the cleaned flights.

Usage: python 02b_eda.py <clean_dir> <fig_dir>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, AQUA, VIOLET, RED = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#ec4647"
TXT, TXT2, GRID, GRAY = "#191919", "#666666", "#e6e6e6", "#9a9a9a"
plt.rcParams.update({
    "font.family": "serif", "font.size": 9, "axes.titlesize": 9.5, "axes.edgecolor": "#bbbbbb",
    "axes.labelcolor": TXT, "xtick.color": TXT2, "ytick.color": TXT2, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "legend.fontsize": 8, "lines.linewidth": 1.4,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.03, "savefig.dpi": 160,
})


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from flights import label  # noqa: E402


def circling_mask(d, dt):
    """Simple EDA rule: rolling median |turn rate| > 8 deg/s over ~20 s."""
    w = max(3, int(round(20 / dt)) | 1)
    r = d.turn_rate_dps.abs().rolling(w, center=True, min_periods=w // 2).median()
    return (r > 8).to_numpy() & d.usable.to_numpy()


def segments(mask):
    dm = np.diff(np.r_[0, mask.astype(int), 0])
    return list(zip(np.flatnonzero(dm == 1), np.flatnonzero(dm == -1)))


def main(clean_dir, fig_dir):
    fig_dir = Path(fig_dir); fig_dir.mkdir(parents=True, exist_ok=True)
    flights = {p.stem: pd.read_parquet(p) for p in sorted(Path(clean_dir).glob("*.parquet"))}
    stats = []

    # ---------------------------------------------------- Fig A: all tracks by phase
    fig, axes = plt.subplots(4, 4, figsize=(10, 10.5))
    for ax, (name, d) in zip(axes.flat, flights.items()):
        dt = float(np.median(np.diff(d.t)))
        circ = circling_mask(d, dt); u = d.usable.to_numpy()
        x, y = d.x_m / 1000, d.y_m / 1000
        ax.plot(np.where(u, x, np.nan), np.where(u, y, np.nan), color=BLUE, lw=0.5)
        ax.plot(np.where(circ, x, np.nan), np.where(circ, y, np.nan), color=ORANGE, lw=0.9)
        ax.set_aspect("equal", "datalim"); ax.set_title(label(name), fontsize=8)
        ax.tick_params(labelsize=7); ax.grid(False)
        seg = [(a, b) for a, b in segments(circ) if (b - a) * dt >= 30]
        stats.append({"flight": name, "dt": dt, "usable_h": u.sum() * dt / 3600,
                      "circling_pct": 100 * circ.sum() / max(u.sum(), 1), "n_thermals": len(seg)})
    for ax in axes.flat[len(flights):]:
        ax.axis("off")
    axes.flat[-1].plot([], [], color=BLUE, label="cruise"); axes.flat[-1].plot([], [], color=ORANGE, lw=2, label="circling")
    axes.flat[-1].legend(loc="center", fontsize=10)
    fig.supxlabel("East (km)"); fig.supylabel("North (km)")
    fig.tight_layout(); fig.savefig(fig_dir / "eda_tracks.png"); plt.close(fig)

    # ---------------------------------------------------- Fig B: one flight over time
    name = next(n for n in flights if n.startswith("F10_"))
    d = flights[name]; dt = 1.0
    th = (d.t - d.t.iloc[0]) / 3600
    circ = circling_mask(d, dt)
    fig, axs = plt.subplots(3, 1, figsize=(7.2, 6.2), sharex=True)
    for ax in axs:
        for a, b in segments(d.engine.to_numpy()):
            ax.axvspan(th.iloc[a], th.iloc[b - 1], color="#fff1e8", lw=0)
    axs[0].plot(th, d.alt_press_m, color=BLUE, lw=0.8, label="pressure altitude")
    axs[0].plot(th, d.alt_gps_m, color=GRAY, lw=0.6, label="GPS altitude")
    axs[0].set_ylabel("Altitude (m)"); axs[0].legend(loc="lower center", ncol=2)
    axs[0].text(th.iloc[np.flatnonzero(d.engine)[0]], axs[0].get_ylim()[1] * 0.97, " engine", fontsize=7, color=TXT2, va="top")
    axs[1].plot(th, d.gs_ms * 3.6, color=BLUE, lw=0.5, label="ground speed (from GPS)")
    axs[1].plot(th, d.tas_kmh, color=ORANGE, lw=0.5, alpha=0.8, label="true airspeed (logger)")
    axs[1].set_ylabel("Speed (km/h)"); axs[1].set_ylim(0, 300); axs[1].legend(loc="lower center", ncol=2)
    axs[2].plot(th, d.turn_rate_dps, color=GRAY, lw=0.4)
    axs[2].plot(th, np.where(circ, d.turn_rate_dps, np.nan), color=ORANGE, lw=0.5, label="circling")
    axs[2].set_ylim(-40, 40); axs[2].set_ylabel("Turn rate (°/s)"); axs[2].set_xlabel("Hours since first fix")
    axs[2].legend(loc="upper right")
    axs[0].set_title(f"{label(name)}: altitude, speed and turn rate")
    fig.tight_layout(); fig.savefig(fig_dir / "eda_timeseries_F10.png"); plt.close(fig)

    # ---------------------------------------------------- Fig C: distributions
    all_tr, tas_c, tas_s, cl_c, cl_s = [], [], [], [], []
    tas_std, gs_std = [], []
    for name, d in flights.items():
        dt = float(np.median(np.diff(d.t))); u = d.usable.to_numpy(); circ = circling_mask(d, dt)
        all_tr.append(d.turn_rate_dps[u].to_numpy())
        cl_c.append(d.climb_ms[circ].to_numpy()); cl_s.append(d.climb_ms[u & ~circ].to_numpy())
        if "tas_kmh" in d and d.tas_kmh.gt(0).mean() > 0.5:
            tas_c.append(d.tas_kmh[circ].to_numpy()); tas_s.append(d.tas_kmh[u & ~circ].to_numpy())
            for a, b in segments(circ):
                if (b - a) * dt >= 30:
                    tas_std.append(d.tas_kmh.iloc[a:b].std()); gs_std.append((d.gs_ms.iloc[a:b] * 3.6).std())
    fig, axs = plt.subplots(1, 3, figsize=(10, 2.9))
    tr = np.concatenate(all_tr); tr = tr[np.isfinite(tr)]
    axs[0].hist(np.clip(tr, -40, 40), bins=160, color=BLUE); axs[0].set_yscale("log")
    axs[0].set_xlabel("Turn rate (°/s)"); axs[0].set_ylabel("Samples (log scale)"); axs[0].set_title("(a) Turn rate, all flights")
    axs[0].text(-30, 3e4, "left\ncircles", ha="center", fontsize=7.5, color=TXT)
    axs[0].text(30, 3e4, "right\ncircles", ha="center", fontsize=7.5, color=TXT)
    bins = np.linspace(-6, 6, 121)
    axs[1].hist(np.concatenate(cl_s), bins=bins, density=True, color=BLUE, alpha=0.6, label="cruise")
    axs[1].hist(np.concatenate(cl_c), bins=bins, density=True, color=ORANGE, alpha=0.6, label="circling")
    axs[1].set_xlabel("Climb rate (m/s)"); axs[1].set_title("(b) Climb rate by phase"); axs[1].legend()
    bins = np.linspace(60, 260, 101)
    axs[2].hist(np.concatenate(tas_s), bins=bins, density=True, color=BLUE, alpha=0.6, label="cruise")
    axs[2].hist(np.concatenate(tas_c), bins=bins, density=True, color=ORANGE, alpha=0.6, label="circling")
    axs[2].set_xlabel("True airspeed (km/h)"); axs[2].set_title("(c) Airspeed by phase"); axs[2].legend()
    for ax in axs[1:]:
        ax.set_yticklabels([])
    fig.tight_layout(); fig.savefig(fig_dir / "eda_distributions.png"); plt.close(fig)

    # ---------------------------------------------------- Fig D: GS vs logger GSP check
    names, errs = [], []
    for name, d in flights.items():
        if "gsp_ms" in d:
            e = ((d.gs_ms - d.gsp_ms) * 3.6)[d.usable].dropna().to_numpy()
            names.append(label(name)); errs.append(e)
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.boxplot(errs, orientation="horizontal", showfliers=False, widths=0.55,
               medianprops=dict(color=ORANGE, lw=1.6), boxprops=dict(color=BLUE),
               whiskerprops=dict(color=BLUE), capprops=dict(color=BLUE))
    ax.set_yticks(range(1, len(names) + 1)); ax.set_yticklabels(names, fontsize=7.5)
    ax.axvline(0, color=TXT2, lw=0.8)
    ax.set_xlabel("Computed ground speed − logger ground speed (km/h)")
    ax.set_title("Check of the derivative step: boxes = middle 50%, whiskers = 1.5 IQR")
    fig.tight_layout(); fig.savefig(fig_dir / "eda_groundspeed_check.png"); plt.close(fig)

    # ---------------------------------------------------- Fig E: flight-computer wind, same day
    fig, axs = plt.subplots(2, 1, figsize=(7.2, 4.4), sharex=True)
    for code_, col in [("F07", BLUE), ("F09", ORANGE)]:
        name = next(n for n in flights if n.startswith(code_ + "_")); d = flights[name]; ok = d.usable & d.fc_wind_ms.notna()
        tl = (d.t[ok] / 3600 + 2) % 24       # Namibia local time = UTC+2
        axs[0].plot(tl, d.fc_wind_ms[ok].rolling(300, min_periods=60).median(), color=col, lw=1.4, label=label(name))
        axs[1].plot(tl, d.fc_wind_dir_deg[ok], ".", ms=0.6, color=col, alpha=0.4)
    axs[0].set_ylabel("Wind speed (m/s)\n5-min median"); axs[0].legend(loc="upper left")
    axs[1].set_ylabel("Wind from (°)"); axs[1].set_ylim(0, 360); axs[1].set_yticks([0, 90, 180, 270, 360])
    axs[1].set_xlabel("Local time (h), Namibia")
    axs[0].set_title("Wind reported by the flight computers of two gliders, 12/12/2026")
    fig.tight_layout(); fig.savefig(fig_dir / "eda_fc_wind_1212.png"); plt.close(fig)

    st = pd.DataFrame(stats)
    print(st.round(1).to_string(index=False))
    print(f"\nCircles >=30 s with TAS: {len(tas_std)}; median std TAS = {np.median(tas_std):.1f} km/h,"
          f" median std GS = {np.median(gs_std):.1f} km/h")
    st.to_csv(fig_dir / "eda_summary.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
