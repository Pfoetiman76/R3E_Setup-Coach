# -*- coding: utf-8 -*-
"""1.7.1: Profil-Datenbank — gelernte Reifen-Warmwerte je Auto.

Statt nur fester Kalibrierungsfenster (rules.CAR_WINDOWS) lernt der Coach
aus jedem analysierten Coachlog, in welchem Bereich die Reifen je Achse
warm gefahren wurden. Warmphase = letzte 30 % der Session, nur rollende
Samples (speed >= 40 km/h), mindestens 20 Samples je Achse — dieselbe
Auswahl wie der Reifen-Check in rules.rule_tyre_temps, damit gelerntes
Fenster und Check zusammenpassen.

tyre_profiles.json liegt neben den anderen Coach-Dateien (store.app_dir()).
Ab MIN_SESSIONS Sessionen je Auto ersetzt das gelernte Achs-Fenster das
Festfenster; sind die Achs-Mittel ueber die Sessionen zu uneinheitlich
(Spread > MAX_SPREAD), bleibt es beim Festfenster.

Qt-frei, robust gegen kaputte Dateien (gleiche Strategie wie store.py).
"""

from __future__ import annotations

import json
import os
from datetime import datetime

PROFILE_FILENAME = "tyre_profiles.json"
SCHEMA_VERSION = 1
MIN_SESSIONS = 3        # Sessionen je Auto, ab denen ein Fenster gilt
MAX_SESSIONS = 20      # je Auto behalten (neueste zuerst)
MAX_SPREAD = 12.0      # Streuung der Achs-Mittel (°C), sonst kein Fenster
WINDOW_PAD = 8.0       # gelerntes Fenster = Median +/- pad (°C)
MIN_SAMPLES = 20       # Warm-Samples je Achse in einer Session
MIN_ROWS = 100         # Mindestsamples gesamt, sonst ist die Session zu kurz


def _app_dir():
    try:
        from .store import app_dir
        return app_dir()
    except Exception:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def default_profile_path():
    return os.path.join(_app_dir(), PROFILE_FILENAME)


def _load(path=None):
    p = path or default_profile_path()
    try:
        with open(p, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        if isinstance(d, dict) and isinstance(d.get("vehicles"), dict):
            return d
    except Exception:
        pass
    return {"schema_version": SCHEMA_VERSION, "vehicles": {}}


def _save(data, path=None):
    p = path or default_profile_path()
    try:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, p)
        return True
    except Exception:
        return False


def warm_stats(session, min_speed=40.0):
    """Achs-Mitteltemperaturen der Warmphase (letzte 30 %, rollend).

    Rückgabe: {"front": float, "rear": float, "samples": int} oder None,
    wenn Reifenkanäle fehlen oder zu wenige Warm-Samples vorliegen.
    """
    corners = ("fl", "fr", "rl", "rr")
    try:
        if not all(session.has(f"tyre_temp_{c}") for c in corners):
            return None
        speed = session.col("speed") or []
        cols = {c: session.col(f"tyre_temp_{c}") for c in corners}
        n = min(len(cols[c]) for c in corners)
        if n < MIN_ROWS:
            return None
        tail_from = int(n * 0.7)
        out = {"samples": 0}
        for axle, a_l, a_r in (("front", "fl", "fr"), ("rear", "rl", "rr")):
            sel = []
            for i in range(tail_from, n):
                s = speed[i] if i < len(speed) else None
                if s is None or s < min_speed:
                    continue
                l = cols[a_l][i]
                r = cols[a_r][i]
                if l is None or r is None:
                    continue
                sel.append((l + r) / 2.0)
            if len(sel) < MIN_SAMPLES:
                return None
            out[axle] = sum(sel) / len(sel)
            out["samples"] = max(out["samples"], len(sel))
        return out
    except Exception:
        return None


def learn(session, vehicle=None, path=None):
    """Session in die Profil-Datenbank aufnehmen; True bei Erfolg.

    Nur sinnvolle Daten werden gelernt (warm_stats != None); ohne
    Fahrzeugnamen im Log-Meta passiert nichts.
    """
    vehicle = str(vehicle or "").strip()
    if not vehicle:
        return False
    stats = warm_stats(session)
    if not stats:
        return False
    data = _load(path)
    key = vehicle.lower()
    veh = data["vehicles"].setdefault(key, {})
    sessions = veh.get("sessions")
    if not isinstance(sessions, list):
        sessions = []
        veh["sessions"] = sessions
    sessions.insert(0, {
        "at": datetime.now().isoformat(timespec="seconds"),
        "front": round(stats["front"], 2),
        "rear": round(stats["rear"], 2),
        "samples": int(stats["samples"]),
    })
    del sessions[MAX_SESSIONS:]
    data["schema_version"] = SCHEMA_VERSION
    return _save(data, path)


def _median(vals):
    s = sorted(vals)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2.0


def _is_num(v):
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


def windows(vehicle, path=None):
    """Gelernte Achs-Fenster für ein Auto oder None.

    Rückgabe: {"front": (lo, hi), "rear": (lo, hi), "sessions": N}.
    None, wenn weniger als MIN_SESSIONS Sessionen gelernt sind oder die
    Achs-Mittel zu uneinheitlich sind (Spread > MAX_SPREAD) — dann bleibt
    die Analyse beim Festfenster aus rules.CAR_WINDOWS.
    """
    vehicle = str(vehicle or "").strip().lower()
    if not vehicle:
        return None
    veh = _load(path)["vehicles"].get(vehicle) or {}
    sessions = [s for s in (veh.get("sessions") or [])
                if isinstance(s, dict) and _is_num(s.get("front")) and _is_num(s.get("rear"))]
    if len(sessions) < MIN_SESSIONS:
        return None
    out = {"sessions": len(sessions)}
    for axle in ("front", "rear"):
        vals = [float(s[axle]) for s in sessions]
        if max(vals) - min(vals) > MAX_SPREAD:
            return None
        c = _median(vals)
        out[axle] = (round(c - WINDOW_PAD, 1), round(c + WINDOW_PAD, 1))
    return out
