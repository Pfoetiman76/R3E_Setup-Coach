"""0.7.0: Konkrete, priorisierte Setup-Hinweise aus den Fundstellen.

Kombiniert die Diagnosen des Regelwerks mit den gespeicherten Setup-Werten
aus setups.json: Wo ein aktueller Wert vorliegt, nennt der Coach ein
konkretes Ziel (z. B. "Stabi vorne: 4 → 3" oder "Bremsbalance: 56 % → 54 %"),
sonst eine klar gerichtete Stufenänderung ("eine Stufe weicher").

1.1.0: Abbildung der kurvenweisen Balance-Fundstellen (balance.py):
Langsamkurven-Untersteuern -> mechanisch (Stabi vorn), Schnellkurven-
Untersteuern -> Aero (Frontflügel), Übersteuern -> Stabi hinten bzw.
Heckflügel.

Qt-frei, reine Python-Standardbibliothek — dieselben Regeln wie
parser/rules/store (R3E-Datenkonzept).
"""

from .rules import adjustable_fields

ADVICE_HEADER = {
    "de": "Empfohlene nächste Schritte (priorisiert — oben zuerst testen):",
    "en": "Recommended next steps (prioritized — test the top one first):",
}

NO_ADVICE = {
    "de": "Keine konkreten Setup-Änderungen abgeleitet.",
    "en": "No concrete setup changes derived.",
}

LABELS = {
    "arb_front": {"de": "Stabi vorne", "en": "Front anti-roll bar"},
    "arb_rear": {"de": "Stabi hinten", "en": "Rear anti-roll bar"},
    "ride_height_front": {"de": "Fahrzeughöhe vorn", "en": "Front ride height"},
    "ride_height_rear": {"de": "Fahrzeughöhe hinten", "en": "Rear ride height"},
    "wing_front": {"de": "Frontflügel", "en": "Front wing"},
    "wing_rear": {"de": "Heckflügel", "en": "Rear wing"},
    "camber_front": {"de": "Sturz vorne", "en": "Front camber"},
    "camber_rear": {"de": "Sturz hinten", "en": "Rear camber"},
    "brake_bias": {"de": "Bremsbalance", "en": "Brake bias"},
    "pressure_front": {"de": "Reifendruck vorne", "en": "Front tyre pressure"},
    "pressure_rear": {"de": "Reifendruck hinten", "en": "Rear tyre pressure"},
}

UNITS = {
    "brake_bias": "%",
    "pressure_front": "kPa",
    "pressure_rear": "kPa",
}


def _num(v):
    if isinstance(v, bool):
        return None
    return v if isinstance(v, (int, float)) else None


def _fmt(v):
    return f"{v:g}"


def _label(field, lang):
    return LABELS.get(field, {}).get(lang, field)


def _unit(field):
    return UNITS.get(field, "")


def _is_pressure(field):
    return field in ("pressure_front", "pressure_rear")


def _disp(field, v):
    """Anzeigewert: Reifendruck intern bar, Anzeige kPa (1.8.0.1,
    wie im R3E-Setup-Bildschirm)."""
    return v * 100.0 if (_is_pressure(field) and v is not None) else v


def _item(rule, severity, field, current, target, text):
    return {
        "rule": rule,
        "severity": severity,
        "field": field,
        "current": current,
        "target": target,
        "text": text,
    }


def _with_value(rule, severity, field, current, target, direction_de, direction_en,
                reason_de, reason_en):
    unit = _unit(field)
    suffix = f" {unit}" if unit else ""
    cur_s = f"{_fmt(_disp(field, current))}{suffix}"
    tgt_s = f"{_fmt(_disp(field, target))}{suffix}"
    label_de, label_en = _label(field, "de"), _label(field, "en")
    return _item(rule, severity, field, current, target,
                 {"de": f"{label_de}: {cur_s} → {tgt_s} ({direction_de}; Grund: {reason_de}).",
                  "en": f"{label_en}: {cur_s} → {tgt_s} ({direction_en}; reason: {reason_en})."})


def _without_value(rule, severity, field, change_de, change_en):
    label_de, label_en = _label(field, "de"), _label(field, "en")
    return _item(rule, severity, field, None, None,
                 {"de": f"{label_de} {change_de}.",
                  "en": f"{label_en} {change_en}."})


def _step_advice(rule, severity, field, delta, word_de, word_en, reason_de, reason_en, chassis):
    """Stufenfeld (Stabi/Fahrzeughöhe): Ziel = aktueller Wert ± 1 Stufe."""
    current = _num((chassis or {}).get(field))
    if current is not None:
        return _with_value(rule, severity, field, current, current + delta,
                           f"eine Stufe {word_de}", f"one step {word_en}",
                           reason_de, reason_en)
    return _without_value(rule, severity, field,
                          f"eine Stufe {word_de}", f"one step {word_en}")


def _delta_advice(rule, severity, field, delta, reason_de, reason_en, values):
    """Zielfeld mit Einheit (Druck, Bremsbalance): Ziel = aktueller Wert + delta."""
    current = _num((values or {}).get(field))
    unit = _unit(field)
    amount = _fmt(_disp(field, float(abs(delta))))
    word_de, word_en = ("erhöhen", "raise") if delta > 0 else ("senken", "lower")
    if current is not None:
        return _with_value(rule, severity, field, current, current + delta,
                           f"{word_de} um {amount} {unit}", f"{word_en} by {amount} {unit}", reason_de, reason_en)
    return _without_value(rule, severity, field,
                          f"um {amount} {unit} {word_de}", f"{word_en} by {amount} {unit}")


STATE_WORDS = {
    "cold": {"de_word": "erhöhen", "en_word": "raise", "state_de": "Reifen zu kalt",
             "state_en": "tyres too cold"},
    "hot": {"de_word": "senken", "en_word": "lower", "state_de": "Reifen zu heiß",
            "state_en": "tyres too hot"},
}


def _pressure_window_advice(rule, severity, state, tires, axle=None):
    words = STATE_WORDS.get(state, STATE_WORDS["hot"])
    out = []
    # 1.1.0.1: Fenster-Finding ist achsenspezifisch -> nur diese Achse raten
    if axle == "front":
        fields = ("pressure_front",)
    elif axle == "rear":
        fields = ("pressure_rear",)
    else:
        fields = ("pressure_front", "pressure_rear")
    for field in fields:
        current = _num((tires or {}).get(field))
        delta = +0.1 if state == "cold" else -0.1
        if current is not None:
            out.append(_with_value(rule, severity, field, current, current + delta,
                                   f"{words['de_word']} um 10 kPa", f"{words['en_word']} by 10 kPa",
                                   words["state_de"], words["state_en"]))
        else:
            out.append(_item(
                rule, severity, field, None, None,
                {"de": f"{_label(field, 'de')} um 10 kPa {words['de_word']} ({words['state_de']}).",
                 "en": f"{_label(field, 'en')} {words['en_word']} by 10 kPa ({words['state_en']})."}))
    return out


def build_advice(findings, chassis=None, tires=None, vehicle=None):
    """Priorisierte concrete Änderungsvorschläge aus Finding-Objekten.

    chassis/tires: gespeicherte Werte aus setups.json (optional). Ohne
    gespeicherte Werte bleibt der Hinweis eine Stufenangabe. Die
    Reihenfolge folgt den Fundstellen (analyze sortiert bereits high → low).
    vehicle: Fahrzeugname (Meta) — filtert Vorschläge auf die im Spiel
    einstellbaren Parameter (rules.adjustable_fields, 1.7.0.2).
    """
    chassis = chassis or {}
    tires = tires or {}
    out = []
    for f in findings:
        data = getattr(f, "data", None) or {}
        rule, sev = f.rule, f.severity
        if sev == "low":
            # 1.7.0: low = Hinweis (Streckengeometrie, FWD-normal) —
            # keine Setup-Aenderung, keine Advice.
            continue
        if rule == "understeer":
            out.append(_step_advice(rule, sev, "arb_front", -1, "weicher", "softer",
                                    "Untersteuern in Kurven", "understeer in corners", chassis))
            out.append(_delta_advice(rule, sev, "brake_bias", +2.0,
                                      "Untersteuern in Kurven", "understeer in corners", chassis))
        elif rule == "oversteer":
            out.append(_step_advice(rule, sev, "arb_rear", -1, "weicher", "softer",
                                    "Übersteuerneigung des Hecks", "rear oversteer tendency", chassis))
        elif rule == "aero_understeer":
            # 0.9.4.0: Abtriebsbalance zu hecklastig — mehr Abtrieb vorn
            # (oder weniger hinten, wenn Luftwiderstand zählt).
            out.append(_step_advice(rule, sev, "wing_front", +1, "höher", "higher",
                                    "hoher Lenkaufwand in Schnellkurven — Abtrieb vorn fehlt",
                                    "excess steering effort in fast corners — front downforce missing",
                                    chassis))
            out.append(_step_advice(rule, sev, "wing_rear", -1, "niedriger", "lower",
                                    "Alternative zu mehr Frontabtrieb: Heckflügel senken",
                                    "alternative to more front downforce: lower the rear wing",
                                    chassis))
        elif rule == "aero_oversteer":
            # 0.9.4.0: Heck in Schnellkurven unruhig — Abtrieb hinten fehlt.
            out.append(_step_advice(rule, sev, "wing_rear", +1, "höher", "higher",
                                    "Heck in Schnellkurven unruhig — Abtrieb hinten fehlt",
                                    "nervous rear in fast corners — rear downforce missing",
                                    chassis))
        elif rule == "balance_understeer":
            # 1.1.0: gemessene Kurven-Analyse — Schnellkurven Aero, sonst mechanisch
            band = data.get("band", "slow")
            if band == "fast":
                out.append(_step_advice(rule, sev, "wing_front", +1, "höher", "higher",
                                        "Untersteuern in Schnellkurven (Gierraten-Messung) — Abtrieb vorn fehlt",
                                        "understeer in fast corners (yaw-rate measurement) — front downforce missing",
                                        chassis))
            else:
                out.append(_step_advice(rule, sev, "arb_front", -1, "weicher", "softer",
                                        "Untersteuern beim Einlenken (Gierraten-Messung)",
                                        "understeer on corner entry (yaw-rate measurement)",
                                        chassis))
        elif rule == "balance_oversteer":
            # 1.1.0: Heck begrenzt — mechanisch, in Schnellkurven zusätzlich Aero
            out.append(_step_advice(rule, sev, "arb_rear", -1, "weicher", "softer",
                                    "Übersteuern des Hecks (Gierraten-/Gegenlenk-Messung)",
                                    "rear oversteer (yaw-rate/countersteer measurement)",
                                    chassis))
            if data.get("band") == "fast":
                out.append(_step_advice(rule, sev, "wing_rear", +1, "höher", "higher",
                                        "Übersteuern in Schnellkurven — Abtrieb hinten fehlt",
                                        "oversteer in fast corners — rear downforce missing",
                                        chassis))
        elif rule == "tire_wear_axle":
            # 1.1.0: Achs-Verschleiß aus Rest-Grip — Balance-Arbeit lenken
            direction = data.get("direction", "front")
            if direction == "front":
                out.append(_step_advice(rule, sev, "arb_front", -1, "weicher", "softer",
                                        "Vorderachse nutzt sich schneller ab — Front entlasten",
                                        "front axle wears faster — unload the front",
                                        chassis))
            else:
                out.append(_step_advice(rule, sev, "arb_rear", -1, "weicher", "softer",
                                        "Hinterachse nutzt sich schneller ab — Heck entlasten",
                                        "rear axle wears faster — unload the rear",
                                        chassis))
        elif rule == "tire_wear_side":
            # 1.1.0: Rest-Grip-Spreizung je Achse — Sturz-Seite korrigieren
            axle = data.get("axle", "front")
            field = "camber_front" if axle == "front" else "camber_rear"
            lower = data.get("lower", "left")
            low_de = "linken" if lower == "left" else "rechten"
            low_en = "left" if lower == "left" else "right"
            axle_de = "vorne" if axle == "front" else "hinten"
            axle_en = "front" if axle == "front" else "rear"
            out.append(_item(rule, sev, field, None, None,
                             {"de": f"Sturz {axle_de} auf der {low_de} Seite um eine Stufe negativer — "
                                    f"der Reifen dort trägt mehr Last (Rest-Grip-Spreizung).",
                              "en": f"One step more negative camber {axle_en} on the {low_en} side — "
                                    f"that tyre carries more load (remaining-grip split)."}))
        elif rule == "brake_balance":
            direction = data.get("direction", "too_front")
            delta = -2.0 if direction == "too_front" else +2.0
            reason_de = ("vordere Bremsscheiben deutlich heißer als hintige"
                         if direction == "too_front"
                         else "hintere Bremsscheiben deutlich heißer als vordere")
            reason_en = ("front brake discs much hotter than rears"
                         if direction == "too_front"
                         else "rear brake discs much hotter than fronts")
            out.append(_delta_advice(rule, sev, "brake_bias", delta,
                                     reason_de, reason_en, chassis))
        elif rule == "tyre_temp_balance":
            direction = data.get("direction", "front_hot")
            field = "pressure_front" if direction == "front_hot" else "pressure_rear"
            reason_de = ("Vorderreifen deutlich heißer" if direction == "front_hot"
                         else "Hinterreifen deutlich heißer")
            reason_en = ("front tyres much hotter" if direction == "front_hot"
                         else "rear tyres much hotter")
            out.append(_delta_advice(rule, sev, field, -0.1, reason_de, reason_en, tires))
        elif rule == "tyre_temp_side":
            hot = data.get("hotter", "left")
            hot_de = "links" if hot == "left" else "rechts"
            hot_en = "left" if hot == "left" else "right"
            out.append(_item(rule, sev, None, None, None,
                             {"de": f"Reifendruck auf der heißeren Seite ({hot_de}) um 10 kPa senken — "
                                    f"die Strecke belastet diese Seite stärker.",
                              "en": f"Lower tyre pressure on the hotter side ({hot_en}) by 10 kPa — "
                                    f"the track loads that side more."}))
        elif rule == "tyre_temp_window":
            out.extend(_pressure_window_advice(rule, sev, data.get("state", "hot"), tires,
                                               data.get("axle")))
        elif rule == "bottoming":
            for field in ("ride_height_front", "ride_height_rear"):
                out.append(_step_advice(rule, sev, field, +1, "höher", "higher",
                                        "Fahrzeug schlägt auf Geraden durch",
                                        "car bottoms out on straights", chassis))

    # 1.8.0: Auto-Filter — nur Parameter vorschlagen, die im Spiel fuer
    # dieses Auto auch einstellbar sind (3 Stufen: Auto -> Klasse ->
    # universeller Fallback). Ohne Fahrzeugangabe (alte Logs) keine
    # Einschraenkung.
    allowed = adjustable_fields(vehicle) if vehicle else None
    if allowed is not None:
        out = [a for a in out
               if not a.get("field") or a["field"] in allowed]

    # 1.1.0.3: Redundanz-Filter. Band-Findings desselben Signals (z. B.
    # Untersteuern in Langsam- UND Mittelkurven) mappen auf dieselbe Änderung
    # ("Stabi vorne weicher"), weitere Regeln können dasselbe Setup-Feld
    # erneut nennen. Jedes Setup-Feld landet nur EINMAL in der Liste — die
    # erste (= wichtigste, analyze sortiert high→low) Nennung gewinnt. Das
    # entfernt auch widersprüchliche Zweit-Empfehlungen am selben Feld.
    # Freitext-Hinweise ohne Feld (z. B. Reifendruck je Seite) werden über
    # ihren Wortlaut entdoppelt.
    seen = set()
    uniq = []
    for a in out:
        key = a.get("field") or (a.get("text") or {}).get("de", "")
        if key in seen:
            continue
        seen.add(key)
        uniq.append(a)
    return uniq


def advice_dicts(advice, lang="de"):
    """Maschinenlesbar (Persistenz immer Deutsch — wie finding_dicts)."""
    return [
        {
            "rule": a["rule"],
            "severity": a["severity"],
            "field": a["field"],
            "current": a["current"],
            "target": a["target"],
            "text": a["text"].get(lang, a["text"].get("de", "")),
        }
        for a in advice
    ]


def render_lines(advice, lang="de"):
    """Nummerierte Zeilen (ohne Kopfzeile) für Bericht/GUI."""
    return [f"{i}) {a['text'].get(lang, a['text'].get('de', ''))}"
            for i, a in enumerate(advice, 1)]
