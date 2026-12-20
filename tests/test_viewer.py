"""Tests für viewer.py (P1.1): Segmentierung, Gültigkeitsregel, Lookups."""
import math
import os
import tempfile

from r3e_coach.logdata import write_log
from r3e_coach.viewer import ViewerData, load_viewer

COLUMNS = ["time", "lap_time", "speed", "pos_x", "pos_z", "lap_distance", "lap_no"]
UNITS = ["s", "s", "km/h", "m", "m", "m", ""]


def _write(rows, meta=None, path=None):
    m = {"track": "Testring", "layout": "GP", "vehicle": "Testcar"}
    m.update(meta or {})
    p = path or os.path.join(tempfile.mkdtemp(), "t.coachlog")
    write_log(p, m, COLUMNS, UNITS, rows)
    return p


def _oval_row(t, lap_time, dist, lap_no):
    """Oval: x = cos, z = sin mit Radius 100 (lap_distance in Metern)."""
    ang = dist * (2 * math.pi / 1000.0)
    return [t, lap_time, 80.0 + 40.0 * math.sin(ang / 4.0),
            100.0 * math.cos(ang), 100.0 * math.sin(ang), dist, lap_no]


def _lap_rows(lap_no, start_t, duration=60.0, n=600):
    """Eine gültige Runde: 1000 m, 60 s, lap_distance-Reset bei 0."""
    return [_oval_row(start_t + duration * i / n, duration * i / n,
                      1000.0 * i / n, lap_no) for i in range(n)]


def test_segmentierung_und_gueltigkeit():
    rows = []
    rows += _lap_rows(2, 0.0)
    rows += _lap_rows(3, 60.0)
    data = ViewerData(_write(rows))
    assert len(data.laps) == 2
    assert all(l.valid for l in data.laps), [repr(l) for l in data.laps]
    assert data.laps[0].lap_no == 2
    assert abs(data.laps[0].lap_time - 60.0) < 1.0
    assert data.fastest is data.laps[0]


def test_standstart_ist_ungueltig():
    """R4-Fall der Clio-Session: Start bei dist 322 m => nicht gültig."""
    rows = []
    # unvollständige erste Runde (Start mitten auf der Strecke bei 322 m)
    rows += [_oval_row(20.0 + 0.1 * i, 40.0 + 0.1 * i, 322.0 + 20.0 * i, 4)
             for i in range(200)]
    rows += _lap_rows(5, 40.0)
    rows += _lap_rows(6, 100.0)
    data = ViewerData(_write(rows))
    invalid = [l for l in data.laps if l.lap_no == 4]
    assert len(invalid) == 1
    assert not invalid[0].valid, "Standstart-Runde darf nicht gültig sein"
    valid = [l for l in data.laps if l.valid]
    assert {l.lap_no for l in valid} == {5, 6}
    assert data.fastest.lap_no == 5


def test_letzte_unvollstaendige_runde_ungueltig():
    rows = _lap_rows(2, 0.0)
    # angebrochene Runde: Start bei 0, aber nur 100 m und 8 s
    rows += [_oval_row(60.0 + 0.1 * i, 0.1 * i, 100.0 * i / 100.0, 3)
             for i in range(100)]
    data = ViewerData(_write(rows))
    assert len(data.laps) == 2
    assert data.laps[0].valid and not data.laps[1].valid
    assert data.fastest is data.laps[0]


def test_bounds_und_trace():
    rows = _lap_rows(2, 0.0)
    data = ViewerData(_write(rows))
    minx, maxx, minz, maxz = data.bounds
    assert minx <= -99.0 and maxx >= 99.0
    assert minz <= -99.0 and maxz >= 99.0
    assert len(data.trace) == len(rows)
    assert all(len(p) == 2 for p in data.trace)


def test_letzte_abgeschnittene_runde_ungueltig():
    """Lesson Clio-Subset: letzte Runde endet bei 95 % der Distanz => ungültig."""
    rows = _lap_rows(2, 0.0)
    # abgeschnittene Runde: nur 950 von 1000 m
    rows += [_oval_row(60.0 + 57.0 * i / 570, 57.0 * i / 570,
                       950.0 * i / 570, 3) for i in range(570)]
    data = ViewerData(_write(rows))
    assert len(data.laps) == 2
    assert data.laps[0].valid, "vollständige Runde muss gültig sein"
    assert not data.laps[1].valid, "abgeschnittene letzte Runde darf nicht gültig sein"
    assert data.fastest is data.laps[0]


def test_letzte_vollstaendige_runde_gueltig():
    """Endet die Aufnahme an der Ziellinie, bleibt die Runde gültig."""
    rows = _lap_rows(2, 0.0) + _lap_rows(3, 0.0, duration=61.0, n=600)
    data = ViewerData(_write(rows))
    assert data.laps[0].valid and data.laps[1].valid
    assert data.fastest is data.laps[0]


def test_klick_lookups():
    rows = _lap_rows(2, 0.0) + _lap_rows(3, 60.0)
    data = ViewerData(_write(rows))
    lap3 = data.lap_by_number(3)
    # Klick auf einen Punkt der Runde 3
    i0 = lap3.start + 111
    idx = data.nearest_index_on_lap(lap3, data.x[i0], data.z[i0])
    assert lap3.start <= idx < lap3.end
    assert abs(data.dist[idx] - data.dist[i0]) < 2.0
    # Distanz-Lookup für den Graph
    j = data.index_at_distance(lap3, 500.0)
    assert abs(data.dist[j] - 500.0) < 2.0
    # sample_info
    info = data.sample_info(i0)
    assert info is not None and len(info) == 4
    assert data.sample_info(-1) is None and data.sample_info(10**9) is None


def test_altes_24_spalten_log_wird_abgelehnt():
    p = os.path.join(tempfile.mkdtemp(), "alt.coachlog")
    write_log(p, {"track": "T"}, ["time", "speed"], ["s", "km/h"],
              [[0.0, 100.0], [0.1, 101.0]])
    try:
        ViewerData(p)
        raise AssertionError("24-Spalten-Log muss abgelehnt werden")
    except ValueError as exc:
        assert "Positionsdaten" in str(exc)


def test_fastest_ohne_gueltige_runden():
    # nur Standstart-Fragmente
    rows = [_oval_row(0.1 * i, 0.1 * i, 322.0 + 20.0 * i, 4) for i in range(300)]
    data = ViewerData(_write(rows))
    assert data.fastest is None
    assert not any(l.valid for l in data.laps)
    # ViewerData bleibt trotzdem klickbar (eine Gesamtrunde)
    assert data.n == 300


def test_load_viewer_kompatibel():
    rows = _lap_rows(2, 0.0)
    p = _write(rows)
    assert load_viewer(p).n == len(rows)
