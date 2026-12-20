"""Viewer P1.1 (1.2.0): Coachlog-Lader für Streckenkarte und Speed-Graph.

Qt-freie Daten-Schicht; gui.py rendert (Karte + Graph mit Klick-Sync).

Design (20.12., festgelegt):
- Runde A per Dropdown wählbar, Runde B (Referenz) = automatisch die
  schnellste gültige Runde der Session.
- Gültigkeitsregel: nur Runden bewerten, die mit lap_distance-Reset an
  der Ziellinie starten (lap_distance startet ~0) — verhindert
  Standstart-/Fenster-Artefakte (Lesson Nürburgring-Clio-Session: R4
  startete bei dist 322 m mit 41 s lap_time).
- Gap (P1.2) = kumulative Zeitdifferenz beim Passieren gleicher
  lap_distance (t_A - t_B).

Lädt direkt .coachlog (44 Spalten); alte 24-Spalten-Logs ohne
pos_x/pos_z/lap_distance werden abgelehnt (Viewer braucht Positionen).
"""

import math

from .logdata import read_log

MIN_LAP_SECONDS = 30.0   # kürzer = kein vollständiger Umlauf (Fenster-Artefakt)
MIN_LAP_METERS = 500.0   # lap_distance-Maximum einer gültigen Runde
START_BAND_METERS = 50.0 # lap_distance am Rundenanfang (Reset an der Ziellinie)
RESET_DROP_METERS = 100.0  # lap_distance-Rückgang, der einen Rundenwechsel markiert

_CHANNEL_KEYS = ("time", "lap_time", "speed", "pos_x", "pos_z", "lap_distance", "lap_no")
# Optionale Kanäle (3D-Replay ab 1.3.0); fehlen sie, wird mit 0 gearbeitet
_REPLAY_KEYS = ("pos_y", "throttle", "brake", "steer", "g_lat")


def _col(rows, n):
    """Spalte als Float-Liste; None/fehlend -> nan."""
    out = []
    for row in rows:
        v = row[n] if n < len(row) else None
        out.append(v if v is not None else math.nan)
    return out


class Lap:
    """Ein Runden-Segment (Indices in die Sample-Arrays)."""

    __slots__ = ("lap_no", "start", "end", "valid", "lap_time")

    def __init__(self, lap_no, start, end, lap_time):
        self.lap_no = lap_no
        self.start = start
        self.end = end  # exklusiv
        self.lap_time = lap_time
        self.valid = False

    @property
    def duration(self):
        return self.end - self.start

    def __repr__(self):  # pragma: no cover - Debug-Hilfe
        return (f"Lap({self.lap_no}, {self.start}..{self.end}, "
                f"valid={self.valid}, {self.lap_time:.2f}s)")


class ViewerData:
    """Coachlog für Karte/Graph: Sample-Arrays + Runden-Segmente.

    Attribute:
      t, spd, x, z, dist, lap_no: Listen pro Sample (nan statt None)
      laps: Liste von Lap (in Session-Reihenfolge)
      fastest: schnellste gültige Runde oder None
      bounds: (min_x, max_x, min_z, max_z) der endlichen Positionen
      trace: [(x, z), ...] der ganzen Session (für die blass gezeichnete Linie)
      meta: Kopfdaten des Logs
    """

    def __init__(self, path):
        meta, columns, units, rows = read_log(path)
        self.meta = meta
        self.path = path
        idx = {name: columns.index(name) for name in _CHANNEL_KEYS + _REPLAY_KEYS
               if name in columns}
        for name in ("time", "speed", "pos_x", "pos_z", "lap_distance"):
            if name not in idx:
                raise ValueError(
                    "Log ohne Positionsdaten — für den Viewer wird ein "
                    "44-Spalten-Coachlog (ab 1.0.0) benötigt. Fehlt: " + name)
        n = len(rows)
        self.t = _col(rows, idx["time"])
        self.spd = _col(rows, idx["speed"])
        self.x = _col(rows, idx["pos_x"])
        self.z = _col(rows, idx["pos_z"])
        self.dist = _col(rows, idx["lap_distance"])
        self.lap_no = _col(rows, idx["lap_no"]) if "lap_no" in idx else [math.nan] * n
        self.lap_time_ch = _col(rows, idx["lap_time"]) if "lap_time" in idx else [math.nan] * n
        # 1.3.0: Kanäle für den 3D-Replay (optional; Höhe pos_y)
        self.y = _col(rows, idx["pos_y"]) if "pos_y" in idx else [0.0] * n
        self.thr = _col(rows, idx["throttle"]) if "throttle" in idx else [0.0] * n
        self.brk = _col(rows, idx["brake"]) if "brake" in idx else [0.0] * n
        self.steer = _col(rows, idx["steer"]) if "steer" in idx else [0.0] * n
        self.g_lat = _col(rows, idx["g_lat"]) if "g_lat" in idx else [0.0] * n
        self.units = {name: units[idx[name]] if idx[name] < len(units) else ""
                      for name in idx}
        self.n = n
        self.laps = self._segment_laps()
        # Letzte Runde: nur gültig, wenn sie (fast) die volle Distanz hat —
        # ein am Datenende abgeschnittenes Segment ist nie vollständig.
        # Referenzdistanz nur aus Segmenten mit Start an der Ziellinie
        # (Standstart-Fragmente starten mitten auf der Strecke und würden
        # die Referenz sonst verfälschen).
        if self.laps:
            proper = [l for l in self.laps
                      if math.isfinite(self.dist[l.start])
                      and self.dist[l.start] <= START_BAND_METERS]
            pool = proper or self.laps
            global_max = max(max((v for v in self.dist[l.start:l.end]
                                  if math.isfinite(v)), default=0.0)
                             for l in pool)
            last = self.laps[-1]
            if last.valid and global_max > 0 and max(
                    v for v in self.dist[last.start:last.end]
                    if math.isfinite(v)) < 0.98 * global_max:
                last.valid = False
        valid = [l for l in self.laps if l.valid]
        self.fastest = min(valid, key=lambda l: l.lap_time) if valid else None
        self.trace = [(self.x[i], self.z[i]) for i in range(n)]
        xs = [v for v in self.x if math.isfinite(v)]
        zs = [v for v in self.z if math.isfinite(v)]
        self.bounds = (min(xs), max(xs), min(zs), max(zs)) if xs and zs else (0.0, 1.0, 0.0, 1.0)

    # ---------- Segmentierung ----------

    def _segment_laps(self):
        laps = []
        if self.n == 0:
            return laps
        starts = [0]
        for i in range(1, self.n):
            d_prev, d = self.dist[i - 1], self.dist[i]
            lap_changed = (math.isfinite(self.lap_no[i]) and
                           math.isfinite(self.lap_no[i - 1]) and
                           self.lap_no[i] != self.lap_no[i - 1])
            reset = math.isfinite(d) and math.isfinite(d_prev) and d_prev - d > RESET_DROP_METERS
            if lap_changed or reset:
                starts.append(i)
        starts.append(self.n)
        for a, b in zip(starts, starts[1:]):
            if b - a < 2:
                continue
            lap_no = self.lap_no[a]
            lap_no = int(lap_no) if math.isfinite(lap_no) else None
            seg = self.dist[a:b]
            finite = [v for v in seg if math.isfinite(v)]
            if not finite:
                continue
            t0, t1 = self.t[a], self.t[b - 1]
            duration = (t1 - t0) if (math.isfinite(t0) and math.isfinite(t1)) else math.nan
            # Bevorzugt den lap_time-Kanal am Rundenende (exakter),
            # Fallback Zeitdifferenz; bei Widerspruch > 10 % gilt die Zeitdifferenz.
            lt = self.lap_time_ch[b - 1]
            if not (math.isfinite(lt) and math.isfinite(duration)
                    and abs(lt - duration) <= 0.1 * max(lt, duration, 1.0)):
                lt = duration if math.isfinite(duration) else math.inf
            lap = Lap(lap_no, a, b, lt)
            starts_ok = math.isfinite(seg[0]) and seg[0] <= START_BAND_METERS
            lap.valid = (starts_ok
                         and math.isfinite(lap.lap_time)
                         and lap.lap_time > MIN_LAP_SECONDS
                         and max(finite) > MIN_LAP_METERS)
            laps.append(lap)
        return laps

    # ---------- Lookups für Klick-Sync ----------

    def nearest_index_on_lap(self, lap, px, pz):
        """Sample-Index auf der Runde mit der kleinsten quadrierten Distanz."""
        best, best_d = lap.start, math.inf
        for i in range(lap.start, lap.end):
            dx = self.x[i] - px
            dz = self.z[i] - pz
            d2 = dx * dx + dz * dz
            if math.isfinite(d2) and d2 < best_d:
                best, best_d = i, d2
        return best

    def index_at_distance(self, lap, dist):
        """Sample-Index auf der Runde mit lap_distance am nächsten an dist."""
        best, best_d = lap.start, math.inf
        for i in range(lap.start, lap.end):
            d = self.dist[i]
            if not math.isfinite(d):
                continue
            dd = abs(d - dist)
            if dd < best_d:
                best, best_d = i, dd
        return best

    def sample_info(self, i):
        """(lap_no, t, dist, speed) eines Samples, nan-sicher."""
        if i is None or not (0 <= i < self.n):
            return None
        return (self.lap_no[i], self.t[i], self.dist[i], self.spd[i])

    def lap_by_number(self, lap_no):
        for lap in self.laps:
            if lap.lap_no == lap_no:
                return lap
        return None


def load_viewer(path):
    """Lädt ein Coachlog als ViewerData."""
    return ViewerData(path)
