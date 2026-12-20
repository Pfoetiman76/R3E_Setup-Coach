"""Tests für replay3d.py (P3): Export einer eigenständigen 3D-Replay-HTML."""
import json
import math
import os
import re
import tempfile

from r3e_coach.logdata import write_log
from r3e_coach.viewer import ViewerData
from r3e_coach.replay3d import build_replay_html, export_replay

COLUMNS = ["time", "lap_time", "speed", "throttle", "brake", "steer", "g_lat",
           "pos_x", "pos_y", "pos_z", "lap_distance", "lap_no"]
UNITS = ["s", "s", "km/h", "0-1", "0-1", "deg", "g", "m", "m", "m", "m", ""]


def _write(rows, path=None):
    p = path or os.path.join(tempfile.mkdtemp(), "t.coachlog")
    write_log(p, {"track": "Testring", "layout": "GP", "vehicle": "Testcar",
                  "recorded_at": "2026-12-20T15:00:00"}, COLUMNS, UNITS, rows)
    return p


def _lap(lap_no, t0, n=400, duration=60.0):
    rows = []
    for i in range(n):
        d = 1000.0 * i / n
        ang = d * (2 * math.pi / 1000.0)
        rows.append([t0 + duration * i / n, duration * i / n, 80.0,
                    1.0 if i % 50 < 25 else 0.0, 0.0 if i % 50 < 25 else 0.5,
                    5.0 * math.sin(ang / 3.0), 0.3 * math.cos(ang),
                    100.0 * math.cos(ang), 20.0 + 10.0 * math.sin(ang / 2.0),
                    100.0 * math.sin(ang), d, lap_no])
    return rows


def _load():
    p = _write(_lap(2, 0.0) + _lap(3, 60.0, duration=62.0))
    return ViewerData(p)


def test_html_ist_selbststaendig_und_ersetzt_alle_platzhalter():
    data = _load()
    lap_b = data.fastest  # Runde 2 (60 s)
    lap_a = data.lap_by_number(3)
    html = build_replay_html(data, lap_a, lap_b)
    assert not re.findall(r"__[A-Z]+__", html)
    assert "var DATA = " in html and "var DATAB = " in html
    assert "<script>" in html and "</script>" in html
    assert "http://" not in html and "https://" not in html.replace(
        "http://www.w3.org", "X")  # keine externen Abhängigkeiten
    assert "Runde 3 vs." in html and "Runde 2 (Referenz" in html
    assert "R3" in html  # Rundenlabels


def test_daten_entsprechen_den_runden():
    data = _load()
    lap_a = data.lap_by_number(3)
    html = build_replay_html(data, lap_a, data.fastest)
    m = re.search(r"var DATA = (\[.*?\]);", html, re.S)
    arr = json.loads(m.group(1))
    assert len(arr) == 400
    assert arr[0][0] == 60.0  # t am Rundenanfang
    assert abs(arr[-1][0] - (60.0 + 62.0 * 399 / 400)) < 0.05
    assert arr[0][6] == 100.0  # pos_x
    assert 10.0 <= arr[0][7] <= 30.0  # Hoehe pos_y
    m_b = re.search(r"var DATAB = (\[.*?\]);", html, re.S)
    arr_b = json.loads(m_b.group(1))
    assert len(arr_b) == 400 and arr_b[0][0] == 0.0
    m_d = re.search(r"var DISTA = (\[.*?\]);", html, re.S)
    dist = json.loads(m_d.group(1))
    assert len(dist) == 400 and abs(dist[-1] - 997.5) < 0.5


def test_export_schreibt_datei_neben_log():
    data = _load()
    path = export_replay(data, data.fastest)
    assert os.path.isfile(path)
    assert path.endswith("_3d-replay.html")
    assert os.path.dirname(path) == os.path.dirname(data.path)
    html = open(path, encoding="utf-8").read()
    assert html.startswith("<!doctype") or html.startswith("<!DOCTYPE")


def test_lap_b_fehlt_benutzt_a_als_referenz():
    data = _load()
    html = build_replay_html(data, data.fastest)
    assert "R2" in html
    # beide Runden-Arrays identisch
    a = re.search(r"var DATA = (\[.*?\]);", html, re.S).group(1)
    b = re.search(r"var DATAB = (\[.*?\]);", html, re.S).group(1)
    assert a == b


def test_ohne_runde_fehler():
    data = _load()
    try:
        build_replay_html(data, None)
        raise AssertionError("ohne Runde muss Fehler kommen")
    except ValueError:
        pass


def test_hoehe_aus_pos_y():
    data = _load()
    lap = data.fastest
    html = build_replay_html(data, lap)
    arr = json.loads(re.search(r"var DATA = (\[.*?\]);", html, re.S).group(1))
    ys = [r[7] for r in arr]
    assert min(ys) < 25.0 and max(ys) > 25.0  # 20..30 laut Synthetik
