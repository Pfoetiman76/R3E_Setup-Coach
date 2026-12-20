"""M3: Pit-Menü-Automatik — Strategie ins R3E-MFD einstellen (1.4.0.0).

Stellt Tankmenge (und künftig Reifenwahl) automatisch im R3E-Pit-MFD
ein, angetrieben von der Strategie-Engine oder einem Sprachbefehl
("Boxenstopp vorbereiten X Liter").

Tastenbelegung (von Marcel in R3E zugewiesen, 18.12.):
  MFD an/aus      = U
  MFD auswählen   = J
  Hoch/Runter     = Pfeiltasten UP/DOWN
  Rechts/Links     = RIGHT/LEFT
  Pit-Request und Begrenzer bleiben auf der Buttonbox (nicht simulieren).

Sicherheit: Der Controller startet IMMER im Trockenlauf
(dry_run=True, nur Tastenliste statt Tastendrucke) und wird über
pit_menu_enabled in der GUI scharf geschaltet. Vor dem ersten
Live-Einsatz unbedingt der Trockenlauf-Verifikation folgen.

Qt-frei und ohne pydirectinput importierbar: die Tasten werden
über einen injizierbaren "Driver" gesendet (Dict key -> send(key)),
im Trockenlauf nur protokolliert.
"""

import time

DEFAULT_KEYS = {
    "open": "u",        # MFD an/aus
    "select": "j",      # MFD-Eintrag auswählen
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
}

# MFD-Struktur (R3E Pit-Register, Reihenfolge im Spiel):
#   1) Reifen: 4x Reifen einzeln, 2x Achsen, "alle", 3x "keine" (In-game-
#      Reihenfolge kann je Version abweichen -> im Trockenlauf prüfen!)
#   2) Tanken: Liter in Schrittweite REFUEL_STEP (Standard 5 L)
#   3) Reparatur
# Diese Sequenz ist bewusst als Datenmodell gebaut, damit die
# Schritte im Trockenlauf lesbar protokolliert werden.
REFUEL_STEP_L = 5.0
REFUEL_MAX_L = 110.0


class _LoggingDriver:
    """Trockenlauf: sammelt (key, seit Sekunden seit Start)."""

    def __init__(self):
        self.actions = []
        self._t0 = time.time()

    def send(self, key, hold=0.05):
        self.actions.append((key, round(time.time() - self._t0, 3)))
        return True


class PyDirectInputDriver:
    """Echte Tastendrücke über pydirectinput (optional)."""

    def __init__(self, pause=0.03):
        import pydirectinput
        pydirectinput.PAUSE = pause
        self._pdi = pydirectinput

    def send(self, key, hold=0.05):
        try:
            self._pdi.keyDown(key)
            time.sleep(hold)
            self._pdi.keyUp(key)
            return True
        except Exception:
            return False


class PitMenuController:
    """Baut die Tastensequenz für einen Boxenstopp und spielt sie ab.

    apply(refuel_liters, change_tires) liefert die Liste der geplanten
    Schritte [(key, grund), ...] zurück — auch im Trockenlauf, damit
    Tests und die Trockenlauf-Verifikation dieselbe Sequenz sehen.
    """

    def __init__(self, keys=None, driver=None, dry_run=True):
        self.keys = dict(DEFAULT_KEYS)
        self.keys.update(keys or {})
        self.dry_run = dry_run
        self._driver = driver if driver is not None else _LoggingDriver()

    # ---- Sequenzbau (rein, testbar) ----

    def plan(self, refuel_liters=0.0, change_tires=False, all_tires=False):
        """Liefert [(key, grund)] für den kompletten MFD-Ablauf."""
        steps = []
        k = self.keys
        steps.append((k["open"], "MFD öffnen"))
        steps.append((k["select"], "Pit-Register wählen"))
        steps.append((k["down"], "zum Reifen-Feld"))
        if change_tires or all_tires:
            steps.append((k["select"], "Reifenwahl öffnen"))
            steps.append((k["down"], "nächste Option (Reifen ändern)"))
            steps.append((k["select"], "Option bestätigen"))
            steps.append((k["left"], "zurück zum Register"))
        else:
            steps.append((k["select"], "Reifenwahl öffnen (kein Wechsel)"))
            steps.append((k["select"], "Option 'keine' bestätigen"))
            steps.append((k["left"], "zurück zum Register"))
        steps.append((k["down"], "zum Tanken-Feld"))
        if refuel_liters and refuel_liters > 0:
            n = int(round(min(refuel_liters, REFUEL_MAX_L) / REFUEL_STEP_L))
            steps.append((k["select"], "Tanken-Feld wählen"))
            for i in range(n):
                steps.append((k["up"], "Tankmenge +%.0f L (Schritt %d/%d)"
                              % (REFUEL_STEP_L, i + 1, n)))
            steps.append((k["select"], "Tankmenge bestätigen"))
        steps.append((k["open"], "MFD schließen"))
        return steps

    # ---- Ausführung ----

    def apply(self, refuel_liters=0.0, change_tires=False, all_tires=False,
              pause=0.15):
        """Spielt die Sequenz ab. Liefert (ok, steps, fehler)."""
        steps = self.plan(refuel_liters, change_tires, all_tires)
        errors = []
        for key, reason in steps:
            ok = self._driver.send(key)
            if not ok:
                errors.append("Taste %s (%s) fehlgeschlagen" % (key, reason))
            time.sleep(pause)
        return (not errors, steps, errors)
