# -*- coding: utf-8 -*-
"""Tests: Voice-Befehls-Parser (Qt-frei) + Pit-Menü-Sequenzen (M3)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from r3e_coach.voice import (
    parse_command, VoiceCommand, _extract_liters, vosk_available,
    INTENT_FUEL_STATUS, INTENT_TIRE_STATUS, INTENT_RECOMMENDATION,
    INTENT_PREPARE_STOP, INTENT_MANDATORY_ON, INTENT_MANDATORY_OFF,
    INTENT_CANCEL,
)
from r3e_coach.pitmenu import PitMenuController, _LoggingDriver, REFUEL_STEP_L


def test_tank_status():
    assert parse_command("wie viel Sprit habe ich noch").intent == INTENT_FUEL_STATUS
    assert parse_command("Tank Status").intent == INTENT_FUEL_STATUS
    assert parse_command("Tank soll").intent == INTENT_FUEL_STATUS


def test_reifen_status():
    assert parse_command("Reifenstatus bitte").intent == INTENT_TIRE_STATUS
    assert parse_command("wie ist der Verschleiß der Reifen").intent == INTENT_TIRE_STATUS


def test_empfehlung():
    assert parse_command("Empfehlung vorlesen").intent == INTENT_RECOMMENDATION
    assert parse_command("was empfiehlt der Coach").intent == INTENT_RECOMMENDATION


def test_boxenstopp_vorbereiten_mit_litern():
    cmd = parse_command("Boxenstopp vorbereiten mit 20 Litern")
    assert cmd.intent == INTENT_PREPARE_STOP
    assert cmd.liters == 20.0
    assert cmd.change_tires is False


def test_boxenstopp_vorbereiten_reifen_und_wortzahl():
    cmd = parse_command("Boxenstopp vorbereiten fünfzehn Liter und Reifen wechseln")
    assert cmd.intent == INTENT_PREPARE_STOP
    assert cmd.liters == 15.0
    assert cmd.change_tires is True


def test_boxenstopp_vorbereiten_ohne_angaben():
    cmd = parse_command("Boxenstopp vorbereiten")
    assert cmd.intent == INTENT_PREPARE_STOP
    assert cmd.liters is None
    assert cmd.change_tires is False


def test_pflichtboxenstop_an_aus():
    assert parse_command("Pflichtboxenstop an").intent == INTENT_MANDATORY_ON
    assert parse_command("Pflichtboxenstop aus").intent == INTENT_MANDATORY_OFF
    assert parse_command("Pflichtboxenstop aktivieren").intent == INTENT_MANDATORY_ON


def test_abbrechen():
    assert parse_command("Abbrechen").intent == INTENT_CANCEL


def test_unverstaendlich():
    assert parse_command("Hallo wie geht es dir") is None
    assert parse_command("") is None


def test_liters_ziffern_und_komma():
    assert _extract_liters("nachfüllen 22,5 liter bitte") == 22.5
    assert _extract_liters("nachfüllen 10 liter") == 10.0


def test_engine_ohne_vosk_passiv():
    from r3e_coach.voice import VoiceEngine
    eng = VoiceEngine(model_path=None, callback=None)
    assert eng.available() is False
    assert eng.begin_utterance() is False  # startet nicht, wirft nie
    assert eng.end_utterance() is None     # kein Text


def test_menue_sequenz_trockenlauf():
    drv = _LoggingDriver()
    ctrl = PitMenuController(driver=drv, dry_run=True)
    ok, steps, errors = ctrl.apply(refuel_liters=20.0, change_tires=False)
    assert ok and not errors
    ups = [r for k, r in steps if "Tankmenge +" in r]
    assert len(ups) == int(round(20.0 / REFUEL_STEP_L))
    assert any("MFD öffnen" in r for _, r in steps)
    assert any("Tankmenge bestätigen" in r for _, r in steps)
    assert drv.actions, "Trockenlauf-Treiber muss die Tasten mitgeschrieben haben"


def test_menue_sequenz_reifenwechsel():
    ctrl = PitMenuController(driver=_LoggingDriver(), dry_run=True)
    _, steps, _ = ctrl.apply(refuel_liters=0.0, change_tires=True)
    assert any("Reifen ändern" in r for _, r in steps)
    assert not any("Tankmenge" in r for _, r in steps), \
        "ohne Liter keine Tank-Schritte"


def test_menue_cap():
    ctrl = PitMenuController(driver=_LoggingDriver(), dry_run=True)
    _, steps, _ = ctrl.apply(refuel_liters=500.0)
    ups = [r for k, r in steps if "Tankmenge +" in r]
    assert len(ups) == int(round(110.0 / REFUEL_STEP_L))


def test_pydirectinput_fehlt_fehlerfrei():
    """Ohne pydirectinput darf der Import von pitmenu trotzdem klappen."""
    import r3e_coach.pitmenu as pm
    ctrl = pm.PitMenuController(driver=_LoggingDriver(), dry_run=True)
    assert ctrl.plan(10.0, False)
