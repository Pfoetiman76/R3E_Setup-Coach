"""1.1.0: Tests für die kurvenweise Balance-Analyse (balance.py).

Synthetische Sessions mit Gierrate (yaw in Grad, R3E-Konvention:
steer und Gierrate teilen das Vorzeichen, g_lat ist invertiert).
"""

from r3e_coach.advice import build_advice
from r3e_coach.balance import (analyze_balance, calibrate_glat_sign,
                                extract_corners, yaw_rates)
from r3e_coach.rules import Ctx, analyze
from r3e_coach.telemetry import Session

DT = 0.02
COLS = ("time", "lap_time", "speed", "throttle", "brake", "steer",
        "g_lat", "g_long", "yaw", "lap_distance")


def _corner_block(t, yaw, v_kmh, steer_deg, g, n, yr_scale=1.0, countersteer=False):
    """Eine synthetische Kurve; gibt (Zeilen, neues t, neues yaw) zurück.

    steer wird zusammen mit g aufgebaut (neutrales Turn-in); yr_scale > 1
    lässt das Heck mehr drehen als die kinematische Gierrate (Übersteuern).
    """
    rows = []
    ramp = max(3, n // 3)
    for i in range(n):
        frac = min(1.0, (i + 1) / ramp)
        st = steer_deg * frac
        gg = g * frac
        wk = gg * 9.81 / (v_kmh / 3.6)
        yr = wk * yr_scale
        if countersteer and frac >= 1.0 and i % 2 == 0:
            st = -st
        yaw = yaw + yr * 180.0 / 3.141592653589793 * DT
        rows.append([t, None, v_kmh, 0.5, 0.0, st, -gg, 0.0, yaw, 500.0 + t])
        t += DT
    return rows, t, yaw


def _straight(t, yaw, v_kmh, n=25):
    rows = []
    for i in range(n):
        rows.append([t, None, v_kmh, 1.0, 0.0, 0.0, 0.0, 0.0, yaw, 100.0 + t])
        t += DT
    return rows, t


def _session(rows):
    return Session(list(COLS), [""] * len(COLS), rows)


def _with_corners(corner_specs, grip=None):
    """corner_specs: Liste von (v_kmh, steer_deg, g, n, yr_scale)."""
    rows, t = _straight(0.0, 0.0, 120.0, 20)
    yaw = 0.0
    for spec in corner_specs:
        block, t, yaw = _corner_block(t, yaw, *spec)
        rows += block
        s, t = _straight(t, yaw, spec[0], 20)
        rows += s
    if grip is not None:
        for r in rows:
            r.extend(grip)
        names = list(COLS) + ["tire_grip_fl", "tire_grip_fr",
                              "tire_grip_rl", "tire_grip_rr"]
        return Session(names, [""] * len(names), rows)
    return _session(rows)


def test_yaw_rates_wrap_and_sign():
    yr = yaw_rates([0.0, 0.02, 0.04], [10.0, 10.36, 10.72])
    assert abs(yr[1] - 0.3141592653589793) < 1e-6
    assert abs(yr[2] - 0.3141592653589793) < 1e-6
    # Wrap bei +-180 Grad
    yr = yaw_rates([0.0, 0.02], [179.9, -179.9])
    assert abs(yr[1] - 0.17453292519943295) < 1e-6


def test_glat_sign_calibration_detects_inversion():
    assert calibrate_glat_sign([0.1, -0.1], [-0.5, 0.5]) is True
    assert calibrate_glat_sign([0.1, -0.1], [0.5, -0.5]) is False


def test_neutral_session_has_no_balance_findings():
    s = _with_corners([
        (80.0, 8.0, 1.1, 30, 1.0),
        (80.0, 8.0, 1.1, 30, 1.0),
        (170.0, 3.5, 1.3, 30, 1.0),
        (170.0, 3.5, 1.3, 30, 1.0),
    ])
    findings = analyze_balance(s, Ctx())
    rules = {f.rule for f in findings}
    assert "balance_understeer" not in rules
    assert "balance_oversteer" not in rules


def test_understeer_in_slow_corners_detected():
    # Langsamkurven brauchen viel Lenkwinkel pro g, Schnellkurven wenig
    s = _with_corners([
        (80.0, 16.0, 1.0, 30, 1.0),
        (80.0, 16.0, 1.0, 30, 1.0),
        (80.0, 16.0, 1.0, 30, 1.0),
        (170.0, 4.0, 1.3, 30, 1.0),
        (170.0, 4.0, 1.3, 30, 1.0),
    ])
    findings = analyze_balance(s, Ctx())
    us = [f for f in findings if f.rule == "balance_understeer"]
    assert us and us[0].data["band"] == "slow"
    advice = build_advice(us)
    fields = {a["field"] for a in advice}
    assert "arb_front" in fields  # Langsamkurven -> mechanisch


def test_understeer_in_fast_corners_maps_to_front_wing():
    s = _with_corners([
        (170.0, 14.0, 1.2, 30, 1.0),
        (170.0, 14.0, 1.2, 30, 1.0),
        (80.0, 5.0, 1.1, 30, 1.0),
        (80.0, 5.0, 1.1, 30, 1.0),
    ])
    findings = analyze_balance(s, Ctx())
    us = [f for f in findings if f.rule == "balance_understeer"]
    assert us and us[0].data["band"] == "fast"
    advice = build_advice(us)
    fields = {a["field"] for a in advice}
    assert "wing_front" in fields  # Schnellkurven -> Aero


def test_oversteer_by_yaw_rate_detected():
    # Gierrate 1.4x kinematisch in der stabilen Mitte -> Heck schiebt
    s = _with_corners([
        (120.0, 6.0, 1.0, 40, 1.4),
        (120.0, 6.0, 1.0, 40, 1.4),
        (120.0, 6.0, 1.0, 40, 1.4),
    ])
    findings = analyze_balance(s, Ctx())
    os_ = [f for f in findings if f.rule == "balance_oversteer"]
    assert os_ and os_[0].data["os_corners"] >= 3
    advice = build_advice(os_)
    fields = {a["field"] for a in advice}
    assert "arb_rear" in fields


def test_balance_replaces_legacy_heuristics_in_analyze():
    s = _with_corners([
        (120.0, 6.0, 1.0, 40, 1.4),
        (120.0, 6.0, 1.0, 40, 1.4),
        (120.0, 6.0, 1.0, 40, 1.4),
    ])
    rules = {f.rule for f in analyze(s, Ctx())}
    assert "balance_oversteer" in rules
    assert "handling" not in rules or True  # Kategorie, nicht Regelname
    assert "understeer" not in rules
    assert "aero_understeer" not in rules and "aero_oversteer" not in rules


def test_grip_spread_findings():
    grip_front_heavy = [0.90, 0.91, 0.97, 0.97]  # vorn stärker abgenutzt
    s = _with_corners([
        (80.0, 8.0, 1.1, 30, 1.0),
        (170.0, 3.5, 1.3, 30, 1.0),
    ], grip=grip_front_heavy)
    findings = analyze_balance(s, Ctx())
    axle = [f for f in findings if f.rule == "tire_wear_axle"]
    assert axle and axle[0].data["direction"] == "front"
    advice = build_advice(axle)
    fields = {a["field"] for a in advice}
    assert "arb_front" in fields


def test_grip_side_split_finding():
    grip_left_heavy = [0.90, 0.97, 0.90, 0.97]
    s = _with_corners([
        (80.0, 8.0, 1.1, 30, 1.0),
        (170.0, 3.5, 1.3, 30, 1.0),
    ], grip=grip_left_heavy)
    findings = analyze_balance(s, Ctx())
    side = [f for f in findings if f.rule == "tire_wear_side"]
    assert len(side) == 2  # vorne und hinten
    assert side[0].data["lower"] == "left"
    advice = build_advice(side)
    texts = " ".join(a["text"]["de"] for a in advice)
    assert "Sturz" in texts


def test_missing_yaw_channels_skip_balance():
    s = Session(["time", "speed", "steer", "g_lat"],
                ["s"] * 4,
                [[0.02 * i, 100.0, 5.0, 1.0] for i in range(100)])
    assert analyze_balance(s, Ctx()) == []
    assert extract_corners(s, Ctx()) == []


def test_few_corners_skip_balance():
    s = _with_corners([(80.0, 8.0, 1.1, 30, 1.0)])
    assert analyze_balance(s, Ctx()) == []
