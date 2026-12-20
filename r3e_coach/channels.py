import re

CORNERS = ("fl", "fr", "rl", "rr")


def normalize(name):
    return re.sub(r"[^a-z0-9]+", "", str(name).lower())


BASE_PATTERNS = {
    "time": [r"^time$", r"^sessiontime$", r"^racetime$", r"^elapsedtime$"],
    "lap_time": [r"^laptime$", r"^lastlaptime$", r"^prevlaptime$"],
    "speed": [r"^speed$", r"^gpsspeed$", r"^vehiclespeed$", r"^carspeed$", r"^velocity$", r"^drivespeed$"],
    "throttle": [r"^throttle$", r"^throttlepos(?:ition)?$", r"^accelerator(?:pos)?$", r"^apps$"],
    "brake": [r"^brake$", r"^brakepress(?:ure)?$", r"^brakepos(?:ition)?$"],
    "steer": [r"^steeringangle$", r"^steerangle$", r"^steer$", r"^steering$", r"^handwheelangle$", r"^steeredangle$"],
    "g_lat": [
        r"^glat$", r"^latg$", r"^gforcelat$", r"^gforcey$",
        r"^latacc(?:el(?:eration)?)?$", r"^lateralacc(?:el(?:eration)?)?$", r"^accellat$",
    ],
    "g_long": [
        r"^glong$", r"^longg$", r"^gforcelong$", r"^gforcex$",
        r"^longacc(?:el(?:eration)?)?$", r"^longitudinalacc(?:el(?:eration)?)?$", r"^accellong$",
    ],
    # 1.1.0: Kanäle der 44-Spalten-Coachlogs für die Kurven-Analyse
    "yaw": [r"^yaw$", r"^heading$", r"^orientationyaw$"],
    "pitch": [r"^pitch$", r"^orientationpitch$"],
    "roll": [r"^roll$", r"^orientationroll$"],
    "lap_distance": [r"^lapdistance$", r"^distancelap$", r"^lapdist$"],
    "lap_no": [r"^lapno$", r"^lapnumber$", r"^lapnum$"],
    "pos_x": [r"^posx$", r"^positionx$", r"^x$"],
    "pos_y": [r"^posy$", r"^positiony$", r"^y$"],
    "pos_z": [r"^posz$", r"^positionz$", r"^z$"],
    "downforce": [r"^downforcen$", r"^downforce$", r"^aerodownforce$"],
}

CORNER_STEMS = {
    "tyre_temp": ["tyretemp", "tiretemp"],
    "tyre_press": ["tyrepress", "tirepress", "tp"],
    "brake_temp": ["braketemp", "brakedisktemp", "brakedisctemp"],
    "susp_travel": ["susptravel", "suspensiontravel", "wheely", "susppos", "rideheight"],
    # 1.1.0: Rest-Grip (R3E liefert 1.0 = frisch) je Rad
    "tyre_grip": ["tyregrip", "tiregrip"],
    "tyre_wear": ["tyrewear", "tirewear"],
}


def _corner_regex(stem):
    c = "|".join(CORNERS)
    suffix = r"(?:[imo]|inner|centre|center|outer)?"
    return re.compile(rf"^(?:{re.escape(stem)}({c})|(?:{c}){re.escape(stem)}){suffix}$")


CORNER_REGEXES = [(kind, [(stem, _corner_regex(stem)) for stem in stems])
                  for kind, stems in CORNER_STEMS.items()]


def _match_base(norm):
    for key, patterns in BASE_PATTERNS.items():
        for pat in patterns:
            if re.match(pat, norm):
                return key
    return None


def resolve(names):
    mapping = {}
    for i, name in enumerate(names):
        norm = normalize(name)
        if not norm:
            continue
        base = _match_base(norm)
        if base:
            mapping.setdefault(base, []).append(i)
            continue
        for kind, regexes in CORNER_REGEXES:
            for stem, rx in regexes:
                m = rx.match(norm)
                if m:
                    mapping.setdefault(f"{kind}_{m.group(1)}", []).append(i)
                    break
    return mapping
