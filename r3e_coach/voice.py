"""Sprachsteuerung Push-to-Talk (1.4.0.0, M3-Vorstufe).

Offline-Erkennung mit VOSK (deutsch, ~45 MB, CPU) + sounddevice als
optionale Abhängigkeiten: Der Coach startet und läuft vollständig
ohne beide Pakete, das Sprachmodul meldet sich dann nur als
"nicht verfügbar".

Zwei Schichten:
  - parse_command(text): rein textbasiert, Qt-frei, vollständig
    testbar — bildet einen erkannten Satz auf einen Intent ab
    (Statusabfragen, Boxenstopp vorbereiten, Pflichtboxenstop
    an/aus, Abbrechen).
  - VoiceEngine: Mikrofon-Aufnahme während Push-to-Talk, Erkennung
    über VOSK und Übergabe des Textes an einen Callback.

Die Befehle sind bewusst deutsch; Marcels Befehlssatz aus dem
Chat vom 18.12.: Tank-Soll abfragen, Empfehlung vorlesen,
Reifenstatus, "Boxenstopp vorbereiten X Liter / Reifen wechseln",
Pflichtboxenstop an/aus, Abbrechen.
"""

import os
import re
import time


def _log_voice_error(context, exc):
    """1.8.0.2: Audio/VOSK-Fehler ins Fehler-Log neben der Config
    schreiben (gui importiert voice — daher eigener Mini-Logger)."""
    try:
        from .bridge_config import default_config_path
        from pathlib import Path
        path = Path(default_config_path()).parent / "r3e-coach-error.log"
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n[%s] voice/%s: %r\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), context, exc))
    except Exception:
        pass

# ausgeschriebene Zahlen bis 99 (Ziffern erkennt der Parser separat)
_NUM_WORDS = {
    "null": 0, "kein": 0, "keine": 0, "ein": 1, "eine": 1, "einen": 1,
    "eins": 1, "zwei": 2, "drei": 3, "vier": 4, "fuenf": 5,
    "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10,
    "elf": 11, "zwoelf": 12, "dreizehn": 13, "vierzehn": 14,
    "fuenfzehn": 15, "sechzehn": 16, "siebzehn": 17, "achtzehn": 18,
    "neunzehn": 19, "zwanzig": 20, "dreissig": 30, "vierzig": 40,
    "fuenfzig": 50, "sechzig": 60, "siebzig": 70, "achtzig": 80,
    "neunzig": 90,
}
_TENS_RE = re.compile(r"(\w+)?und(\w+)")


def _normalize(text):
    """Kleinschreibung, Umlaute transliterieren, Satzzeichen raus."""
    t = (text or "").lower().strip()
    t = (t.replace("ß", "ss").replace("ä", "ae").replace("ö", "oe")
         .replace("ü", "ue"))
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _extract_liters(text):
    """Liter-Angabe aus dem Befehl: Ziffern oder ausgeschrieben."""
    m = re.search(r"(\d{1,3})(?:[.,](\d))?\s*(?:liter|l\b)", text)
    if m:
        val = int(m.group(1))
        if m.group(2):
            return val + int(m.group(2)) / 10.0
        return float(val)
    # ausgeschriebene Zahl direkt vor "liter"
    m = re.search(r"((?:\w+\s){0,2}\w+)\s*(?:liter|l\b)", text)
    if m:
        words = m.group(1).split()
        total = 0
        found = False
        for w in words:
            if w in _NUM_WORDS:
                total += _NUM_WORDS[w]
                found = True
                continue
            tm = _TENS_RE.match(w)
            if tm:
                a, b = tm.group(1), tm.group(2)
                if a in _NUM_WORDS and b in _NUM_WORDS:
                    total += _NUM_WORDS[a] + _NUM_WORDS[b]
                    found = True
                    continue
            total = 0  # Wort gehört nicht zur Zahl -> neu ansetzen
            found = False
        if found and total > 0:
            return float(total)
    return None


# Intents (Konvention: kleiner Name, GUI mappt auf Aktionen)
INTENT_FUEL_STATUS = "fuel_status"
INTENT_TIRE_STATUS = "tire_status"
INTENT_RECOMMENDATION = "recommendation"
INTENT_PREPARE_STOP = "prepare_stop"
INTENT_MANDATORY_ON = "mandatory_on"
INTENT_MANDATORY_OFF = "mandatory_off"
INTENT_CANCEL = "cancel"


class VoiceCommand:
    """Ergebnis von parse_command()."""

    def __init__(self, intent, liters=None, change_tires=False, text=""):
        self.intent = intent
        self.liters = liters
        self.change_tires = change_tires
        self.text = text

    def __repr__(self):
        return ("VoiceCommand(intent=%r, liters=%r, change_tires=%r)"
                % (self.intent, self.liters, self.change_tires))


def parse_command(text):
    """Bildet erkannten Text auf einen Befehl ab (None = unverständlich).

    Reihenfolge wichtig: "boxenstopp vorbereiten" prüfen, bevor
    einzelne Schlüsselwörter wie "boxenstopp" etwas anderes triggern.
    """
    t = _normalize(text)
    if not t:
        return None
    if "vorbereiten" in t or "vorbereite" in t:
        liters = _extract_liters(t)
        change_tires = bool(
            re.search(r"reifen\s*(?:\w+\s+){0,2}wechsel", t)
            or "neue reifen" in t or "reifenwechsel" in t)
        # Pflichtboxenstop-Kombination bleibt separat matchbar
        return VoiceCommand(INTENT_PREPARE_STOP, liters=liters,
                            change_tires=change_tires, text=t)
    if re.search(r"pflicht\w*\s*box\w*", t) or "pflichtboxenstop" in t:
        if re.search(r"\b(an|ein|aktivier\w*|anschalt\w*)\b", t):
            return VoiceCommand(INTENT_MANDATORY_ON, text=t)
        if re.search(r"\b(aus|deaktivier\w*|ab)\b", t):
            return VoiceCommand(INTENT_MANDATORY_OFF, text=t)
    if re.search(r"\babbrechen\b|\brueckgaengig\b|\brückgängig\b", t):
        return VoiceCommand(INTENT_CANCEL, text=t)
    if re.search(r"empfehl|empfiehlt|empfiehl", t) or re.search(r"was\s+raetst|was\s+rätst", t):
        return VoiceCommand(INTENT_RECOMMENDATION, text=t)
    if re.search(r"reifen", t) and re.search(r"status|verschleiß|zustand|wie", t):
        return VoiceCommand(INTENT_TIRE_STATUS, text=t)
    if re.search(r"tank|sprit|kraftstoff|sprits", t) and re.search(
            r"wie\s*viel|status|rest|übrig|soll", t):
        return VoiceCommand(INTENT_FUEL_STATUS, text=t)
    if re.search(r"^tank\b", t) or "tank status" in t:
        return VoiceCommand(INTENT_FUEL_STATUS, text=t)
    return None


def vosk_available():
    """True, wenn VOSK + sounddevice importierbar sind."""
    try:
        import vosk  # noqa: F401
        import sounddevice  # noqa: F401
        return True
    except Exception:
        return False


def default_input_device():
    """1.8.0.1: Name des Windows-Standard-Eingabegeraets (Mikrofon-Diagnose,
    z. B. 'Microphone (VR-Headset)'). None, wenn nicht ermittelbar."""
    try:
        import sounddevice as sd
        idx = sd.default.device[0]
        info = sd.query_devices(idx)
        name = info.get("name") if isinstance(info, dict) else None
        if not name and idx is not None:
            info = sd.query_devices(idx, kind="input")
            name = info.get("name")
        return name
    except Exception:
        return None


def find_vosk_model(search_dirs=None):
    """Sucht ein VOSK-Modell (Ordner vosk-model-small-de-*) in den
    üblichen Orten: übergebene Liste, App-Ordner, Config-Ordner,
    Documents. Liefert den Pfad oder None."""
    import sys
    from pathlib import Path
    candidates = list(search_dirs or [])
    try:
        candidates.append(Path(sys.argv[0]).resolve().parent)
    except Exception:
        pass
    try:
        exe_dir = Path(getattr(sys, "_MEIPASS", ".")).resolve()
        candidates.append(exe_dir)
    except Exception:
        pass
    # Modellordner neben der Exe (exe-dir / _MEIPASS) reicht; Home und
    # Documents als Fallback. Keine Laufwerks-Enumeration (zu langsam).
    candidates.extend([Path.home(), Path.home() / "Documents"])
    for base in candidates:
        try:
            if not base.is_dir():
                continue
            for entry in base.iterdir():
                name = entry.name.lower()
                if entry.is_dir() and name.startswith("vosk-model") \
                        and "de" in name:
                    return str(entry)
        except Exception:
            continue
    return None


class VoiceEngine:
    """Push-to-Talk-Erkennung (nur nutzbar mit VOSK + sounddevice).

    begin_utterance() startet die Aufnahme, end_utterance() beendet
    sie, erkennt den Text und ruft callback(VoiceCommand|None) auf.
    Ohne VOSK/sounddevice bleibt das Objekt passiv (available()
    False) und wirft nie: die GUI läuft dann ohne Sprachmodul.
    """

    SAMPLE_RATE = 16000

    def __init__(self, model_path=None, callback=None):
        self.model_path = model_path
        self.callback = callback
        # 1.6.2.0: Eingabegeraet (Index oder None = Windows-Standard)
        self.device = None
        self._model = None
        self._recognizer = None
        self._stream = None
        self._frames = []

    def available(self):
        return vosk_available() and bool(self.model_path)

    def _ensure_model(self):
        if self._recognizer is not None:
            return True
        if not vosk_available() or not self.model_path \
                or not os.path.isdir(self.model_path):
            return False
        try:
            import vosk
            vosk.SetLogLevel(-1)
            self._model = vosk.Model(self.model_path)
            self._recognizer = vosk.KaldiRecognizer(self._model, self.SAMPLE_RATE)
            return True
        except Exception:
            self._recognizer = None
            return False

    def begin_utterance(self):
        if not self._ensure_model():
            return False
        self._frames = []
        try:
            import sounddevice as sd

            def _cb(indata, frames, time_info, status):
                self._frames.append(bytes(indata))

            self._stream = sd.RawInputStream(
                samplerate=self.SAMPLE_RATE, blocksize=0, dtype="int16",
                channels=1, callback=_cb, device=self.device)
            self._stream.start()
            return True
        except Exception as _exc:
            _log_voice_error("begin_utterance", _exc)
            self._stream = None
            return False

    def end_utterance(self):
        """Beendet die Aufnahme, erkennt den Text, ruft callback."""
        text = None
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception as _exc:
                _log_voice_error("stream close", _exc)
            self._stream = None
            try:
                data = b"".join(self._frames)
                if data and self._recognizer is not None:
                    import json as _json
                    if self._recognizer.AcceptWaveform(data):
                        res = _json.loads(self._recognizer.Result())
                    else:
                        res = _json.loads(self._recognizer.FinalResult())
                    text = (res.get("text") or "").strip()
            except Exception as _exc:
                _log_voice_error("erkennung", _exc)
                text = None
        self._frames = []
        cmd = parse_command(text) if text else None
        if self.callback:
            try:
                self.callback(cmd, text)
            except Exception as _exc:
                _log_voice_error("callback", _exc)
        return text
