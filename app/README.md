# Thermal Wind – web app

A browser app built on this project: drop a glider flight log (IGC) and it
finds the thermals, estimates the wind in each one and checks the logger's
sensors for faults. Everything runs in the browser; the file is never uploaded.

**Run it:** open `index.html` through any local web server, for example
`python3 -m http.server` in this folder and then http://localhost:8000.
"Try an example flight" loads `examples/F10_Bitterwasser.igc`.

| File | What it holds |
|---|---|
| `core.js` | Analysis: IGC parser, cleaning, Savitzky–Golay kinematics, circling detection (tuned threshold rule), wind methods A and D, physical sensor rules |
| `app.js` | Interface: upload, map, height chart, sensor report, thermal table, CSV copy |
| `head.html`, `body.html` | Page layout and styles |
| `build.sh` | Joins the parts into `index.html` |

It is a simplified port of the Python pipeline: circling uses the threshold
rule only (no PELT), and the wind uses methods A and D. On the 14 project
flights it finds within a few thermals of the Python pipeline and gives the
same median wind to within about 0.2 m/s.
