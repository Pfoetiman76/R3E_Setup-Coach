"""1.0.0: Boxenstopp-Strategie für den Setup-Coach (Integration, Schritt B).

Übernommen aus dem Prototyp r3e_pitstop.py (M1/M2) und auf die
Coach-Architektur gehoben:

- Kein eigener Shared-Memory-Zugriff: die Engine verarbeitet
  TelemetryFrame-Objekte aus r3e_shared (GUI pollt selbst, Tests injizieren).
- Verbrauch pro Runde wird aus den Fuel-Werten der Rundenanfängen EIGEN
  gemessen; der Spiel-Schätzer fuel_per_lap ist nur Fallback.
  (18.12. live am Nürburgring verifiziert: Spiel-Schätzer meldete 3,19 L,
  tatsächlich verbraucht wurden 1,95 L pro Runde.)
- Reifen: R3E liefert Restgrip (1.0 = frisch) inklusive Temperatur-Einfluss
  (kalte Reifen ~0,63, Stillstand 0,0). Referenz ist daher der BESTE
  Grip-Wert je abgeschlossener Runde; verbraucht = 1 - bester Grip.

Die Engine ist Qt-frei und vollständig offline testbar.

1.0.0.1: Training/Practice liefert keine Renndistanz (früher wurde die
Practice-Restzeit zu absurden "713 Runden" hochgerechnet). NEU:
handoff_dict() als Schnittstelle für externe Anzeigen (z. B. PitBoss
VR-Overlay): die GUI schreibt den Schnappschuss + Empfehlung als JSON
neben die Config.
"""

from dataclasses import dataclass, field

DEFAULT_CONFIG = {
    "fuel_safety_factor": 1.15,    # 15 % Zuschlag auf die Restdistanz
    "fuel_reserve_laps": 1.0,      # eine Reserve-Runde zusätzlich
    "tire_wear_threshold": 0.50,   # Wechsel ab 50 % Verbrauch
    "tire_wear_spread": 0.15,      # Spreizung der Ecken -> Management
    "avg_lap_min": 2.0,            # Schätzwert für Zeitrennen
    "prefer_measured_fuel": True,  # Eigenmessung vor Spiel-Schätzer
    "mandatory_pitstop": False,   # 1.0.0.2: Rennen mit Pflichtboxenstop
    "mandatory_min_tires": 2,     # mindestens 2 Reifen wechseln
}

# plausible Verbräuche je Runde (L); Refuel (delta <= 0) fällt heraus
FUEL_DELTA_MIN = 0.05
FUEL_DELTA_MAX = 20.0

# Session-Typen aus r3e_shared (dort 0=Practice, 1=Qualify, 2=Race, 3=Warmup)
SESSION_PRACTICE = 0
SESSION_RACE = 2


@dataclass
class StrategyInput:
    fuel_left: float
    fuel_capacity: float
    fuel_per_lap: float          # L/Runde (Eigenmessung bevorzugt)
    laps_completed: int
    laps_total: int              # 0 = offenes Rennen / Zeitrennen
    session_minutes_left: float  # Restzeit bei Zeitrennen
    tire_wear: tuple             # (FL, FR, RL, RR) verbraucht, 0..1
    wet_track: bool = False
    tire_type_current: str = "dry"
    session_type: int = SESSION_RACE   # 1.0.0.1: Practice ohne Distanz


@dataclass
class StrategyResult:
    refuel_liters: float
    change_tires: bool
    tire_recommendation: str
    reasons: list = field(default_factory=list)


class FuelPerLapTracker:
    """Misst den Verbrauch pro Runde aus den Fuel-Werten der Rundenanfänge."""

    def __init__(self):
        self._lap_start_fuel = {}   # lap_no -> fuel beim ersten Sample
        self._order = []

    def update(self, lap_no, fuel):
        if lap_no is None or fuel is None or fuel < 0:
            return
        if lap_no not in self._lap_start_fuel:
            self._lap_start_fuel[lap_no] = fuel
            self._order.append(lap_no)

    @property
    def per_lap(self):
        vals = []
        for a, b in zip(self._order, self._order[1:]):
            delta = self._lap_start_fuel[a] - self._lap_start_fuel[b]
            if FUEL_DELTA_MIN < delta < FUEL_DELTA_MAX:
                vals.append(delta)
        if len(vals) >= 2:
            return sum(vals) / len(vals)
        return 0.0

    @property
    def laps_measured(self):
        return max(0, len(self._order) - 1)


class GripWearTracker:
    """Restgrip je Runde: der BESTE Gripwert der Runde ist die Referenz.

    Kalte Reifen am Rundenstart (Grip ~0,6) und Stillstand (0,0) dürfen
    nicht als Verschleiß gelten; der Bestwert je Runde nähert den warmen
    Reifen am besten an.
    """

    def __init__(self):
        self._best = {}   # lap_no -> [grip_fl, grip_fr, grip_rl, grip_rr]

    def update(self, lap_no, grip_tuple):
        if lap_no is None or not grip_tuple:
            return
        cur = self._best.setdefault(lap_no, [0.0, 0.0, 0.0, 0.0])
        for i in range(min(4, len(grip_tuple))):
            g = grip_tuple[i]
            if g is not None and g > cur[i]:
                cur[i] = g

    def wear(self):
        """Verbrauch je Ecke (0..1) der jüngsten bekannten Runde."""
        if not self._best:
            return (0.0, 0.0, 0.0, 0.0)
        lap = sorted(self._best)[-1]
        ref = self._best[lap]
        return tuple(min(1.0, max(0.0, 1.0 - g)) for g in ref)


def compute_strategy(s, config=None):
    """Regelwerk: Tankmenge + Reifenentscheidung für den nächsten Stop."""
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(config or {})
    reasons = []

    # --- Restdistanz ---
    # 1.0.0.1: Practice hat keine Renndistanz — die Restzeit des
    # Practice-Fensters darf nicht zu "Runden" hochgerechnet werden
    # (live beobachtet: "ca. 713,7 Runden" im Training am Bathurst).
    if getattr(s, "session_type", SESSION_RACE) == SESSION_PRACTICE:
        return StrategyResult(0.0, False, "-",
                              ["Training — keine Renndistanz; "
                               "Empfehlung gilt nur im Rennen."])
    if s.laps_total and s.laps_total > s.laps_completed:
        laps_left = s.laps_total - s.laps_completed
        dist_label = f"{laps_left:.0f} Restrunden"
    elif s.session_minutes_left and s.session_minutes_left > 0:
        avg = max(cfg["avg_lap_min"], 0.2)
        laps_left = s.session_minutes_left / avg
        dist_label = f"ca. {laps_left:.1f} Runden (Zeitrennen)"
    else:
        return StrategyResult(0.0, False, "-",
                              ["Restdistanz unbekannt (weder Rundenzahl "
                               "noch Restzeit verfügbar)"])

    # --- Tankmenge ---
    if s.fuel_per_lap and s.fuel_per_lap > 0:
        target = min(s.fuel_capacity,
                     laps_left * s.fuel_per_lap * cfg["fuel_safety_factor"]
                     + cfg["fuel_reserve_laps"] * s.fuel_per_lap)
        refuel = max(0.0, target - s.fuel_left)
        reasons.append(
            f"{dist_label}: {laps_left:.1f} x {s.fuel_per_lap:.2f} L/Runde "
            f"x {cfg['fuel_safety_factor']} + {cfg['fuel_reserve_laps']:.0f} "
            f"Reserve-Runde(n) => {refuel:.1f} L nachtanken")
    else:
        refuel = 0.0
        reasons.append("Verbrauch/Runde noch unbekannt — wird nach "
                       "2 Runden aus der Telemetrie gemessen")

    # --- Reifen ---
    wear = [w if w is not None and w >= 0 else 0.0 for w in s.tire_wear]
    avg_wear = sum(wear) / len(wear) if wear else 0.0
    spread = (max(wear) - min(wear)) if wear else 0.0
    change = False
    tire_rec = "kein Wechsel (schnellster Stop)"

    if avg_wear > cfg["tire_wear_threshold"]:
        change = True
        reasons.append(f"Reifenwechsel: mittlerer Verbrauch "
                       f"{avg_wear * 100:.0f}% > Schwelle "
                       f"{cfg['tire_wear_threshold'] * 100:.0f}%")
        tire_rec = "Reifen wechseln"
    if spread > cfg["tire_wear_spread"]:
        change = True
        reasons.append(f"Verschleiß-Spreizung {spread * 100:.0f}% > "
                       f"{cfg['tire_wear_spread'] * 100:.0f}% "
                       "(Management-Wechsel)")
    if s.wet_track and s.tire_type_current != "rain":
        change = True
        reasons.append("Nasse Strecke: Wechsel auf Regenreifen empfohlen")
        tire_rec = "Regenreifen"

    # 1.0.0.2: Pflichtboxenstop — mindestens 2 Reifen MUESSEN gewechselt
    # werden, auch wenn der Verschleiß dafür noch keinen Anlass gibt.
    if cfg.get("mandatory_pitstop") and cfg.get("mandatory_min_tires", 2) >= 1:
        if not change:
            change = True
            reasons.append(f"Pflichtboxenstop: mindestens "
                           f"{cfg['mandatory_min_tires']} Reifen wechseln")
        if not any("Pflichtboxenstop" in r for r in reasons):
            reasons.append(f"Pflichtboxenstop: mindestens "
                           f"{cfg['mandatory_min_tires']} Reifen wechseln")
        tire_rec = f"mindestens {cfg['mandatory_min_tires']} Reifen wechseln"

    # 1.0.0.2: Motor-Aus-Hinweis — beim Stopp mit Tanken/Reifenwechsel
    # muss der Motor aus sein (TTS/Overlay liest "announce" vor).
    if refuel > 0 or change:
        reasons.append("Hinweis: Motor beim Stopp ausschalten")

    return StrategyResult(round(refuel, 1), change, tire_rec, reasons)


class LiveStrategy:
    """Kombiniert Tracker und Regelwerk für den Live-Betrieb (Qt-frei).

    update(frame) nimmt ein r3e_shared.TelemetryFrame (oder jedes Objekt
    mit den gleichnamigen Attributen) und liefert (snapshot, result)
    oder None, wenn keine gültige Sitzung läuft.
    """

    def __init__(self, config=None):
        self.config = dict(DEFAULT_CONFIG)
        self.config.update(config or {})
        self.fuel_tracker = FuelPerLapTracker()
        self.grip_tracker = GripWearTracker()

    def update(self, frame):
        if frame is None or not getattr(frame, "running", False):
            return None
        lap_no = getattr(frame, "lap_no", 0) or 0
        self.fuel_tracker.update(lap_no, getattr(frame, "fuel_left", None))
        self.grip_tracker.update(lap_no, getattr(frame, "tire_grip", None))

        measured = self.fuel_tracker.per_lap
        game_est = getattr(frame, "fuel_per_lap", None) or 0.0
        if measured > 0 and self.config.get("prefer_measured_fuel", True):
            per_lap = measured
        else:
            per_lap = game_est or measured

        si = StrategyInput(
            fuel_left=getattr(frame, "fuel_left", None) or 0.0,
            fuel_capacity=getattr(frame, "fuel_capacity", None) or 0.0,
            fuel_per_lap=per_lap,
            laps_completed=int(lap_no),
            laps_total=int(getattr(frame, "laps_total", 0) or 0),
            session_minutes_left=float(
                getattr(frame, "session_minutes_left", 0.0) or 0.0),
            tire_wear=self.grip_tracker.wear(),
            # Achtung: 0 = Practice ist gueltig, kein "or"-Fallback!
            session_type=(int(getattr(frame, "session_type", SESSION_RACE))
                          if getattr(frame, "session_type", None) is not None
                          else SESSION_RACE),
        )
        result = compute_strategy(si, self.config)
        snap = {
            "lap": int(lap_no),
            "laps_total": si.laps_total,
            "session_type": si.session_type,
            "fuel_left": si.fuel_left,
            "fuel_capacity": si.fuel_capacity,
            "per_lap_measured": measured,
            "per_lap_used": per_lap,
            "per_lap_game": game_est,
            "laps_measured": self.fuel_tracker.laps_measured,
            "wear": si.tire_wear,
            "speed_kmh": getattr(frame, "speed_kmh", None),
        }
        return snap, result


def handoff_dict(snap, result):
    """1.0.0.1: Kompakter Dict-Export für externe Anzeigen (PitBoss
    VR-Overlay). Die GUI ergänzt "ts" (Unix-Zeit) und schreibt das
    als JSON neben die Config; PitBoss pollt die Datei und rendert
    Empfehlung + Gründe auf seiner VR-Tafel."""
    return {
        "lap": snap.get("lap"),
        "laps_total": snap.get("laps_total"),
        "session_type": snap.get("session_type"),
        "fuel_left": round(snap.get("fuel_left") or 0.0, 2),
        "fuel_capacity": round(snap.get("fuel_capacity") or 0.0, 1),
        "per_lap_measured": round(snap.get("per_lap_measured") or 0.0, 3),
        "per_lap_used": round(snap.get("per_lap_used") or 0.0, 3),
        "per_lap_game": round(snap.get("per_lap_game") or 0.0, 3),
        "laps_measured": snap.get("laps_measured"),
        "wear": [round(w, 3) for w in (snap.get("wear") or (0.0, 0.0, 0.0, 0.0))],
        "speed_kmh": snap.get("speed_kmh"),
        "refuel_liters": result.refuel_liters,
        "change_tires": result.change_tires,
        "tire_recommendation": result.tire_recommendation,
        "reasons": list(result.reasons),
        # 1.0.0.2: Sprach-Hinweise für PitBoss (TTS bei Boxeneinfahrt)
        "announce": (["Motor ausschalten"]
                     if (result.refuel_liters > 0 or result.change_tires)
                     else []),
        # 1.1.0.2: Pflichtboxenstop-Status für PitBoss (Tafelzeile + TTS) —
        # der Coach trägt den Grund in reasons, PitBoss liest das Flag direkt.
        "mandatory_pitstop": any("Pflichtboxenstop" in str(r)
                                 for r in result.reasons),
    }


def simulate():
    """Trockenlauf ohne Spiel (CLI/GUI-Entwicklung)."""
    live = LiveStrategy()
    for lap, fuel in [(0, 50.0), (1, 48.0), (2, 46.1), (3, 44.2), (4, 42.1)]:
        live.fuel_tracker.update(lap, fuel)
    return compute_strategy(StrategyInput(
        fuel_left=8.0, fuel_capacity=120.0,
        fuel_per_lap=live.fuel_tracker.per_lap,
        laps_completed=4, laps_total=8, session_minutes_left=0.0,
        tire_wear=(0.45, 0.52, 0.30, 0.28)))
