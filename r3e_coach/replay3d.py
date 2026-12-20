"""3D-Replay-Export (P3, 1.3.0): erzeugt aus einem Coachlog eine
vollständig eigenständige HTML-Datei mit 3D-Strecke, Replay-Auto,
Referenz-Ghost, Kanal-Doppelwänden, Balance-Färbung und Gap-Kurve.

Die Vorlage stammt aus dem Design-Preview (Canvas "r3e-3d-replay-preview"),
ist offline (Canvas-2D-Projektion, keine externen Abhängigkeiten) und wird
hier als Konstante eingebettet — kein extra Datei-Handling für PyInstaller.

Runde A = gewählte Replay-Runde, Runde B = Referenz (normalerweise die
schnellste gültige Runde). Datenspalten je Sample:
[t, speed(km/h), throttle, brake, steer(deg), g_lat, pos_x, pos_y(Höhe), pos_z]
"""

import json
import math
import os
import re


TEMPLATE = r"""
<!doctype html>
<html lang="de">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>R3E Telemetrie 3D &ndash; Balance-Analyse (__SUB__)</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { height: 100%; }
  body {
    font-family: "Segoe UI", system-ui, sans-serif;
    background: #05070c; color: #dfe6f1; overflow: hidden;
    display: flex; flex-direction: column;
  }
  header {
    display: flex; align-items: center; gap: 14px;
    padding: 8px 14px; background: #0a0e17; border-bottom: 1px solid #1d2534;
    flex: 0 0 auto;
  }
  header h1 { font-size: 15px; font-weight: 600; color: #fff; white-space: nowrap; }
  header .sub { font-size: 11px; color: #8b97ab; white-space: nowrap; }
  #hint { margin-left: auto; font-size: 11px; color: #67718a; white-space: nowrap; }
  #stage { flex: 1 1 auto; position: relative; min-height: 0; }
  #view { width: 100%; height: 100%; display: block; cursor: grab; }
  #view.dragging { cursor: grabbing; }
  #hud {
    position: absolute; top: 12px; left: 12px; width: 200px;
    background: rgba(8,12,20,.85); border: 1px solid #232c40; border-radius: 10px;
    padding: 10px 12px; pointer-events: none;
  }
  #hud .speed { font-size: 32px; font-weight: 700; line-height: 1; color: #fff; }
  #hud .unit { font-size: 11px; color: #8b97ab; }
  #hud .row { display: flex; align-items: center; gap: 6px; margin-top: 6px; font-size: 10px; color: #8b97ab; }
  #hud .row .lbl { width: 32px; }
  .bar { flex: 1; height: 6px; background: #161d2b; border-radius: 4px; overflow: hidden; }
  .bar i { display: block; height: 100%; width: 0%; border-radius: 4px; }
  #thrBar i { background: #35c46f; }
  #brkBar i { background: #ff5252; }
  #hud .row .val { width: 30px; text-align: right; color: #dfe6f1; }
  #hud .meta { margin-top: 7px; font-size: 10px; color: #55617a; line-height: 1.5; }
  #legend {
    position: absolute; top: 12px; right: 12px;
    background: rgba(8,12,20,.85); border: 1px solid #232c40; border-radius: 10px;
    padding: 9px 11px; font-size: 11px; color: #8b97ab; pointer-events: none;
  }
  #legend .chip { display: inline-block; width: 22px; height: 11px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }
  #legend .row { margin: 4px 0; }
  #legend .small { font-size: 9px; color: #55617a; margin-top: 5px; max-width: 170px; }
  #minimap {
    position: absolute; right: 12px; bottom: 12px;
    background: rgba(8,12,20,.85); border: 1px solid #232c40; border-radius: 10px;
    pointer-events: none;
  }
  #controls {
    flex: 0 0 auto; display: flex; align-items: center; gap: 10px;
    padding: 8px 14px; background: #0a0e17; border-top: 1px solid #1d2534;
    flex-wrap: wrap;
  }
  button, select {
    background: #151d2c; color: #dfe6f1; border: 1px solid #232c40;
    border-radius: 7px; padding: 5px 12px; font-size: 12px; cursor: pointer;
  }
  button:hover { background: #1f2a40; }
  #playBtn { width: 74px; font-weight: 600; }
  #timeSlider { flex: 1; min-width: 200px; accent-color: #4da3ff; }
  label.chk { font-size: 12px; color: #8b97ab; display: flex; align-items: center; gap: 5px; cursor: pointer; }
  #tLabel { font-size: 11px; color: #8b97ab; width: 88px; text-align: right; font-variant-numeric: tabular-nums; }
  #bottom { flex: 0 0 auto; height: 116px; background: #070b12; border-top: 1px solid #1d2534; position: relative; }
  #profile { width: 100%; height: 100%; display: block; }
</style>
</head>
<body>
<header>
  <h1>R3E Telemetrie 3D &ndash; Balance-Analyse</h1>
  <span class="sub">__SUB__</span>
  <span id="hint">Ziehen = Kamera drehen &middot; Mausrad = Zoomen</span>
</header>
<div id="stage">
  <canvas id="view"></canvas>
  <div id="hud">
    <div class="speed"><span id="spdVal">0</span> <span class="unit">km/h</span></div>
    <div class="row"><span class="lbl">Gas</span><span class="bar" id="thrBar"><i></i></span><span class="val" id="thrVal">0%</span></div>
    <div class="row"><span class="lbl">Bremse</span><span class="bar" id="brkBar"><i></i></span><span class="val" id="brkVal">0%</span></div>
    <div class="meta" id="hMeta">t 0.0 s</div>
    <div class="meta" id="balMeta">Balance: neutral</div>
    <div class="meta" id="gapMeta">Gap zu __LAPB__: &mdash;</div>
  </div>
  <div id="legend">
    <div class="row"><span class="chip" style="background:#35c46f"></span>Untersteuern</div>
    <div class="row"><span class="chip" style="background:#e646c8"></span>&Uuml;bersteuern</div>
    <div class="small">Proxy: Quer-g vs. Lenkwinkel&times;Speed, kalibriert auf Rundenmedian</div>
    <div class="small">Balance = Asphaltf&auml;rbung der Strecke</div>
    <div class="small">3D-Graphen (mittig &uuml;ber der Strecke): Speed / Gas / Bremse / Lenkung als Doppelw&auml;nde</div>
    <div class="small">Doppelw&auml;nde pro Kanal: dunkle Farbe = __LAPA__, helle Farbe = __LAPB__ &middot; Speed blau, Gas gr&uuml;n, Bremse rot/rosa, Lenkung violett</div>
    <div class="row"><span class="chip" style="background:#ffb347"></span>Rennlinie Runde __LAPB__ (Referenz)</div>
    <div class="small">Untere Graphen &uuml;ber Distanz: kr&auml;ftig = __LAPB__, gedimmt = __LAPA__ &middot; Gap = Zeitverlust gg&uuml;. __LAPB__</div>
  </div>
  <canvas id="minimap" width="220" height="170"></canvas>
</div>
<div id="controls">
  <button id="playBtn">&#9654; Play</button>
  <input type="range" id="timeSlider" min="0" max="0" value="0" step="1"/>
  <span id="tLabel">t 0.0 s</span>
  <select id="rateSel">
    <option value="0.25">0.25&times;</option>
    <option value="0.5">0.5&times;</option>
    <option value="1" selected>1&times;</option>
    <option value="2">2&times;</option>
    <option value="4">4&times;</option>
  </select>
  <label class="chk"><input type="checkbox" id="followChk" checked/> Kamera folgt Auto</label>
  <label class="chk"><input type="checkbox" id="wideChk" checked/> Strecke breit</label>
  <label class="chk"><input type="checkbox" id="chkSpeed" checked/> Speed</label>
  <label class="chk"><input type="checkbox" id="chkThr" checked/> Gas</label>
  <label class="chk"><input type="checkbox" id="chkBrk" checked/> Bremse</label>
  <label class="chk"><input type="checkbox" id="chkSteer" checked/> Lenkung</label>
  <button id="camReset">Kamera zur&uuml;cksetzen</button>
</div>
<div id="bottom"><canvas id="profile"></canvas></div>
<script>
"use strict";
window.onerror = function (msg) {
  var el = document.getElementById("hint");
  if (el) { el.textContent = "Fehler: " + msg; el.style.color = "#ff5252"; }
  return false;
};
window.addEventListener("load", function () { setTimeout(resize, 60); });
// Daten: [t, speed, thr, brk, steer(deg), g_lat, pos_x, pos_y(=Hoehe), pos_z]
var DATA = __DATAA__;
var DATAB = __DATAB__;
var DISTA = __DISTA__;
var DISTB = __DISTB__;

var view = document.getElementById("view");
var ctx = view.getContext("2d");
var prof = document.getElementById("profile");
var pctx = prof.getContext("2d");
var N = DATA.length;
var NB = DATAB.length, T0A = DATA[0][0];
function tBatDist(d) {
  if (d < DISTB[0] || d > DISTB[NB - 1]) return null;
  var j = 0;
  while (j < NB - 2 && DISTB[j + 1] < d) j++;
  var d0 = DISTB[j], d1 = DISTB[j + 1];
  var f = d1 > d0 ? (d - d0) / (d1 - d0) : 0;
  return DATAB[j][0] + (DATAB[j + 1][0] - DATAB[j][0]) * f;
}
function bIdxNear(d) {
  if (d < DISTB[0] || d > DISTB[NB - 1]) return -1;
  var j = 0;
  while (j < NB - 2 && DISTB[j + 1] < d) j++;
  return j;
}
var GAP = new Array(N);
for (var i = 0; i < N; i++) {
  var tB = tBatDist(DISTA[i]);
  // Gap = kumulierte Zeitdifferenz beim Passieren dieser Stelle: >0 heisst __LAPA__ war langsamer als __LAPB__
  GAP[i] = tB === null ? null : (DATA[i][0] - T0A) - tB;
}
var VMAX = 0, SMAX = 0;
for (var i = 0; i < N; i++) { VMAX = Math.max(VMAX, DATA[i][1]); SMAX = Math.max(SMAX, Math.abs(DATA[i][4])); }

var minX = 1e9, maxX = -1e9, minY = 1e9, maxY = -1e9, minZ = 1e9, maxZ = -1e9;
for (var i = 0; i < N; i++) {
  var p = DATA[i];
  minX = Math.min(minX, p[6]); maxX = Math.max(maxX, p[6]);
  minY = Math.min(minY, p[7]); maxY = Math.max(maxY, p[7]);
  minZ = Math.min(minZ, p[8]); maxZ = Math.max(maxZ, p[8]);
}
var CX = (minX + maxX) / 2, CY = (minY + maxY) / 2, CZ = (minZ + maxZ) / 2;
var SPAN = Math.max(maxX - minX, maxZ - minZ, 250);
var GROUND = minY - 5;

// --- Balance-Index (Untersteuern/Übersteuern-Proxy) ---
var RAW = new Array(N);
for (var i = 0; i < N; i++) {
  var s = Math.abs(DATA[i][4]), v = DATA[i][1];
  RAW[i] = (s > 1.5 && v > 40) ? Math.abs(DATA[i][5]) / (s * v) : 0;
}
var ratios = [];
for (var i = 0; i < N; i++) if (RAW[i] > 0) ratios.push(RAW[i]);
ratios.sort(function (a, b) { return a - b; });
var MED = ratios[Math.floor(ratios.length / 2)] || 1;
var US = new Array(N);
for (var i = 0; i < N; i++) {
  var r = RAW[i] > 0 ? (RAW[i] / MED - 1) : 0;
  var s3 = 0, c = 0;
  for (var k = Math.max(0, i - 2); k <= Math.min(N - 1, i + 2); k++) { s3 += (RAW[k] > 0 ? (RAW[k] / MED - 1) : 0); c++; }
  r = s3 / c;
  US[i] = Math.max(-1, Math.min(1, r * 2.2));
}
function usColor(us, alpha) {
  if (us < -0.08) return "rgba(53,196,111," + (alpha * (0.45 + 0.55 * Math.min(1, -us))) + ")";
  if (us > 0.08) return "rgba(230,70,200," + (alpha * (0.45 + 0.55 * Math.min(1, us))) + ")";
  return "rgba(110,125,150," + (alpha * 0.42) + ")";
}

// --- Kamera / Interaktion ---
var YEX = 1;
function wy(y) { return y; }
var cam = { az: 2.4, el: 0.55, dist: SPAN * 1.35, tx: CX, ty: CY, tz: CZ };
function resetCam() {
  cam.az = 2.4; cam.el = 0.55; cam.dist = SPAN * 1.35;
  cam.tx = CX; cam.ty = CY; cam.tz = CZ;
}
var idx = 0, playing = true, rate = 1, follow = true;
var slider = document.getElementById("timeSlider");
slider.max = String(N - 1);
var playBtn = document.getElementById("playBtn");
function setPlaying(v) { playing = v; playBtn.innerHTML = v ? "&#10074;&#10074; Pause" : "&#9654; Play"; }
playBtn.addEventListener("click", function () { if (!playing && idx >= N - 1) idx = 0; setPlaying(!playing); });
slider.addEventListener("input", function () { idx = +slider.value; });
document.getElementById("rateSel").addEventListener("change", function (e) { rate = +e.target.value; });
document.getElementById("followChk").addEventListener("change", function (e) { follow = e.target.checked; });
document.getElementById("camReset").addEventListener("click", function () { resetCam(); });
var ROADF = 1.8;
document.getElementById("wideChk").addEventListener("change", function (e) { ROADF = e.target.checked ? 1.8 : 1; });

var CHON = { speed: true, thr: true, brk: true, steer: true };
[["chkSpeed", "speed"], ["chkThr", "thr"], ["chkBrk", "brk"], ["chkSteer", "steer"]].forEach(function (p) {
  document.getElementById(p[0]).addEventListener("change", function (e) { CHON[p[1]] = e.target.checked; });
});

var dragging = false, lastX = 0, lastY = 0, pinchDist = 0;
view.addEventListener("mousedown", function (e) { dragging = true; lastX = e.clientX; lastY = e.clientY; view.classList.add("dragging"); });
window.addEventListener("mousemove", function (e) {
  if (!dragging) return;
  cam.az -= (e.clientX - lastX) * 0.008;
  cam.el = Math.min(1.45, Math.max(0.06, cam.el + (e.clientY - lastY) * 0.006));
  lastX = e.clientX; lastY = e.clientY;
});
window.addEventListener("mouseup", function () { dragging = false; view.classList.remove("dragging"); });
view.addEventListener("wheel", function (e) {
  e.preventDefault();
  cam.dist = Math.min(SPAN * 5, Math.max(SPAN * 0.25, cam.dist * (1 + Math.sign(e.deltaY) * 0.12)));
}, { passive: false });
view.addEventListener("touchstart", function (e) {
  if (e.touches.length === 1) { dragging = true; lastX = e.touches[0].clientX; lastY = e.touches[0].clientY; }
  else if (e.touches.length === 2) { pinchDist = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY); }
}, { passive: true });
view.addEventListener("touchmove", function (e) {
  if (e.touches.length === 1 && dragging) {
    cam.az -= (e.touches[0].clientX - lastX) * 0.008;
    cam.el = Math.min(1.45, Math.max(0.06, cam.el + (e.touches[0].clientY - lastY) * 0.006));
    lastX = e.touches[0].clientX; lastY = e.touches[0].clientY;
  } else if (e.touches.length === 2) {
    var d = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
    cam.dist = Math.min(SPAN * 5, Math.max(SPAN * 0.25, cam.dist * pinchDist / d));
    pinchDist = d;
  }
}, { passive: true });
view.addEventListener("touchend", function () { dragging = false; });

var W = 0, H = 0, focal = 0;
function resize() {
  var r = view.parentElement.getBoundingClientRect();
  if (r.width < 5 || r.height < 5) { setTimeout(resize, 250); return; }
  W = view.width = Math.round(r.width * devicePixelRatio);
  H = view.height = Math.round(r.height * devicePixelRatio);
  view.style.width = r.width + "px"; view.style.height = r.height + "px";
  focal = 0.9 * Math.max(W, H);
  var pr = prof.getBoundingClientRect();
  prof.width = Math.round(pr.width * devicePixelRatio);
  prof.height = Math.round(pr.height * devicePixelRatio);
}
window.addEventListener("resize", resize);

function project(x, y, z) {
  var ce = Math.cos(cam.el), se = Math.sin(cam.el);
  var px = cam.tx + cam.dist * ce * Math.sin(cam.az);
  var py = cam.ty + cam.dist * se;
  var pz = cam.tz + cam.dist * ce * Math.cos(cam.az);
  var fx = cam.tx - px, fy = cam.ty - py, fz = cam.tz - pz;
  var fl = Math.hypot(fx, fy, fz); fx /= fl; fy /= fl; fz /= fl;
  var rx = fz, ry = 0, rz = -fx;
  var rl = Math.hypot(rx, ry, rz) || 1; rx /= rl; rz /= rl;
  var ux = fy * rz - fz * ry, uy = fz * rx - fx * rz, uz = fx * ry - fy * rx;
  var dx = x - px, dy = y - py, dz = z - pz;
  var depth = dx * fx + dy * fy + dz * fz;
  if (depth < 1) return { x: 0, y: 0, d: 0, ok: false };
  var sx = dx * rx + dy * ry + dz * rz;
  var sy = dx * ux + dy * uy + dz * uz;
  return { x: W / 2 + focal * sx / depth, y: H / 2 - focal * sy / depth, d: depth, ok: true };
}

var HALF_W = 4.5, WALL_H = 3.5;

function drawScene() {
  ctx.clearRect(0, 0, W, H);
  var g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, "#0a1226"); g.addColorStop(0.65, "#070b14"); g.addColorStop(1, "#05070c");
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

  // Bodengitter
  ctx.strokeStyle = "rgba(60,72,100,0.16)"; ctx.lineWidth = 1;
  var step = 50, gx0 = Math.floor(minX / step) * step, gx1 = Math.ceil(maxX / step) * step;
  var gz0 = Math.floor(minZ / step) * step, gz1 = Math.ceil(maxZ / step) * step;
  for (var gx = gx0; gx <= gx1; gx += step) {
    var a = project(gx, wy(GROUND), gz0), b = project(gx, wy(GROUND), gz1);
    if (a.ok && b.ok) { ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); }
  }
  for (var gz = gz0; gz <= gz1; gz += step) {
    var a2 = project(gx0, wy(GROUND), gz), b2 = project(gx1, wy(GROUND), gz);
    if (a2.ok && b2.ok) { ctx.beginPath(); ctx.moveTo(a2.x, a2.y); ctx.lineTo(b2.x, b2.y); ctx.stroke(); }
  }

  // Asphaltband am Boden (durchgehend)
  ctx.strokeStyle = "#232b39";
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  ctx.lineWidth = Math.max(4, 1500 * ROADF / cam.dist * devicePixelRatio);
  ctx.beginPath();
  var okPrev = false;
  for (var i = 0; i < N; i++) {
    var q = project(DATA[i][6], wy(GROUND), DATA[i][8]);
    if (!q.ok) { okPrev = false; continue; }
    if (okPrev) ctx.lineTo(q.x, q.y); else { ctx.moveTo(q.x, q.y); okPrev = true; }
  }
  ctx.stroke();

  // Balance-Faerbung der Streckenoberflaeche (keine Wand mehr): Segmente von hinten nach vorne
  var segs = [];
  for (var i = 0; i + 1 < N; i++) {
    var mx = (DATA[i][6] + DATA[i + 1][6]) / 2, mz = (DATA[i][8] + DATA[i + 1][8]) / 2;
    var pm = project(mx, wy(GROUND), mz);
    if (pm.ok) segs.push({ i: i, d: pm.d });
  }
  segs.sort(function (a, b) { return b.d - a.d; });
  var HW = HALF_W * ROADF;
  for (var si = 0; si < segs.length; si++) {
    var i = segs[si].i;
    var p0 = DATA[i], p1 = DATA[i + 1];
    var dxz = p1[6] - p0[6], dzz = p1[8] - p0[8];
    var len = Math.hypot(dxz, dzz); if (len < 0.01) continue;
    var nx = -dzz / len, nz = dxz / len;
    var us = (US[i] + US[i + 1]) / 2;
    var au = Math.abs(us);
    var col = au <= 0.08
      ? "rgba(70,82,102,0.55)"
      : (us < 0
          ? "rgba(53,196,111," + (0.15 + 0.6 * Math.min(1, au)).toFixed(3) + ")"
          : "rgba(230,70,200," + (0.15 + 0.6 * Math.min(1, au)).toFixed(3) + ")");
    var a0 = project(p0[6] - nx * HW, wy(GROUND), p0[8] - nz * HW);
    var a1 = project(p1[6] - nx * HW, wy(GROUND), p1[8] - nz * HW);
    var b1 = project(p1[6] + nx * HW, wy(GROUND), p1[8] + nz * HW);
    var b0 = project(p0[6] + nx * HW, wy(GROUND), p0[8] + nz * HW);
    if (!a0.ok || !a1.ok || !b0.ok || !b1.ok) continue;
    ctx.fillStyle = col;
    ctx.beginPath();
    ctx.moveTo(a0.x, a0.y); ctx.lineTo(a1.x, a1.y);
    ctx.lineTo(b1.x, b1.y); ctx.lineTo(b0.x, b0.y);
    ctx.closePath(); ctx.fill();
    ctx.strokeStyle = col;
    ctx.lineWidth = Math.max(1, 60 / a0.d * devicePixelRatio);
    ctx.stroke();
  }

  // Referenz-Rennlinie Runde B knapp ueber dem Asphalt
  ctx.strokeStyle = "rgba(255,179,71,0.85)";
  ctx.lineJoin = "round"; ctx.lineCap = "round";
  ctx.lineWidth = Math.max(1.5, 1200 / cam.dist * devicePixelRatio);
  ctx.beginPath();
  var okPrevB = false;
  for (var j = 0; j < NB; j++) {
    var b = DATAB[j];
    var qb = project(b[6], wy(b[7]) + 1.5, b[8]);
    if (!qb.ok) { okPrevB = false; continue; }
    if (okPrevB) ctx.lineTo(qb.x, qb.y); else { ctx.moveTo(qb.x, qb.y); okPrevB = true; }
  }
  ctx.stroke();

  // 3D-Telemetrie-Graphen: Speed/Gas/Bremse/Lenkung als schwebende Kurvenwaende
  var CHANNELS = [
    { key: "speed", off: -5,  fill: "rgba(38,70,165,0.34)",  edge: "rgba(38,70,165,0.95)",  fillB: "rgba(130,175,255,0.28)", edgeB: "rgba(130,175,255,0.95)", maxH: 26, val: function (r) { return r[1] / VMAX; } },
    { key: "thr",   off: -1.7, fill: "rgba(16,138,64,0.34)",  edge: "rgba(16,138,64,0.95)",  fillB: "rgba(125,255,176,0.28)", edgeB: "rgba(125,255,176,0.95)", maxH: 20, val: function (r) { return r[2]; } },
    { key: "brk",   off: 1.7,  fill: "rgba(214,40,40,0.34)",  edge: "rgba(214,40,40,0.95)",  fillB: "rgba(255,143,168,0.28)", edgeB: "rgba(255,143,168,0.95)", maxH: 20, val: function (r) { return r[3]; } },
    { key: "steer", off: 5,    fill: "rgba(126,38,214,0.34)", edge: "rgba(126,38,214,0.95)", fillB: "rgba(201,160,255,0.28)", edgeB: "rgba(201,160,255,0.95)", maxH: 14, val: function (r) { return Math.abs(r[4]) / SMAX; } }
  ];
  for (var ci = 0; ci < CHANNELS.length; ci++) {
    var ch = CHANNELS[ci];
    if (!CHON[ch.key]) continue;
    // Wand B (__LAPB__): eigenes helles Farbpaar, gleiche Geometrie
    for (var j = 0; j + 1 < NB; j++) {
      var q0 = DATAB[j], q1 = DATAB[j + 1];
      var dxz = q1[6] - q0[6], dzz = q1[8] - q0[8];
      var len = Math.hypot(dxz, dzz); if (len < 0.01) continue;
      var pxn = -dzz / len * (ch.off + 0.5), pzn = dxz / len * (ch.off + 0.5);
      var h0 = 1.2 + ch.val(q0) * ch.maxH * YEX;
      var h1 = 1.2 + ch.val(q1) * ch.maxH * YEX;
      var c0 = project(q0[6] + pxn, wy(q0[7]), q0[8] + pzn);
      var c1 = project(q1[6] + pxn, wy(q1[7]), q1[8] + pzn);
      var d1 = project(q1[6] + pxn, wy(q1[7]) + h1, q1[8] + pzn);
      var d0 = project(q0[6] + pxn, wy(q0[7]) + h0, q0[8] + pzn);
      if (!c0.ok || !c1.ok || !d0.ok || !d1.ok) continue;
      ctx.fillStyle = ch.fillB;
      ctx.beginPath();
      ctx.moveTo(c0.x, c0.y); ctx.lineTo(c1.x, c1.y);
      ctx.lineTo(d1.x, d1.y); ctx.lineTo(d0.x, d0.y);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = ch.edgeB;
      ctx.lineWidth = Math.max(1, 60 / c0.d * devicePixelRatio);
      ctx.beginPath(); ctx.moveTo(d0.x, d0.y); ctx.lineTo(d1.x, d1.y); ctx.stroke();
    }
    // Wand A (__LAPA__, kraeftig): etwas nach aussen versetzt, wie gehabt tiefensortiert
    for (var si = 0; si < segs.length; si++) {
      var i = segs[si].i;
      var p0 = DATA[i], p1 = DATA[i + 1];
      var dxz = p1[6] - p0[6], dzz = p1[8] - p0[8];
      var len = Math.hypot(dxz, dzz); if (len < 0.01) continue;
      var pxn = -dzz / len * (ch.off - 0.5), pzn = dxz / len * (ch.off - 0.5);
      var h0 = 1.2 + ch.val(p0) * ch.maxH * YEX;
      var h1 = 1.2 + ch.val(p1) * ch.maxH * YEX;
      var b0 = project(p0[6] + pxn, wy(p0[7]), p0[8] + pzn);
      var b1 = project(p1[6] + pxn, wy(p1[7]), p1[8] + pzn);
      var t1 = project(p1[6] + pxn, wy(p1[7]) + h1, p1[8] + pzn);
      var t0 = project(p0[6] + pxn, wy(p0[7]) + h0, p0[8] + pzn);
      if (!b0.ok || !b1.ok || !t0.ok || !t1.ok) continue;
      ctx.fillStyle = ch.fill;
      ctx.beginPath();
      ctx.moveTo(b0.x, b0.y); ctx.lineTo(b1.x, b1.y);
      ctx.lineTo(t1.x, t1.y); ctx.lineTo(t0.x, t0.y);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = ch.fill;
      ctx.lineWidth = Math.max(1, 60 / b0.d * devicePixelRatio);
      ctx.stroke();
      ctx.strokeStyle = ch.edge;
      ctx.lineWidth = Math.max(1, 60 / t0.d * devicePixelRatio);
      ctx.beginPath(); ctx.moveTo(t0.x, t0.y); ctx.lineTo(t1.x, t1.y); ctx.stroke();
    }
  }

  // Auto-Marker
  var iC = Math.max(0, Math.min(N - 1, Math.round(idx)));
  var cp = DATA[iC];
  var P = project(cp[6], wy(cp[7]), cp[8]);
  if (P.ok) {
    var nxt = DATA[Math.min(iC + 1, N - 1)], prv = DATA[Math.max(iC - 1, 0)];
    var hx = nxt[6] - prv[6], hz = nxt[8] - prv[8];
    var hl = Math.hypot(hx, hz) || 1; hx /= hl; hz /= hl;
    var H1 = project(cp[6] + hx * 12, wy(cp[7]), cp[8] + hz * 12);
    var ang = H1.ok ? Math.atan2(H1.y - P.y, H1.x - P.x) : 0;
    var rad = Math.max(8, 2400 / P.d * devicePixelRatio);
    var pulse = 1 + 0.18 * Math.sin(performance.now() / 180);
    ctx.strokeStyle = "#ff5252";
    ctx.lineWidth = Math.max(1.5, rad * 0.16);
    ctx.beginPath(); ctx.arc(P.x, P.y, rad * pulse, 0, Math.PI * 2); ctx.stroke();
    ctx.save();
    ctx.translate(P.x, P.y); ctx.rotate(ang);
    ctx.shadowColor = "#4da3ff"; ctx.shadowBlur = 16 * devicePixelRatio;
    ctx.fillStyle = "#ffffff";
    ctx.beginPath();
    ctx.moveTo(rad * 1.2, 0);
    ctx.lineTo(-rad * 0.7, -rad * 0.62);
    ctx.lineTo(-rad * 0.7, rad * 0.62);
    ctx.closePath(); ctx.fill();
    ctx.restore();
  }

  // Ghost-Marker Runde __LAPB__ an gleicher Distanz wie das Auto
  var jB = bIdxNear(DISTA[iC]);
  if (jB >= 0) {
    var gbd = DATAB[jB];
    var GB = project(gbd[6], wy(gbd[7]) + 1.5, gbd[8]);
    if (GB.ok) {
      var gr = Math.max(6, 1400 / GB.d * devicePixelRatio);
      ctx.strokeStyle = "#ffb347";
      ctx.lineWidth = Math.max(1.5, gr * 0.16);
      ctx.beginPath(); ctx.arc(GB.x, GB.y, gr, 0, Math.PI * 2); ctx.stroke();
    }
  }
}

// --- Minimap ---
var mini = document.getElementById("minimap");
var mctx = mini.getContext("2d");
var mW = mini.width, mH = mini.height;
var mScale = Math.min((mW - 20) / (maxX - minX), (mH - 20) / (maxZ - minZ));
function mmapX(x) { return (mW - (maxX - minX) * mScale) / 2 + (x - minX) * mScale; }
function mmapZ(z) { return (mH - (maxZ - minZ) * mScale) / 2 + (z - minZ) * mScale; }
function drawMinimap() {
  mctx.clearRect(0, 0, mW, mH);
  mctx.strokeStyle = "#4d5a6e"; mctx.lineWidth = 4; mctx.lineCap = "round";
  mctx.beginPath();
  for (var i = 0; i < N; i++) {
    var x = mmapX(DATA[i][6]), y = mmapZ(DATA[i][8]);
    if (i === 0) mctx.moveTo(x, y); else mctx.lineTo(x, y);
  }
  mctx.stroke();
  var lim = Math.max(0, Math.min(N - 1, Math.floor(idx)));
  // aktuelle Balance auf der Minimap faerben
  for (var i = 0; i < lim; i++) {
    var us = US[i];
    if (Math.abs(us) < 0.3) continue;
    mctx.strokeStyle = usColor(us, 0.9); mctx.lineWidth = 2.5;
    mctx.beginPath();
    mctx.moveTo(mmapX(DATA[i][6]), mmapZ(DATA[i][8]));
    mctx.lineTo(mmapX(DATA[i + 1][6]), mmapZ(DATA[i + 1][8]));
    mctx.stroke();
  }
  var cx2 = mmapX(DATA[lim][6]), cy2 = mmapZ(DATA[lim][8]);
  mctx.fillStyle = "#fff";
  mctx.beginPath(); mctx.arc(cx2, cy2, 4, 0, Math.PI * 2); mctx.fill();
  mctx.strokeStyle = "#ff5252"; mctx.lineWidth = 2;
  mctx.beginPath(); mctx.arc(cx2, cy2, 6.5, 0, Math.PI * 2); mctx.stroke();
}

// --- Telemetrie-Graphen unten (Speed, Gas, Bremse, Lenkung) ---
function drawProfile() {
  var w = prof.width, h = prof.height;
  pctx.clearRect(0, 0, w, h);
  pctx.fillStyle = "#070b12"; pctx.fillRect(0, 0, w, h);
  var pad = 6 * devicePixelRatio;
  var DMAX = Math.max(DISTA[N - 1], DISTB[NB - 1]);
  function XD(d) { return xoffG + d / DMAX * (w - xoffG - pad * 2); }
  var xoffG = 52 * devicePixelRatio;
  var rows = [
    { name: "Speed",   col: "#dfe6f1", key: "speed", val: function (r) { return r[1] / VMAX; } },
    { name: "Gas",     col: "#35c46f", key: "thr",   val: function (r) { return r[2]; } },
    { name: "Bremse",  col: "#ff5252", key: "brk",   val: function (r) { return r[3]; } },
    { name: "Lenkung", col: "#4da3ff", key: "steer", val: function (r) { return Math.abs(r[4]) / SMAX; } }
  ].filter(function (rw) { return CHON[rw.key]; });
  rows.push({ name: "Gap __LAPB__", col: "#ffb347", key: "gap", val: null });
  var rowH = (h - pad * (rows.length + 1)) / rows.length;
  pctx.font = (9 * devicePixelRatio) + "px sans-serif";
  for (var ri = 0; ri < rows.length; ri++) {
    var rw = rows[ri];
    var y0 = pad + ri * (rowH + pad);
    pctx.fillStyle = "#55617a";
    pctx.fillText(rw.name, pad, y0 + rowH * 0.7);
    var xoff = 52 * devicePixelRatio;
    pctx.strokeStyle = "rgba(40,50,70,0.8)";
    pctx.lineWidth = 1;
    pctx.strokeRect(xoff, y0, w - xoff - pad, rowH);
    if (rw.key === "gap") {
      var yz = y0 + rowH / 2;
      pctx.strokeStyle = "rgba(85,97,122,0.6)"; pctx.lineWidth = 1;
      pctx.beginPath(); pctx.moveTo(xoff, yz); pctx.lineTo(xoff + (w - xoff - pad * 2), yz); pctx.stroke();
      var gmax = 0.5;
      for (var gi = 0; gi < N; gi++) if (GAP[gi] !== null) gmax = Math.max(gmax, Math.abs(GAP[gi]));
      var runs = [], cur = null;
      for (var gi = 0; gi < N; gi++) {
        if (GAP[gi] !== null) { if (!cur) { cur = []; runs.push(cur); } cur.push(gi); }
        else cur = null;
      }
      for (var rn = 0; rn < runs.length; rn++) {
        var run = runs[rn];
        pctx.fillStyle = "rgba(255,179,71,0.22)";
        pctx.beginPath();
        pctx.moveTo(XD(DISTA[run[0]]), yz);
        for (var k = 0; k < run.length; k++) pctx.lineTo(XD(DISTA[run[k]]), yz - GAP[run[k]] / gmax * (rowH / 2 - devicePixelRatio));
        pctx.lineTo(XD(DISTA[run[run.length - 1]]), yz);
        pctx.closePath(); pctx.fill();
        pctx.beginPath();
        for (var k = 0; k < run.length; k++) {
          var gx = XD(DISTA[run[k]]), gy = yz - GAP[run[k]] / gmax * (rowH / 2 - devicePixelRatio);
          if (k === 0) pctx.moveTo(gx, gy); else pctx.lineTo(gx, gy);
        }
        pctx.strokeStyle = "#ffb347"; pctx.lineWidth = 1.3 * devicePixelRatio; pctx.stroke();
      }
    } else {
      pctx.beginPath();
      for (var j = 0; j < NB; j++) {
        var xb = XD(DISTB[j]);
        var yb = y0 + rowH - rw.val(DATAB[j]) * (rowH - 2 * devicePixelRatio) - devicePixelRatio;
        if (j === 0) pctx.moveTo(xb, yb); else pctx.lineTo(xb, yb);
      }
      pctx.strokeStyle = rw.col; pctx.lineWidth = 1.6 * devicePixelRatio; pctx.stroke();
      pctx.beginPath();
      pctx.globalAlpha = 0.45;
      for (var i = 0; i < N; i++) {
        var x = XD(DISTA[i]);
        var y = y0 + rowH - rw.val(DATA[i]) * (rowH - 2 * devicePixelRatio) - devicePixelRatio;
        if (i === 0) pctx.moveTo(x, y); else pctx.lineTo(x, y);
      }
      pctx.strokeStyle = rw.col; pctx.lineWidth = 1.3 * devicePixelRatio; pctx.stroke();
      pctx.globalAlpha = 1;
    }
  }
  // Playhead (Distanz)
  var px2 = XD(DISTA[Math.min(N - 1, Math.round(idx))]);
  pctx.strokeStyle = "#fff"; pctx.lineWidth = 1.2 * devicePixelRatio;
  pctx.beginPath(); pctx.moveTo(px2, 0); pctx.lineTo(px2, h); pctx.stroke();
}

// --- HUD ---
var spdVal = document.getElementById("spdVal"), thrI = document.querySelector("#thrBar i"),
    brkI = document.querySelector("#brkBar i"), thrVal = document.getElementById("thrVal"),
    brkVal = document.getElementById("brkVal"), hMeta = document.getElementById("hMeta"),
    balMeta = document.getElementById("balMeta"), tLabel = document.getElementById("tLabel"),
    gapMeta = document.getElementById("gapMeta");
function updateHUD() {
  var iC = Math.max(0, Math.min(N - 1, Math.round(idx)));
  var r = DATA[iC];
  spdVal.textContent = r[1];
  thrI.style.width = (r[2] * 100) + "%"; thrVal.textContent = Math.round(r[2] * 100) + "%";
  brkI.style.width = (r[3] * 100) + "%"; brkVal.textContent = Math.round(r[3] * 100) + "%";
  hMeta.textContent = "t " + r[0].toFixed(1) + " s \u00b7 Lenk " + r[4].toFixed(1) + "\u00b0 \u00b7 g-lat " + r[5].toFixed(2);
  var us = US[iC];
  var bal = us < -0.25 ? "Untersteuern" : (us > 0.25 ? "\u00dcbersteuern" : "neutral");
  balMeta.textContent = "Balance: " + bal + " (" + (us >= 0 ? "+" : "") + us.toFixed(2) + ")";
  balMeta.style.color = us < -0.25 ? "#35c46f" : (us > 0.25 ? "#e646c8" : "#55617a");
  var g = GAP[iC];
  if (g === null) {
    gapMeta.textContent = "Gap zu __LAPB__: \u2014 (keine __LAPB__-Referenz)";
    gapMeta.style.color = "#55617a";
  } else {
    gapMeta.textContent = "Gap zu __LAPB__: " + (g >= 0 ? "+" : "") + g.toFixed(2) + " s";
    gapMeta.style.color = g > 0 ? "#ff5252" : "#35c46f";
  }
  tLabel.textContent = "t " + r[0].toFixed(1) + " s";
}

// --- Loop ---
var last = performance.now();
function loop(now) {
  var dt = (now - last) / 1000; last = now;
  if (playing) {
    idx += dt * 5 * rate;
    if (idx >= N - 1) { idx = N - 1; setPlaying(false); }
    slider.value = String(Math.floor(idx));
  }
  if (follow) {
    var r = DATA[Math.max(0, Math.min(N - 1, Math.floor(idx)))];
    var k = 1 - Math.pow(0.001, dt);
    cam.tx += (r[6] - cam.tx) * k;
    cam.ty += (wy(r[7]) - cam.ty) * k;
    cam.tz += (r[8] - cam.tz) * k;
  }
  drawScene();
  drawMinimap();
  drawProfile();
  updateHUD();
  requestAnimationFrame(loop);
}
setPlaying(true);
resize();
requestAnimationFrame(loop);
</script>
</body>
</html>
"""


def _clean_series(values):
    """nan -> letzten endlichen Wert (Anfang: 0)."""
    out = []
    last = 0.0
    for v in values:
        if v == v and math.isfinite(v):
            last = v
        out.append(last)
    return out


def _series(data, lap, key):
    seg = getattr(data, key)[lap.start:lap.end]
    return _clean_series(seg)


def _lap_rows(data, lap):
    """Sample-Zeilen für die HTML-Vorlage."""
    t = _series(data, lap, "t")
    spd = _series(data, lap, "spd")
    thr = _series(data, lap, "thr")
    brk = _series(data, lap, "brk")
    steer = _series(data, lap, "steer")
    glat = _series(data, lap, "g_lat")
    x = _series(data, lap, "x")
    y = _series(data, lap, "y")
    z = _series(data, lap, "z")
    rows = []
    for i in range(len(t)):
        rows.append([round(t[i], 3), round(spd[i], 1), round(thr[i], 2),
                     round(brk[i], 2), round(steer[i], 2), round(glat[i], 2),
                     round(x[i], 1), round(y[i], 1), round(z[i], 1)])
    return rows


def _dist_list(data, lap):
    dist = _clean_series(getattr(data, "dist")[lap.start:lap.end])
    return [round(v, 1) for v in dist]


def _lap_label(lap):
    if lap is None:
        return "R?"
    no = lap.lap_no
    return "R?" if no is None else f"R{int(no)}"


def build_replay_html(data, lap_a, lap_b=None):
    """Baut die eigenständige 3D-Replay-HTML-Seite.

    lap_a: Replay-Runde (Runde A); lap_b: Referenzrunde (Runde B, None = A).
    """
    if data is None or lap_a is None:
        raise ValueError("Keine Replay-Runde ausgewählt")
    lap_b = lap_b or lap_a
    data_a = json.dumps(_lap_rows(data, lap_a), separators=(",", ":"))
    data_b = json.dumps(_lap_rows(data, lap_b), separators=(",", ":"))
    dist_a = json.dumps(_dist_list(data, lap_a), separators=(",", ":"))
    dist_b = json.dumps(_dist_list(data, lap_b), separators=(",", ":"))
    meta = data.meta
    sub = ("{track} ({layout}) &middot; {vehicle} &middot; Runde {la} vs. "
           "Runde {lb} (Referenz, {tb:.2f} s) &middot; Coachlog {date} &middot; "
           "Setup-Coach 3D-Replay").format(
        track=meta.get("track", "?"), layout=meta.get("layout", "?"),
        vehicle=meta.get("vehicle", "?"),
        la=lap_a.lap_no if lap_a.lap_no is not None else "?",
        lb=lap_b.lap_no if lap_b.lap_no is not None else "?",
        tb=lap_b.lap_time if math.isfinite(lap_b.lap_time) else 0.0,
        date=meta.get("recorded_at", "?"))
    html = (TEMPLATE.lstrip("\n")
            .replace("__DATAA__", data_a)
            .replace("__DATAB__", data_b)
            .replace("__DISTA__", dist_a)
            .replace("__DISTB__", dist_b)
            .replace("__SUB__", sub)
            .replace("__LAPA__", _lap_label(lap_a))
            .replace("__LAPB__", _lap_label(lap_b)))
    leftovers = re.findall(r"__[A-Z]+__", html)
    if leftovers:
        raise ValueError("Unersetzte Platzhalter: " + ", ".join(set(leftovers)))
    return html


def export_replay(data, lap_a, lap_b=None, out_path=None):
    """Schreibt die 3D-Replay-HTML neben die Aufzeichnung. Liefert den Pfad."""
    html = build_replay_html(data, lap_a, lap_b)
    if out_path is None:
        stem = re.sub(r"\.coachlog$", "", os.path.basename(data.path or "replay"),
                      flags=re.I)
        directory = os.path.dirname(os.path.abspath(data.path or "."))
        out_path = os.path.join(directory, stem + "_3d-replay.html")
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html)
    return out_path
