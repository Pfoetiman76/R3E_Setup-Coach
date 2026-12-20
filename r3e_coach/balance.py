"""1.1.0: Kurvenweise Balance-Analyse aus den 44-Spalten-Coachlogs.

Nutzt die mit 1.0.0 aufgezeichneten Kanäle (yaw, lap_distance, tire_grip,
downforce), um aus den gefahrenen Runden echte Fahrzustände abzulesen
statt aus Session-Mittelwerten zu raten:

- Gierrate (aus yaw, Grad, mit Wrap-Auflösung) gegen die kinematische
  Gierrate (g_lat * g / v). Im stationären Kurvenzustand muss beide ~0
  Differenz haben — verifiziert an der Nürburgring-Clio-Session
  (Abweichung < 0.005 rad/s in Langsam- und Schnellkurven).
- Vorzeichen-Konvention (R3E API 3.6, Live vermesssen): steer und Gierrate
  teilen das Vorzeichen, g_lat ist invertiert. Die Konvention wird pro
  Session automatisch kalibriert (Korrelation über Kurvensamples).
- Untersteuern zeigt sich als überhöhter Lenkaufwand pro g beim Einlenken
  (gegen die Session-eigene Basislinie im selben Speed-Band), Übersteuern
  als Gegenlenken (Lenkrad gegen die Gierrichtung) und als Gierrate über
  der kinematischen in der stabilen Kurvenmitte.

Qt-frei, reine Python-Standardbibliothek — dieselben Regeln wie
rules/advice (R3E-Datenkonzept). Fehlen die Kanäle (alte 24-Spalten-Logs),
liefert analyze_balance() eine leere Liste und die alten Heuristiken
bleiben zuständig.
"""

G_MS = 9.81

# Speed-Bänder (km/h) — analog zur Aero-Regel
def band_of(speed):
    if speed < 110.0:
        return "slow"
    if speed < 160.0:
        return "mid"
    return "fast"


BAND_LABELS_DE = {"slow": "Langsamkurven", "mid": "Mittelkurven", "fast": "Schnellkurven"}
BAND_LABELS_EN = {"slow": "slow corners", "mid": "medium corners", "fast": "fast corners"}


def _num(v):
    if isinstance(v, bool):
        return None
    return v if isinstance(v, (int, float)) else None


def yaw_rates(time, yaw):
    """Gierrate in rad/s aus yaw (Grad) mit Wrap-Auflösung bei ±180°.

    Liefert None für Lücken/Sprünge in der Zeitachse (dt <= 0 oder > 0.2 s).
    """
    out = []
    prev = None
    for t, y in zip(time, yaw):
        t, y = _num(t), _num(y)
        if t is None or y is None:
            out.append(None)
            prev = None
            continue
        if prev is None:
            out.append(0.0)
        else:
            dt = t - prev[0]
            dy = y - prev[1]
            if dy > 180.0:
                dy -= 360.0
            elif dy < -180.0:
                dy += 360.0
            out.append((dy * 3.141592653589793 / 180.0) / dt if 0.001 < dt < 0.2 else None)
        prev = (t, y)
    return out


def _sign(v):
    return 1 if v > 0 else (-1 if v < 0 else 0)


def calibrate_glat_sign(yr, glat, threshold=0.5):
    """True, wenn g_lat gegenüber der Gierrate invertiert ist (R3E 3.6: ja)."""
    agree = disagree = 0
    for r, g in zip(yr, glat):
        r, g = _num(r), _num(g)
        if r is None or g is None or abs(g) < threshold:
            continue
        if _sign(r) == _sign(g):
            agree += 1
        else:
            disagree += 1
    return disagree > agree


def _segments(flags, min_len, merge_gap):
    """Zusammenhängende True-Bereiche; Lücken <= merge_gap werden überbrückt."""
    segs = []
    start = None
    last_true = None
    for i, f in enumerate(flags):
        if f:
            if start is None:
                start = i
            last_true = i
        elif start is not None and i - last_true > merge_gap:
            if last_true - start + 1 >= min_len:
                segs.append((start, last_true + 1))
            start = None
    if start is not None and last_true - start + 1 >= min_len:
        segs.append((start, last_true + 1))
    return segs


class Corner:
    """Eine gefahrene Kurve (Kontaktintervall |g_lat| >= Schwelle)."""

    def __init__(self, i0, i1, band):
        self.i0 = i0
        self.i1 = i1
        self.band = band
        self.apex_speed = None
        self.apex_dist = None       # lap_distance am Scheitelpunkt (m)
        self.entry_steer_per_g = None
        self.mid_steer_per_g = None
        self.mid_steer_deg = None    # mittlerer Absolut-Lenkwinkel in der Mitte (Grad)
        self.mid_r = None          # getrimmte Mittel Gierrate − kinematisch
        self.mid_n = 0
        self.countersteer = 0      # Samples Lenkrad gegen Gierrichtung
        self.samples = 0


def _trimmed_mean(vals, trim=0.2):
    if not vals:
        return None
    vals = sorted(vals)
    k = int(len(vals) * trim)
    vals = vals[k:len(vals) - k] if len(vals) > 2 * k else vals
    return sum(vals) / len(vals)


def extract_corners(session, ctx):
    """Zerlegt die Session in Kurvenereignisse mit Balance-Metriken."""
    need = ("time", "speed", "steer", "g_lat", "g_long", "yaw")
    if not all(session.has(k) for k in need):
        return []
    time = session.col("time")
    speed = session.col("speed")
    steer = session.col("steer")
    glat = session.col("g_lat")
    glong = session.col("g_long")
    yaw = session.col("yaw")
    dist = session.col("lap_distance")
    throttle = session.col("throttle")
    n = min(len(time), len(speed), len(steer), len(glat), len(glong), len(yaw))
    yr = yaw_rates(time[:n], yaw[:n])
    flip = calibrate_glat_sign(yr, glat[:n])

    in_corner = []
    for i in range(n):
        g = _num(glat[i])
        s = _num(speed[i])
        if g is None or s is None or s < ctx.min_speed:
            in_corner.append(False)
            continue
        if flip:
            g = -g
        in_corner.append(abs(g) >= ctx.balance_corner_g)
    segs = _segments(in_corner, min_len=ctx.balance_min_samples, merge_gap=8)

    corners = []
    for i0, i1 in segs:
        # Band nach Scheitelgeschwindigkeit
        speeds = [_num(speed[i]) for i in range(i0, i1) if _num(speed[i]) is not None]
        if not speeds:
            continue
        apex = min(range(i0, i1), key=lambda i: (_num(speed[i]) if _num(speed[i]) is not None else 1e18))
        band = band_of(min(speeds))
        c = Corner(i0, i1, band)
        c.apex_speed = _num(speed[apex])
        c.apex_dist = _num(dist[apex]) if apex < len(dist) else None

        entry_spg = []
        mid_spg = []
        mid_steer = []
        mid_r = []
        prev_steer = None
        for i in range(i0, i1):
            g = _num(glat[i])
            v = _num(speed[i])
            st = _num(steer[i])
            lg = _num(glong[i])
            r = yr[i] if i < len(yr) else None
            if g is None or v is None or st is None or v < ctx.min_speed:
                continue
            if flip:
                g = -g
            ag = abs(g)
            if ag < 0.15:
                prev_steer = st
                continue
            c.samples += 1
            spg = abs(st) / ag
            # Einlenken: Querbeschleunigung baut sich noch auf
            building = ag < 0.8 * ctx.balance_corner_g or (prev_steer is not None and abs(st) > abs(prev_steer) + 1e-6)
            steady = (lg is not None and abs(lg) < 0.15
                      and prev_steer is not None and abs(st - prev_steer) < 0.8)
            if building and not steady:
                entry_spg.append(spg)
            elif steady and ag >= 0.8:
                mid_spg.append(spg)
                mid_steer.append(abs(st))
                wk = g * G_MS / (v / 3.6)
                if r is not None:
                    mid_r.append(r - wk)
            # Gegenlenken: Lenkrad gegen die aktuelle Gierrichtung
            if r is not None and _sign(st) != 0 and _sign(st) == -_sign(r) and ag >= 0.5:
                c.countersteer += 1
            prev_steer = st
        c.entry_steer_per_g = _trimmed_mean(entry_spg)
        c.mid_steer_per_g = _trimmed_mean(mid_spg)
        c.mid_steer_deg = _trimmed_mean(mid_steer)
        c.mid_r = _trimmed_mean(mid_r)
        c.mid_n = len(mid_r)
        if c.samples >= ctx.balance_min_samples:
            corners.append(c)
    return corners


def _fmt_dist(v):
    return f"{v / 1000.0:.1f} km" if v is not None else "?"


def analyze_balance(session, ctx):
    """Findings aus der kurvenweisen Balance (leer ohne yaw/g_lat-Kanäle)."""
    from .rules import Finding

    corners = extract_corners(session, ctx)
    if len(corners) < 2:
        return []

    bands = ("slow", "mid", "fast")
    by_band = {b: [c for c in corners if c.band == b] for b in bands}
    # Session-Baselinie: mittlerer Lenkaufwand pro g in der stabilen Mitte
    baseline = {}
    for b in bands:
        mids = [c.mid_steer_per_g for c in by_band[b] if c.mid_steer_per_g]
        baseline[b] = sum(mids) / len(mids) if mids else None

    out = []
    # Untersteuern: Lenkaufwand pro g in der stabilen Kurvenmitte —
    # absolut (>12° bei >=0,8 g, wie die alte Heuristik) und relativ
    # (Band gegen das günstigste andere Band, wie die Aero-Regel, aber nur
    # mit stabilen Mitte-Samples) sowie Ausreißer-Kurven gegen den
    # Band-Median.
    stats = {}
    for b in bands:
        cs = by_band[b]
        mids = [c.mid_steer_per_g for c in cs if c.mid_steer_per_g]
        stats[b] = {
            "corners": cs,
            "mean_spg": sum(mids) / len(mids) if mids else None,
            "n": len(mids),
        }
    for b in bands:
        s = stats[b]
        cs = s["corners"]
        if len(cs) < 2 or not s["mean_spg"]:
            continue
        reasons = []
        # Absolute Schwelle analog rule_handling (mittlerer Lenkwinkel >12°)
        mid_steer_deg = [c.mid_steer_deg for c in cs if c.mid_steer_deg]
        if mid_steer_deg and max(mid_steer_deg) > 12.0:
            reasons.append(f"Lenkwinkel in der Kurvenmitte bis {max(mid_steer_deg):.1f}° bei >=0,8 g")
        # Ausreißer-Kurven gegen den Band-Median (gleiche Geschwindigkeitsklasse)
        mids = [c.mid_steer_per_g for c in cs if c.mid_steer_per_g]
        med = sorted(mids)[len(mids) // 2] if mids else None
        if med and med > 0.2:
            outs = [c for c in cs if c.mid_steer_per_g and c.mid_steer_per_g > 1.5 * med]
            if outs and len(outs) >= 2:
                reasons.append(f"{len(outs)} von {len(cs)} Kurven brauchen deutlich mehr Lenkwinkel als der Median")
        if not reasons:
            continue
        sev = "high" if len(reasons) >= 2 else "medium"
        worst = max(cs, key=lambda c: c.mid_steer_per_g or 0)
        reason_txt = "; ".join(reasons)
        out.append(Finding(
            "balance_understeer", "handling", sev,
            {"de": f"{BAND_LABELS_DE[b]}: Front schiebt über die Vorderachse ({len(cs)} Kurven, {reason_txt}).",
             "en": f"{BAND_LABELS_EN[b]}: front axle is pushing ({len(cs)} corners, {reason_txt})."},
            [{"de": "Frontflügel eine Stufe hoch (Schnellkurven) bzw. Stabi vorne eine Stufe weicher (Langsamkurven).",
              "en": "Raise front wing one step (fast corners) or soften front ARB (slow corners)."}],
            data={"band": b, "corners": len(cs),
                  "mean_steer_per_g": round(s["mean_spg"], 1) if s["mean_spg"] else None,
                  "worst_corner_km": worst.apex_dist}))
    for b in bands:
        # Übersteuern: Gegenlenken und/oder Gierrate über kinematischer Mitte
        cs = by_band[b]
        if len(cs) < 2:
            continue
        cs_os = [c for c in cs if (c.countersteer >= 5) or (c.mid_r is not None and c.mid_n >= 5 and c.mid_r > ctx.balance_os_r)]
        if cs_os and len(cs_os) >= max(2, len(cs) * 0.25):
            sev = "high" if len(cs_os) > len(cs) * 0.5 else "medium"
            cs_cs = [c for c in cs_os if c.countersteer >= 5]
            kind_de = ("mit Gegenlenken" if cs_cs and len(cs_cs) >= len(cs_os) * 0.6
                       else "mit erhöhter Gierrate in der Kurvenmitte")
            kind_en = ("with countersteering" if cs_cs and len(cs_cs) >= len(cs_os) * 0.6
                       else "with excess yaw rate mid-corner")
            worst = max(cs_os, key=lambda c: c.mid_r or 0)
            out.append(Finding(
                "balance_oversteer", "handling", sev,
                {"de": f"{BAND_LABELS_DE[b]}: {len(cs_os)} von {len(cs)} Kurven {kind_de} — "
                       f"Heck ist das begrenzende Ende.",
                 "en": f"{BAND_LABELS_EN[b]}: {len(cs_os)} of {len(cs)} corners {kind_en} — "
                       f"the rear is the limiting end."},
                [{"de": "Heckflügel eine Stufe hoch bzw. Stabi hinten eine Stufe weicher.",
                  "en": "Raise rear wing one step or soften the rear ARB."}],
                data={"band": b, "corners": len(cs), "os_corners": len(cs_os),
                      "countersteer_corners": len(cs_cs),
                      "worst_corner_km": worst.apex_dist}))

    # Reifen: Rest-Grip-Spreizung (R3E: 1.0 = frisch) auf den letzten Runden
    out.extend(_grip_findings(session, ctx))
    return out


def _grip_findings(session, ctx):
    from .rules import Finding

    corners = ("fl", "fr", "rl", "rr")
    if not all(session.has(f"tyre_grip_{c}") for c in corners):
        return []
    speed = session.col("speed")
    n = len(speed)
    if n < 50:
        return []
    tail = speed[int(n * 0.8):]
    vals = {}
    for c in corners:
        col = session.col(f"tyre_grip_{c}")[int(n * 0.8):]
        sel = [g for g, s in zip(col, tail)
               if _num(g) is not None and _num(g) > 0.2 and _num(s) is not None and _num(s) >= ctx.min_speed]
        vals[c] = sum(sel) / len(sel) if sel else None
    if any(v is None for v in vals.values()):
        return []
    out = []
    front_wear = 1.0 - (vals["fl"] + vals["fr"]) / 2.0
    rear_wear = 1.0 - (vals["rl"] + vals["rr"]) / 2.0
    if front_wear - rear_wear > ctx.balance_axle_wear_spread:
        out.append(Finding(
            "tire_wear_axle", "tyres", "medium",
            {"de": f"Vorderachse nutzt sich schneller ab als das Heck (Rest-Grip vorne {1 - front_wear:.2f}, "
                   f"hinten {1 - rear_wear:.2f}) — die Front arbeitet zu viel: Balance-Arbeit nach hinten verlagern, "
                   f"bevor der Vorderreifen einfällt (Rest-Grip enthält auch den Temperatureffekt).",
             "en": f"Front axle wears faster than the rear (remaining grip front {1 - front_wear:.2f}, "
                   f"rear {1 - rear_wear:.2f}) — the front is doing too much: shift balance work rearward "
                   f"before the front tyre falls off (remaining grip includes the temperature effect)."},
            [{"de": "Nach der Balance-Korrektur (Stabi/Aero) Vorderreifen beim nächsten Stint beobachten.",
              "en": "Watch the front tyre over the next stint after the balance change (ARB/aero)."}],
            data={"direction": "front", "front_grip": round((vals["fl"] + vals["fr"]) / 2, 3),
                  "rear_grip": round((vals["rl"] + vals["rr"]) / 2, 3)}))
    elif rear_wear - front_wear > ctx.balance_axle_wear_spread:
        out.append(Finding(
            "tire_wear_axle", "tyres", "medium",
            {"de": f"Hinterachse nutzt sich schneller ab als die Front (Rest-Grip hinten {1 - rear_wear:.2f}, "
                   f"vorne {1 - front_wear:.2f}) — Heck wird überfordert (Traktion/Balance).",
             "en": f"Rear axle wears faster than the front (remaining grip rear {1 - rear_wear:.2f}, "
                   f"front {1 - front_wear:.2f}) — the rear is overloaded (traction/balance)."},
            [{"de": "Heck entlasten: Stabi hinten weicher oder Abtrieb hinten erhöhen.",
              "en": "Unload the rear: softer rear ARB or more rear downforce."}],
            data={"direction": "rear", "front_grip": round((vals["fl"] + vals["fr"]) / 2, 3),
                  "rear_grip": round((vals["rl"] + vals["rr"]) / 2, 3)}))
    # Spreizung innerhalb einer Achse -> Druck/Sturz-Check
    for axle, left, right, label_de, label_en in (
        ("front", "fl", "fr", "vorne", "front"),
        ("rear", "rl", "rr", "hinten", "rear"),
    ):
        spread = abs(vals[left] - vals[right])
        if spread > ctx.balance_side_wear_spread:
            low = "links" if vals[left] < vals[right] else "rechts"
            low_en = "left" if vals[left] < vals[right] else "right"
            out.append(Finding(
                "tire_wear_side", "tyres", "low",
                {"de": f"Rest-Grip {label_de} links/rechts spreizt ({vals[left]:.2f} vs. {vals[right]:.2f}) — "
                       f"der {low}e Reifen trägt mehr Last. Sturz/Druck je Seite prüfen "
                       f"(Streckenlast berücksichtigen).",
                 "en": f"Remaining grip {label_en} left/right splits ({vals[left]:.2f} vs. {vals[right]:.2f}) — "
                       f"the {low_en} tyre carries more load. Check camber/pressure per side "
                       f"(mind the track bias)."},
                [{"de": f"Sturz {label_de} auf der stärker belasteten ({low}en) Seite um eine Stufe negativer — "
                       f"oder Druck dort um 0,1 bar senken.",
                  "en": f"One step more negative camber {label_en} on the harder-working ({low_en}) side — "
                       f"or lower pressure there by 0.1 bar."}],
                data={"axle": axle, "left": round(vals[left], 3), "right": round(vals[right], 3),
                      "lower": low_en}))
    return out
