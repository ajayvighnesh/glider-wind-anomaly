"""Explainer video: wind estimation and sensor anomaly detection from glider flight logs.
Usage: python3 render.py [scene_numbers...] [--still t]   (renders scenes to scenes/NN.mp4)"""
import math, os, subprocess, sys
import numpy as np
import cairocffi as cairo

W, H, FPS = 1920, 1080, 30
BG = (0x14/255, 0x21/255, 0x3D/255)
PAPER = (0.96, 0.97, 0.96)
MUTED = (0.66, 0.72, 0.82)
FAINT = (0.30, 0.37, 0.50)
BLUE = (0x25/255, 0x7D/255, 0xE0/255)
SKY = (0x7F/255, 0xB2/255, 0xF0/255)
AMBER = (0xF2/255, 0xA5/255, 0x41/255)
RED = (0xE8/255, 0x5D/255, 0x5D/255)
GREEN = (0x4C/255, 0xC3/255, 0x8A/255)
D = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "f10.npz"))

def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)

def prog(t, a, b):
    return ease((t - a) / (b - a)) if b > a else float(t >= a)

def text(c, s, x, y, size, color=PAPER, bold=False, align="left", alpha=1.0, medium=False):
    if alpha <= 0:
        return 0
    face = "Inter Medium" if medium and not bold else "Inter"
    c.select_font_face(face, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    ext = c.text_extents(s)
    w = ext[4]
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    c.set_source_rgba(*color, alpha)
    c.move_to(x, y)
    c.show_text(s)
    return w

def rrect(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()

def arrow(c, x0, y0, x1, y1, color, width=6, head=22, alpha=1.0):
    ang = math.atan2(y1 - y0, x1 - x0)
    c.set_source_rgba(*color, alpha)
    c.set_line_width(width)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    bx, by = x1 - head * 0.8 * math.cos(ang), y1 - head * 0.8 * math.sin(ang)
    c.move_to(x0, y0); c.line_to(bx, by); c.stroke()
    c.move_to(x1, y1)
    c.line_to(x1 - head * math.cos(ang - 0.42), y1 - head * math.sin(ang - 0.42))
    c.line_to(x1 - head * math.cos(ang + 0.42), y1 - head * math.sin(ang + 0.42))
    c.close_path(); c.fill()

def heading(c, t, eyebrow, title):
    a = prog(t, 0.1, 0.7)
    text(c, eyebrow.upper(), 120, 140 - 12 * (1 - a), 24, SKY, bold=True, alpha=a)
    text(c, title, 120, 205 - 12 * (1 - a), 54, PAPER, bold=True, alpha=a)

def caption(c, t, s, start=0.8):
    a = prog(t, start, start + 0.6)
    text(c, s, 120, 1000, 30, MUTED, alpha=a)

# ---------------------------------------------------------------- scenes
def s_title(c, t, T):
    a = prog(t, 0.2, 1.2)
    text(c, "PORTFOLIO PROJECT", W / 2, 360, 26, SKY, bold=True, align="center", alpha=a)
    text(c, "Wind estimation and sensor anomaly", W / 2, 470, 76, PAPER, bold=True, align="center", alpha=prog(t, 0.5, 1.5))
    text(c, "detection from glider flight logs", W / 2, 560, 76, PAPER, bold=True, align="center", alpha=prog(t, 0.7, 1.7))
    text(c, "What a circling glider's GPS track reveals about the wind,", W / 2, 660, 34, MUTED, align="center", alpha=prog(t, 1.4, 2.3))
    text(c, "and how to catch faulty sensor data first", W / 2, 708, 34, MUTED, align="center", alpha=prog(t, 1.6, 2.5))
    text(c, "Ajay Vignesh Vijayakumar Ambika  ·  M.Sc. Data and Knowledge Engineering, OVGU Magdeburg", W / 2, 900, 26, FAINT, align="center", alpha=prog(t, 2.2, 3.0))

def s_problem(c, t, T):
    heading(c, t, "The problem", "Logs record where it flew, not where the nose pointed")
    x, y = D["x"] - D["x"][0], D["y"] - D["y"][0]
    span = max(np.ptp(x), np.ptp(y))
    sc = 520 / span
    cx, cy = 1260 - (x.max() + x.min()) / 2 * sc, 600 + (y.max() + y.min()) / 2 * sc
    n = int(len(x) * prog(t, 1.0, 7.0))
    if n > 1:
        c.set_line_width(4); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.set_source_rgba(*SKY, 0.9)
        c.move_to(cx + x[0] * sc, cy - y[0] * sc)
        for i in range(1, n):
            c.line_to(cx + x[i] * sc, cy - y[i] * sc)
        c.stroke()
        px, py = cx + x[n - 1] * sc, cy - y[n - 1] * sc
        c.set_source_rgb(*PAPER); c.arc(px, py, 11, 0, 2 * math.pi); c.fill()
    wa = prog(t, 6.0, 7.2)
    if wa > 0:
        wE, wN = float(D["wE"]), float(D["wN"])
        L = 160 / math.hypot(wE, wN)
        arrow(c, 1600, 330, 1600 + wE * L * wa, 330 - wN * L * wa, AMBER, width=8, head=30)
        text(c, "wind, 5.3 m/s", 1600, 290, 28, AMBER, bold=True, align="center", alpha=wa)
    lines = [("A glider climbs by circling in a thermal.", 1.0),
             ("The wind pushes every circle sideways,", 2.4),
             ("so the track drifts.", 3.4),
             ("The log stores position, height and", 4.8),
             ("often airspeed, but no heading.", 5.6)]
    for i, (s, st) in enumerate(lines):
        text(c, s, 120, 420 + i * 62, 36, PAPER if i < 3 else MUTED, alpha=prog(t, st, st + 0.6))
    text(c, "So the wind has to come from the circles.", 120, 780, 38, AMBER, bold=True, alpha=prog(t, 7.4, 8.2))
    caption(c, t, "Real thermal: flight F10, Bitterwasser, Namibia · 217 s, 5 turns at 3,000 m", 1.5)

def s_data(c, t, T):
    heading(c, t, "The data", "14 real cross-country flights from WeGlide")
    stats = [(14, "{:,.0f}", "flights", "Spain · UK · Namibia · South Africa"),
             (360155, "{:,.0f}", "GPS fixes", "logged every 1 to 4 seconds"),
             (112, "{:,.0f}", "flight hours", "3 days, 2 seasons")]
    for i, (v, f, lab, sub) in enumerate(stats):
        x = 120 + i * 580
        a = prog(t, 0.8 + i * 0.5, 1.6 + i * 0.5)
        val = v * prog(t, 0.8 + i * 0.5, 3.0 + i * 0.5)
        rrect(c, x, 330, 520, 330, 22); c.set_source_rgba(0.11, 0.18, 0.33, a); c.fill()
        text(c, f.format(val), x + 44, 470, 96, SKY, bold=True, alpha=a)
        text(c, lab, x + 44, 540, 38, PAPER, bold=True, alpha=a)
        text(c, sub, x + 44, 600, 26, MUTED, alpha=a)
    text(c, "12 of 14 log true airspeed  ·  most also log the flight computer's own wind", 120, 790, 34, PAPER, alpha=prog(t, 3.6, 4.4))
    caption(c, t, "I wrote my own parser to read every sensor channel in the IGC files", 4.6)

def s_pipeline(c, t, T):
    heading(c, t, "The pipeline", "Six steps, from raw files to validated results")
    steps = [("1", "Data", "parse IGC"), ("2", "Cleaning", "grid, kinematics"), ("3", "Circling", "find thermals"),
             ("4", "Wind", "4 methods"), ("5", "Anomalies", "faulty sensors"), ("6", "Validation", "check it all")]
    bw, gap = 250, 42
    x0 = (W - (6 * bw + 5 * gap)) / 2
    for i, (n, name, sub) in enumerate(steps):
        st = 0.8 + i * 0.7
        a = prog(t, st, st + 0.5)
        x = x0 + i * (bw + gap)
        hot = i in (3, 4) and t > 5.6
        rrect(c, x, 420 - 20 * (1 - a), bw, 230, 20)
        c.set_source_rgba(*(BLUE if hot else (0.11, 0.18, 0.33)), a); c.fill()
        text(c, n, x + 28, 490, 44, SKY if not hot else PAPER, bold=True, alpha=a)
        text(c, name, x + 28, 570, 36, PAPER, bold=True, alpha=a)
        text(c, sub, x + 28, 615, 24, MUTED if not hot else PAPER, alpha=a)
        if i < 5:
            aa = prog(t, st + 0.4, st + 0.8)
            arrow(c, x + bw + 6, 535, x + bw + gap - 6, 535, FAINT, width=4, head=14, alpha=aa)
    text(c, "Before any analysis: a literature review of about 20 papers", W / 2, 790, 34, PAPER, align="center", alpha=prog(t, 5.2, 6.0))
    caption(c, t, "The two analysis steps, wind and anomalies, are the core of the project", 5.8)

def s_circling(c, t, T):
    heading(c, t, "Step 3", "Find the circles: turn rate over time")
    tt, tr = D["tr_t"], np.nan_to_num(D["tr"])
    px0, px1, py0, py1 = 140, 1780, 330, 820
    ymax = 30.0
    def X(v): return px0 + (v - tt.min()) / (tt.max() - tt.min()) * (px1 - px0)
    def Y(v): return (py0 + py1) / 2 - v / ymax * (py1 - py0) / 2
    c.set_source_rgba(*FAINT, 1); c.set_line_width(1.5)
    c.move_to(px0, Y(0)); c.line_to(px1, Y(0)); c.stroke()
    ta = prog(t, 3.0, 3.8)
    if ta > 0:
        c.set_source_rgba(*AMBER, 0.12 * ta)
        c.rectangle(px0, Y(4), px1 - px0, Y(-4) - Y(4)); c.fill()
        text(c, "± 4 °/s threshold", px1, Y(4) - 14, 24, AMBER, align="right", alpha=ta)
    circ = np.abs(tr) > 4
    ha = prog(t, 4.2, 5.2)
    if ha > 0:
        i = 0
        while i < len(tt):
            if circ[i]:
                j = i
                while j < len(tt) and circ[j]: j += 1
                if tt[j - 1] - tt[i] > 30:
                    c.set_source_rgba(*BLUE, 0.28 * ha)
                    c.rectangle(X(tt[i]), py0, X(tt[j - 1]) - X(tt[i]), py1 - py0); c.fill()
                i = j
            else:
                i += 1
    n = int(len(tt) * prog(t, 0.8, 3.2))
    if n > 1:
        c.set_source_rgba(*SKY, 1); c.set_line_width(2.5); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.move_to(X(tt[0]), Y(np.clip(tr[0], -ymax, ymax)))
        for i in range(1, n):
            c.line_to(X(tt[i]), Y(np.clip(tr[i], -ymax, ymax)))
        c.stroke()
    text(c, "20 minutes of flight F10", px0, py1 + 46, 24, MUTED, alpha=prog(t, 0.8, 1.4))
    text(c, "Threshold rule + PELT change points", 140, 945, 34, PAPER, bold=True, alpha=prog(t, 5.4, 6.0))
    text(c, "F1 0.99 on synthetic test flights  ·  600 thermals found in the real flights", 140, 1000, 30, MUTED, alpha=prog(t, 6.0, 6.6))

def s_wind(c, t, T):
    heading(c, t, "Step 4", "In velocity space, the circle's centre is the wind")
    vE, vN, gs, trk = D["vE"], D["vN"], D["gs"], D["trk"]
    wE, wN = float(D["wE"]), float(D["wN"])
    cx, cy, sc = 520, 620, 8.0
    c.set_source_rgba(*FAINT, 1); c.set_line_width(1.5)
    c.move_to(cx - 290, cy); c.line_to(cx + 290, cy); c.stroke()
    c.move_to(cx, cy - 290); c.line_to(cx, cy + 290); c.stroke()
    text(c, "east", cx + 300, cy + 8, 22, MUTED)
    text(c, "north", cx + 12, cy - 300, 22, MUTED)
    n = int(len(vE) * prog(t, 0.8, 5.0))
    for i in range(n):
        c.set_source_rgba(*SKY, 0.75); c.arc(cx + vE[i] * sc, cy - vN[i] * sc, 5, 0, 2 * math.pi); c.fill()
    fa = prog(t, 5.2, 6.2)
    if fa > 0:
        r = float(np.median(np.hypot(vE - wE, vN - wN)))
        c.set_source_rgba(*PAPER, 0.8 * fa); c.set_line_width(3)
        c.arc(cx + wE * sc, cy - wN * sc, r * sc, 0, 2 * math.pi); c.stroke()
        arrow(c, cx, cy, cx + wE * sc, cy - wN * sc, AMBER, width=8, head=22, alpha=fa)
        c.set_source_rgba(*AMBER, fa); c.arc(cx + wE * sc, cy - wN * sc, 7, 0, 2 * math.pi); c.fill()
        text(c, "wind", cx + wE * sc - 20, cy - wN * sc + 52, 28, AMBER, bold=True, align="right", alpha=fa)
    text(c, "each dot = one second of ground velocity", cx, 1005, 24, MUTED, align="center", alpha=prog(t, 0.8, 1.4))
    # right panel: ground speed vs track
    px0, px1, py0, py1 = 1080, 1800, 420, 860
    a2 = prog(t, 6.6, 7.4)
    if a2 > 0:
        text(c, "Ground speed against track direction", px0, 380, 30, PAPER, bold=True, alpha=a2)
        c.set_source_rgba(*FAINT, a2); c.set_line_width(1.5)
        c.move_to(px0, py1); c.line_to(px1, py1); c.stroke()
        g0, g1 = gs.min() - 1, gs.max() + 1
        k = int(len(gs) * prog(t, 7.0, 9.5))
        for i in range(k):
            c.set_source_rgba(*SKY, 0.7)
            c.arc(px0 + trk[i] / 360 * (px1 - px0), py1 - (gs[i] - g0) / (g1 - g0) * (py1 - py0), 4.5, 0, 2 * math.pi); c.fill()
        sa = prog(t, 9.5, 10.3)
        if sa > 0:
            ws, wfrom = math.hypot(wE, wN), math.degrees(math.atan2(wE, wN)) % 360
            tasm = float(np.median(np.hypot(vE - wE, vN - wN)))
            c.set_source_rgba(*AMBER, sa); c.set_line_width(4)
            for j in range(0, 361, 3):
                g = tasm + ws * math.cos(math.radians(j - wfrom))
                X, Y = px0 + j / 360 * (px1 - px0), py1 - (g - g0) / (g1 - g0) * (py1 - py0)
                (c.move_to if j == 0 else c.line_to)(X, Y)
            c.stroke()
        text(c, "0°", px0, py1 + 36, 22, MUTED, alpha=a2)
        text(c, "360°", px1, py1 + 36, 22, MUTED, align="right", alpha=a2)
        text(c, "fast downwind, slow upwind: a sine wave", px0, py1 + 90, 28, MUTED, alpha=prog(t, 9.8, 10.5))
    text(c, "Wind from 56°, 5.3 m/s  ·  flight computer: 58°, 5.4 m/s", 1080, 1010, 28, AMBER, bold=True, alpha=prog(t, 10.6, 11.3))

def bars(c, t, items, x0, y0, bw, gap, maxv, start, unit, fmt="{:.2f}", best=None, height=420):
    for i, (lab, v, col) in enumerate(items):
        a = prog(t, start + i * 0.35, start + i * 0.35 + 0.9)
        y = y0 + i * (bw + gap)
        L = v / maxv * height * a
        text(c, lab, x0 - 24, y + bw * 0.68, 30, PAPER, align="right", alpha=prog(t, start, start + 0.5))
        rrect(c, x0, y, max(L, 8), bw, 8); c.set_source_rgba(*col, 1); c.fill()
        text(c, fmt.format(v * a) + unit, x0 + L + 18, y + bw * 0.68, 30, PAPER, bold=(lab == best), alpha=a)

def s_methods(c, t, T):
    heading(c, t, "Result: wind", "Using the logged airspeed cuts the error by more than half")
    items = [("A  ground-speed sine fit", 1.28, FAINT), ("B  circle drift", 0.86, FAINT),
             ("C  airspeed variance", 1.25, FAINT), ("D  airspeed-aided fit", 0.49, AMBER)]
    text(c, "Median wind error on synthetic flights with known wind", 720, 330, 28, MUTED, alpha=prog(t, 0.6, 1.2))
    bars(c, t, items, 720, 380, 78, 34, 1.4, 1.0, " m/s", best="D  airspeed-aided fit", height=760)
    text(c, "On 310 real thermals, D agrees with the gliders' flight computers to within 0.69 m/s", 120, 900, 32, PAPER, alpha=prog(t, 4.0, 4.8))
    caption(c, t, "D: |ground velocity − wind| = k · logged airspeed, fitted over the whole thermal", 5.0)

def s_anomaly(c, t, T):
    heading(c, t, "Step 5", "Catch faulty sensor data before it spoils the wind")
    rng = np.random.default_rng(3)
    s = np.linspace(0, 300, 600)
    base = 1500 + 2.0 * s + 40 * np.sin(s / 25)
    gps = base + rng.normal(0, 4, s.size)
    baro = base + rng.normal(0, 2, s.size) - 15
    gps[(s > 70) & (s < 74)] += 260
    fz = (s > 140) & (s < 190); baro[fz] = baro[np.argmax(s > 140)]
    dr = s > 225; baro[dr] += (s[dr] - 225) * 2.4
    px0, px1, py0, py1 = 140, 1140, 330, 820
    lo, hi = base.min() - 60, base.max() + 320
    def X(v): return px0 + v / 300 * (px1 - px0)
    def Y(v): return py1 - (v - lo) / (hi - lo) * (py1 - py0)
    n = int(s.size * prog(t, 0.8, 3.6))
    for arr, col, lab, ly in ((gps, SKY, "GPS altitude", 0), (baro, PAPER, "barometric altitude", 1)):
        if n > 1:
            c.set_source_rgba(*col, 0.95); c.set_line_width(3); c.set_line_join(cairo.LINE_JOIN_ROUND)
            c.move_to(X(s[0]), Y(arr[0]))
            for i in range(1, n): c.line_to(X(s[i]), Y(arr[i]))
            c.stroke()
        c.set_source_rgba(*col, prog(t, 0.8, 1.4)); c.rectangle(px0 + ly * 300, py1 + 40, 26, 6); c.fill()
        text(c, lab, px0 + 36 + ly * 300, py1 + 50, 24, MUTED, alpha=prog(t, 0.8, 1.4))
    for (a0, a1, lab), st in zip(((68, 78, "spike"), (140, 190, "frozen"), (225, 300, "drift")), (4.0, 4.6, 5.2)):
        a = prog(t, st, st + 0.5)
        c.set_source_rgba(*RED, 0.22 * a); c.rectangle(X(a0), py0, X(a1) - X(a0), py1 - py0); c.fill()
        text(c, lab, (X(a0) + X(a1)) / 2, py0 - 14, 26, RED, bold=True, align="center", alpha=a)
    text(c, "7 fault types injected into real flights", 1260, 330, 30, PAPER, bold=True, alpha=prog(t, 5.8, 6.4))
    text(c, "Detection F1 on held-out test flights", 1260, 372, 24, MUTED, alpha=prog(t, 5.8, 6.4))
    items = [("Ensemble", 0.58, GREEN), ("Slow-fault", 0.48, FAINT), ("Rules", 0.45, FAINT),
             ("Robust z", 0.37, FAINT), ("Isol. Forest", 0.08, RED)]
    bars(c, t, items, 1470, 410, 52, 22, 0.6, 6.2, "", best="Ensemble", height=300)
    text(c, "Physics-based rules beat Isolation Forest", 120, 990, 34, AMBER, bold=True, alpha=prog(t, 8.6, 9.3))

def s_lessons(c, t, T):
    heading(c, t, "Validation and lessons", "Real data kept exposing gaps in my tests")
    cards = [("Slow circling", "window rule matched 69 % → retuned to 96 %"),
             ("Too-perfect airspeed", "0.21 m/s was too good → honest 0.49 m/s"),
             ("Irregular sampling", "22 false alarms per hour → cut to 6")]
    for i, (h, s) in enumerate(cards):
        x = 120 + i * 580
        a = prog(t, 0.8 + i * 0.6, 1.5 + i * 0.6)
        rrect(c, x, 330, 520, 250, 22); c.set_source_rgba(0.11, 0.18, 0.33, a); c.fill()
        text(c, h, x + 40, 420, 38, PAPER, bold=True, alpha=a)
        words = s.split(" → ")
        text(c, words[0] + " →", x + 40, 480, 27, MUTED, alpha=a)
        text(c, words[1], x + 40, 525, 27, AMBER, bold=True, alpha=a)
    text(c, "ECMWF model wind: about 2.7 m/s from every method, close to the 2.1 m/s between nearby gliders", 120, 690, 30, PAPER, alpha=prog(t, 3.2, 3.9))
    text(c, "Next: Kalman filter between thermals · per-flight airspeed lag · more gliders per day", 120, 760, 30, MUTED, alpha=prog(t, 4.2, 4.9))
    caption(c, t, "Every iteration is documented; one script reproduces every number in about two minutes", 5.2)

def s_end(c, t, T):
    a = prog(t, 0.3, 1.2)
    text(c, "Code, report and slides", W / 2, 430, 40, MUTED, align="center", alpha=a)
    text(c, "github.com/ajayvighnesh/glider-wind-anomaly", W / 2, 530, 62, SKY, bold=True, align="center", alpha=prog(t, 0.6, 1.5))
    text(c, "Ajay Vignesh Vijayakumar Ambika", W / 2, 700, 36, PAPER, bold=True, align="center", alpha=prog(t, 1.2, 2.0))
    text(c, "ajayvighnesh28@gmail.com  ·  linkedin.com/in/ajay-vignesh-bbaa91291", W / 2, 756, 28, MUTED, align="center", alpha=prog(t, 1.4, 2.2))

SCENES = [(s_title, 6.0), (s_problem, 10.5), (s_data, 7.5), (s_pipeline, 8.5), (s_circling, 8.5),
          (s_wind, 13.0), (s_methods, 8.5), (s_anomaly, 11.5), (s_lessons, 8.5), (s_end, 6.0)]

def frame(fn, t, T):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surf)
    c.set_source_rgb(*BG); c.paint()
    c.set_antialias(cairo.ANTIALIAS_BEST)
    fn(c, t, T)
    fade = min(1.0, t / 0.4, (T - t) / 0.4)
    if fade < 1:
        c.set_source_rgba(*BG, 1 - max(fade, 0)); c.paint()
    return surf

def render(i):
    fn, T = SCENES[i]
    os.makedirs("scenes", exist_ok=True)
    tmp, out = f"scenes/{i:02d}.tmp.mp4", f"scenes/{i:02d}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for k in range(int(round(T * FPS))):
        p.stdin.write(bytes(frame(fn, k / FPS, T).get_data()))
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, out)

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--still" in args:
        k = args.index("--still"); tt = float(args[k + 1]); ids = [int(a) for a in args[:k]]
        for i in ids:
            frame(SCENES[i][0], tt, SCENES[i][1]).write_to_png(f"still_{i:02d}.png")
    else:
        for i in ([int(a) for a in args] or range(len(SCENES))):
            render(i)
