import os
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox,
                               QFileDialog, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLineEdit, QMainWindow,
                               QPlainTextEdit, QPushButton, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout,
                               QWidget)

from . import __version__
from .advice import build_advice
from .bridge_config import load_gui_config, default_config_path
from .logdata import read_log, session_from_log
from .queries import connect as db_connect, lap_stats
from .recorder import (STATE_MENUS, STATE_PAUSED, STATE_PIT,
                       STATE_RECORDING, STATE_STOPPED, STATE_WAITING,
                       Recorder, default_recordings_dir)
from .report import finding_dicts, render_text
from .setup_sheet import build_sheet, suggest_filename, write_sheet
from .rules import Ctx, analyze
from .store import (add_analysis, default_store_path, ensure_entry, entry_key,
                    get_entry, list_keys, load, save, upsert_values)
from .theme import apply_theme
from .viewer import ViewerData
from .replay3d import export_replay
from .updater import _start_swap, check_for_update, prepare_update
from .r3e_shared import R3EMemory
from .strategy import DEFAULT_CONFIG as STRATEGY_DEFAULTS
from .strategy import LiveStrategy, handoff_dict
from .voice import (VoiceEngine, find_vosk_model, vosk_available,
                    default_input_device,
                    INTENT_FUEL_STATUS, INTENT_TIRE_STATUS,
                    INTENT_RECOMMENDATION, INTENT_PREPARE_STOP,
                    INTENT_MANDATORY_ON, INTENT_MANDATORY_OFF,
                    INTENT_CANCEL)
from .pitmenu import PitMenuController, _LoggingDriver, DEFAULT_KEYS

LABELS = {
    "de": {
        "title": "R3E Setup-Coach",
        "tab_record": "1) Aufzeichnen (RaceRoom)",
        "tab_analyze": "2) Telemetrie analysieren",
        "tab_setups": "3) Setups",
        "tab_pitstop": "4) Pitstop",
        "pit_group": "Boxenstopp-Strategie (live)",
        "pit_waiting": "Warte auf RaceRoom — Spiel bitte starten.",
        "pit_notrack": "Nicht auf der Strecke — Empfehlung erscheint auf der Fahrt.",
        "pit_lap": "Runde {lap} / {total}",
        "pit_fuel": "Tank:",
        "pit_cons": "Verbrauch:",
        "pit_wear": "Verschleiß:",
        "pit_rec": "Empfehlung:",
        "pit_measured": "Eigenmessung",
        "pit_game": "Spiel-Schätzer",
        "pit_nocons": "wird nach 2 Runden gemessen",
        "pit_refuel": "{liters:.1f} L nachtanken",
        "pit_tire_change": "Reifen wechseln",
        "pit_tire_keep": "Reifen bleiben (schnellster Stop)",
        "pit_mandatory": "Pflichtboxenstop (mindestens 2 Reifen)",
        "voice_group": "Sprachsteuerung (Push-to-Talk)",
        "voice_btn": "Sprechen (gedrückt halten)",
        "voice_none": "—",
        "voice_off": "Sprachmodul (VOSK) fehlt in dieser Installation — bitte die aktuelle Version installieren; sie baut VOSK automatisch mit (kein pip nötig).",
        "voice_no_model": "Sprachmodul ist da, aber der deutsche Modellordner (vosk-model-small-de) fehlt neben der App — der Installer ab 1.5.1.0 legt ihn automatisch mit in den Programmordner.",
        "voice_key_label": "Push-to-Talk-Taste (systemweit, z. B. Buttonbox-Taste):",
        "voice_key_hint": "Leer lassen = nur der Button oben. Beispiele: f9, space, pause, scroll lock — oder Wheel-/Buttonbox-Button über „Lernen“",
        "voice_learn_btn": "Lernen …",
        "voice_learn_active": "Jetzt Taste oder Wheel-Button drücken (10 s) …",
        "voice_learn_done": "Belegt: {key}",
        "audio_test": "Audio-Test",
        "audio_no_tts": "TTS nicht verfügbar — keine Stimme gefunden.",
        "voice_ready": "Sprachsteuerung bereit — Button gedrückt halten und sprechen.",
        "voice_rec": "Aufnahme … jetzt sprechen",
        "voice_nocon": "Keine gültige Telemetrie — Frage im Rennen nochmal stellen.",
        "voice_misunderstood": "Sprachbefehl nicht verstanden — bitte wiederholen.",
        "voice_nothing_heard": "Nichts gehört — Mikrofon prüfen. Ton läuft über die VR: ist das VR-Mikrofon das Windows-Standardeingabegerät?",
        "voice_mic_test": "Mikro-Test",
        "voice_mic_ok": "Mikro-Test erkannt: {text}",
        "voice_mic_fail": "Mikro-Test: nichts erkannt — Mikrofon prüfen (VR-Mikrofon als Windows-Standardeingabegerät einstellen).",
        "voice_mic_label": "Mikrofon:",
        "voice_mic_default": "Windows-Standard",
        "voice_menu_check": "Pit-Menü im Spiel automatisch einstellen (erst Trockenlauf prüfen!)",
        "pit_mfd_hint": "Pit-Menü = das Boxen-Menü im Spiel (Tankmenge, Reifenwahl). „Boxenstopp vorbereiten …“ stellt es über deine MFD-Tasten (U, J, Pfeile) ein. Trockenlauf (Standard): die Tastenfolge wird nur geplant und protokolliert — es geht nichts ans Spiel, du kannst in Ruhe prüfen, ob die Reihenfolge stimmt. Erst wenn sie passt, Haken setzen: dann tippt der Coach die Sequenz wirklich ins Spiel.",
        "voice_prep": "Boxenstopp vorbereitet: {liters} L, Reifen: {tires}",
        "voice_cancel": "Abgebrochen.",
        "voice_menu_dry": "MFD-Sequenz geplant (Trockenlauf): {n} Schritte",
        "voice_menu_on": "MFD-Sequenz ausgeführt: {n} Schritte",
        "voice_menu_err": "MFD-Fehler: {err}",
        "pit_dry_title": "Trockenlauf-Protokoll (letzte Planung) — steht auch in r3e-coach-pitmenu-dryrun.log neben der Config:",
        "pit_keys_group": "MFD-Tasten (wie im Spiel belegt):",
        "pit_keys_hint": "Namen wie deine R3E-Belegung, z. B. u, j, up, down, left, right — gelten für Trockenlauf UND echte Ausführung. Leer lassen = Standard.",
        "pit_key_open": "MFD an/aus:",
        "pit_key_select": "Auswählen:",
        "pit_key_up": "Hoch:",
        "pit_key_down": "Runter:",
        "pit_key_left": "Links:",
        "pit_key_right": "Rechts:",
        "record": "Telemetrie aufzeichnen",
        "start": "Aufzeichnung starten",
        "stop": "Aufzeichnung stoppen",
        "outdir": "Zielordner:",
        "browse_out": "Wählen …",
        "rec_state_stopped": "Aufzeichnung gestoppt.",
        "rec_state_waiting": "Warte auf RaceRoom — Spiel bitte starten.",
        "rec_state_menus": "RaceRoom läuft — warte, bis Sie auf der Strecke sind.",
        "rec_state_paused": "Spiel pausiert — Aufzeichnung ruht.",
        "rec_state_pit": "In der Boxengasse — Aufzeichnung ruht.",
        "rec_state_recording": "Aufzeichnung läuft: {track} — {vehicle} ({samples} Samples)",
        "rec_saved": "Gespeichert: {file}",
        "rec_error": "Fehler bei der Aufzeichnung: {err}",
        "auto_record": "Automatisch aufzeichnen, sobald RaceRoom läuft (Start-Knopf entfällt)",
        "auto_started": "Automatische Aufzeichnung aktiv — warte auf RaceRoom …",
        "analyze": "Telemetrie analysieren und speichern",
        "log": "Aufzeichnung (.coachlog):",
        "browse": "Durchsuchen …",
        "run": "Analysieren",
        "run_save": "Analysieren und speichern",
        "sheet_btn": "Setup-Zettel …",
        "sheet_saved": "Setup-Zettel gespeichert: {file}",
        "sheet_need": "Bitte zuerst analysieren: Der Zettel beruht auf der aktuellen Telemetrie-Analyse.",
        "track": "Strecke:",
        "layout": "Layout:",
        "vehicle": "Fahrzeug:",
        "setups": "Gespeicherte Setups",
        "refresh": "Aktualisieren",
        "notes": "Notizen:",
        "target": "Zielzeit (ms):",
        "apply_values": "Setup-Werte übernehmen",
        "col_key": "Strecke | Layout | Fahrzeug",
        "col_target": "Zielzeit",
        "col_best": "Bestzeit (Resultate)",
        "col_avg": "Ø-Zeit (Resultate)",
        "col_updated": "Aktualisiert",
        "ready": "Bereit.",
        "need_log": "Bitte eine .coachlog-Aufzeichnung auswählen.",
        "need_key": "Bitte Strecke und Fahrzeug angeben, um die Analyse zu speichern.",
        "saved": "Analyse gespeichert unter '{key}'.",
        "values_saved": "Setup-Werte gespeichert.",
        "no_setups": "Noch keine Setups gespeichert.",
        "update_available": "Update verfügbar: {tag}",
        "update_current": "Version {version} — aktuell",
        "update_check_failed": "Version {version} — Update-Prüfung fehlgeschlagen",
        "update_btn": "Update installieren",
        "donate_btn": "Spende ☕",
        "update_downloading": "Update wird geladen …",
        "update_restart": "Update installiert — App startet neu …",
        "update_error": "Update fehlgeschlagen: {err}",
        "update_no_exe": "Kein Exe-Modus (aus Quelle gestartet) — Update bitte manuell ausführen.",
        "tab_viewer": "5) Viewer (Karte & Graph)",
        "view_group": "Telemetrie-Viewer (P1.1)",
        "view_log": "Aufzeichnung (.coachlog):",
        "view_load": "Laden",
        "view_lap": "Runde:",
        "view_best": "Referenz (Runde B): schnellste gültige Runde",
        "view_best_none": "Referenz: keine gültige Runde in dieser Aufzeichnung",
        "view_need": "Bitte eine .coachlog-Aufzeichnung mit Positionsdaten laden (44-Spalten-Format ab 1.0.0).",
        "view_loaded": "Geladen: {track} — {vehicle} ({laps} Runden, {samples} Samples)",
        "view_marker": "Runde {lap} · {time:.1f} s · {dist:.0f} m · {speed:.0f} km/h",
        "view_lap_line": "Runde {lap} ({time:.2f} s){extra}",
        "view_invalid": " — ungültig",
        "view_hint": "Karte oder Graph anklicken: Marker springt synchron. Referenzrunde (orange) = schnellste gültige Runde.",
        "view_replay": "3D-Replay exportieren",
        "view_replay_saved": "3D-Replay gespeichert und geöffnet: {file}",
        "view_replay_need": "Bitte zuerst eine Aufzeichnung laden und eine Runde wählen.",
    },
    "en": {
        "title": "R3E Setup Coach",
        "tab_record": "1) Record (RaceRoom)",
        "tab_analyze": "2) Analyze telemetry",
        "tab_setups": "3) Setups",
        "tab_pitstop": "4) Pit stop",
        "pit_group": "Pit stop strategy (live)",
        "pit_waiting": "Waiting for RaceRoom — please start the game.",
        "pit_notrack": "Not on track — recommendation appears while driving.",
        "pit_lap": "Lap {lap} / {total}",
        "pit_fuel": "Fuel:",
        "pit_cons": "Consumption:",
        "pit_wear": "Tire wear:",
        "pit_rec": "Recommendation:",
        "pit_measured": "measured",
        "pit_game": "game estimate",
        "pit_nocons": "measuring — available after 2 laps",
        "pit_refuel": "refuel {liters:.1f} L",
        "pit_tire_change": "change tires",
        "pit_tire_keep": "keep tires (fastest stop)",
        "pit_mandatory": "Mandatory stop (at least 2 tires)",
        "voice_group": "Voice control (push-to-talk)",
        "voice_btn": "Speak (hold)",
        "voice_none": "—",
        "voice_off": "Voice module (VOSK) missing in this installation — please install the latest version; it bundles VOSK automatically.",
        "voice_no_model": "Voice module present, but the German model folder (vosk-model-small-de) is missing next to the app — installer 1.5.1.0+ ships it into the program folder.",
        "voice_key_label": "Push-to-talk key (system-wide, e.g. button box key):",
        "voice_key_hint": "Leave empty = only the button above. Examples: f9, space, pause, scroll lock — or a wheel/button box button via \"Learn\"",
        "voice_learn_btn": "Learn …",
        "voice_learn_active": "Now press a key or wheel button (10 s) …",
        "voice_learn_done": "Assigned: {key}",
        "audio_test": "Audio test",
        "audio_no_tts": "TTS not available — no voice found.",
        "voice_ready": "Voice control ready — hold the button and speak.",
        "voice_rec": "Recording … speak now",
        "voice_nocon": "No valid telemetry — ask again while racing.",
        "voice_misunderstood": "Speech command not understood — please repeat.",
        "voice_nothing_heard": "Nothing heard — check the microphone. Audio runs via VR: is the VR mic the Windows default input device?",
        "voice_mic_test": "Mic test",
        "voice_mic_ok": "Mic test recognized: {text}",
        "voice_mic_fail": "Mic test: nothing recognized — check the microphone (set the VR mic as Windows default input).",
        "voice_mic_label": "Microphone:",
        "voice_mic_default": "Windows default",
        "voice_menu_check": "Set the in-game pit menu automatically (check the dry run first!)",
        "pit_mfd_hint": "Pit menu = the in-game pit stop menu (refuel, tires). 'Prepare pit stop …' sets it via your MFD keys (U, J, arrows). Dry run (default): the key sequence is only planned and logged — nothing is sent to the game, verify the order at your leisure. Only tick the box once it matches: then the coach really types the sequence in game.",
        "voice_prep": "Pit stop prepared: {liters} L, tires: {tires}",
        "voice_cancel": "Cancelled.",
        "voice_menu_dry": "MFD sequence planned (dry run): {n} steps",
        "voice_menu_on": "MFD sequence executed: {n} steps",
        "voice_menu_err": "MFD error: {err}",
        "pit_dry_title": "Dry-run protocol (last plan) — also written to r3e-coach-pitmenu-dryrun.log next to the config:",
        "pit_keys_group": "MFD keys (as assigned in game):",
        "pit_keys_hint": "Names as in your R3E assignment, e.g. u, j, up, down, left, right — used for dry run AND real execution. Leave empty = default.",
        "pit_key_open": "MFD on/off:",
        "pit_key_select": "Select:",
        "pit_key_up": "Up:",
        "pit_key_down": "Down:",
        "pit_key_left": "Left:",
        "pit_key_right": "Right:",
        "record": "Record telemetry",
        "start": "Start recording",
        "stop": "Stop recording",
        "outdir": "Destination folder:",
        "browse_out": "Browse …",
        "rec_state_stopped": "Recording stopped.",
        "rec_state_waiting": "Waiting for RaceRoom — please start the game.",
        "rec_state_menus": "RaceRoom running — waiting until you are on track.",
        "rec_state_paused": "Game paused — recording idle.",
        "rec_state_pit": "In pit lane — recording idle.",
        "rec_state_recording": "Recording: {track} — {vehicle} ({samples} samples)",
        "rec_saved": "Saved: {file}",
        "rec_error": "Recording error: {err}",
        "auto_record": "Record automatically as soon as RaceRoom runs (no start button needed)",
        "auto_started": "Automatic recording active — waiting for RaceRoom …",
        "analyze": "Analyze telemetry and save",
        "log": "Recording (.coachlog):",
        "browse": "Browse …",
        "run": "Analyze",
        "run_save": "Analyze and save",
        "sheet_btn": "Setup sheet …",
        "sheet_saved": "Setup sheet saved: {file}",
        "sheet_need": "Please analyze first: the sheet is based on the current telemetry analysis.",
        "track": "Track:",
        "layout": "Layout:",
        "vehicle": "Vehicle:",
        "setups": "Saved setups",
        "refresh": "Refresh",
        "notes": "Notes:",
        "target": "Target lap (ms):",
        "apply_values": "Apply setup values",
        "col_key": "Track | Layout | Vehicle",
        "col_target": "Target lap",
        "col_best": "Best lap (results)",
        "col_avg": "Avg lap (results)",
        "col_updated": "Updated",
        "ready": "Ready.",
        "need_log": "Please pick a .coachlog recording.",
        "need_key": "Please provide track and vehicle to save the analysis.",
        "saved": "Analysis saved under '{key}'.",
        "values_saved": "Setup values saved.",
        "no_setups": "No setups saved yet.",
        "update_available": "Update available: {tag}",
        "update_current": "Version {version} — up to date",
        "update_check_failed": "Version {version} — update check failed",
        "update_btn": "Install update",
        "donate_btn": "Donate ☕",
        "update_downloading": "Downloading update …",
        "update_restart": "Update installed — restarting app …",
        "update_error": "Update failed: {err}",
        "update_no_exe": "Not running as exe (started from source) — please update manually.",
        "tab_viewer": "5) Viewer (map & graph)",
        "view_group": "Telemetry viewer (P1.1)",
        "view_log": "Recording (.coachlog):",
        "view_load": "Load",
        "view_lap": "Lap:",
        "view_best": "Reference (lap B): fastest valid lap",
        "view_best_none": "Reference: no valid lap in this recording",
        "view_need": "Please load a .coachlog recording with position data (44-column format since 1.0.0).",
        "view_loaded": "Loaded: {track} — {vehicle} ({laps} laps, {samples} samples)",
        "view_marker": "Lap {lap} · {time:.1f} s · {dist:.0f} m · {speed:.0f} km/h",
        "view_lap_line": "Lap {lap} ({time:.2f} s){extra}",
        "view_invalid": " — invalid",
        "view_hint": "Click map or graph: marker moves in sync. Reference lap (orange) = fastest valid lap.",
        "view_replay": "Export 3D replay",
        "view_replay_saved": "3D replay saved and opened: {file}",
        "view_replay_need": "Please load a recording and pick a lap first.",
    },
}

STATE_LABELS = {
    STATE_STOPPED: "rec_state_stopped",
    STATE_WAITING: "rec_state_waiting",
    STATE_MENUS: "rec_state_menus",
    STATE_PAUSED: "rec_state_paused",
    STATE_PIT: "rec_state_pit",
    STATE_RECORDING: "rec_state_recording",
}


def _icon_candidates():
    """Kandidaten-Pfade für das Fenster-Icon.

    PNG bevorzugt: Qt kann die PNG-komprimierten Einträge der ICO-Datei
    nicht lesen (Windows für Exe/Verknüpfung schon) — das Fenster- und
    Taskleisten-Icon lädt daher assets/app.png, das ICO bleibt Fallback.
    """
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        internal = Path(getattr(sys, "_MEIPASS", exe_dir / "_internal"))
        bases = [internal, exe_dir, exe_dir / "_internal"]
    else:
        bases = [Path(__file__).resolve().parent.parent / "assets"]
    return [b / "app.png" for b in bases] + [b / "app.ico" for b in bases]


def _app_icon():
    """QIcon aus app.png/app.ico, oder None, wenn nichts Ladbares vorhanden ist."""
    for cand in _icon_candidates():
        if cand.is_file():
            icon = QIcon(str(cand))
            if not icon.isNull():
                return icon
    return None


class _UpdateSignals(QObject):
    """Thread-sichere Rückmeldung aus dem Update-Worker-Thread an die GUI.

    Qt-Regel: QTimer darf NUR im (GUI-)Hauptthread verwendet werden. Ein
    Hintergrund-Thread meldet daher Ergebnisse über Signale.
    """

    done = Signal(str)    # Pfad des Tausch-Batches
    failed = Signal(str)  # Fehlermeldung


# ---------- Viewer P1.1 (1.2.0): Karte + Speed-Graph mit Klick-Sync ----------

VIEW_MARGIN = 24
COL_TRACE = QColor(110, 110, 110)
COL_REF = QColor(255, 140, 0)      # Runde B: schnellste gültige Runde (orange)
COL_LAP = QColor(0, 190, 255)     # Runde A: gewählte Runde
COL_MARK = QColor(255, 70, 70)


class _TrackMap(QWidget):
    """Streckenkarte aus pos_x/pos_z: blasse Session-Spur, Referenz- und
    gewählte Runde, Marker; Klick wählt das nächste Sample."""

    def __init__(self, win, parent=None):
        super().__init__(parent)
        self.win = win
        self.setMinimumSize(280, 280)

    def _transform(self, data, w, h):
        minx, maxx, minz, maxz = data.bounds
        span = max(maxx - minx, maxz - minz, 1.0)
        scale = max(min(w, h) - 2 * VIEW_MARGIN, 10)
        def tx(x):
            return VIEW_MARGIN + (x - minx) / span * scale + (w - scale) / 2
        def tz(z):
            return VIEW_MARGIN + (maxz - z) / span * scale + (h - scale) / 2
        return tx, tz, span, scale

    def paintEvent(self, event):
        data = self.win.viewer_data
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.palette().base())
        if data is None:
            painter.end()
            return
        w, h = self.width(), self.height()
        tx, tz, _, _ = self._transform(data, w, h)

        def stroke(color, width, points):
            pen = QPen(color)
            pen.setWidthF(width)
            painter.setPen(pen)
            prev = None
            for pt in points:
                if pt is None:
                    prev = None
                    continue
                p = (tx(pt[0]), tz(pt[1]))
                if prev is not None:
                    painter.drawLine(int(prev[0]), int(prev[1]), int(p[0]), int(p[1]))
                prev = p

        stroke(COL_TRACE, 1.0, data.trace)
        best = self.win.viewer_best
        if best is not None:
            stroke(COL_REF, 1.4, [(data.x[i], data.z[i]) for i in range(best.start, best.end)])
        lap = self.win.viewer_lap
        if lap is not None and lap is not best:
            stroke(COL_LAP, 1.8, [(data.x[i], data.z[i]) for i in range(lap.start, lap.end)])
        idx = self.win.viewer_index
        if idx is not None and idx < data.n:
            x, z = data.x[idx], data.z[idx]
            if x == x and z == z:
                pen = QPen(COL_MARK)
                pen.setWidthF(2.2)
                painter.setPen(pen)
                painter.drawEllipse(int(tx(x)) - 5, int(tz(z)) - 5, 10, 10)
        painter.end()

    def mousePressEvent(self, event):
        data = self.win.viewer_data
        lap = self.win.viewer_lap
        if data is None or lap is None:
            return
        w, h = self.width(), self.height()
        _, _, span, scale = self._transform(data, w, h)
        minx, maxx, minz, maxz = data.bounds
        def wx(px):
            return minx + (px - VIEW_MARGIN - (w - scale) / 2) / scale * span
        def wz(pz):
            return maxz - (pz - VIEW_MARGIN - (h - scale) / 2) / scale * span
        pos = event.position()
        idx = data.nearest_index_on_lap(lap, wx(pos.x()), wz(pos.y()))
        if idx is not None:
            self.win._viewer_set_index(idx)


class _SpeedGraph(QWidget):
    """Speed über lap_distance der gewählten Runde; Klick wählt Sample."""

    def __init__(self, win, parent=None):
        super().__init__(parent)
        self.win = win
        self.setMinimumSize(280, 200)

    def _axes(self, data, lap, w, h):
        dmax = max((v for v in data.dist[lap.start:lap.end] if v == v), default=1.0)
        smax = max((v for v in data.spd[lap.start:lap.end] if v == v), default=1.0)
        dmax = max(dmax, 1.0)
        smax = max(smax * 1.05, 1.0)
        left, bottom = 42, 24
        gx, gy = w - 12, h - bottom
        def px(d):
            return left + d / dmax * (gx - left)
        def py(s):
            return gy - s / smax * (gy - 12)
        return px, py, dmax, smax, left, gx, gy

    def paintEvent(self, event):
        data = self.win.viewer_data
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.palette().base())
        if data is None:
            painter.end()
            return
        lap = self.win.viewer_lap
        if lap is None:
            painter.end()
            return
        w, h = self.width(), self.height()
        px, py, dmax, smax, left, gx, gy = self._axes(data, lap, w, h)
        # Gitter + Achsenbeschriftung
        pen = QPen(self.palette().text().color())
        pen.setWidthF(0.6)
        painter.setPen(pen)
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            y = py(smax * frac)
            painter.drawLine(int(left), int(y), int(gx), int(y))
            painter.drawText(2, int(y) + 4, str(int(smax * frac)))
        for frac in (0.0, 0.5, 1.0):
            x = px(dmax * frac)
            painter.drawText(int(x) - 14, h - 8, f"{int(dmax * frac)}m")
        # Speed-Kurve
        pen = QPen(COL_LAP)
        pen.setWidthF(1.6)
        painter.setPen(pen)
        prev = None
        for i in range(lap.start, lap.end):
            d, s = data.dist[i], data.spd[i]
            if d != d or s != s:
                prev = None
                continue
            p = (px(d), py(s))
            if prev is not None:
                painter.drawLine(int(prev[0]), int(prev[1]), int(p[0]), int(p[1]))
            prev = p
        # Marker (Klick-Sync)
        idx = self.win.viewer_index
        if idx is not None and lap.start <= idx < lap.end:
            d, s = data.dist[idx], data.spd[idx]
            if d == d and s == s:
                pen = QPen(COL_MARK)
                pen.setWidthF(1.6)
                painter.setPen(pen)
                painter.drawLine(int(px(d)), 12, int(px(d)), int(gy))
                painter.drawEllipse(int(px(d)) - 4, int(py(s)) - 4, 8, 8)
        painter.drawText(2, 12, "km/h")
        painter.end()

    def mousePressEvent(self, event):
        data = self.win.viewer_data
        lap = self.win.viewer_lap
        if data is None or lap is None:
            return
        w, h = self.width(), self.height()
        _, _, dmax, _, left, gx, _ = self._axes(data, lap, w, h)
        px = event.position().x()
        if px < left or px > gx:
            return
        dist = (px - left) / (gx - left) * dmax
        idx = data.index_at_distance(lap, dist)
        if idx is not None:
            self.win._viewer_set_index(idx)


class _VoiceSignals(QObject):
    # 1.5.2.0: threadsichere Bruecke fuer den systemweiten PTT-Hook
    # (keyboard-Modul ruft aus eigenem Thread; Qt-Signale sind queued).
    ptt_down = Signal()
    msg = Signal(str)
    ptt_up = Signal()


class CoachGui(QMainWindow):
    def __init__(self, lang="de"):
        super().__init__()
        self.lang = lang
        self.t = LABELS[lang]
        self.recorder = None
        self.recorder_thread = None
        self._rec_files_seen = set()
        self.config, self._config_path = load_gui_config()
        self.update_info = None
        self._update_signals = _UpdateSignals()
        self._update_signals.done.connect(self._on_update_done)
        self._update_signals.failed.connect(self._on_update_error)
        self.setWindowTitle(
            f"{self.t['title']} {__version__} – AI generated")
        # 1.8.2.0: Fenster frei skalierbar — die letzte Fenstergroesse
        # wird in der Config gemerkt und beim Start wiederhergestellt.
        self.setMinimumSize(680, 460)
        self.resize(880, 640)
        try:
            _ww = int(self.config.get("window_width") or 0)
            _wh = int(self.config.get("window_height") or 0)
            if _ww >= 680 and _wh >= 460:
                self.resize(_ww, _wh)
        except Exception:
            pass

        # 1.5.3.0-Hotfix: MFD-Controller VOR dem Tab-Bau anlegen
        # (der Pitstop-Reiter liest pit_menu_ctrl.keys fuer die Felder)
        self.pit_menu_ctrl = PitMenuController(
            keys=self._pit_keys_from_config(),
            driver=_LoggingDriver(), dry_run=True)

        tabs = QTabWidget()
        tabs.addTab(self._build_record_tab(), self.t["tab_record"])
        tabs.addTab(self._build_analyze_tab(), self.t["tab_analyze"])
        tabs.addTab(self._build_setups_tab(), self.t["tab_setups"])
        tabs.addTab(self._build_pitstop_tab(), self.t["tab_pitstop"])
        tabs.addTab(self._build_viewer_tab(), self.t["tab_viewer"])
        self.setCentralWidget(tabs)

        self.status_label = QLabel(self.t["ready"])
        self.statusBar().addPermanentWidget(self.status_label)
        self.update_btn = QPushButton(self.t["update_btn"])
        self.update_btn.setEnabled(False)
        self.update_btn.clicked.connect(self.install_update)
        self.statusBar().addPermanentWidget(self.update_btn)
        self.donate_btn = QPushButton(self.t["donate_btn"])
        self.donate_btn.clicked.connect(self.open_donation)
        self.statusBar().addPermanentWidget(self.donate_btn)

        self.rec_poll = QTimer(self)
        self.rec_poll.setInterval(500)
        self.rec_poll.timeout.connect(self._poll_recorder)
        QTimer.singleShot(0, self._auto_start_recording)
        QTimer.singleShot(0, self._check_update)
        # 1.8.0.5: Update-Suche periodisch im Hintergrund (alle 30 min),
        # damit neue Versionen ohne App-Neustart auffallen
        self.update_poll = QTimer(self)
        self.update_poll.setInterval(30 * 60 * 1000)
        self.update_poll.timeout.connect(self._auto_check_update)
        self.update_poll.start()
        # 1.0.0 (Schritt B): Pitstop-Strategie mit eigenem 1-Hz-Poll
        str_cfg = dict(STRATEGY_DEFAULTS)
        str_cfg["mandatory_pitstop"] = bool(self.config.get("pit_mandatory",
                                                            False))
        self.str_engine = LiveStrategy(str_cfg)
        self._last_snap = None
        self._last_res = None
        self.str_memory = None
        self.str_poll = QTimer(self)
        self.str_poll.setInterval(1000)
        self.str_poll.timeout.connect(self._poll_strategy)
        # 1.4.0.0: Sprachsteuerung (VOSK optional) + M3 Pit-Menü
        self.voice_engine = VoiceEngine(find_vosk_model(),
                                        callback=self.voice_command_received)
        # 1.8.0.1: Mikrofon-Diagnose (Windows-Standardeingabegeraet)
        self._voice_mic_name = default_input_device()
        # 1.8.0.6: gewaehltes Mikrofon aus der Config anwenden
        self._voice_apply_mic_config()
        # 1.5.2.0: systemweiter Push-to-Talk-Hotkey (keyboard, optional)
        self._voice_kb = None
        self._voice_hotkey_key = None
        try:
            import keyboard as _kb
            self._voice_kb = _kb
        except Exception:
            self._voice_kb = None
        self._voice_signals = _VoiceSignals()
        self._voice_signals.ptt_down.connect(self.voice_ptt_pressed)
        self._voice_signals.ptt_up.connect(self.voice_ptt_released)
        self._voice_signals.msg.connect(
            lambda s: self.voice_last_label.setText(s))
        # 1.6.0.0: Wheel-/Gamepad-Button als PTT (pygame/SDL, optional)
        self._voice_pg = None
        self._voice_joysticks = []
        try:
            import pygame as _pg
            _pg.init()
            _pg.joystick.init()
            self._voice_pg = _pg
        except Exception:
            self._voice_pg = None
        self._voice_joy_target = None
        self._voice_joy_state = False
        self._voice_joy_timer = QTimer(self)
        self._voice_joy_timer.setInterval(30)
        self._voice_joy_timer.timeout.connect(self._voice_joy_poll)
        self._voice_learn_timer = QTimer(self)
        self._voice_learn_timer.setInterval(30)
        self._voice_learn_timer.timeout.connect(self._voice_learn_poll)
        self._voice_learn_deadline = 0.0
        self._voice_learn_pending = None
        self._tts = None
        self._voice_tts_info = "TTS: keine Stimme gefunden"
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech
            # 1.8.0.4: Engine-Scan — sapi kann 0 Stimmen melden, obwohl
            # Windows OneCore-Stimmen hat (winrt-Engine sieht sie).
            # Beste Engine mit Stimmen gewinnt, deutsche Stimme bevorzugt.
            _engines = []
            try:
                _engines = list(QTextToSpeech.availableEngines())
            except Exception:
                pass
            _seen = []
            log_info("TTS: availableEngines=%r" % (_engines,))
            for _name in _engines + ["sapi", "winrt"]:
                if not _name or _name in _seen:
                    continue
                _seen.append(_name)
                # 1.8.1.2: 'mock' ist Qts Test-Engine - meldet immer 2
                # Fake-Stimmen, spricht aber nichts. Nie auswaehlen!
                if _name == "mock":
                    log_info("TTS-Engine 'mock' (Qt-Test) uebersprungen")
                    continue
                try:
                    _cand = QTextToSpeech(_name)
                    # 1.8.0.7: Qt >= 6.8 nennt die Methode availableVoices()
                    # (locale-gefiltert) bzw. allVoices(), aeltere Qt: voices().
                    _voices = []
                    try:
                        for _loc in _cand.availableLocales():
                            if str(_loc.name()).startswith("de"):
                                _cand.setLocale(_loc)
                                break
                    except Exception:
                        pass
                    _fn = getattr(_cand, "availableVoices", None)
                    if _fn is None:
                        _fn = getattr(_cand, "voices", None)
                    if _fn is not None:
                        _voices = list(_fn())
                    if not _voices:
                        _all = getattr(_cand, "allVoices", None)
                        if _all is not None:
                            _voices = list(_all())
                except Exception as _exc:
                    log_exception("TTS engine " + str(_name), _exc)
                    continue
                log_info("TTS-Engine %r: %d Stimmen" % (_name, len(_voices)))
                if not _voices:
                    continue
                _de = None
                for v in _voices:
                    try:
                        if str(v.locale().name()).startswith("de"):
                            _de = v
                            break
                    except Exception:
                        pass
                try:
                    _cand.setVolume(1.0)
                except Exception:
                    pass
                _cand.setVoice(_de or _voices[0])
                self._tts = _cand
                self._voice_tts_info = "TTS: %s, %d Stimmen" % (
                    _name, len(_voices))
                break
            if self._tts is None:
                self._voice_tts_info = (
                    "TTS: keine Stimme gefunden - Windows: Einstellungen, "
                    "Zeit und Sprache, Sprache Deutsch, Sprachoptionen, "
                    "Stimme hinzufuegen")
        except Exception:
            self._tts = None
        self.str_poll.start()
        # 1.2.0 (Viewer P1.1): Karte + Speed-Graph mit Klick-Sync
        self.viewer_data = None
        self.viewer_lap = None
        self.viewer_best = None
        self.viewer_index = None

    # ---------- Oberfläche ----------

    def _build_record_tab(self):
        box = QGroupBox(self.t["record"])
        grid = QGridLayout(box)
        grid.addWidget(QLabel(self.t["outdir"]), 0, 0)
        self.outdir_edit = QLineEdit(self.config.get("recordings_dir") or default_recordings_dir())
        grid.addWidget(self.outdir_edit, 0, 1)
        browse = QPushButton(self.t["browse_out"])
        browse.clicked.connect(self.browse_outdir)
        grid.addWidget(browse, 0, 2)
        self.rec_state_label = QLabel(self.t["rec_state_stopped"])
        grid.addWidget(self.rec_state_label, 1, 0, 1, 3)
        self.auto_record_check = QCheckBox(self.t["auto_record"])
        self.auto_record_check.setChecked(bool(self.config.get("auto_record", True)))
        self.auto_record_check.toggled.connect(self._toggle_auto_record)
        grid.addWidget(self.auto_record_check, 2, 0, 1, 3)
        row = QHBoxLayout()
        self.rec_start_btn = QPushButton(self.t["start"])
        self.rec_start_btn.clicked.connect(self.start_recording)
        self.rec_stop_btn = QPushButton(self.t["stop"])
        self.rec_stop_btn.setEnabled(False)
        self.rec_stop_btn.clicked.connect(self.stop_recording)
        row.addWidget(self.rec_start_btn)
        row.addWidget(self.rec_stop_btn)
        row.addStretch(1)
        grid.addLayout(row, 3, 0, 1, 3)  # 0.9.1: eigene Zeile 3 — 0.8.1 legte Knöpfe und Haken beide auf Zeile 2 (Überdeckung)
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(box)
        lay.addStretch(1)
        return page

    def _build_analyze_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        grid = QGridLayout()
        grid.addWidget(QLabel(self.t["log"]), 0, 0)
        self.log_edit = QLineEdit()
        grid.addWidget(self.log_edit, 0, 1)
        browse = QPushButton(self.t["browse"])
        browse.clicked.connect(self.browse_log)
        grid.addWidget(browse, 0, 2)
        grid.addWidget(QLabel(self.t["track"]), 1, 0)
        self.track_edit = QLineEdit()
        grid.addWidget(self.track_edit, 1, 1)
        grid.addWidget(QLabel(self.t["layout"]), 2, 0)
        self.layout_edit = QLineEdit()
        grid.addWidget(self.layout_edit, 2, 1)
        grid.addWidget(QLabel(self.t["vehicle"]), 3, 0)
        self.vehicle_edit = QLineEdit()
        grid.addWidget(self.vehicle_edit, 3, 1)
        lay.addLayout(grid)
        row = QHBoxLayout()
        run = QPushButton(self.t["run"])
        run.clicked.connect(self.run_analyze)
        run_save = QPushButton(self.t["run_save"])
        run_save.clicked.connect(self.run_analyze_save)
        row.addWidget(run)
        row.addWidget(run_save)
        sheet_btn = QPushButton(self.t["sheet_btn"])
        sheet_btn.clicked.connect(self.make_setup_sheet)
        row.addWidget(sheet_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        lay.addWidget(self.output, 1)
        return page

    def _build_setups_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(QLabel(self.t["setups"]))
        refresh = QPushButton(self.t["refresh"])
        refresh.clicked.connect(self.reload_setups)
        row.addStretch(1)
        row.addWidget(refresh)
        lay.addLayout(row)
        self.setups_table = QTableWidget(0, 5)
        self.setups_table.setHorizontalHeaderLabels(
            [self.t["col_key"], self.t["col_target"], self.t["col_best"],
             self.t["col_avg"], self.t["col_updated"]])
        self.setups_table.horizontalHeader().setStretchLastSection(True)
        self.setups_table.setColumnWidth(0, 420)
        self.setups_table.setColumnWidth(1, 100)
        self.setups_table.setColumnWidth(2, 130)
        self.setups_table.setColumnWidth(3, 130)
        self.setups_table.itemDoubleClicked.connect(self._show_setup_detail)
        self.setups_table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.setups_table)
        detail = QGridLayout()
        detail.addWidget(QLabel(self.t["target"]), 0, 0)
        self.target_edit = QLineEdit()
        detail.addWidget(self.target_edit, 0, 1)
        detail.addWidget(QLabel(self.t["notes"]), 0, 2)
        self.notes_edit = QLineEdit()
        detail.addWidget(self.notes_edit, 0, 3)
        self.apply_btn = QPushButton(self.t["apply_values"])
        self.apply_btn.clicked.connect(self.apply_setup_values)
        detail.addWidget(self.apply_btn, 0, 4)
        lay.addLayout(detail)
        self.detail_view = QPlainTextEdit()
        self.detail_view.setReadOnly(True)
        lay.addWidget(self.detail_view, 1)
        return page

    # ---------- Pitstop-Strategie (1.0.0, Schritt B) ----------

    def _build_pitstop_tab(self):
        box = QGroupBox(self.t["pit_group"])
        grid = QGridLayout(box)
        self.pit_state_label = QLabel(self.t["pit_waiting"])
        self.pit_state_label.setWordWrap(True)
        grid.addWidget(self.pit_state_label, 0, 0, 1, 2)
        grid.addWidget(QLabel(self.t["pit_fuel"]), 1, 0)
        self.pit_fuel_label = QLabel("-")
        grid.addWidget(self.pit_fuel_label, 1, 1)
        grid.addWidget(QLabel(self.t["pit_cons"]), 2, 0)
        self.pit_cons_label = QLabel("-")
        grid.addWidget(self.pit_cons_label, 2, 1)
        grid.addWidget(QLabel(self.t["pit_wear"]), 3, 0)
        self.pit_wear_label = QLabel("-")
        grid.addWidget(self.pit_wear_label, 3, 1)
        grid.addWidget(QLabel(self.t["pit_rec"]), 4, 0)
        self.pit_rec_label = QLabel("-")
        self.pit_rec_label.setWordWrap(True)
        self.pit_rec_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        grid.addWidget(self.pit_rec_label, 4, 1)
        self.pit_reasons = QPlainTextEdit()
        self.pit_reasons.setReadOnly(True)
        grid.addWidget(self.pit_reasons, 5, 0, 1, 2)
        grid.setRowStretch(5, 1)  # 1.8.2.0: Gruende-Feld wächst mit dem Fenster
        self.pit_mandatory_check = QCheckBox(self.t["pit_mandatory"])
        self.pit_mandatory_check.setChecked(
            bool(self.config.get("pit_mandatory", False)))
        self.pit_mandatory_check.toggled.connect(self._toggle_pit_mandatory)
        grid.addWidget(self.pit_mandatory_check, 6, 0, 1, 2)
        # 1.4.0.0: Sprachsteuerung + M3 Pit-Menü-Automatik
        vbox = QGroupBox(self.t["voice_group"])
        vgrid = QGridLayout(vbox)
        self.voice_status_label = QLabel("")
        self.voice_status_label.setWordWrap(True)
        vgrid.addWidget(self.voice_status_label, 0, 0, 1, 2)
        self.voice_btn = QPushButton(self.t["voice_btn"])
        self.voice_btn.pressed.connect(self.voice_ptt_pressed)
        self.voice_btn.released.connect(self.voice_ptt_released)
        vgrid.addWidget(self.voice_btn, 1, 0)
        self.voice_heard_label = QLabel(self.t["voice_none"])
        self.voice_heard_label.setWordWrap(True)
        vgrid.addWidget(self.voice_heard_label, 1, 1)
        # 1.5.2.0: systemweite Push-to-Talk-Taste (z. B. Buttonbox-Taste)
        vgrid.addWidget(QLabel(self.t["voice_key_label"]), 2, 0)
        self.voice_key_edit = QLineEdit(
            str(self.config.get("voice_ptt_key", "") or ""))
        self.voice_key_edit.setToolTip(self.t["voice_key_hint"])
        self.voice_key_edit.editingFinished.connect(
            self._voice_apply_hotkey)
        vgrid.addWidget(self.voice_key_edit, 2, 1)
        # 1.6.0.0: Taste oder Wheel-Button per Lern-Funktion belegen
        self.voice_learn_btn = QPushButton(self.t["voice_learn_btn"])
        self.voice_learn_btn.clicked.connect(self._voice_learn_start)
        vgrid.addWidget(self.voice_learn_btn, 2, 2)
        # 1.6.2.0: Audio-Test (Piep + TTS-Stimme)
        self.voice_audio_btn = QPushButton(self.t["audio_test"])
        self.voice_audio_btn.clicked.connect(self._voice_audio_test)
        vgrid.addWidget(self.voice_audio_btn, 2, 3)
        self.voice_mic_btn = QPushButton(self.t["voice_mic_test"])
        self.voice_mic_btn.clicked.connect(self._voice_mic_test)
        vgrid.addWidget(self.voice_mic_btn, 2, 4)
        # 1.8.0.6: Mikrofon-Auswahl — Virtual Desktop & Co. setzen gern
        # ihr virtuelles Geraet als Windows-Standard; hier fest waehlbar
        vgrid.addWidget(QLabel(self.t["voice_mic_label"]), 2, 5)
        self.voice_mic_combo = QComboBox()
        self.voice_mic_combo.addItem(self.t["voice_mic_default"])
        self._voice_input_devices = []
        try:
            import sounddevice as _sd
            for _i, _d in enumerate(_sd.query_devices()):
                if _d.get("max_input_channels", 0) > 0:
                    self._voice_input_devices.append((_i, _d["name"]))
                    self.voice_mic_combo.addItem(_d["name"])
        except Exception:
            self._voice_input_devices = []
        _want = str(self.config.get("voice_input_device", "") or "")
        if _want:
            for _j, (_idx, _nm) in enumerate(self._voice_input_devices):
                if _nm == _want:
                    self.voice_mic_combo.setCurrentIndex(_j + 1)
                    break
        self.voice_mic_combo.currentIndexChanged.connect(
            self._voice_mic_changed)
        vgrid.addWidget(self.voice_mic_combo, 2, 6)
        self.pit_menu_check = QCheckBox(self.t["voice_menu_check"])
        self.pit_menu_check.setChecked(
            bool(self.config.get("pit_menu_enabled", False)))
        self.pit_menu_check.toggled.connect(self._toggle_pit_menu)
        vgrid.addWidget(self.pit_menu_check, 3, 0, 1, 2)
        pit_hint = QLabel(self.t["pit_mfd_hint"])
        pit_hint.setWordWrap(True)
        vgrid.addWidget(pit_hint, 4, 0, 1, 2)
        self.voice_last_label = QLabel(self.t["voice_none"])
        self.voice_last_label.setWordWrap(True)
        vgrid.addWidget(self.voice_last_label, 5, 0, 1, 2)
        # 1.5.2.1: Trockenlauf-Protokoll im Reiter
        pit_dry_title = QLabel(self.t["pit_dry_title"])
        pit_dry_title.setWordWrap(True)
        vgrid.addWidget(pit_dry_title, 6, 0, 1, 2)
        self.pit_dry_log = QPlainTextEdit()
        self.pit_dry_log.setReadOnly(True)
        self.pit_dry_log.setMaximumHeight(160)
        vgrid.addWidget(self.pit_dry_log, 7, 0, 1, 2)
        # 1.5.3.0: MFD-Tasten wie im Spiel hinterlegbar (wie PTT-Taste)
        pit_keys_box = QGroupBox(self.t["pit_keys_group"])
        pit_keys_box.setToolTip(self.t["pit_keys_hint"])
        kgrid = QGridLayout(pit_keys_box)
        kgrid.setContentsMargins(8, 8, 8, 8)
        self.pit_key_edits = {}
        for i, kname in enumerate(("open", "select", "up",
                                   "down", "left", "right")):
            r, c = divmod(i, 2)
            kgrid.addWidget(QLabel(self.t["pit_key_" + kname]), r, c * 2)
            edit = QLineEdit(self.pit_menu_ctrl.keys.get(kname, ""))
            edit.editingFinished.connect(self._pit_keys_changed)
            self.pit_key_edits[kname] = edit
            kgrid.addWidget(edit, r, c * 2 + 1)
        vgrid.addWidget(pit_keys_box, 8, 0, 1, 2)
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(box)
        lay.addWidget(vbox)
        lay.addStretch(1)
        QTimer.singleShot(0, self._voice_apply_hotkey)
        return page

    # ---------- Voice + M3 Pit-Menü (1.4.0.0) ----------

    def _voice_audio_test(self):
        """1.6.2.0: Piep + TTS-Stimme testen, Ergebnis sichtbar."""
        self._voice_beep()
        if self._tts is not None:
            try:
                self._tts.say("Sprachtest. Eins, zwei, drei.")
                self.voice_last_label.setText(self._voice_tts_info)
            except Exception as _exc:
                self.voice_last_label.setText(
                    "TTS fehlgeschlagen: %s" % _exc)
        else:
            self.voice_last_label.setText(self.t["audio_no_tts"])

    def _voice_mic_test(self):
        """1.8.0.1: 3 Sekunden aufnehmen, erkannten Text VORlesen.
        1.8.0.2: komplett abgesichert, Fehler landen im Error-Log."""
        try:
            if not self.voice_engine.available():
                self._voice_answer(self.t["voice_off"])
                return
            if not self.voice_engine.begin_utterance():
                self._voice_answer(self.t["voice_mic_fail"])
                return
            self._voice_beep()
            self.voice_btn.setEnabled(False)
            self.voice_mic_btn.setEnabled(False)
            QTimer.singleShot(3000, self._voice_mic_test_finish)
        except Exception as _exc:
            log_exception("Mikro-Test", _exc)
            self.voice_mic_btn.setEnabled(True)
            self._voice_answer("Mikro-Test abgebrochen: %s" % _exc)

    def _voice_mic_test_finish(self):
        try:
            cb = self.voice_engine.callback
            self.voice_engine.callback = self._voice_mic_test_result
            self.voice_engine.end_utterance()
            self.voice_engine.callback = cb
        except Exception as _exc:
            log_exception("Mikro-Test Ende", _exc)
        self.voice_btn.setEnabled(True)
        self.voice_mic_btn.setEnabled(True)

    def _voice_mic_test_result(self, cmd, text):
        if text:
            self._voice_answer(self.t["voice_mic_ok"].format(text=text))
        else:
            self._voice_answer(self.t["voice_mic_fail"])

    def _voice_mic_changed(self, index):
        """1.8.0.6: Mikrofon-Auswahl uebernehmen und in der Config merken."""
        if not hasattr(self, "voice_engine"):
            return  # Signal feuert schon beim Tab-Bau, Engine fehlt noch
        devs = getattr(self, "_voice_input_devices", None) or []
        if index > 0 and index <= len(devs):
            dev_idx, name = devs[index - 1]
            self.voice_engine.device = dev_idx
            self._voice_mic_name = name
            saved = name
        else:
            self.voice_engine.device = None
            self._voice_mic_name = default_input_device()
            saved = ""
        try:
            path = self._config_path or default_config_path()
            data = load_gui_config(path)[0]
            from .bridge_config import save_config
            data["voice_input_device"] = saved
            save_config(path, data)
            self._config_path = path
        except Exception:
            pass
        try:
            self.voice_status_label.setText(self._voice_state_text())
        except Exception:
            pass

    def _voice_apply_mic_config(self):
        """1.8.0.6: gespeichertes Mikrofon beim Start anwenden."""
        want = str(self.config.get("voice_input_device", "") or "")
        self.voice_engine.device = None
        self._voice_mic_name = default_input_device()
        if not want:
            return
        for idx, name in getattr(self, "_voice_input_devices", None) or []:
            if name == want:
                self.voice_engine.device = idx
                self._voice_mic_name = name
                return

    def _voice_state_text(self):
        if self.voice_engine.available():
            mic = (" — Mikro: %s" % self._voice_mic_name) if self._voice_mic_name else ""
            return self.t["voice_ready"] + mic + " " + self._voice_tts_info
        if not vosk_available():
            return self.t["voice_off"]
        return self.t["voice_no_model"]

    def _voice_apply_hotkey(self):
        # 1.5.2.0: systemweite PTT-Taste setzen (keyboard-Modul).
        # 1.6.0.0: alternativ Wheel-/Gamepad-Button "joy:<joy>:<button>"
        # (pygame-Polling im GUI-Thread, 30 ms). Leer = nur GUI-Button.
        key = self.voice_key_edit.text().strip().lower()
        kb = self._voice_kb
        if kb is not None:
            try:
                kb.unhook_all()
            except Exception:
                pass
        self._voice_joy_timer.stop()
        self._voice_hotkey_key = None
        if key.startswith("joy:"):
            try:
                _j, idx_s, btn_s = key.split(":")
                idx, btn = int(idx_s), int(btn_s)
                self._voice_refresh_joysticks()
                if (0 <= idx < len(self._voice_joysticks)
                        and btn < self._voice_joysticks[idx].get_numbuttons()):
                    self._voice_joy_target = (idx, btn)
                    self._voice_joy_state = \
                        self._voice_joysticks[idx].get_button(btn)
                    self._voice_joy_timer.start()
                    self._voice_hotkey_key = key
            except Exception:
                self._voice_hotkey_key = None
        elif key and kb is not None:
            try:
                kb.on_press_key(
                    key, lambda _e: self._voice_signals.ptt_down.emit(),
                    suppress=False)
                kb.on_release_key(
                    key, lambda _e: self._voice_signals.ptt_up.emit(),
                    suppress=False)
                self._voice_hotkey_key = key
            except Exception:
                self._voice_hotkey_key = None
        try:
            path = self._config_path or default_config_path()
            data = load_gui_config(path)[0]
            from .bridge_config import save_config
            data["voice_ptt_key"] = key
            save_config(path, data)
            self._config_path = path
        except Exception:
            pass

    def _voice_refresh_joysticks(self):
        """pygame-Joystick-Instanzen aktualisieren (erkennt neu
        angesteckte Wheels/Buttonboxen)."""
        if self._voice_pg is None:
            self._voice_joysticks = []
            return self._voice_joysticks
        try:
            self._voice_pg.event.pump()
            n = self._voice_pg.joystick.get_count()
            if n != len(self._voice_joysticks):
                self._voice_joysticks = []
                for i in range(n):
                    js = self._voice_pg.joystick.Joystick(i)
                    js.init()
                    self._voice_joysticks.append(js)
        except Exception:
            pass
        return self._voice_joysticks

    def _voice_joy_poll(self):
        """30-ms-Poll des belegten Wheel-Buttons (GUI-Thread)."""
        down = False
        try:
            self._voice_pg.event.pump()
            idx, btn = self._voice_joy_target
            if 0 <= idx < len(self._voice_joysticks):
                down = bool(self._voice_joysticks[idx].get_button(btn))
        except Exception:
            down = False
        if down != self._voice_joy_state:
            self._voice_joy_state = down
            if down:
                self.voice_ptt_pressed()
            else:
                self.voice_ptt_released()

    def _voice_learn_start(self):
        """1.6.0.0: naechste Taste (keyboard) oder Wheel-Button (pygame)
        einfangen. keyboard-Callback merkt nur, Auswertung im GUI-Thread."""
        kb = self._voice_kb
        if kb is not None:
            try:
                kb.unhook_all()
            except Exception:
                pass
            try:
                kb.on_press(
                    lambda e: setattr(self, "_voice_learn_pending",
                                      ("kb", e.name)))
            except Exception:
                pass
        self._voice_joy_timer.stop()
        self._voice_refresh_joysticks()
        self._voice_learn_pending = None
        self._voice_learn_deadline = time.time() + 10.0
        self._voice_learn_timer.start()
        self.voice_last_label.setText(self.t["voice_learn_active"])

    def _voice_learn_poll(self):
        pend = self._voice_learn_pending
        if pend is not None:
            self._voice_learn_capture(pend[0], pend[1])
            return
        try:
            self._voice_pg.event.pump()
            for i, js in enumerate(self._voice_joysticks):
                for b in range(js.get_numbuttons()):
                    if js.get_button(b):
                        self._voice_learn_capture("joy", "joy:%d:%d" % (i, b))
                        return
        except Exception:
            pass
        if time.time() > self._voice_learn_deadline:
            self._voice_learn_timer.stop()
            if self._voice_kb is not None:
                try:
                    self._voice_kb.unhook_all()
                except Exception:
                    pass
            self._voice_apply_hotkey()

    def _voice_learn_capture(self, kind, key):
        self._voice_learn_timer.stop()
        if self._voice_kb is not None:
            try:
                self._voice_kb.unhook_all()
            except Exception:
                pass
        if kind == "kb":
            key = str(key).strip().lower()
        self.voice_key_edit.setText(key)
        self.voice_last_label.setText(
            self.t["voice_learn_done"].format(key=key))
        self._voice_apply_hotkey()

    def voice_ptt_pressed(self):
        if not self.voice_engine.available():
            self.voice_status_label.setText(self._voice_state_text())
            return
        if self.voice_engine.begin_utterance():
            self._voice_beep()  # 1.6.1.0: Bestaetigungston
            self.voice_status_label.setText(self.t["voice_rec"])

    def _voice_beep(self, freq=880.0, ms=90):
        """1.6.1.0: kurzer Bestaetigungston beim PTT-Start
        (sounddevice im Hintergrund-Thread; Fallback System-Beep)."""
        def _play():
            try:
                import array as _array
                import math as _math
                import sounddevice as _sd
                sr = 44100
                n = max(1, int(sr * ms / 1000.0))
                buf = _array.array(
                    "f", (0.35 * _math.sin(2 * _math.pi * freq * i / sr)
                          * (1 - i / n) for i in range(n)))
                _sd.play(buf, sr, blocking=False)
            except Exception as _exc:
                # 1.6.2.0: Fehler sichtbar machen statt stiller Piep
                self._voice_signals.msg.emit(
                    "Piep fehlgeschlagen: %s" % _exc)
                try:
                    QApplication.beep()
                except Exception:
                    pass
        threading.Thread(target=_play, daemon=True).start()

    def voice_ptt_released(self):
        if not self.voice_engine.available():
            return
        self.voice_engine.end_utterance()
        self.voice_status_label.setText(self._voice_state_text())

    def voice_command_received(self, cmd, text):
        """Callback aus VoiceEngine (GUI-Thread): Intent ausführen."""
        t = self.t
        self.voice_heard_label.setText(text or self.t["voice_none"])
        # 1.6.1.0: Gesagtes per TTS wiederholen (vor der Antwort)
        if cmd is not None and text and self._tts is not None:
            try:
                self._tts.say(text)
            except Exception:
                pass
        if cmd is None:
            # 1.8.0.1: hörbares Feedback statt stiller Text (VR!)
            # 1.8.0.2 FIX: t war hier noch nicht definiert (NameError)
            self._voice_answer(t["voice_misunderstood"] if text else self.t["voice_nothing_heard"])
            return
        t = self.t
        if cmd.intent == INTENT_FUEL_STATUS:
            snap = self._last_snap
            if snap:
                self._voice_answer(
                    f"{snap['fuel_left']:.1f} Liter von {snap['fuel_capacity']:.0f} Litern an Bord.")
            else:
                self._voice_answer(t["voice_nocon"])
        elif cmd.intent == INTENT_TIRE_STATUS:
            snap = self._last_snap
            if snap:
                w = snap["wear"]
                self._voice_answer(
                    "Verschleiß vorne {:.0f} und {:.0f} Prozent, hinten {:.0f} und {:.0f} Prozent.".format(
                        w[0] * 100, w[1] * 100, w[2] * 100, w[3] * 100))
            else:
                self._voice_answer(t["voice_nocon"])
        elif cmd.intent == INTENT_RECOMMENDATION:
            snap, res = self._last_snap, self._last_res
            if snap and res:
                parts = []
                if res.refuel_liters > 0:
                    parts.append("{:.0f} Liter nachtanken.".format(
                        res.refuel_liters))
                parts.append(("Reifen wechseln." if res.change_tires
                              else "Reifen behalten."))
                self._voice_answer(" ".join(parts))
            else:
                self._voice_answer(t["voice_nocon"])
        elif cmd.intent == INTENT_PREPARE_STOP:
            liters = cmd.liters
            tires = cmd.change_tires
            if liters is None and self._last_res is not None:
                liters = self._last_res.refuel_liters
                if not tires:
                    tires = self._last_res.change_tires
            liters = float(liters or 0.0)
            self._voice_answer(t["voice_prep"].format(
                liters=liters, tires=(t["pit_tire_change"] if tires
                                      else t["pit_tire_keep"])))
            self._voice_apply_menu(liters, tires)
        elif cmd.intent == INTENT_MANDATORY_ON:
            self.pit_mandatory_check.setChecked(True)
            self._voice_answer(t["pit_mandatory"] + ": an.")
        elif cmd.intent == INTENT_MANDATORY_OFF:
            self.pit_mandatory_check.setChecked(False)
            self._voice_answer(t["pit_mandatory"] + ": aus.")
        elif cmd.intent == INTENT_CANCEL:
            self._voice_answer(t["voice_cancel"])

    def _voice_answer(self, text):
        self.voice_last_label.setText(text)
        try:
            if self._tts is not None:
                self._tts.say(text)
        except Exception:
            pass

    def _voice_apply_menu(self, liters, change_tires):
        """M3: Pit-MFD-Sequenz ausführen (Trockenlauf oder echt)."""
        t = self.t
        dry = not self.pit_menu_check.isChecked()
        if dry:
            ok, steps, errors = self.pit_menu_ctrl.apply(
                refuel_liters=liters, change_tires=change_tires)
            lines = ["%d. %s — %s" % (i + 1, k, r)
                     for i, (k, r) in enumerate(steps)]
            lines += ["FEHLER: " + er for er in errors]
            text = "\n".join(lines)
            self.pit_dry_log.setPlainText(text)
            try:  # 1.5.2.1: Protokoll neben die Config schreiben
                p = Path(self._config_path or default_config_path()).parent
                (p / "r3e-coach-pitmenu-dryrun.log").write_text(
                    text + "\n", encoding="utf-8")
            except Exception:
                pass
            self._voice_answer(t["voice_menu_dry"].format(n=len(steps)))
            return
        try:
            from .pitmenu import PyDirectInputDriver
            ctrl = PitMenuController(driver=PyDirectInputDriver(),
                                    keys=self.pit_menu_ctrl.keys,
                                    dry_run=False)
            threading.Thread(
                target=lambda: ctrl.apply(refuel_liters=liters,
                                          change_tires=change_tires),
                daemon=True).start()
            self._voice_answer(t["voice_menu_on"].format(
                n=int(round(liters / 5.0)) + 8))
        except Exception as exc:
            self._voice_answer(t["voice_menu_err"].format(err=exc))

    def _pit_keys_from_config(self):
        """1.5.3.0: MFD-Tasten aus der Config, Fallback Standard."""
        keys = dict(DEFAULT_KEYS)
        try:
            saved = self.config.get("pit_menu_keys") or {}
            for k, v in saved.items():
                if k in keys and v:
                    keys[k] = str(v)
        except Exception:
            pass
        return keys

    def _pit_keys_changed(self):
        """1.5.3.0: MFD-Tasten übernehmen, Controller neu bauen, speichern."""
        keys = {}
        for kname, edit in self.pit_key_edits.items():
            v = edit.text().strip()
            if v:
                keys[kname] = v
        self.pit_menu_ctrl = PitMenuController(
            keys=dict(DEFAULT_KEYS, **keys),
            driver=_LoggingDriver(), dry_run=True)
        try:
            path = self._config_path or default_config_path()
            data = load_gui_config(path)[0]
            from .bridge_config import save_config
            data["pit_menu_keys"] = keys
            save_config(path, data)
            self._config_path = path
        except Exception:
            pass

    def _toggle_pit_menu(self, checked):
        """M3-Schalter in der Config sichern (Fehler still)."""
        try:
            path = self._config_path or default_config_path()
            data = load_gui_config(path)[0]
            from .bridge_config import save_config
            data["pit_menu_enabled"] = bool(checked)
            save_config(path, data)
            self._config_path = path
        except Exception:
            pass

    # ---------- Viewer P1.1 (1.2.0) ----------

    def _build_viewer_tab(self):
        box = QGroupBox(self.t["view_group"])
        grid = QGridLayout(box)
        grid.addWidget(QLabel(self.t["view_log"]), 0, 0)
        self.viewer_log_edit = QLineEdit()
        rec_dir = self.config.get("recordings_dir") or default_recordings_dir()
        self.viewer_log_edit.setText(rec_dir if os.path.isdir(rec_dir) else "")
        grid.addWidget(self.viewer_log_edit, 0, 1)
        browse = QPushButton(self.t["browse"])
        browse.clicked.connect(self.viewer_browse)
        grid.addWidget(browse, 0, 2)
        load = QPushButton(self.t["view_load"])
        load.clicked.connect(self.viewer_load_log)
        grid.addWidget(load, 0, 3)
        replay_btn = QPushButton(self.t["view_replay"])
        replay_btn.clicked.connect(self.export_replay_3d)
        grid.addWidget(replay_btn, 0, 4)
        grid.addWidget(QLabel(self.t["view_lap"]), 1, 0)
        self.viewer_lap_combo = QComboBox()
        self.viewer_lap_combo.currentIndexChanged.connect(self.viewer_select_lap)
        grid.addWidget(self.viewer_lap_combo, 1, 1)
        self.viewer_best_label = QLabel("-")
        grid.addWidget(self.viewer_best_label, 1, 2, 1, 2)
        self.viewer_marker_label = QLabel(self.t["view_need"])
        self.viewer_marker_label.setWordWrap(True)
        grid.addWidget(self.viewer_marker_label, 2, 0, 1, 4)
        hint = QLabel(self.t["view_hint"])
        hint.setWordWrap(True)
        grid.addWidget(hint, 3, 0, 1, 4)
        row = QHBoxLayout()
        self.view_map = _TrackMap(self)
        self.view_graph = _SpeedGraph(self)
        row.addWidget(self.view_map, 1)
        row.addWidget(self.view_graph, 1)
        inner = QWidget()
        inner.setLayout(row)
        grid.addWidget(inner, 4, 0, 1, 4)
        grid.setRowStretch(4, 1)  # 1.8.2.0: Karte/Graph füllen das Fenster
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(box)
        lay.setStretchFactor(box, 1)
        return page

    def viewer_browse(self):
        start = self.viewer_log_edit.text().strip() or str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self, self.t["view_load"], start, "Coachlog (*.coachlog);;Alle Dateien (*.*)")
        if path:
            self.viewer_log_edit.setText(path)
            self.viewer_load_log()

    def viewer_load_log(self):
        path = self.viewer_log_edit.text().strip()
        if not path:
            self.viewer_marker_label.setText(self.t["view_need"])
            return
        try:
            data = ViewerData(path)
        except (OSError, ValueError) as exc:
            self.viewer_data = None
            self.viewer_lap = None
            self.viewer_best = None
            self.viewer_index = None
            self.viewer_marker_label.setText(str(exc))
            self.viewer_lap_combo.clear()
            self.view_map.update()
            self.view_graph.update()
            return
        self.viewer_data = data
        self.viewer_best = data.fastest
        combo = self.viewer_lap_combo
        combo.blockSignals(True)
        combo.clear()
        for lap in data.laps:
            extra = "" if lap.valid else self.t["view_invalid"]
            combo.addItem(self.t["view_lap_line"].format(
                lap=lap.lap_no if lap.lap_no is not None else "?",
                time=lap.lap_time, extra=extra))
            combo.setItemData(combo.count() - 1, data.laps.index(lap), Qt.UserRole)
        combo.blockSignals(False)
        if data.fastest is not None:
            combo.setCurrentIndex(data.laps.index(data.fastest))
            self.viewer_best_label.setText(self.t["view_best"])
        else:
            self.viewer_best_label.setText(self.t["view_best_none"])
        self.viewer_marker_label.setText(self.t["view_loaded"].format(
            track=data.meta.get("track", "?"), vehicle=data.meta.get("vehicle", "?"),
            laps=len(data.laps), samples=data.n))

    def export_replay_3d(self):
        """P3 (1.3.0): 3D-Replay als eigenständige HTML exportieren."""
        if self.viewer_data is None or self.viewer_lap is None:
            self.viewer_marker_label.setText(self.t["view_replay_need"])
            return
        try:
            path = export_replay(self.viewer_data, self.viewer_lap,
                                self.viewer_best)
        except (OSError, ValueError) as exc:
            self.viewer_marker_label.setText(str(exc))
            return
        self.status_label.setText(
            self.t["view_replay_saved"].format(file=path))
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def viewer_select_lap(self, index):
        if self.viewer_data is None or index < 0:
            return
        pos = self.viewer_lap_combo.itemData(index)
        if pos is None or not (0 <= pos < len(self.viewer_data.laps)):
            return
        self.viewer_lap = self.viewer_data.laps[pos]
        self.viewer_index = None
        self.view_map.update()
        self.view_graph.update()

    def _viewer_set_index(self, idx):
        """Klick-Sync: Karte/Graph setzen denselben Marker."""
        if self.viewer_data is None or idx is None:
            return
        self.viewer_index = idx
        info = self.viewer_data.sample_info(idx)
        if info and self.viewer_lap is not None:
            lap_no, t, dist, speed = info
            self.viewer_marker_label.setText(self.t["view_marker"].format(
                lap=self.viewer_lap.lap_no if self.viewer_lap.lap_no is not None else "?",
                time=self.viewer_lap.lap_time, dist=dist if dist == dist else 0.0,
                speed=speed if speed == speed else 0.0))
        self.view_map.update()
        self.view_graph.update()

    def _poll_strategy(self):
        """1-Hz-Poll: eigener Shared-Memory-Leser + Strategie-Engine."""
        try:
            if self.str_memory is None:
                self.str_memory = R3EMemory()
            frame = self.str_memory.read_frame()
        except Exception:
            self.str_memory = None
            return
        if not frame.running:
            self.pit_state_label.setText(self.t["pit_waiting"])
            return
        if frame.in_menus or frame.in_pitlane:
            self.pit_state_label.setText(self.t["pit_notrack"])
            return
        out = self.str_engine.update(frame)
        if out is None:
            return
        snap, res = out
        self._last_snap, self._last_res = snap, res
        self._write_pitstop_handoff(snap, res)
        total = snap["laps_total"] or 0
        self.pit_state_label.setText(
            self.t["pit_lap"].format(lap=snap["lap"], total=total))
        self.pit_fuel_label.setText(
            f"{snap['fuel_left']:.1f} / {snap['fuel_capacity']:.0f} L")
        if snap["per_lap_used"] > 0:
            src = (self.t["pit_measured"] if snap["per_lap_measured"] > 0
                   else self.t["pit_game"])
            self.pit_cons_label.setText(
                f"{snap['per_lap_used']:.2f} L/Runde ({src})")
        else:
            self.pit_cons_label.setText(self.t["pit_nocons"])
        w = snap["wear"]
        self.pit_wear_label.setText(
            f"FL {w[0] * 100:.0f}% | FR {w[1] * 100:.0f}% | "
            f"RL {w[2] * 100:.0f}% | RR {w[3] * 100:.0f}%")
        tires = (self.t["pit_tire_change"] if res.change_tires
                 else self.t["pit_tire_keep"])
        if res.tire_recommendation == "-" and res.refuel_liters <= 0.0:
            # 1.0.0.1: keine Renndistanz (Training) — nur Gründe zeigen
            self.pit_rec_label.setText("—")
        else:
            self.pit_rec_label.setText(
                self.t["pit_refuel"].format(liters=res.refuel_liters)
                + " | " + tires)
        self.pit_reasons.setPlainText("\n".join(res.reasons))

    def _write_pitstop_handoff(self, snap, res):
        """1.0.0.1: Empfehlung als JSON neben die Config schreiben —
        Polling-Schnittstelle für PitBoss (VR-Overlay). Fehler still:
        die Live-Anzeige im Reiter darf davon nie abhängen."""
        try:
            import json as _json
            import time as _time
            cfg_path = Path(self._config_path or default_config_path())
            hand = handoff_dict(snap, res)
            hand["ts"] = round(_time.time(), 2)
            with open(cfg_path.with_name("r3e-coach-pitstop.json"), "w",
                      encoding="utf-8") as fh:
                _json.dump(hand, fh, ensure_ascii=False)
        except Exception:
            pass

    def _toggle_pit_mandatory(self, checked):
        """1.0.0.2: Pflichtboxenstop-Schalter live und in der Config."""
        try:
            self.str_engine.config["mandatory_pitstop"] = bool(checked)
        except Exception:
            pass
        try:
            path = self._config_path or default_config_path()
            data = load_gui_config(path)[0]
            from .bridge_config import save_config
            data["pit_mandatory"] = bool(checked)
            save_config(path, data)
            self._config_path = path
        except Exception:
            pass
    # ---------- Aufzeichnung ----------

    def browse_outdir(self):
        path = QFileDialog.getExistingDirectory(self, self.t["outdir"],
                                                self.outdir_edit.text().strip() or "")
        if path:
            self.outdir_edit.setText(path)

    def _persist_recordings_dir(self, out_dir):
        try:
            path = self._config_path or default_config_path()
            try:
                data = load_gui_config(path)[0]
            except Exception:
                data = {}
            if data.get("recordings_dir") == out_dir:
                return
            from .bridge_config import save_config
            data["recordings_dir"] = out_dir
            save_config(path, data)
            self._config_path = path
        except Exception:
            pass

    def _persist_auto_record(self, enabled):
        """auto_record in der Config sichern (Fehler still — Aufnahme läuft weiter)."""
        try:
            path = self._config_path or default_config_path()
            try:
                data = load_gui_config(path)[0]
            except Exception:
                data = {}
            from .bridge_config import save_config
            data["auto_record"] = bool(enabled)
            save_config(path, data)
            self._config_path = path
        except Exception:
            pass

    def _auto_start_recording(self):
        """0.8.1: Wie PitBoss — die App startet die Aufzeichnung von selbst."""
        if self.auto_record_check.isChecked():
            self.start_recording()
            self.rec_state_label.setText(self.t["auto_started"])

    def _toggle_auto_record(self, checked):
        self._persist_auto_record(checked)
        if checked:
            if self.recorder is None:
                self.start_recording()
                self.rec_state_label.setText(self.t["auto_started"])
        else:
            if self.recorder is not None:
                self.stop_recording()

    def start_recording(self):
        if self.recorder is not None:
            return
        out_dir = self.outdir_edit.text().strip() or default_recordings_dir()
        self._persist_recordings_dir(out_dir)
        self.recorder = Recorder(out_dir=out_dir)
        self.recorder_thread = threading.Thread(target=self.recorder.run, daemon=True)
        self.recorder_thread.start()
        self.rec_start_btn.setEnabled(False)
        self.rec_stop_btn.setEnabled(True)
        self.rec_poll.start()
        if not self.auto_record_check.isChecked():
            self.auto_record_check.blockSignals(True)
            self.auto_record_check.setChecked(True)
            self.auto_record_check.blockSignals(False)
            self._persist_auto_record(True)

    def stop_recording(self, user_stop=True):
        if self.recorder is None:
            return
        rec = self.recorder
        rec.stop()
        if self.recorder_thread is not None:
            self.recorder_thread.join(timeout=5)
        self.recorder = None
        self.recorder_thread = None
        self.rec_poll.stop()
        self.rec_state_label.setText(self.t["rec_state_stopped"])
        self.rec_start_btn.setEnabled(True)
        self.rec_stop_btn.setEnabled(False)
        if user_stop and self.auto_record_check.isChecked():
            self.auto_record_check.blockSignals(True)
            self.auto_record_check.setChecked(False)
            self.auto_record_check.blockSignals(False)
            self._persist_auto_record(False)

    def _poll_recorder(self):
        """Fragt den Recorder-Status ab (reiner Lesezugriff im GUI-Thread)."""
        if self.recorder is None:
            return
        st = self.recorder.status()
        label = STATE_LABELS.get(st["state"], "rec_state_stopped")
        if st["state"] == STATE_RECORDING:
            self.rec_state_label.setText(self.t[label].format(
                track=st["meta"].get("track", "?"),
                vehicle=st["meta"].get("vehicle", "?"),
                samples=st["samples"]))
        else:
            self.rec_state_label.setText(self.t[label])
        if st["error"]:
            self.status_label.setText(self.t["rec_error"].format(err=st["error"]))
        for path in st["files"]:
            if path not in self._rec_files_seen:
                self._rec_files_seen.add(path)
                self.status_label.setText(self.t["rec_saved"].format(file=os.path.basename(path)))
                self.log_edit.setText(path)  # neueste Aufzeichnung direkt zum Analysieren

    def closeEvent(self, event):
        # 1.8.2.0: Fenstergroesse fuer den naechsten Start merken
        try:
            path = self._config_path or default_config_path()
            data = load_gui_config(path)[0]
            from .bridge_config import save_config
            data["window_width"] = int(self.width())
            data["window_height"] = int(self.height())
            save_config(path, data)
            self._config_path = path
        except Exception:
            pass
        self.stop_recording(user_stop=False)
        super().closeEvent(event)

    # ---------- Analyse ----------

    def browse_log(self):
        path, _ = QFileDialog.getOpenFileName(self, self.t["log"], "",
                                              "Coach-Log (*.coachlog);;Alle Dateien (*.*)")
        if path:
            self.log_edit.setText(path)
            self._fill_key_from_log(path)

    def _fill_key_from_log(self, path):
        """Strecke/Layout/Fahrzeug automatisch aus dem Log übernehmen."""
        try:
            meta, _, _, _ = read_log(path)
        except (OSError, ValueError):
            return
        if meta.get("track"):
            self.track_edit.setText(meta["track"])
        if meta.get("layout"):
            self.layout_edit.setText(meta["layout"])
        if meta.get("vehicle"):
            self.vehicle_edit.setText(meta["vehicle"])

    def _stored_setup_values(self):
        """Gespeicherte Setup-Werte, wenn Strecke+Auto im Reiter stehen."""
        track = self.track_edit.text().strip()
        vehicle = self.vehicle_edit.text().strip()
        if not track or not vehicle:
            return None, None
        try:
            key = entry_key(track, self.layout_edit.text().strip() or None, vehicle)
            entry = get_entry(load(default_store_path()), key)
        except (OSError, ValueError):
            return None, None
        if not entry:
            return None, None
        return entry.get("chassis") or None, entry.get("tires") or None

    def _analyze_current(self):
        path = self.log_edit.text().strip()
        if not path:
            self._show(self.t["need_log"])
            return None
        try:
            session = session_from_log(path)
        except (OSError, ValueError) as exc:
            self._show(str(exc))
            return None
        # 1.7.1: Profil-Datenbank - Session lernt Reifen-Warmwerte je
        # Auto, gelerntes Fenster (falls verfuegbar) ersetzt das Festfenster.
        try:
            from . import profile as _profile
            _veh = str((getattr(session, "meta", None) or {}).get("vehicle") or "").strip()
        except Exception:
            _profile = None
            _veh = ""
        _wins = None
        if _profile is not None and _veh:
            try:
                _profile.learn(session, _veh)
                _wins = _profile.windows(_veh)
            except Exception:
                _wins = None
        _ctx = Ctx()
        if _wins:
            _ctx.tyre_windows = _wins
        findings = analyze(session, _ctx)
        chassis, tires = self._stored_setup_values()
        vehicle = ((session.meta or {}).get("vehicle") or "").strip() or None
        advice = build_advice(findings, chassis, tires, vehicle=vehicle)
        self._show(render_text(findings, session, lang=self.lang, advice=advice))
        return {"session": session, "findings": findings, "advice": advice}

    def run_analyze(self):
        self._analyze_current()

    def make_setup_sheet(self):
        """0.9.0: Setup-Zettel — Garage-Checkliste aus der aktuellen Analyse."""
        result = self._analyze_current()
        if result is None:
            self._show(self.t["sheet_need"])
            return
        meta = {
            "track": self.track_edit.text().strip() or None,
            "layout": self.layout_edit.text().strip() or None,
            "vehicle": self.vehicle_edit.text().strip() or None,
        }
        key = None
        if meta["track"] and meta["vehicle"]:
            key = entry_key(meta["track"], meta["layout"] or None, meta["vehicle"])
        text = build_sheet(meta, result["advice"], lang=self.lang, key=key,
                           log_source=os.path.abspath(self.log_edit.text().strip()))
        default = os.path.join(self.outdir_edit.text().strip()
                               or os.path.expanduser("~"),
                               suggest_filename(meta, lang=self.lang))
        path, _ = QFileDialog.getSaveFileName(
            self, self.t["sheet_btn"], default, "Textdatei (*.txt);;Alle Dateien (*.*)")
        if not path:
            return
        write_sheet(path, text)
        self._show(text)
        self.status_label.setText(self.t["sheet_saved"].format(file=path))

    def run_analyze_save(self):
        result = self._analyze_current()
        if result is None:
            return
        track = self.track_edit.text().strip()
        vehicle = self.vehicle_edit.text().strip()
        if not track or not vehicle:
            self._show(self.t["need_key"])
            return
        key = entry_key(track, self.layout_edit.text().strip() or None, vehicle)
        data = load()
        add_analysis(data, key, {
            "log_source": os.path.abspath(self.log_edit.text().strip()),
            "samples": len(result["session"]),
            "findings": finding_dicts(result["findings"]),
        })
        save(data, default_store_path())
        self.status_label.setText(self.t["saved"].format(key=key))
        self.reload_setups()

    # ---------- Setups ----------

    def reload_setups(self):
        data = load(default_store_path())
        keys = list_keys(data)
        self.setups_table.setRowCount(0)
        if not keys:
            self.setups_table.setRowCount(1)
            item = QTableWidgetItem(self.t["no_setups"])
            item.setFlags(Qt.NoItemFlags)
            self.setups_table.setItem(0, 0, item)
            return
        self.setups_table.setRowCount(len(keys))
        with db_connect() as conn:
            for row, key in enumerate(keys):
                entry = data["setups"][key]
                self.setups_table.setItem(row, 0, QTableWidgetItem(key))
                target = entry.get("target_lap_ms")
                track, layout, vehicle = key.split("|", 2)
                stats = lap_stats(conn, track, layout, vehicle)
                best, avg = (stats or {}).get("best_ms"), (stats or {}).get("avg_ms")
                target_item = QTableWidgetItem(
                    f"{target / 1000:.3f} s" if isinstance(target, (int, float)) else "—")
                target_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if isinstance(target, (int, float)) and best:
                    delta = target - best
                    target_item.setToolTip(
                        f"Delta Ziel − Best: {delta / 1000:+.3f} s")
                    target_item.setForeground(
                        QColor("#8fd18f") if delta < 0 else QColor("#f2a3a3")
                        if delta > 2000 else QColor("#e6e6e8"))
                self.setups_table.setItem(row, 1, target_item)
                best_item = QTableWidgetItem(
                    f"{best / 1000:.3f} s" if best else "—")
                best_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.setups_table.setItem(row, 2, best_item)
                avg_item = QTableWidgetItem(
                    f"{avg / 1000:.3f} s" if avg else "—")
                avg_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.setups_table.setItem(row, 3, avg_item)
                self.setups_table.setItem(row, 4, QTableWidgetItem(entry.get("updated_at") or "—"))

    def _show_setup_detail(self, item):
        import json as _json
        row = item.row()
        key_item = self.setups_table.item(row, 0)
        if key_item is None or "|" not in key_item.text():
            return
        key = key_item.text()
        data = load(default_store_path())
        entry = data["setups"].get(key)
        if entry is None:
            return
        target = entry.get("target_lap_ms")
        self.target_edit.setText(str(target) if isinstance(target, int) else "")
        self.notes_edit.setText(entry.get("notes") or "")
        self.detail_view.setPlainText(_json.dumps({key: entry}, ensure_ascii=False, indent=2))

    def apply_setup_values(self):
        row = self.setups_table.currentRow()
        key_item = self.setups_table.item(row, 0) if row >= 0 else None
        if key_item is None or "|" not in key_item.text():
            return
        track, layout, vehicle = key_item.text().split("|", 2)
        key = entry_key(track, layout, vehicle)
        data = load(default_store_path())
        ensure_entry(data, key)
        target = self.target_edit.text().strip()
        upsert_values(data, key, notes=self.notes_edit.text().strip() or None,
                      target_lap_ms=int(target) if target.isdigit() else None)
        save(data, default_store_path())
        self.status_label.setText(self.t["values_saved"])
        self.reload_setups()

    # ---------- Ausgabe / Update ----------

    def _show(self, text):
        self.output.setPlainText(text)

    def _auto_check_update(self):
        """1.8.0.5: periodische Update-Suche — nur solange kein
        Update bekannt ist (Button erscheint dann von selbst)."""
        if self.update_info is None:
            self._check_update()

    def _check_update(self):
        try:
            info = check_for_update()
            failed = False
        except Exception:
            info = None
            failed = True
        self.update_info = info
        if info is not None:
            self._show(self.t["update_available"].format(tag=info.tag))
            self.update_btn.setEnabled(True)
        elif failed:
            self._show(self.t["update_check_failed"].format(version=__version__))
        else:
            self._show(self.t["update_current"].format(version=__version__))

    def open_donation(self):
        """Spenden-Link (PayPal) im Browser öffnen."""
        try:
            QDesktopServices.openUrl(
                QUrl("https://www.paypal.me/MWijnandts"))
        except Exception:
            pass

    def install_update(self):
        if self.update_info is None:
            return
        self.update_btn.setEnabled(False)
        self.status_label.setText(self.t["update_downloading"])
        self._show(self.t["update_downloading"])

        def work():
            try:
                cmd_path = prepare_update(self.update_info)
                self._update_signals.done.emit(str(cmd_path))
            except Exception as exc:
                self._update_signals.failed.emit(str(exc))

        threading.Thread(target=work, daemon=True).start()

    def _on_update_done(self, cmd_path):
        self._show(self.t["update_restart"])
        self.status_label.setText(self.t["update_restart"])
        _start_swap(cmd_path)
        QApplication.instance().quit()

    def _on_update_error(self, err):
        self._show(self.t["update_error"].format(err=err))
        self.status_label.setText(self.t["update_error"].format(err=err))
        self.update_btn.setEnabled(True)


def main_gui(lang="de"):
    _enable_crash_log()  # 1.8.0.2: Absturz-Ursachen protokollieren
    app = QApplication(sys.argv)
    apply_theme(app)
    icon = _app_icon()
    if icon is not None:
        app.setWindowIcon(icon)
    window = CoachGui(lang=lang)
    window.show()
    window.reload_setups()
    sys.exit(app.exec())


def crash_log_path():
    """1.8.0.2: Fehler-Logdatei neben der Config (Exe-Ordner bzw. Home)."""
    try:
        return Path(default_config_path()).parent / "r3e-coach-error.log"
    except Exception:
        return Path.home() / "r3e-coach-error.log"


def log_exception(context, exc):
    """1.8.0.2: Exception mit Traceback ins Fehler-Log schreiben."""
    try:
        import traceback
        with open(crash_log_path(), "a", encoding="utf-8") as fh:
            fh.write("\n[%s] %s: %s\n%s" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), context, exc,
                traceback.format_exc()))
    except Exception:
        pass


def log_info(msg):
    """1.8.0.6: Diagnose-Zeile ins Fehler-Log schreiben."""
    try:
        with open(crash_log_path(), "a", encoding="utf-8") as fh:
            fh.write("[%s] %s\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def _enable_crash_log():
    """1.8.0.2: faulthandler + excepthook in r3e-coach-error.log.
    Schreibt auch bei NATIVEN Abstuerzen (PortAudio/VOSK/Qt) einen
    Traceback aller Threads, damit 'Programm schliesst sich' dienbar wird."""
    try:
        import faulthandler
        fh = open(crash_log_path(), "a", encoding="utf-8")
        fh.write("\n==== Coach-Start %s (v%s) ====\n" % (
            time.strftime("%Y-%m-%d %H:%M:%S"), __version__))
        fh.flush()
        faulthandler.enable(file=fh, all_threads=True)

        def _hook(etype, value, tb):
            try:
                import traceback as _tb
                fh.write("\nUnbehandelter Fehler:\n")
                _tb.print_exception(etype, value, tb, file=fh)
                fh.flush()
            except Exception:
                pass

        sys.excepthook = _hook
    except Exception:
        pass
