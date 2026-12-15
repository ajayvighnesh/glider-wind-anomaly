"""Figures for the literature review. All data plots use synthetic data."""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from scipy.optimize import curve_fit
from scipy.signal import savgol_filter
import ruptures as rpt

import os
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
BLUE, ORANGE, AQUA, VIOLET, RED = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#ec4647"
TXT, TXT2, GRID, GRAY = "#191919", "#666666", "#e6e6e6", "#9a9a9a"

plt.rcParams.update({
    "font.family": "serif", "font.size": 9, "axes.labelsize": 9,
    "axes.titlesize": 9.5, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TXT,
    "xtick.color": TXT2, "ytick.color": TXT2, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False, "legend.fontsize": 8,
    "lines.linewidth": 1.6, "savefig.bbox": "tight", "savefig.pad_inches": 0.03,
})
rng = np.random.default_rng(7)


def synth_note(ax, loc="lower right"):
    x, ha = (0.99, "right") if "right" in loc else (0.01, "left")
    y, va = (0.02, "bottom") if "lower" in loc else (0.98, "top")
    ax.text(x, y, "synthetic data", transform=ax.transAxes, ha=ha, va=va,
            fontsize=7, color=TXT2, style="italic")


def box(ax, x, y, w, h, text, fc="#f3f6fb", ec=BLUE, fs=8.5, bold=False):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                 boxstyle="round,pad=0.02,rounding_size=0.06", fc=fc, ec=ec, lw=1.1))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=TXT,
            weight="bold" if bold else "normal", linespacing=1.25)


def arrow(ax, p, q, color=TXT2):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=10,
                                 color=color, lw=1.0, shrinkA=2, shrinkB=2))


# ---------------------------------------------------------------- Fig 1: pipeline
fig, ax = plt.subplots(figsize=(7.0, 1.9))
ax.set_xlim(0, 10.5); ax.set_ylim(0, 2.2); ax.axis("off")
steps = [("IGC flight logs\nGNSS, pressure\naltitude, airspeed", ""),
         ("Preprocessing\nsync, smoothing,\nderivatives", "Sec. 3.1"),
         ("Segmentation\ncircling vs cruise", "Sec. 3.2"),
         ("Wind estimation\nmodel-free +\nmodel-based", "Sec. 2"),
         ("Validation\nsynthetic + ERA5", "Sec. 2.5")]
xs = np.linspace(0.95, 9.55, len(steps))
for (t, s), x in zip(steps, xs):
    box(ax, x, 1.45, 1.85, 1.0, t, fs=7.4)
for a, b in zip(xs[:-1], xs[1:]):
    arrow(ax, (a + 0.93, 1.45), (b - 0.93, 1.45))
box(ax, (xs[1] + xs[2]) / 2 + 0.6, 0.33, 3.3, 0.5,
    "Anomaly detection + evaluation (Sec. 4--5)", fc="#fff4ee", ec=ORANGE, fs=7.8)
arrow(ax, (xs[1], 0.97), (xs[1] + 0.3, 0.6), ORANGE)
arrow(ax, (xs[2] + 1.3, 0.6), (xs[3] - 0.2, 0.97), ORANGE)
fig.savefig(OUT + "fig1_pipeline.pdf"); plt.close(fig)

# ---------------------------------------------------------------- Fig 2: taxonomy
fig, ax = plt.subplots(figsize=(7.0, 2.9))
ax.set_xlim(0, 10); ax.set_ylim(0, 4.2); ax.axis("off")
box(ax, 5, 3.75, 2.6, 0.5, "Wind estimation from flight data", bold=True)
box(ax, 2.0, 2.75, 2.7, 0.62, "Direct\nairspeed + attitude sensors", fc="#eef9f6", ec=AQUA)
box(ax, 7.0, 2.75, 2.7, 0.62, "Indirect\naircraft as the sensor", fc="#eef9f6", ec=AQUA)
arrow(ax, (4.2, 3.6), (2.6, 3.07)); arrow(ax, (5.8, 3.6), (6.5, 3.07))
box(ax, 2.0, 1.7, 2.7, 0.62, "Wind triangle per sample\nLangelaan et al. (2011)", fc="white", ec=GRAY, fs=7.6)
arrow(ax, (2.0, 2.43), (2.0, 2.02))
box(ax, 5.4, 1.7, 2.4, 0.62, "Model-free\n(needs heading changes)", fc="#f4f1fd", ec=VIOLET)
box(ax, 8.6, 1.7, 2.4, 0.62, "Model-based\n(dynamics + filter)", fc="#f4f1fd", ec=VIOLET)
arrow(ax, (6.6, 2.43), (5.8, 2.02)); arrow(ax, (7.4, 2.43), (8.2, 2.02))
leaves = ["Ground-speed fit\nEq. (2)", "Circle drift\n(centre motion)", "Velocity envelope\nÁkos et al. (2008)",
          "Airspeed variance\nWeinzierl et al. (2016)"]
lx = [3.55, 4.95, 6.35, 7.75]  # placed under model-free
for t, x in zip(leaves, [2.9, 4.35, 5.8, 7.25]):
    pass
# model-free leaves in a row at bottom-left/centre
for t, x in zip(leaves, [1.1, 3.2, 5.3, 7.4]):
    box(ax, x, 0.45, 1.95, 0.62, t, fc="white", ec=GRAY, fs=6.6)
    arrow(ax, (5.4, 1.38), (x, 0.77), VIOLET)
box(ax, 9.35, 0.45, 1.25, 0.62, "KF / EKF\nCho et al. (2011)", fc="white", ec=GRAY, fs=6.6)
arrow(ax, (8.9, 1.38), (9.3, 0.77), VIOLET)
fig.savefig(OUT + "fig2_taxonomy.pdf"); plt.close(fig)

# ---------------------------------------------------------------- Fig 3: wind triangle
fig, ax = plt.subplots(figsize=(3.3, 2.6))
ax.set_aspect("equal"); ax.axis("off")
va = np.array([3.0, 2.2]); w = np.array([1.6, -0.9]); vg = va + w
for vec, start, col, lab, off in [(va, (0, 0), BLUE, r"$\mathbf{v}_a$ (air-relative)", (-0.55, 0.25)),
                                  (w, va, ORANGE, r"$\mathbf{w}$ (wind)", (0.25, 0.3)),
                                  (vg, (0, 0), TXT, r"$\mathbf{v}_g$ (ground, GNSS)", (0.15, -0.55))]:
    ax.annotate("", xy=np.array(start) + vec, xytext=start,
                arrowprops=dict(arrowstyle="-|>", color=col, lw=2, mutation_scale=14))
    mid = np.array(start) + vec / 2
    ax.text(mid[0] + off[0], mid[1] + off[1], lab, color=TXT, fontsize=9, ha="center")
ax.set_xlim(-0.6, 5.2); ax.set_ylim(-0.9, 2.8)
ax.text(2.3, -0.85, r"$\mathbf{v}_g = \mathbf{v}_a + \mathbf{w}$", ha="center", fontsize=10)
fig.savefig(OUT + "fig3_wind_triangle.pdf"); plt.close(fig)

# ---------------------------------------------------------------- simulate circling glider
V, R, dt = 25.0, 64.0, 1.0
omega = V / R
w_from_deg, W = 250.0, 4.0
w_to = np.deg2rad((w_from_deg + 180) % 360)          # direction wind blows TO (compass)
wE, wN = W * np.sin(w_to), W * np.cos(w_to)
T = 6 * 2 * np.pi / omega
t = np.arange(0, T, dt)
hdg = omega * t                                        # compass heading, clockwise-ish
vaE, vaN = V * np.sin(hdg), V * np.cos(hdg)
E = np.cumsum((vaE + wE) * dt); N = np.cumsum((vaN + wN) * dt)
E_n = E + rng.normal(0, 1.5, E.size); N_n = N + rng.normal(0, 1.5, N.size)
vE = savgol_filter(E_n, 7, 2, deriv=1, delta=dt); vN = savgol_filter(N_n, 7, 2, deriv=1, delta=dt)
gs = np.hypot(vE, vN)[5:-5]; trk = (np.degrees(np.arctan2(vE, vN)) % 360)[5:-5]


def gs_model(th, V0, Wf, thw):
    return V0 + Wf * np.cos(np.radians(th - thw))


p, _ = curve_fit(gs_model, trk, gs, p0=[25, 3, 60])
V_fit, W_fit, thw_fit = p
if W_fit < 0:
    W_fit, thw_fit = -W_fit, thw_fit + 180
from_fit = (thw_fit + 180) % 360

# circle drift: fit a circle per turn (Kasa), regress centres
period = int(round(2 * np.pi / omega / dt))
cents, ctimes = [], []
for k in range(0, E_n.size - period + 1, period):
    x, y = E_n[k:k + period], N_n[k:k + period]
    A = np.c_[2 * x, 2 * y, np.ones_like(x)]
    sol, *_ = np.linalg.lstsq(A, x ** 2 + y ** 2, rcond=None)
    cents.append(sol[:2]); ctimes.append(t[k:k + period].mean())
cents = np.array(cents); ctimes = np.array(ctimes)
dE = np.polyfit(ctimes, cents[:, 0], 1)[0]; dN = np.polyfit(ctimes, cents[:, 1], 1)[0]
W_drift = np.hypot(dE, dN); from_drift = (np.degrees(np.arctan2(dE, dN)) + 180) % 360
with open(OUT + "wind_results.txt", "w") as f:
    f.write(f"true: {W:.2f} m/s from {w_from_deg:.0f}\n")
    f.write(f"sine fit: {W_fit:.2f} m/s from {from_fit:.1f}\n")
    f.write(f"drift: {W_drift:.2f} m/s from {from_drift:.1f}\n")

# ---------------------------------------------------------------- Fig 4: circling
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.0, 3.0), gridspec_kw={"width_ratios": [1, 1.25]})
a1.plot(E_n, N_n, color=BLUE, lw=0.9, label="GNSS track")
a1.plot(cents[:, 0], cents[:, 1], "o", ms=5, color=ORANGE, mec="white", mew=1.2, label="fitted circle centres")
a1.annotate("", xy=cents[-1], xytext=cents[0],
            arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=1.6))
a1.set_aspect("equal"); a1.set_xlabel("East (m)"); a1.set_ylabel("North (m)")
a1.set_title("(a) Circles drift with the wind")
a1.legend(loc="upper left", fontsize=7); synth_note(a1)
th = np.linspace(0, 360, 361)
a2.plot(trk, gs, "o", ms=3, color=BLUE, alpha=0.55, mec="none", label="ground speed samples")
a2.plot(th, gs_model(th, *p), color=ORANGE, lw=2, label="fit, Eq. (2)")
a2.set_xlim(0, 360); a2.set_xticks(range(0, 361, 90))
a2.set_xlabel("Track angle (deg)"); a2.set_ylabel("Ground speed (m/s)")
a2.set_title("(b) Ground speed vs track angle")
a2.legend(loc="lower left", fontsize=7); synth_note(a2)
fig.tight_layout(); fig.savefig(OUT + "fig4_circling.pdf"); plt.close(fig)

# ---------------------------------------------------------------- Fig 5: sampling + ACF
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.0, 2.8))
seg = slice(0, 2 * period)
a1.plot(E[seg], N[seg], color=GRAY, lw=1, label="true path")
a1.plot(E_n[seg], N_n[seg], "o-", ms=2.5, lw=0.8, color=BLUE, label="1 s logging")
a1.plot(E_n[seg][::5], N_n[seg][::5], "s--", ms=4.5, lw=1.2, color=ORANGE, label="5 s logging")
a1.set_aspect("equal"); a1.set_xlabel("East (m)"); a1.set_ylabel("North (m)")
a1.set_title("(a) Two circles at 1 s and 5 s logging")
a1.legend(loc="upper left", fontsize=7); synth_note(a1)
x = gs - gs.mean()
acf = np.array([np.sum(x[:x.size - k] * x[k:]) for k in range(61)]) / np.sum(x * x)
a2.axhline(0, color=GRAY, lw=0.8)
a2.vlines(range(61), 0, acf, color=BLUE, lw=1.4)
a2.axhspan(-1.96 / np.sqrt(x.size), 1.96 / np.sqrt(x.size), color=GRID, alpha=0.8, lw=0)
pk = int(round(2 * np.pi / omega))
a2.annotate(f"lag ≈ {pk} s = one circle", xy=(pk, acf[pk]), xytext=(pk + 8, 0.75),
            fontsize=7.5, color=TXT, arrowprops=dict(arrowstyle="-", color=TXT2, lw=0.8))
a2.set_xlabel("Lag (s)"); a2.set_ylabel("Autocorrelation")
a2.set_title("(b) ACF of ground speed while circling"); synth_note(a2, "lower left")
fig.tight_layout(); fig.savefig(OUT + "fig5_sampling_acf.pdf"); plt.close(fig)

# ---------------------------------------------------------------- Fig 6: segmentation
phases = [("cruise", 90), ("circle", 110), ("cruise", 120), ("circle", 140), ("cruise", 80)]
tr = []
for ph, n in phases:
    base = 14.0 if ph == "circle" else 0.0
    tr.append(base + rng.normal(0, 2.2 if ph == "cruise" else 2.6, n)
              + (rng.normal(0, 4, n) * (rng.random(n) < 0.06) if ph == "cruise" else 0))
tr = np.concatenate(tr); ts = np.arange(tr.size)
trs = savgol_filter(tr, 11, 2)
thresh = (np.convolve(trs > 8, np.ones(25), "same") / 25) > 0.8
bk = rpt.Pelt(model="l2", min_size=15).fit(trs).predict(pen=3000)
true_bk = np.cumsum([n for _, n in phases])[:-1]
fig, ax = plt.subplots(figsize=(7.0, 2.6))
for (ph, n), s in zip(phases, np.r_[0, true_bk]):
    if ph == "circle":
        ax.axvspan(s, s + n, color="#eef4fc", lw=0)
ax.plot(ts, tr, color=GRAY, lw=0.6, label="turn rate (raw)")
ax.plot(ts, trs, color=BLUE, lw=1.6, label="turn rate (Savitzky–Golay)")
ax.axhline(8, color=TXT2, lw=0.9, ls=":")
ax.text(ts[-1], 8.6, "8 °/s threshold", ha="right", fontsize=7, color=TXT2)
for i, b in enumerate(bk[:-1]):
    ax.axvline(b, color=ORANGE, lw=1.4, ls="--", label="PELT change points" if i == 0 else None)
ax.fill_between(ts, -12, -9, where=thresh, color=AQUA, lw=0, label="threshold rule: circling")
ax.text(5, 22, "shaded = true circling", fontsize=7, color=TXT2)
ax.set_ylim(-13, 25); ax.set_xlim(0, ts[-1])
ax.set_xlabel("Time (s)"); ax.set_ylabel("Turn rate (°/s)")
ax.legend(loc="upper center", ncol=4, fontsize=7, bbox_to_anchor=(0.5, 1.17))
synth_note(ax, "lower right")
fig.tight_layout(); fig.savefig(OUT + "fig6_segmentation.pdf"); plt.close(fig)

# ---------------------------------------------------------------- Fig 7: anomaly types
n = 600; ta = np.arange(n)
alt = 1200 + 0.9 * ta + 25 * np.sin(ta / 25) + rng.normal(0, 1.5, n)
obs = alt.copy()
spikes = [110, 340, 470]; obs[spikes] += [70, -60, 55]
fz = slice(200, 250); obs[fz] = obs[200]
dr = slice(380, 460); obs[dr] += np.linspace(0, 45, 80)
win = 31
pad = np.pad(obs, win // 2, mode="edge")
med = np.array([np.median(pad[i:i + win]) for i in range(n)])
mad = np.array([np.median(np.abs(pad[i:i + win] - med[i])) for i in range(n)])
rz = 0.6745 * (obs - med) / np.maximum(mad, 1e-6)
flag = np.abs(rz) > 3.5
# frozen detector: zero first difference over >= 5 samples
d0 = np.r_[1, np.abs(np.diff(obs))] < 1e-9
frozen = np.convolve(d0, np.ones(5), "same") >= 5
fig, (a1, a2) = plt.subplots(2, 1, figsize=(7.0, 4.2), sharex=True,
                             gridspec_kw={"height_ratios": [1.4, 1]})
a1.axvspan(fz.start, fz.stop, color="#fff4ee", lw=0); a1.axvspan(dr.start, dr.stop, color="#f4f1fd", lw=0)
a1.plot(ta, obs, color=BLUE, lw=1.1, label="observed altitude")
a1.plot(ta, alt, color=GRAY, lw=0.8, ls="--", label="true altitude")
a1.plot(ta[spikes], obs[spikes], "o", ms=6, color=RED, mec="white", mew=1.2, label="injected spikes")
a1.text(225, alt.min() + 5, "frozen\n(subsequence)", ha="center", fontsize=7, color=TXT)
a1.text(420, alt.min() + 5, "drift\n(subsequence)", ha="center", fontsize=7, color=TXT)
a1.text(110, obs[110] + 12, "point", ha="center", fontsize=7, color=TXT)
a1.set_ylabel("Altitude (m)"); a1.legend(loc="upper left", fontsize=7); synth_note(a1)
a1.set_title("(a) Injected fault types")
a2.plot(ta, rz, color=BLUE, lw=1)
a2.axhspan(-3.5, 3.5, color=GRID, alpha=0.7, lw=0)
a2.plot(ta[flag], rz[flag], "o", ms=4, color=RED, mec="white", mew=0.8, label="MAD flag, |z| > 3.5")
a2.plot(ta[frozen], np.full(frozen.sum(), -9), "|", ms=7, color=ORANGE, label="rule: zero change ≥ 5 s")
a2.set_ylim(-11, 11); a2.set_xlabel("Time (s)"); a2.set_ylabel("Robust z-score")
a2.set_title("(b) Rolling median + MAD catches spikes; a rule catches the freeze; the slow drift is missed until its abrupt end")
a2.legend(loc="upper left", fontsize=7, ncol=2)
fig.tight_layout(); fig.savefig(OUT + "fig7_anomaly_types.pdf"); plt.close(fig)

# ---------------------------------------------------------------- Fig 8: PA%K on random scores
n = 20000
lab = np.zeros(n, bool)
starts = rng.choice(np.arange(0, n - 300), 25, replace=False)
segs = []
for s in starts:
    L = int(rng.integers(40, 250)); lab[s:s + L] = True; segs.append((s, s + L))
merged, cur = [], None
idx = np.flatnonzero(np.diff(np.r_[0, lab.astype(int), 0]))
segs = list(zip(idx[::2], idx[1::2]))


def f1_at(pred):
    tp = np.sum(pred & lab); fp = np.sum(pred & ~lab); fn = np.sum(~pred & lab)
    return 0 if tp == 0 else 2 * tp / (2 * tp + fp + fn)


def pak(pred, K):
    p = pred.copy()
    for s, e in segs:
        if p[s:e].mean() * 100 > K or (K == 0 and p[s:e].any()):
            p[s:e] = True
    return p


Ks = [0, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
score = rng.random(n)
res = []
for K in Ks:
    best = 0
    for q in np.linspace(0.5, 0.999, 60):
        pred = score > q
        pk_ = pak(pred, K) if K < 100 else pred
        best = max(best, f1_at(pk_))
    res.append(best)
fig, ax = plt.subplots(figsize=(4.6, 2.7))
ax.plot(Ks, res, "o-", color=ORANGE, ms=5, mec="white", mew=1.2)
ax.annotate(f"PA (K = 0): F1 = {res[0]:.2f}", xy=(0, res[0]), xytext=(18, res[0] - 0.02),
            fontsize=7.5, color=TXT, arrowprops=dict(arrowstyle="-", color=TXT2, lw=0.8))
ax.annotate(f"point-wise (K = 100): F1 = {res[-1]:.2f}", xy=(100, res[-1]), xytext=(30, res[-1] - 0.16),
            fontsize=7.5, color=TXT, arrowprops=dict(arrowstyle="-", color=TXT2, lw=0.8))
ax.set_ylim(0, 1); ax.set_xlabel("K (% of a segment that must be flagged)")
ax.set_ylabel("Best F1 of a random detector")
synth_note(ax, "lower left")
fig.tight_layout(); fig.savefig(OUT + "fig8_pak.pdf"); plt.close(fig)
with open(OUT + "wind_results.txt", "a") as f:
    f.write(f"random PA F1={res[0]:.3f}, pointwise={res[-1]:.3f}, anomaly share={lab.mean():.3f}\n")
print(open(OUT + "wind_results.txt").read())
