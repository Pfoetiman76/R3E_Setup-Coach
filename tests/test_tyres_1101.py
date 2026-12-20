"""1.1.0.1: Widerspruchsfreie Reifen-Hinweise und robuste Konsistenz-Runde."""

from r3e_coach.advice import build_advice
from r3e_coach.rules import Ctx, analyze
from r3e_coach.telemetry import Session


def make_session(**cols):
    names = list(cols.keys())
    rows = [list(r) for r in zip(*cols.values())]
    return Session(names, [""] * len(names), rows)


def tyre_cols(n=100, fl=85.0, fr=85.0, rl=60.0, rr=60.0):
    return {
        "time": [0.02 * i for i in range(n)],
        "speed": [150.0] * n,
        "throttle": [0.5] * n,
        "brake": [0.0] * n,
        "steer": [0.0] * n,
        "g_lat": [0.0] * n,
        "g_long": [0.0] * n,
        "tyre_temp_fl": [fl] * n,
        "tyre_temp_fr": [fr] * n,
        "tyre_temp_rl": [rl] * n,
        "tyre_temp_rr": [rr] * n,
    }


def rules_of(findings):
    return [f.rule for f in findings]


def test_window_is_per_axle_and_ignores_warmup_phase():
    # Front kalt (68 C), Heck im Fenster: nur EIN Fenster-Finding fuer die Front
    cols = tyre_cols(fl=68.0, fr=68.0, rl=85.0, rr=85.0)
    findings = analyze(make_session(**cols), Ctx())
    windows = [f for f in findings if f.rule == "tyre_temp_window"]
    assert len(windows) == 1
    assert windows[0].data["axle"] == "front"
    assert windows[0].data["state"] == "cold"


def test_window_uses_only_last_30_percent():
    # Erste 70 Samples Front kalt (Warmfahrt), letzte 30 im Fenster:
    # kein Fenster-Finding mehr, obwohl der Gesamt-Durchschnitt kalt waere.
    n = 100
    cols = tyre_cols(n=n, fl=85.0, fr=85.0, rl=85.0, rr=85.0)
    for c in ("tyre_temp_fl", "tyre_temp_fr"):
        cols[c] = [50.0 if i < 70 else 85.0 for i in range(n)]
    findings = analyze(make_session(**cols), Ctx())
    assert "tyre_temp_window" not in rules_of(findings)


def test_window_hot_axle_triggers_hot_state():
    cols = tyre_cols(fl=105.0, fr=105.0, rl=85.0, rr=85.0)
    findings = analyze(make_session(**cols), Ctx())
    windows = [f for f in findings if f.rule == "tyre_temp_window"]
    assert len(windows) == 1
    assert windows[0].data["axle"] == "front"
    assert windows[0].data["state"] == "hot"


def test_window_advice_is_axle_specific_not_all_round():
    # Front kalt, Heck heiss: Advice nennt nur die jeweilige Achse. Seit 1.1.0.3
    # entdoppelt build_advice pro Setup-Feld: pressure_rear hat das (hoehere)
    # tyre_temp_balance-Finding (rear_hot) schon, das Fenster-Finding fuer das
    # Heck faellt weg - die Front (kalt, sonst nirgends beraten) bleibt.
    cols = tyre_cols(fl=68.0, fr=68.0, rl=110.0, rr=110.0)
    findings = analyze(make_session(**cols), Ctx())
    advice = build_advice(findings)
    win_fields = [a["field"] for a in advice if a["rule"] == "tyre_temp_window"]
    assert win_fields == ["pressure_front"]
    texts = " ".join(a["text"]["de"] for a in advice if a["rule"] == "tyre_temp_window")
    assert "rundum" not in texts
    # pressure_rear kommt genau einmal (aus tyre_temp_balance) vor
    all_fields = [a["field"] for a in advice]
    assert all_fields.count("pressure_rear") == 1


def test_front_hot_balance_advice_has_no_wing_contradiction():
    cols = tyre_cols(fl=98.0, fr=98.0, rl=80.0, rr=80.0)
    findings = analyze(make_session(**cols), Ctx())
    f = next(f for f in findings if f.rule == "tyre_temp_balance")
    joined = " ".join(a["de"] for a in f.actions) + " " + f.text["de"]
    assert "Frontflügel" not in joined and "Heckflügel" not in joined
    assert "Stabi vorne" in joined
    assert "Vorderachse" in f.text["de"]


def test_consistency_uses_only_complete_laps():
    # lap_time-Spur mit Artefakten (10-s-Werte, Fenster-Reset), aber gueltige
    # Runden vor jedem lap_no-Wechsel sollen die Streuung bestimmen.
    n = 400
    good = [100.0, 103.0, 101.5, 100.5, 102.5]
    lap_time, lap_no, dist = [], [], []
    t = 0.0
    for lap in range(5):
        cur = good[lap % len(good)]
        for i in range(80):
            lap_time.append(10.0 if i % 7 == 0 else min(i * 1.3, cur))
            lap_no.append(float(lap))
            dist.append(float(i * 10))
        # Ende der Runde: vollstaendige Rundenzeit vor dem lap_no-Wechsel
        lap_time[-1] = cur
        dist[-1] = 790.0
    lap_no.append(5.0)
    lap_time.append(0.0)
    dist.append(0.0)
    cols = tyre_cols(n=len(lap_time))
    cols["lap_time"] = lap_time
    cols["lap_no"] = lap_no
    cols["lap_distance"] = dist
    findings = analyze(make_session(**cols), Ctx())
    cons = [f for f in findings if f.rule == "consistency"]
    assert cons, "Streuung der 5 gueltigen Runden muss erkannt werden"
    assert 1.0 < cons[0].data["delta_pct"] < 5.0


def test_consistency_ignores_artifacts_without_valid_laps():
    # Nur Artefakte (10-s-Werte) und keine lap_no-Wechsel: kein Finding
    cols = tyre_cols(n=100)
    cols["lap_time"] = [10.0 if i % 3 else 12.0 for i in range(100)]
    cols["lap_no"] = [3.0] * 100
    cols["lap_distance"] = [float(i) for i in range(100)]
    findings = analyze(make_session(**cols), Ctx())
    assert "consistency" not in rules_of(findings)
