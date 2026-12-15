# What I tried

## Step 3: circling detection

| Version | Idea | What happened | Decision |
|---|---|---|---|
| v1 threshold | Rolling median of the turn rate magnitude above a threshold, segments of at least 30 s, gaps under 10 s bridged | First tuning grid (6-10 deg/s) chose its lowest value, so the grid was extended. Final: 4 deg/s, 15 s window | Simple and most robust to coarser sampling |
| v2 window (Weinzierl et al., 2016) | Consistent turn direction and more than 180 deg of turn on each side of the window centre | Stork settings (19 fixes, 180 deg) do not fit gliders, which circle more slowly. Half-window set in seconds; tuned to 20 s and 90 deg. Window marking extends segments, so boundaries are 8-10 s too long | Kept as a literature baseline, not used for wind estimation |
| v3 PELT (Killick et al., 2012) | Change points in the signed turn rate, segment labelled circling if its mean turn rate is at least a threshold | The ruptures library was too slow on 30,000-sample flights (over 2 minutes for one flight). Wrote a vectorised PELT for the squared-error cost: under 1 s per flight. Tuned: penalty factor 80, label threshold 4 deg/s | Sharpest boundaries (about 1 s error) |
| v4 consensus | Circling only where v1 and v3 agree | Slightly fewer, slightly shorter segments; highest precision | **Used for wind estimation** (clean boundaries matter for the wind fits) |

**Synthetic data was too easy at first.** The first synthetic flights circled at 10-20 deg/s and all methods scored F1 of about 0.99. On real flight F10 (Bitterwasser, 15/12), circling at 7-9 deg/s, v2 agreed with v1 on only 69% of the circling time (IoU 0.69). The synthetic range was widened to 6-20 deg/s and all methods retuned. Agreement on that flight rose to 0.86 (v1-v2) and 0.96 (v1-v3).

**Remaining limits.** Thermals shorter than 30 s (a single fast circle) are missed by design: event recall is about 0.94 on synthetic data. The ridge flight (F13, Worcester, 15/12) has almost no circling and is excluded from wind estimation.

## Step 4: wind estimation

Four estimators, one estimate per thermal (v4 consensus segments with at least 360 deg of turn: 503 thermals in 13 flights).

| Method | Idea | Result |
|---|---|---|
| A ground-speed fit | gs = V + W cos(track - theta); solved as a linear least-squares problem | Assumes constant airspeed; error grows with airspeed variation |
| B circle drift | Kasa circle fit per full turn, linear regression of the centres on time | Needs 2+ full circles; worst on real data (circle shapes are irregular) |
| C airspeed variance (Weinzierl et al., 2016) | Wind that makes \|vg - w\| most constant (Nelder-Mead) | Almost identical to A. Simplified: plain variance instead of their AR(1) airspeed model |
| D airspeed-aided fit | \|vg - w\| = k * TAS, robust least squares for wE, wN, k | Best everywhere. Uses the logged airspeed; k absorbs calibration error |

**No heading in IGC files.** The planned "wind triangle per sample" (Langelaan et al., 2011) needs the air-velocity direction, which IGC logs do not contain. Method D uses the airspeed magnitude as a constraint over a whole thermal instead.

**Synthetic test was too kind to method D at first.** With a perfect logged airspeed, D had 0.21 m/s median error. Real airspeed sensors have calibration error, lag and noise, so the synthetic logger now adds a scale error (0.95-1.05), a 0-2 s lag and 1 km/h noise. D's error rose to 0.49 m/s; it is still the best method. The synthetic airspeed variation in thermals (median std 6.7 km/h) matches the real flights (6.1 km/h).

**Flight-computer wind is a reference, not ground truth.** It is computed on board from the same GPS and airspeed sensors, probably with a similar method, so agreement with it is partly circular. Synthetic flights (known wind) and ERA5 (step 6) are the independent checks.

**Finding: logged airspeed reads about 7% high.** The fitted scale factor k has a median of 0.93 (IQR 0.89-0.97): the horizontal air-relative speed seen by GPS is lower than the logged TAS. Possible causes: pitot position error in turns, or the TAS definition used by the logger. Without k, method D would be biased.

**Glider pairs show natural wind variability.** For 148 pairs of thermals from different gliders (less than 20 km, 15 min and 500 m apart), estimates differ by about 2.1 m/s (median), for every method and for the flight computers too. Real wind varies that much between nearby thermals, which limits any per-thermal comparison.

## Step 5: anomaly detection

Seven fault types were injected into the real flights (0.5 per type per flight hour; 3-8 % of fixes).
Thresholds were tuned on 7 training flights and reported on the other 7 (split by flight).

| Version | What happened | Decision |
|---|---|---|
| Rolling median + MAD (M) | z-scores exploded: whole-metre altitude and smooth airspeed give a rolling MAD of zero | Added a noise floor per feature (sensor resolution). Still weak: a 31 s window adapts to slow faults |
| MAD per flight phase (M2) | One median and MAD per phase (circling / cruise), the contextual idea from Chandola et al. (2009) | Much better than M; kept |
| Isolation Forest (I) | Good at spikes, but at an acceptable alarm rate it misses most faults; no notion of time | Kept as the ML comparison; does not beat simple rules |
| Slow-fault detector (S) | Added after M, M2 and I all missed drift and bias: 60 s median of the GPS-baro and airspeed-groundspeed residuals, scaled per phase | Only detector that finds drift and bias (about 50 %) |
| Ensemble E = R or M2 or S | Combines the strengths | **Best: F1 0.58, 6 alarms per hour** |

**Thresholds by F1 alone are not usable.** The F1-optimal thresholds gave 30-70 alarms per flight hour on flights without faults. A second threshold rule was added: at most 2 alarms per hour on the training flights without faults ("alarm budget"). The table reports those.

**Irregular sampling caused false alarms.** Two LXNAV loggers (flights F02 and F06) log 2-3 % of fixes at 2 s instead of 1 s. The neighbour-difference features assumed even spacing, so every 2 s step looked like a jump: 51 and 62 alarms per hour on those flights. Interpolating between neighbours by time fixed it (ensemble alarms fell from 22 to 6 per hour). This is the "irregular sampling" open problem named by Blazquez-Garcia et al. (2021).

**Point-adjust scoring would have hidden all of this.** With "any point flagged" counting as a detection (Kim et al., 2022), a random detector "finds" 100 % of freezes, drifts and biases. With "at least half the fault flagged", it finds none.

**Many "false alarms" are real.** On the original flights the rules flag 63 events in 109 flight hours: 31 gaps in the fixes, 16 position jumps or impossible speeds, 13 periods with the barometric altitude stuck while GPS altitude changes, 1 altitude jump, 2 stuck airspeeds. These are natural anomalies, so the reported false-alarm rates are an upper bound.

## Step 6: robustness and validation

**Model wind instead of ERA5.** The plan was to compare with ERA5 through Open-Meteo. Two problems:
the build machine cannot reach open-meteo.com (network allowlist), and Open-Meteo's ERA5 archive has no
pressure-level wind (the 700 hPa values came back empty). Gliders thermal at 0.7-5.4 km, so surface wind is useless.
The Open-Meteo Historical Forecast API does have pressure-level wind (ECMWF IFS 0.25 deg analysis, 850-500 hPa).
The data was therefore fetched from a web browser with a short JavaScript snippet: 3 requests (one per day, 204 grid cells), with the
interpolation to each thermal's time and altitude done in the browser, so only 503 wind vectors had to be copied back.
`scripts/06a_fetch_model_wind.py` reproduces the same download in Python wherever the site is reachable.

**Synthetic sweeps (wind).**
- GPS noise from 0.5 to 5 m hardly changes any method: the Savitzky-Golay smoothing absorbs it.
- Logging interval from 1 to 8 s barely matters for the wind fits on synthetic circles. Ákos et al. (2008) found that 5 s logging loses circle detail; that is true for the circle shape, but a least-squares fit over many circles still recovers the wind. Real circles are less regular, so this is an optimistic result.
- More circles help the methods that need them (B: 1.24 m/s at 2-3 circles to 0.84 at 8+).
- Airspeed variation is the main error source for A and C (0.68 to 1.67 m/s); D also degrades (0.20 to 0.80) but stays best.

**Fault-size sweep (anomaly ensemble).** Position jumps of 25 m and more: always found; 10 m: 14 %.
Altitude drift over 120 s: 45 % at 50 m, 91 % at 100 m. Airspeed bias: 67 % at 20 %, 92 % at 30 %; 5 % or less is not detectable.

**Real thermals vs model wind.** All methods differ from the model by about 2.7 m/s (median); the flight computer by 2.3 m/s.
Nearby gliders differ from each other by 2.1 m/s (step 4). So the comparison is limited by how well a 25 km, hourly
model can represent the wind in one thermal, not by the methods; it cannot rank A, C and D. It does show that there is
no large systematic bias: components correlate with the model (r = 0.74 east, 0.67 north), median speed bias -0.2 to -0.4 m/s.
One exception: on 01/08 (Spain/UK) the glider estimates are about 1.5 m/s weaker than the model. Thermals in the
convective boundary layer may move slower than the free-atmosphere wind the model gives; this is a hypothesis, not tested.

## Anonymising and a reproducibility fix

Pilots are no longer named anywhere in the project: files are named `<code>_<date>_<WeGlide ID>.igc` (F01-F14, same order as before),
and `data/flights.csv` lists code, WeGlide ID, site, glider and logger. All results were rerun and compared with the previous ones:
every number is identical except the fault-size sweep, which had used Python's `hash()` for its random seed. That value changes
from run to run, so the sweep was not reproducible; it now uses a fixed CRC32 seed and gives the same result on every run.
The corrected numbers: 10 m position jumps 14 % (was 21 %), 50 m altitude drift 45 % (was 54 %), 100 m drift 91 % (was 89 %).
