// Builds the 6-slide summary deck as a .pptx.  Usage: npm install pptxgenjs && node docs/slides/build.js
const pptxgen = require("pptxgenjs");


const path = require("path");
const FIG = path.join(__dirname, "../../reports/figures") + "/";
const THEME = {
  name: "Glider wind",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "14213D", lt1: "FFFFFF", dk2: "4A5568", lt2: "F4F6F9",
    accent1: "1F66C1", accent2: "7FB2F0", accent3: "E9F1FB", accent4: "1D2D4F",
    accent5: "C9D6EA", accent6: "6B7480", hlink: "1F66C1", folHlink: "6B7480",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";            // 13.33 x 7.5 in
pres.title = "Wind estimation and sensor anomaly detection from glider flight logs";
pres.author = "Ajay Vignesh Vijayakumar Ambika";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = { text1: HEX.dk1, text2: HEX.dk2, background1: HEX.lt1, background2: HEX.lt2,
  accent1: HEX.accent1, accent2: HEX.accent2, accent3: HEX.accent3, accent4: HEX.accent4, accent5: HEX.accent5, accent6: HEX.accent6 };

const M = 0.67;                         // side margin
const W = 13.333 - 2 * M;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "DARK",
  background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "eyebrow", type: "body", x: M, y: 0.55, w: W, h: 0.35, fontSize: 12, bold: true, charSpacing: 2, color: C.accent2, margin: 0 }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.95, w: W, h: 0.75, fontSize: 32, bold: true, color: C.background1, margin: 0, valign: "top", align: "left" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt2 },
  objects: [
    { placeholder: { options: { name: "eyebrow", type: "body", x: M, y: 0.55, w: W, h: 0.35, fontSize: 12, bold: true, charSpacing: 2, color: C.accent1, margin: 0 }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.95, w: W, h: 0.75, fontSize: 32, bold: true, color: C.text1, margin: 0, valign: "top", align: "left" }, text: "" } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.4, h: 0.3, fontSize: 10, color: HEX.accent6, align: "right" },
});

function text(slide, t, o) { slide.addText(t, Object.assign({ isTextBox: true, margin: 0, color: C.text2, fontSize: 16, valign: "top" }, o)); }

// ---------------------------------------------------------------- 1 cover
pres.addSection({ title: "Project" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Project" });
s.addText("PORTFOLIO PROJECT · DECEMBER 2026", { placeholder: "eyebrow" });
text(s, "Wind estimation and sensor anomaly detection from glider flight logs",
  { x: M, y: 1.0, w: 10.5, h: 1.9, fontSize: 44, bold: true, color: C.background1, objectName: "Cover title" });
text(s, "What the GPS track and airspeed of a circling glider reveal about the wind, and how to catch faulty sensor data first.",
  { x: M, y: 3.0, w: 9.5, h: 0.9, fontSize: 20, color: C.accent5 });
[["14", "real cross-country flights"], ["360,155", "GPS fixes, 112 flight hours"], ["503", "thermals with a wind estimate"]]
  .forEach(([n, l], i) => {
    const x = M + i * 3.1;
    text(s, n, { x, y: 4.45, w: 2.9, h: 0.65, fontSize: 36, bold: true, color: C.accent2, objectName: `Stat ${i + 1}` });
    text(s, l, { x, y: 5.1, w: 2.9, h: 0.35, fontSize: 13, color: C.accent5 });
  });
text(s, "Ajay Vignesh Vijayakumar Ambika", { x: M, y: 6.05, w: 8, h: 0.35, fontSize: 16, bold: true, color: C.background1 });
text(s, "M.Sc. Data and Knowledge Engineering · Otto-von-Guericke University Magdeburg", { x: M, y: 6.42, w: 10, h: 0.3, fontSize: 13, color: C.accent5 });
s.addNotes("Introduce the project in one breath: public glider logs, two questions. Can we get the wind from them, and can we find the sensor faults that would spoil it? Everything is reproducible from one script in the repository.");

// ---------------------------------------------------------------- 2 problem
pres.addSection({ title: "Method and results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method and results" });
s.addText("THE PROBLEM", { placeholder: "eyebrow" });
s.addText("Glider logs carry wind information, and sensor faults", { placeholder: "title" });
text(s, "IGC flight logs store position and altitude, often airspeed, but never heading. So the wind has to come from circling flight, where the glider turns through every direction.",
  { x: M, y: 1.75, w: W, h: 0.75, fontSize: 16 });
const cards2 = [
  ["14 flights", "Public logs from WeGlide: Spain, United Kingdom, Namibia, South Africa; 3 days, 2 seasons"],
  ["12 of 14", "log true airspeed; 9 also log the flight computer’s own wind, decoded from LXNAV extension records"],
  ["0.2–0.9 km/h", "median gap between my computed ground speed and the logger’s own value: the derivative step is verified"],
];
const cw = (W - 2 * 0.35) / 3;
cards2.forEach(([n, t], i) => {
  const x = M + i * (cw + 0.35);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.75, w: cw, h: 2.05, rectRadius: 0.08, fill: { color: C.background1 }, line: { color: "DDE2E8", width: 1 }, objectName: `Card ${i + 1}` });
  text(s, n, { x: x + 0.3, y: 2.98, w: cw - 0.6, h: 0.55, fontSize: 28, bold: true, color: C.text1 });
  text(s, t, { x: x + 0.3, y: 3.6, w: cw - 0.6, h: 1.1, fontSize: 14 });
});
const steps = ["1 Data", "2 Cleaning", "3 Circling", "4 Wind", "5 Anomalies", "6 Validation"];
const sw = 1.62, gap = (W - 6 * sw) / 5;
steps.forEach((t, i) => {
  const x = M + i * (sw + gap), hot = i === 3 || i === 4;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 5.55, w: sw, h: 0.6, rectRadius: 0.08,
    fill: { color: hot ? C.accent1 : C.background1 }, line: { color: hot ? HEX.accent1 : "DDE2E8", width: 1 }, objectName: `Step ${i + 1}` });
  s.addText(t, { isTextBox: true, x, y: 5.55, w: sw, h: 0.6, fontSize: 14, bold: true, align: "center", valign: "middle", margin: 0, color: hot ? C.background1 : C.text1 });
  if (i < 5) s.addText("→", { isTextBox: true, x: x + sw, y: 5.55, w: gap, h: 0.6, fontSize: 16, align: "center", valign: "middle", margin: 0, color: C.accent6 });
});
text(s, "Highlighted: the two analysis steps", { x: M, y: 6.3, w: 6, h: 0.3, fontSize: 11, color: C.accent6 });
s.addNotes("The data: 14 flights, mostly LXNAV flight computers. I wrote my own parser so every extension channel, including airspeed and the computer’s wind, comes through with the right units. The ground-speed check matters: it caught a bug in my first version that biased the southern-hemisphere flights by about 7 km/h.");

// ---------------------------------------------------------------- 3 method
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method and results" });
s.addText("METHOD", { placeholder: "eyebrow" });
s.addText("Find the circles, then fit the wind", { placeholder: "title" });
text(s, "Circling: threshold rule and PELT change points, tuned on synthetic flights (F1 0.99); 600 thermals found.", { x: M, y: 1.6, w: W, h: 0.4, fontSize: 16 });
const imw = 11.4, imh = imw * 516 / 1588;
s.addImage({ path: FIG + "wind_one_thermal.png", x: (13.333 - imw) / 2, y: 2.1, w: imw, h: imh,
  altText: "One thermal of 217 seconds: the drifting circular track, ground velocities on a circle whose centre is the wind, and ground speed against track with a sine fit", objectName: "Thermal figure" });
const meth = [["A  Ground-speed fit", "sine of ground speed vs track; assumes constant airspeed", false],
  ["B  Circle drift", "motion of fitted circle centres between turns", false],
  ["C  Airspeed variance", "wind that keeps airspeed most constant (Weinzierl 2016)", false],
  ["D  Airspeed-aided", "|v_g − w| = k · TAS, with a calibration factor k", true]];
const mw = (W - 3 * 0.25) / 4;
meth.forEach(([h, d, best], i) => {
  const x = M + i * (mw + 0.25);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 5.95, w: mw, h: 1.05, rectRadius: 0.06,
    fill: { color: best ? C.accent3 : C.background1 }, line: { color: best ? HEX.accent1 : "DDE2E8", width: best ? 1.5 : 1 }, objectName: `Method ${h[0]}` });
  text(s, h, { x: x + 0.2, y: 6.05, w: mw - 0.4, h: 0.35, fontSize: 15, bold: true, color: C.text1 });
  text(s, d, { x: x + 0.2, y: 6.42, w: mw - 0.4, h: 0.55, fontSize: 12 });
});
s.addNotes("The three panels show the same thermal three ways. In velocity space the ground velocities lie on a circle, and its centre is the wind. Methods A to C need only GPS. D uses the logged airspeed as a constraint over the whole thermal, because IGC files have no heading for a per-sample wind triangle. The factor k came out at 0.93: logged airspeed reads about 7 percent high.");

// ---------------------------------------------------------------- 4 wind
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method and results" });
s.addText("RESULT: WIND", { placeholder: "eyebrow" });
s.addText("Using the logged airspeed cuts the error by more than half", { placeholder: "title" });
const stats = [["0.49 m/s", "median error of method D on synthetic flights with known wind", C.accent1],
  ["1.28 m/s", "ground-speed fit (A) on the same flights: the constant-airspeed assumption costs accuracy", C.accent6],
  ["0.69 m/s", "method D vs the flight computers’ own wind, 310 real thermals", C.accent1]];
stats.forEach(([n, l, col], i) => {
  const y = 1.95 + i * 1.6;
  text(s, n, { x: M, y, w: 5.2, h: 0.75, fontSize: 44, bold: true, color: col, objectName: `Wind stat ${i + 1}` });
  text(s, l, { x: M, y: y + 0.78, w: 5.2, h: 0.6, fontSize: 14 });
});
const fw = 6.4, fh = fw * 468 / 737;
s.addImage({ path: FIG + "wind_vs_airspeed_variation.png", x: 13.333 - M - fw, y: 2.0, w: fw, h: fh,
  altText: "Scatter of the difference between methods A and D per real thermal against airspeed standard deviation; the median difference rises from 0.27 to 1.55 m/s", objectName: "Airspeed figure" });
text(s, "On 441 real thermals, A drifts from D as airspeed varies: 0.27 → 1.55 m/s", { x: 13.333 - M - fw, y: 2.05 + fh, w: fw, h: 0.35, fontSize: 12, color: C.accent6 });
s.addNotes("The core result. On synthetic flights, where the true wind is known, D is the clear winner at 1, 2 and 4 second logging. On real data I can’t measure error directly, but the plot shows the mechanism: the more the airspeed changes inside a thermal, the more the GPS-only fit disagrees with D. That confirms the limitation flagged in the literature. Caveat: the flight computer is not ground truth; it uses the same sensors.");

// ---------------------------------------------------------------- 5 anomaly
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method and results" });
s.addText("RESULT: ANOMALIES", { placeholder: "eyebrow" });
s.addText("Simple physical rules beat Isolation Forest", { placeholder: "title" });
const hdr = (t, a) => ({ text: t, options: { bold: true, color: C.text1, align: a || "left", fill: { color: C.background1 } } });
const row = (a, b, c, win) => [a, b, c].map((t, j) => ({ text: t, options: { align: j ? "right" : "left", bold: !!win, color: win ? C.accent1 : C.text2 } }));
s.addTable([
  [hdr("Detector"), hdr("F1", "right"), hdr("Alarms per hour", "right")],
  row("R physical rules", "0.45", "0.8"),
  row("M2 robust z-score per flight phase", "0.37", "4.5"),
  row("I Isolation Forest", "0.08", "3.0"),
  row("S slow-fault detector", "0.48", "1.8"),
  row("E ensemble (R + M2 + S), best", "0.58", "6.2", true),
  row("Random baseline", "0.10", "77.5"),
], { x: M, y: 1.9, w: 6.9, colW: [4.2, 1.0, 1.7], fontSize: 15, rowH: 0.48, fill: { color: C.background1 },
  border: { type: "solid", pt: 0.75, color: "DDE2E8" }, margin: [0.06, 0.12, 0.06, 0.12], objectName: "Detector table" });
const pts = [["7 fault types", " injected into real flights; thresholds tuned on 7 flights, scored on 7 others"],
  ["All spikes, dropouts and frozen sensors", " found; slow drift and airspeed bias only about 50 %"],
  ["Honest scoring:", " with point-adjust, a random detector “finds” every drift; with half-the-fault scoring, none"]];
pts.forEach(([b, t], i) => {
  const y = 1.95 + i * 1.12;
  s.addShape(pres.shapes.OVAL, { x: 8.05, y: y + 0.05, w: 0.42, h: 0.42, fill: { color: C.accent1 }, line: { color: HEX.accent1 }, objectName: `Point marker ${i + 1}` });
  s.addText(String(i + 1), { isTextBox: true, x: 8.05, y: y + 0.05, w: 0.42, h: 0.42, fontSize: 14, bold: true, align: "center", valign: "middle", margin: 0, color: C.background1 });
  s.addText([{ text: b, options: { bold: true, color: C.text1 } }, { text: t, options: { color: C.text2 } }],
    { isTextBox: true, x: 8.65, y, w: 4.0, h: 0.95, fontSize: 15, margin: 0, valign: "top" });
});
text(s, "Thresholds capped at 2 false alarms per hour on training flights; F1-optimal thresholds gave 30–70 per hour. On the original flights, the rules also found 63 real problems in 109 hours: gaps, GPS jumps, stuck sensors.",
  { x: M, y: 5.95, w: W, h: 0.7, fontSize: 14 });
s.addNotes("Real faults aren’t labelled, so I injected seven kinds with known positions. Isolation Forest has no notion of time, so at an acceptable alarm rate it finds almost nothing. Cross-sensor checks do the work: GPS against barometric altitude, airspeed against ground speed. Alarm rates were capped at 2 per hour on training flights, because F1-optimal thresholds gave 30 to 70 alarms per hour, which nobody would use.");

// ---------------------------------------------------------------- 6 lessons
pres.addSection({ title: "Lessons" });
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Lessons" });
s.addText("WHAT I LEARNED", { placeholder: "eyebrow" });
s.addText("Real data kept exposing gaps in my synthetic tests", { placeholder: "title" });
const lessons = [["Slow circling", "One flight circled at 7–9 °/s; the literature window rule matched only 69 % of its circling. Widened the synthetic range and retuned: 96 % agreement."],
  ["Too-perfect airspeed", "With an ideal airspeed signal, method D scored 0.21 m/s. Adding calibration error, lag and noise gave an honest 0.49 m/s."],
  ["Irregular sampling", "Loggers that mix 1 s and 2 s steps caused 50–60 false alarms per hour. Time-weighted features cut the ensemble from 22 to 6."]];
lessons.forEach(([h, t], i) => {
  const x = M + i * (cw + 0.35);
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.0, w: cw, h: 2.6, rectRadius: 0.08, fill: { color: C.accent4 }, line: { color: HEX.accent4 }, objectName: `Lesson ${i + 1}` });
  text(s, h, { x: x + 0.3, y: 2.25, w: cw - 0.6, h: 0.45, fontSize: 20, bold: true, color: C.background1 });
  text(s, t, { x: x + 0.3, y: 2.8, w: cw - 0.6, h: 1.7, fontSize: 15, color: C.accent5 });
});
text(s, "Limits: no ground truth on real flights; ECMWF model wind differs by 2.7 m/s, close to the 2.1 m/s between nearby gliders, so it shows no bias but can’t rank methods.",
  { x: M, y: 5.2, w: W, h: 0.7, fontSize: 15, color: C.accent5 });
s.addText([{ text: "Next: ", options: { bold: true, color: C.background1 } }, { text: "a Kalman filter for wind between thermals, per-flight airspeed lag, more gliders per day.", options: { color: C.background1 } }],
  { isTextBox: true, x: M, y: 6.0, w: W, h: 0.4, fontSize: 15, margin: 0 });
s.addNotes("Close on the process, not just the numbers. Each of these changed a method after the first version looked fine. All iterations are logged in what_i_tried.md, and run_pipeline.sh reproduces every number from the raw files in about two minutes.");

(async () => {
  const out = path.join(__dirname, "glider_wind_anomaly_slides.pptx");
  await pres.writeFile({ fileName: out });
  console.log("wrote", out);
})();
