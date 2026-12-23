from dataclasses import dataclass, field

CORNERS = ("fl", "fr", "rl", "rr")
TYRE_IDEAL = (75.0, 100.0)

# 1.7.0: Auto-spezifische Reifen-Zielfenster (°C, Teilvergleich im Namen)
# Kalibriert 1.7.0.1 nach dem grossen R3E-Update (Historic Update 21.10.2026):
# GT3-Reifen heizen laut Patch-Note weniger und kuehlen schneller; Community-
# Telemetrie zeigt settelnde 60-72 C statt des angezeigten 85-C-Optimums.
# Clio-Fenster aus Marcels echten Sessions (Portimao/Dijon): Front 61-87 C,
# Heck 35-54 C (FWD). Untergrenzen nur noch bei wirklich abnormalem Wert.
CAR_WINDOWS = [
    ("dtm 1992", (70, 105)), ("dtm 1995", (70, 105)), ("dtm", (70, 105)),
    ("gt3", (60, 85)), ("gtr 3", (60, 85)), ("gt4", (60, 90)),
    ("silhouette", (60, 95)), ("carrera cup", (60, 95)),
    ("porsche cup", (60, 95)), ("m235i", (55, 90)),
    ("clio", (40, 95)), ("mx-5", (45, 95)), ("mx5", (45, 95)),
    ("golf", (45, 95)), ("civic", (45, 95)), ("cooper", (45, 95)),
]
FWD_HINTS = ["clio", "mx-5", "mx5", "golf", "civic", "cooper", "mini", "124"]

# 1.8.0: Drei-Stufen-Modell fuer einstellbare Setup-Parameter.
# Stufe 1 (Auto), Stufe 2 (Klasse), Stufe 3 (universeller Fallback).
# Nur diese Felder darf build_advice fuer das Auto vorschlagen; alles andere
# wird automatisch rausgefiltert. Quellen: Marcels Setup-Screenshots
# (Clio 21.12.2026, Ford Mustang GT3 EVO DTM 21.12.2026, STCC-Angabe).
# FIX beim Clio u. a.: Bremsbalance, Federrate, Daempfer, Heckfluegel,
# Ganguebersetzungen. GT3: kein Frontfluegel, Gange/Achse/Drehzahl fix;
# Elektronik (TC/ABS) komplett einstellbar. STCC: alles einstellbar.
UNIVERSAL_FIELDS = {
    "camber_front", "camber_rear", "pressure_front", "pressure_rear",
}

CAR_ADJUSTABLE = {
    "clio": {
        "arb_front", "arb_rear", "camber_front", "camber_rear",
        "pressure_front", "pressure_rear", "ride_height_rear",
    },
}

# Klassen-Eintraege: None = alles einstellbar (keine Einschraenkung).
CLASS_ADJUSTABLE = [
    ("super touring", None), ("stcc", None),
    ("gt3", {
        "arb_front", "arb_rear", "camber_front", "camber_rear",
        "pressure_front", "pressure_rear", "brake_bias",
        "ride_height_front", "ride_height_rear", "wing_rear",
        "tc", "abs",
    }),
    ("gtr 3", {
        "arb_front", "arb_rear", "camber_front", "camber_rear",
        "pressure_front", "pressure_rear", "brake_bias",
        "ride_height_front", "ride_height_rear", "wing_rear",
        "tc", "abs",
    }),
]


def adjustable_fields(vehicle):
    """Erlaubte Advice-Felder fuer das Auto.

    Reihenfolge: Auto (exakt) -> Klasse -> universeller Fallback
    (Sturz + Reifendruck, bei praktisch jedem R3E-Auto einstellbar).
    None = keine Einschraenkung (alles einstellbar).
    """
    v = (vehicle or "").lower()
    for key, fields in CAR_ADJUSTABLE.items():
        if key in v:
            return fields
    for key, fields in CLASS_ADJUSTABLE:
        if key in v:
            return fields
    return UNIVERSAL_FIELDS


def tyre_window(vehicle):
    """Zielfenster (°C) fuer den Reifentemperatur-Check, Auto-spezifisch."""
    v = (vehicle or "").lower()
    for key, win in CAR_WINDOWS:
        if key in v:
            return win
    return TYRE_IDEAL


def is_fwd(vehicle):
    """True fuer bekannte Fronttriebler (Front-heiss ist dort normal)."""
    v = (vehicle or "").lower()
    return any(h in v for h in FWD_HINTS)


@dataclass
class Finding:
    rule: str
    category: str
    severity: str
    text: dict
    actions: list = field(default_factory=list)
    # 0.7.0: maschinenlesbare Zusatzdaten (Richtung, Messwerte), aus denen
    # advice.py konkrete Setup-Hinweise mit Zielwerten ableitet.
    data: dict = field(default_factory=dict)


@dataclass
class Ctx:
    min_speed: float = 40.0
    # 1.7.0: Fahrzeugname aus dem Coachlog-Meta (leer bei alten Logs)
    vehicle: str = ""
    # 0.9.4.0: Aero-Balance — Bänder für Schnell-/Langsamkurven (km/h)
    aero_fast_speed: float = 160.0
    aero_slow_speed: float = 110.0
    aero_min_samples: int = 10
    # 1.1.0: kurvenweise Balance-Analyse (balance.py)
    balance_corner_g: float = 0.5       # |g_lat| ab der eine Kurve beginnt
    balance_min_samples: int = 12       # Mindestsamples je Kurve (50 Hz: ~0,25 s)
    balance_us_ratio: float = 1.35      # Einlenk-Lenkaufwand über Baselinie -> Untersteuern
    balance_os_r: float = 0.10          # rad/s Gierrate über kinematischer -> Übersteuern
    balance_axle_wear_spread: float = 0.05   # Rest-Grip-Differenz Vorder-/Hinterachse
    balance_side_wear_spread: float = 0.04   # Rest-Grip-Differenz links/rechts je Achse
    # 1.7.1: gelernte Reifenfenster je Achse aus der Profil-Datenbank
    # (profile.py): {"front": (lo, hi), "rear": (lo, hi), "sessions": N}.
    # Setzt die GUI vor analyze(); ueberschreibt hier das Festfenster.
    tyre_windows: dict = field(default_factory=dict)


def _running_mask(session, min_speed):
    speed = session.col("speed")
    if not speed:
        return [True] * len(session)
    return [(s is not None and s >= min_speed) for s in speed]


def _avg(vals, mask=None):
    if mask is not None:
        sel = [v for v, m in zip(vals, mask) if m and v is not None]
    else:
        sel = [v for v in vals if v is not None]
    return sum(sel) / len(sel) if sel else None


def rule_tyre_temps(session, ctx):
    out = []
    if not all(session.has(f"tyre_temp_{c}") for c in CORNERS):
        return out
    mask = _running_mask(session, ctx.min_speed)
    t = {c: _avg(session.col(f"tyre_temp_{c}"), mask) for c in CORNERS}
    if any(v is None for v in t.values()):
        return out
    front = (t["fl"] + t["fr"]) / 2
    rear = (t["rl"] + t["rr"]) / 2
    left = (t["fl"] + t["rl"]) / 2
    right = (t["fr"] + t["rr"]) / 2
    overall = (front + rear) / 2
    vehicle = (getattr(ctx, "vehicle", "") or "").lower()
    window = tyre_window(vehicle)
    fwd = is_fwd(vehicle)
    # 1.7.1: gelernte Achs-Fenster (Profil-Datenbank) schlagen das
    # Festfenster, wenn vorhanden (profile.windows()).
    learned = getattr(ctx, "tyre_windows", None) or {}
    # 1.7.0: relative Schwelle statt fix 5 °C — niedrige Temperaturniveaus
    # (kleine Autos, kuehle Strecken) schlagen sonst immer fehl.
    spread = max(5.0, overall * 0.08)
    if front - rear > spread:
        _sev = "low" if fwd else "high"
        _advice = ([{"de": "Bei Fronttrieblern normal — keine Setup-Änderung nötig.",
                     "en": "Normal for front-wheel drive — no setup change needed."}]
                   if fwd else
                   [{"de": "Stabi vorne eine Stufe weicher und/oder Bremsbalance 1–2 % nach hinten (R3E-Menü: Fahrwerk/Bremsen).",
                     "en": "Soften the front anti-roll bar one step and/or move brake balance 1–2 % rearward (R3E menu: Suspension/Brakes)."},
                    {"de": "Reifendruck vorne um 10 kPa senken.",
                     "en": "Lower front tyre pressure by 10 kPa."}])
        out.append(Finding(
            "tyre_temp_balance", "tyres", _sev,
            {"de": f"Vorderreifen deutlich heißer als Hinterreifen (vorne {front:.1f} °C, hinten {rear:.1f} °C) — die Vorderachse leistet deutlich mehr Arbeit (Traktion, Bremsen, Lenken; bei Fronttrieblern normal, sonst Front entlasten).",
             "en": f"Front tyres much hotter than rears (front {front:.1f} °C, rear {rear:.1f} °C) — the front axle is doing far more work (traction, braking, steering; normal for FWD, otherwise unload the front)."},
            _advice,
            data={"direction": "front_hot", "front": round(front, 1), "rear": round(rear, 1)}))
    elif rear - front > spread:
        out.append(Finding(
            "tyre_temp_balance", "tyres", "high",
            {"de": f"Hinterreifen deutlich heißer als Vorderreifen (hinten {rear:.1f} °C, vorne {front:.1f} °C) — Heck rutscht / zu wenig Heck-Abstützung.",
             "en": f"Rear tyres much hotter than fronts (rear {rear:.1f} °C, front {front:.1f} °C) — rear sliding / not enough rear support."},
            [{"de": "Stabi hinten eine Stufe weicher (R3E-Menü: Fahrwerk).",
              "en": "Soften the rear anti-roll bar one step (R3E menu: Suspension)."},
             {"de": "Reifendruck hinten um 10 kPa senken.",
              "en": "Lower rear tyre pressure by 10 kPa."}],
            data={"direction": "rear_hot", "front": round(front, 1), "rear": round(rear, 1)}))
    if abs(left - right) > max(4.0, overall * 0.06):
        hot_de = "links" if left > right else "rechts"
        hot_en = "left" if left > right else "right"
        out.append(Finding(
            "tyre_temp_side", "tyres", "low",
            {"de": f"Reifentemperatur links/rechts ungleich ({left:.1f} °C vs. {right:.1f} °C) — Strecke belastet eine Seite stärker.",
             "en": f"Left/right tyre temp imbalance ({left:.1f} °C vs. {right:.1f} °C) — the track loads one side more."},
            [{"de": "Streckengeometrie (Kurvenrichtungen) — Hinweis, keine Setup-Änderung nötig.",
              "en": "Track geometry (corner directions) — informational, no setup change needed."}],
            data={"hotter": "left" if left > right else "right",
                  "left": round(left, 1), "right": round(right, 1)}))
    # 1.1.0.1: Temperaturfenster je Achse, nur über die letzten 30 % der
    # Session. Der frühere Gesamt-Ø über die ganze Session verfälschte das
    # Bild: Warmfahr-/Ausrollrunden und die kältere andere Achse (bei
    # Fronttrieblern fast immer das Heck) zogen den Ø nach unten, während
    # die arbeitende Achse real am Fensterrand lag — und die Druck-Advice
    # ("rundum erhöhen") widersprach der Achs-Balance-Advice ("vorne senken").
    n = len(mask)
    tail_from = int(n * 0.7)
    for axle, a_l, a_r, lbl_de, lbl_en in (
            ("front", "fl", "fr", "Vorderachse", "front axle"),
            ("rear", "rl", "rr", "Hinterachse", "rear axle")):
        col_l = session.col(f"tyre_temp_{a_l}")
        col_r = session.col(f"tyre_temp_{a_r}")
        sel = [(col_l[i] + col_r[i]) / 2 for i in range(tail_from, n)
               if mask[i] and col_l[i] is not None and col_r[i] is not None]
        if len(sel) < 20:
            continue
        axle_avg = sum(sel) / len(sel)
        win = learned.get(axle) or window
        if axle_avg < win[0]:
            state = "cold"
            change_de = "erhöhen"
            change_en = "raise"
        elif axle_avg > win[1]:
            state = "hot"
            change_de = "senken"
            change_en = "lower"
        else:
            continue
        if learned:
            src_de = f" (gelernt aus {learned.get('sessions', 0)} eigenen Sessionen)"
            src_en = f" (learned from {learned.get('sessions', 0)} of your own sessions)"
        else:
            src_de = ""
            src_en = ""
        out.append(Finding(
            "tyre_temp_window", "tyres", "medium",
            {"de": f"{lbl_de} zu {'kalt' if state == 'cold' else 'heiß'} (Ø {axle_avg:.1f} °C in den letzten Runden, Ziel {win[0]:.0f}–{win[1]:.0f} °C{src_de}).",
             "en": f"{lbl_en} too {'cold' if state == 'cold' else 'hot'} (avg {axle_avg:.1f} °C over the last laps, target {win[0]:.0f}–{win[1]:.0f} °C{src_en})."},
            [{"de": f"Reifendruck {axle} um 10 kPa {change_de}.",
              "en": f"{change_en.capitalize()} {axle} tyre pressure by 10 kPa."}],
            data={"axle": axle, "state": state, "avg": round(axle_avg, 1),
                  "window": [round(win[0], 1), round(win[1], 1)],
                  "learned": bool(learned)}))
    return out


def rule_handling(session, ctx):
    out = []
    if not (session.has("steer") and session.has("g_lat")):
        return out
    speed = session.col("speed")
    steer = session.col("steer")
    glat = session.col("g_lat")
    n = min(len(steer), len(glat))
    corner = []
    for i in range(n):
        s = speed[i] if i < len(speed) and speed[i] is not None else ctx.min_speed
        if s >= ctx.min_speed and glat[i] is not None and abs(glat[i]) >= 0.8:
            corner.append(i)
    if len(corner) < 20:
        return out
    mean_steer = sum(abs(steer[i]) for i in corner if steer[i] is not None) / len(corner)
    corrections = 0
    prev_d = None
    prev_s = None
    for i in corner:
        s = steer[i]
        if s is None:
            continue
        if prev_s is not None:
            d = s - prev_s
            if prev_d is not None and prev_d * d < 0 and abs(d) > 0.5:
                corrections += 1
            prev_d = d
        prev_s = s
    time = session.col("time")
    duration_min = ((time[-1] - time[0]) / 60.0) if len(time) > 1 and time[0] is not None and time[-1] is not None else 1.0
    corrections_per_min = corrections / max(duration_min, 1e-9)
    if mean_steer > 12:
        out.append(Finding(
            "understeer", "handling", "high",
            {"de": f"Auffälliges Untersteuern in Kurven (mittlerer Lenkwinkel {mean_steer:.1f}° bei >0,8 g).",
             "en": f"Clear understeer in corners (mean steering angle {mean_steer:.1f}° at >0.8 g)."},
            [{"de": "Frontflügel eine Stufe hoch (R3E-Menü: Aero).",
              "en": "Raise front wing one step (R3E menu: Aero)."},
             {"de": "Stabi vorne eine Stufe weicher oder Federn vorne weicher (R3E-Menü: Fahrwerk).",
              "en": "Soften front anti-roll bar one step or front springs (R3E menu: Suspension)."},
             {"de": "Bremsbalance 1–2 % nach vorne (R3E-Menü: Bremsen).",
              "en": "Move brake balance 1–2 % forward (R3E menu: Brakes)."}],
            data={"mean_steer": round(mean_steer, 1)}))
    elif corrections_per_min > 6:
        out.append(Finding(
            "oversteer", "handling", "medium",
            {"de": f"Viele Lenkkorrekturen in Kurven ({corrections_per_min:.1f}/min) — Heck neigt zum Übersteuern.",
             "en": f"Many steering corrections in corners ({corrections_per_min:.1f}/min) — rear tends to oversteer."},
            [{"de": "Heckflügel eine Stufe hoch (R3E-Menü: Aero).",
              "en": "Raise rear wing one step (R3E menu: Aero)."},
             {"de": "Stabi hinten weicher oder Differential öffnen (R3E-Menü: Fahrwerk/Getriebe).",
              "en": "Soften rear anti-roll bar or open the differential (R3E menu: Suspension/Drivetrain)."}],
            data={"corrections_per_min": round(corrections_per_min, 1)}))
    return out


def rule_brakes(session, ctx):
    out = []
    if not session.has("brake") or not all(session.has(f"brake_temp_{c}") for c in CORNERS):
        return out
    speed = session.col("speed")
    brake = session.col("brake")
    g_long = session.col("g_long")
    n = len(brake)
    mask = []
    lockups = 0
    for i in range(n):
        s = speed[i] if i < len(speed) and speed[i] is not None else ctx.min_speed
        b = brake[i] is not None and brake[i] > 0.5 and s >= ctx.min_speed
        mask.append(b)
        if (brake[i] is not None and brake[i] > 0.9 and s >= ctx.min_speed
                and i < len(g_long) and g_long[i] is not None and g_long[i] < -0.9):
            lockups += 1
    tf = {c: _avg(session.col(f"brake_temp_{c}"), mask) for c in CORNERS}
    if any(v is None for v in tf.values()):
        return out
    front = (tf["fl"] + tf["fr"]) / 2
    rear = (tf["rl"] + tf["rr"]) / 2
    diff = front - rear
    if diff > 60 or (diff > 30 and lockups > 5):
        sev = "high" if lockups > 5 else "medium"
        out.append(Finding(
            "brake_balance", "brakes", sev,
            {"de": f"Bremsbalance zu weit vorne (vorn {front:.0f} °C, hinten {rear:.0f} °C" + (f", {lockups} mutmaßliche Blockierer" if lockups else "") + ").",
             "en": f"Brake balance too far forward (front {front:.0f} °C, rear {rear:.0f} °C" + (f", {lockups} suspected lock-ups" if lockups else "") + ")."},
            [{"de": "Bremsbalance 1–2 % nach hinten verschieben (R3E-Menü: Bremsen).",
              "en": "Move brake balance 1–2 % rearward (R3E menu: Brakes)."},
             {"de": "Bremsdruck vorn reduzieren, falls verstellbar.",
              "en": "Reduce front brake pressure if adjustable."}],
            data={"direction": "too_front", "front": round(front, 1), "rear": round(rear, 1),
                  "lockups": lockups}))
    elif rear - front > 60:
        out.append(Finding(
            "brake_balance", "brakes", "medium",
            {"de": f"Bremsbalance zu weit hinten (hinten {rear:.0f} °C, vorn {front:.0f} °C) — lange Bremswege, Instabilität.",
             "en": f"Brake balance too far rearward (rear {rear:.0f} °C, front {front:.0f} °C) — long stopping distances, instability."},
            [{"de": "Bremsbalance 1–2 % nach vorne verschieben (R3E-Menü: Bremsen).",
              "en": "Move brake balance 1–2 % forward (R3E menu: Brakes)."}],
            data={"direction": "too_rear", "front": round(front, 1), "rear": round(rear, 1),
                  "lockups": lockups}))
    return out


def rule_ride_height(session, ctx):
    out = []
    cols = {c: session.col(f"susp_travel_{c}") for c in CORNERS if session.has(f"susp_travel_{c}")}
    if not cols:
        return out
    throttle = session.col("throttle")
    glat = session.col("g_lat")
    speed = session.col("speed")
    n = min((len(c) for c in cols.values()), default=0)
    straight_vals = []
    for i in range(n):
        th = throttle[i] if i < len(throttle) else None
        g = glat[i] if i < len(glat) else None
        s = speed[i] if i < len(speed) and speed[i] is not None else ctx.min_speed
        if th is not None and th > 0.95 and s >= ctx.min_speed and (g is None or abs(g) < 0.2):
            for c in cols.values():
                if i < len(c) and c[i] is not None:
                    straight_vals.append(c[i])
    if not straight_vals:
        return out
    min_travel = min(straight_vals)
    if min_travel <= 2.0:
        out.append(Finding(
            "bottoming", "suspension", "medium",
            {"de": f"Federweg auf Geraden nahe dem Anschlag (min. {min_travel:.1f} mm) — Fahrzeug schlägt durch.",
             "en": f"Suspension travel on straights near the bump stop (min {min_travel:.1f} mm) — car bottoms out."},
            [{"de": "Fahrzeughöhe vorn/hinten je eine Stufe erhöhen (R3E-Menü: Fahrwerk).",
              "en": "Raise ride height front/rear by one step (R3E menu: Suspension)."},
             {"de": "Federn eine Stufe härter, falls die Höhe nicht weiter angehoben werden soll.",
              "en": "Stiffen springs one step if ride height should stay as is."}],
            data={"min_travel": round(min_travel, 1)}))
    return out


def rule_consistency(session, ctx):
    out = []
    if not session.has("lap_time"):
        return out
    lap_time = session.col("lap_time")
    lap_no = session.col("lap_no") if session.has("lap_no") else None
    dist = session.col("lap_distance") if session.has("lap_distance") else None
    laps = []
    if lap_no is not None and dist is not None:
        # 1.1.0.1: nur vollständige Runden werten — lap_time direkt vor
        # einem lap_no-Wechsel. Fenster-Artefakte (Reset mitten in der
        # Runde, Standstart-Reste, Werte um 10 s) fallen so raus.
        n = min(len(lap_time), len(lap_no), len(dist))
        for i in range(n - 1):
            v = lap_time[i]
            if (v is not None and v > 30
                    and lap_no[i] is not None and lap_no[i + 1] is not None
                    and lap_no[i + 1] > lap_no[i]
                    and dist[i] is not None and dist[i] > 500
                    and (not laps or abs(laps[-1] - v) > 1e-6)):
                laps.append(v)
    if len(laps) < 3:
        # Fallback für alte Logs ohne lap_no/lap_distance
        prev = None
        for v in lap_time:
            if v is not None and v > 30 and v != prev:
                laps.append(v)
            if v is not None:
                prev = v
    if len(laps) < 3:
        return out
    best = min(laps)
    med = sorted(laps)[len(laps) // 2]
    delta = (med - best) / best * 100.0
    if delta > 1.0:
        out.append(Finding(
            "consistency", "consistency", "low",
            {"de": f"Rundenzeiten schwanken um {delta:.1f} % zwischen Best- ({best:.2f} s) und Mittellap ({med:.2f} s).",
             "en": f"Lap times vary by {delta:.1f} % between best ({best:.2f} s) and median lap ({med:.2f} s)."},
            [{"de": "Setup-Schritte einzeln testen und nur beibehalten, wenn die Streuung sinkt.",
              "en": "Test setup changes one at a time and keep them only if the spread shrinks."}],
            data={"delta_pct": round(delta, 1)}))
    return out


def rule_aero(session, ctx):
    """0.9.4.0: Abtriebsbalance aus dem Lenkaufwand Schnell- vs. Langsamkurven.

    Physik: In Schnellkurvenlastet der Abtrieb, in Langsamkurven spielt er
    kaum eine Rolle. Benötigt das Auto in Schnellkurven deutlich mehr
    Lenkwinkel pro g Querbeschleunigung als in Langsamkurven, fehlt Abtrieb
    vorn (hecklastige Aero-Balance); wird das Heck in Schnellkurven bei
    kleinem Lenkaufwand unruhig (viele Korrekturen), fehlt Abtrieb hinten.
    """
    out = []
    if not (session.has("steer") and session.has("g_lat") and session.has("speed")):
        return out
    speed, steer, glat = session.col("speed"), session.col("steer"), session.col("g_lat")
    n = min(len(speed), len(steer), len(glat))
    fast_pg, slow_pg = [], []
    prev_fast = None
    prev_d = None
    fast_corrections = 0
    for i in range(n):
        s, g, st = speed[i], glat[i], steer[i]
        if (s is None or g is None or st is None
                or abs(g) < 0.8 or s < ctx.min_speed):
            continue
        pg = abs(st) / max(abs(g), 0.1)
        if s >= ctx.aero_fast_speed:
            fast_pg.append(pg)
            if prev_fast is not None:
                d = st - prev_fast
                if prev_d is not None and prev_d * d < 0 and abs(d) > 0.5:
                    fast_corrections += 1
                prev_d = d
            prev_fast = st
        elif s <= ctx.aero_slow_speed:
            slow_pg.append(pg)
    if len(fast_pg) < ctx.aero_min_samples or len(slow_pg) < ctx.aero_min_samples:
        return out
    fast_avg = sum(fast_pg) / len(fast_pg)
    slow_avg = sum(slow_pg) / len(slow_pg)
    if slow_avg <= 0.2:
        return out
    ratio = fast_avg / slow_avg
    time = session.col("time")
    duration_min = ((time[-1] - time[0]) / 60.0) if len(time) > 1 and time[0] is not None and time[-1] is not None else 1.0
    fast_corr_min = fast_corrections / max(duration_min, 1e-9)
    if ratio > 1.4:
        out.append(Finding(
            "aero_understeer", "aero", "medium",
            {"de": f"Zu viel Lenkaufwand in Schnellkurven ({fast_avg:.1f}° pro g über {ctx.aero_fast_speed:.0f} km/h "
                   f"gegenüber {slow_avg:.1f}° pro g in Langsamkurven) — Abtriebsbalance ist zu hecklastig.",
             "en": f"Excess steering effort in fast corners ({fast_avg:.1f}° per g above {ctx.aero_fast_speed:.0f} km/h "
                   f"vs. {slow_avg:.1f}° per g in slow corners) — aero balance is too rear-heavy."},
            [{"de": "Frontflügel eine Stufe höher (R3E-Menü: Aero).",
              "en": "Raise front wing one step (R3E menu: Aero)."},
             {"de": "Alternativ Heckflügel eine Stufe niedriger — senkt Luftwiderstand und hält Abtrieb vorn.",
              "en": "Alternatively lower rear wing one step — less drag, keeps front downforce."}],
            data={"fast_steer_per_g": round(fast_avg, 1),
                  "slow_steer_per_g": round(slow_avg, 1),
                  "ratio": round(ratio, 2),
                  "fast_speed": ctx.aero_fast_speed}))
    elif ratio < 0.7 and fast_corr_min > 6.0:
        out.append(Finding(
            "aero_oversteer", "aero", "medium",
            {"de": f"Heck in Schnellkurven unruhig ({fast_corr_min:.1f} Lenkkorrekturen/min bei "
                   f"{fast_avg:.1f}° pro g) — Abtrieb hinten fehlt.",
             "en": f"Rear is nervous in fast corners ({fast_corr_min:.1f} steering corrections/min at "
                   f"{fast_avg:.1f}° per g) — rear downforce is missing."},
            [{"de": "Heckflügel eine Stufe höher (R3E-Menü: Aero).",
              "en": "Raise rear wing one step (R3E menu: Aero)."},
             {"de": "Stabi hinten eine Stufe weicher, falls mehr Abtrieb nicht erwünscht.",
              "en": "Soften rear anti-roll bar one step if more downforce is not wanted."}],
            data={"fast_steer_per_g": round(fast_avg, 1),
                  "slow_steer_per_g": round(slow_avg, 1),
                  "ratio": round(ratio, 2),
                  "fast_corrections_per_min": round(fast_corr_min, 1),
                  "fast_speed": ctx.aero_fast_speed}))
    return out


RULES = [rule_tyre_temps, rule_handling, rule_aero, rule_brakes, rule_ride_height, rule_consistency]
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def analyze(session, ctx=None):
    ctx = ctx or Ctx()
    # 1.7.0: Fahrzeugname aus dem Coachlog-Meta (falls vorhanden)
    if not getattr(ctx, "vehicle", ""):
        try:
            ctx.vehicle = (getattr(session, "meta", None) or {}).get("vehicle") or ""
        except Exception:
            pass
    findings = []
    # 1.1.0: kurvenweise Balance-Analyse geht vor; mit yaw-Kanälen ersetzt
    # sie die Lenkwinkel-/Aero-Heuristiken (desselbe Signale, echte Messung).
    from .balance import analyze_balance
    bal = analyze_balance(session, ctx)
    findings.extend(bal)
    bal_us_fast = any(f.rule == "balance_understeer" and f.data.get("band") == "fast"
                     for f in bal)
    for rule in RULES:
        if bal and rule is rule_handling:
            continue
        if bal_us_fast and rule is rule_aero:
            continue
        findings.extend(rule(session, ctx))
    findings.sort(key=lambda f: SEVERITY_ORDER.get(f.severity, 3))
    return findings
