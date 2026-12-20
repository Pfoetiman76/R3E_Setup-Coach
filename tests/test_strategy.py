"""Tests für die Boxenstopp-Strategie (1.0.0, Schritt B).

Deckt ab: compute_strategy (Tank/Reifen/Restdistanz), FuelPerLapTracker
(Eigenmessung inkl. Refuel-Erkennung), GripWearTracker (Restgrip-Bestwert,
kalte Reifen), LiveStrategy (Ende-zu-Ende mit Fake-Frames).
"""

from types import SimpleNamespace

from r3e_coach.strategy import (FuelPerLapTracker, GripWearTracker,
                                LiveStrategy, StrategyInput,
                                compute_strategy, handoff_dict, simulate)


# ---------- compute_strategy ----------

def test_refuel_over_distance():
    si = StrategyInput(fuel_left=12.0, fuel_capacity=120.0, fuel_per_lap=2.0,
                       laps_completed=7, laps_total=21,
                       session_minutes_left=0.0,
                       tire_wear=(0.1, 0.1, 0.1, 0.1))
    res = compute_strategy(si)
    # 14 Runden * 2.0 * 1.15 + 1 * 2.0 = 34.2; 34.2 - 12 = 22.2
    assert res.refuel_liters == 22.2
    assert not res.change_tires
    assert any("22.2 L" in r for r in res.reasons)


def test_refuel_capped_by_capacity():
    si = StrategyInput(fuel_left=5.0, fuel_capacity=60.0, fuel_per_lap=4.0,
                       laps_completed=1, laps_total=30,
                       session_minutes_left=0.0,
                       tire_wear=(0.0, 0.0, 0.0, 0.0))
    res = compute_strategy(si)
    assert res.refuel_liters == 55.0  # Ziel 60.0 (Deckel), 60 - 5


def test_tire_change_on_wear_threshold():
    si = StrategyInput(fuel_left=50.0, fuel_capacity=60.0, fuel_per_lap=2.0,
                      laps_completed=4, laps_total=10,
                      session_minutes_left=0.0,
                      tire_wear=(0.62, 0.58, 0.44, 0.41))
    res = compute_strategy(si)
    assert res.change_tires
    assert res.tire_recommendation == "Reifen wechseln"


def test_tire_change_on_spread():
    si = StrategyInput(fuel_left=50.0, fuel_capacity=60.0, fuel_per_lap=2.0,
                      laps_completed=4, laps_total=10,
                      session_minutes_left=0.0,
                      tire_wear=(0.40, 0.38, 0.10, 0.12))
    res = compute_strategy(si)
    assert res.change_tires
    assert any("Spreizung" in r for r in res.reasons)


def test_wet_track_forces_rain_tires():
    si = StrategyInput(fuel_left=50.0, fuel_capacity=60.0, fuel_per_lap=2.0,
                      laps_completed=4, laps_total=10,
                      session_minutes_left=0.0,
                      tire_wear=(0.05, 0.05, 0.05, 0.05),
                      wet_track=True, tire_type_current="dry")
    res = compute_strategy(si)
    assert res.change_tires
    assert res.tire_recommendation == "Regenreifen"


def test_timed_race_distance_estimate():
    si = StrategyInput(fuel_left=10.0, fuel_capacity=60.0, fuel_per_lap=2.0,
                       laps_completed=5, laps_total=0,
                       session_minutes_left=20.0,
                       tire_wear=(0.1, 0.1, 0.1, 0.1))
    res = compute_strategy(si)
    assert res.refuel_liters > 0
    assert any("Zeitrennen" in r for r in res.reasons)


def test_unknown_distance():
    si = StrategyInput(fuel_left=30.0, fuel_capacity=60.0, fuel_per_lap=2.0,
                       laps_completed=5, laps_total=0,
                       session_minutes_left=0.0,
                       tire_wear=(0.0, 0.0, 0.0, 0.0))
    res = compute_strategy(si)
    assert res.refuel_liters == 0.0
    assert any("Restdistanz unbekannt" in r for r in res.reasons)


# ---------- FuelPerLapTracker ----------

def test_fuel_tracker_measures_per_lap():
    tr = FuelPerLapTracker()
    for lap, fuel in [(0, 50.0), (1, 48.0), (2, 46.1), (3, 44.0)]:
        tr.update(lap, fuel)
    assert 1.9 < tr.per_lap < 2.1
    assert tr.laps_measured == 3


def test_fuel_tracker_ignores_refuel():
    tr = FuelPerLapTracker()
    for lap, fuel in [(0, 50.0), (1, 48.0), (2, 60.0), (3, 58.0)]:
        tr.update(lap, fuel)
    # Refuel zwischen Runde 1 und 2 (Anstieg) darf nicht negativ zaehlen
    assert tr.per_lap == 2.0


def test_fuel_tracker_needs_two_laps():
    tr = FuelPerLapTracker()
    tr.update(0, 50.0)
    tr.update(1, 48.0)
    assert tr.per_lap == 0.0  # erst ab zwei Differenzen beliebig


# ---------- GripWearTracker ----------

def test_grip_tracker_uses_best_of_lap():
    tr = GripWearTracker()
    # Kalter Start (0,63), warmlaeuft, verschleischt ueber die Runde
    tr.update(0, (0.63, 0.63, 0.60, 0.60))
    tr.update(0, (0.99, 0.99, 0.98, 0.98))
    w = tr.wear()
    assert all(abs(a - b) < 1e-9 for a, b in
               zip(w, (0.01, 0.01, 0.02, 0.02)))
    tr.update(1, (0.90, 0.91, 0.92, 0.92))
    w = tr.wear()
    assert all(abs(a - b) < 1e-9 for a, b in
               zip(w, (0.10, 0.09, 0.08, 0.08)))


def test_grip_tracker_ignores_standstill_zeros():
    tr = GripWearTracker()
    tr.update(0, (0.0, 0.0, 0.0, 0.0))   # Stillstand
    tr.update(0, (0.95, 0.95, 0.95, 0.95))
    w = tr.wear()
    assert all(abs(a - b) < 1e-9 for a, b in
               zip(w, (0.05, 0.05, 0.05, 0.05)))


# ---------- LiveStrategy (Ende-zu-Ende) ----------

def _frame(lap, fuel, grip, laps_total=8, per_lap_game=3.19, running=True):
    return SimpleNamespace(
        running=running, lap_no=lap, fuel_left=fuel, fuel_capacity=120.0,
        fuel_per_lap=per_lap_game, tire_grip=grip, laps_total=laps_total,
        session_minutes_left=0.0, speed_kmh=200.0)


def test_live_strategy_prefers_measured_over_game_estimate():
    live = LiveStrategy()
    live.update(_frame(0, 50.0, (0.99,) * 4))
    live.update(_frame(1, 48.0, (0.99,) * 4))
    out = live.update(_frame(2, 46.0, (0.99,) * 4))
    snap, res = out
    assert 1.9 < snap["per_lap_measured"] < 2.1
    # Eigenmessung (2,0) schlaegt Spiel-Schaetzer (3,19)
    assert snap["per_lap_used"] == snap["per_lap_measured"]
    assert snap["per_lap_used"] != 3.19


def test_live_strategy_falls_back_to_game():
    live = LiveStrategy({"prefer_measured_fuel": False})
    live.update(_frame(0, 50.0, (0.99,) * 4))
    snap, _ = live.update(_frame(1, 48.0, (0.99,) * 4))
    assert snap["per_lap_used"] == 3.19


def test_live_strategy_end_to_end_recommendation():
    live = LiveStrategy()
    fuel = 10.0
    grips = (0.50, 0.50, 0.70, 0.70)   # -> Verschleiss vorn 50%, hinten 30%
    for lap in range(4):
        live.update(_frame(lap, fuel, grips))
        fuel -= 2.0
    snap, res = live.update(_frame(4, fuel, grips))
    # 4 Restrunden * ~2,0 L * 1,15 + 2,0 Reserve - 32,0 im Tank
    assert res.refuel_liters > 0
    assert res.change_tires  # Spreizung 20% > 15% -> Management-Wechsel
    assert snap["laps_total"] == 8


def test_live_strategy_requires_running_session():
    live = LiveStrategy()
    assert live.update(_frame(0, 50.0, (0.99,) * 4, running=False)) is None
    assert live.update(None) is None


def test_simulate_smoke():
    res = simulate()
    assert res.refuel_liters > 0
    assert res.reasons


# ---------- 1.0.0.1: Practice ohne Distanz + PitBoss-Handoff ----------

def test_practice_has_no_race_distance():
    si = StrategyInput(fuel_left=30.0, fuel_capacity=60.0, fuel_per_lap=2.0,
                       laps_completed=5, laps_total=0,
                       session_minutes_left=45.0,
                       tire_wear=(0.0, 0.0, 0.0, 0.0),
                       session_type=0)
    res = compute_strategy(si)
    assert res.refuel_liters == 0.0
    assert not res.change_tires
    assert any("Training" in r for r in res.reasons)


def test_live_strategy_practice_frame():
    live = LiveStrategy()
    frame = SimpleNamespace(
        running=True, lap_no=1, fuel_left=48.0, fuel_capacity=115.0,
        fuel_per_lap=3.19, tire_grip=(0.99,) * 4, laps_total=0,
        session_minutes_left=45.0, speed_kmh=120.0, session_type=0)
    snap, res = live.update(frame)
    assert res.refuel_liters == 0.0
    assert any("Training" in r for r in res.reasons)
    assert snap["session_type"] == 0


def test_handoff_dict_fields():
    live = LiveStrategy()
    live.update(_frame(0, 50.0, (0.99,) * 4))
    snap, res = live.update(_frame(1, 48.0, (0.99,) * 4))
    hand = handoff_dict(snap, res)
    for key in ("lap", "laps_total", "session_type", "fuel_left",
                "fuel_capacity", "per_lap_used", "wear", "refuel_liters",
                "change_tires", "tire_recommendation", "reasons"):
        assert key in hand
    assert hand["session_type"] == 2
    assert len(hand["wear"]) == 4
    assert isinstance(hand["reasons"], list)


# ---------- 1.0.0.2: Pflichtboxenstop + Motor-Aus-Hinweis ----------

def test_mandatory_pitstop_forces_tire_change():
    si = StrategyInput(fuel_left=50.0, fuel_capacity=60.0, fuel_per_lap=2.0,
                      laps_completed=4, laps_total=10,
                      session_minutes_left=0.0,
                      tire_wear=(0.05, 0.05, 0.05, 0.05))
    res = compute_strategy(si, {"mandatory_pitstop": True})
    assert res.change_tires
    assert "mindestens 2" in res.tire_recommendation
    assert any("Pflichtboxenstop" in r for r in res.reasons)


def test_engine_off_hint_on_stop():
    si = StrategyInput(fuel_left=10.0, fuel_capacity=60.0, fuel_per_lap=2.0,
                      laps_completed=4, laps_total=10,
                      session_minutes_left=0.0,
                      tire_wear=(0.05, 0.05, 0.05, 0.05))
    res = compute_strategy(si)
    assert res.refuel_liters > 0
    assert any("Motor beim Stopp ausschalten" in r for r in res.reasons)


def test_handoff_announce_field():
    live = LiveStrategy()
    live.update(_frame(0, 30.0, (0.99,) * 4))
    snap, res = live.update(_frame(1, 8.0, (0.99,) * 4))
    hand = handoff_dict(snap, res)
    assert hand["refuel_liters"] > 0
    assert hand["announce"] == ["Motor ausschalten"]


def test_handoff_mandatory_pitstop_flag():
    # 1.1.0.2: Pflichtboxenstop-Status für PitBoss im Handoff
    live = LiveStrategy()
    live.update(_frame(0, 30.0, (0.99,) * 4))
    snap, res = live.update(_frame(1, 30.0, (0.99,) * 4))
    hand = handoff_dict(snap, res)
    assert hand["mandatory_pitstop"] is False

    live2 = LiveStrategy()
    live2.config["mandatory_pitstop"] = True
    live2.update(_frame(0, 30.0, (0.99,) * 4))
    snap2, res2 = live2.update(_frame(1, 30.0, (0.99,) * 4))
    hand2 = handoff_dict(snap2, res2)
    assert hand2["mandatory_pitstop"] is True
    assert any("Pflichtboxenstop" in r for r in hand2["reasons"])
