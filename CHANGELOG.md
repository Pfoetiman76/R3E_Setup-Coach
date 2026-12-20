# Changelog

## 1.1.0.0 (20.12.2026) — Kurvenweise Balance-Analyse aus den gefahrenen Runden

- NEU: `balance.py` — der Coach liest jetzt aus den 44-Spalten-Coachlogs (yaw, lap_distance, tire_grip) echte Fahrzustände statt aus Session-Mittelwerten zu raten:
  - Gierrate (aus der yaw-Spur, ±180°-Wrap aufgelöst) gegen die kinematische Gierrate (g_lat·g/v) — Vorzeichen-Konvention pro Session automatisch kalibriert (R3E 3.6: g_lat ist zur Gierrate invertiert, live an der Nürburgring-Clio-Session verifiziert)
  - Untersteuern: absolute Lenkwinkel in der stabilen Kurvenmitte (>12° bei ≥0,8 g) und Ausreißer-Kurven gegen den Band-Median (Langsam-/Mittel-/Schnellkurven)
  - Übersteuern: Gegenlenk-Ereignisse (Lenkrad gegen die Gierrichtung) und Gierrate über der kinematischen in der stabilen Kurvenmitte
  - Reifen: Rest-Grip-Spreizung Vorder-/Hinterachse (tire_wear_axle) und links/rechts je Achse (tire_wear_side) aus den letzten 20 % der Session
- `channels.py`: Auflösung der neuen Kanäle (yaw, pitch, roll, lap_distance, lap_no, pos_x/y/z, downforce, tyre_grip/tyre_wear je Rad)
- `rules.py`/`advice.py`: neue Fundstellen mappen auf konkrete Setup-Schritte — Langsamkurven-Untersteuern → Stabi vorne weicher, Schnellkurven → Frontflügel hoch, Übersteuern → Stabi hinten weicher (Schnellkurven zusätzlich Heckflügel), Achs-Verschleiß → Front/Heck entlasten, Seiten-Spreizung → Sturz je Seite
- Mit yaw-Kanälen ersetzt die Kurven-Analyse die alte Lenkwinkel-Heuristik (`rule_handling`); Aero-Regel entfällt, wenn Schnellkurven-Untersteuern bereits gemessen ist. Alte 24-Spalten-Logs laufen unverändert über die alten Regeln
- 12 neue Tests (`test_balance.py`: Gierraten-Wrap, Vorzeichen-Kalibrierung, neutrale/untersteuernde/übersteuernde Sessions, Empfehlungs-Mapping, Grip-Spreizungen)


## 1.0.0.2 (18.12.2026) — Pflichtboxenstop + Motor-Aus-Hinweis

- NEU: Pflichtboxenstop-Schalter im Pitstop-Reiter ( persistent in der Config): erzwingt "mindestens 2 Reifen wechseln" in der Empfehlung, auch ohne Verschleiß-Anlass
- NEU: Motor-Aus-Hinweis bei jedem Stopp mit Tanken/Reifenwechsel (als Grund im Reiter und als `announce`-Feld in der PitBoss-JSON für die Sprachausgabe bei der Boxeneinfahrt)
- 3 neue Tests (Pflichtboxenstop, Motor-Hinweis, announce-Feld)

## 1.0.0.1 (18.12.2026) — Practice-Fix + PitBoss-Handoff

- Training/Practice liefert keine Renndistanz mehr: Die Restzeit des Practice-Fensters wurde vorher mit dem Schätzwert zu absurden "Runden" hochgerechnet (live beobachtet: "ca. 713,7 Runden" am Bathurst); jetzt zeigt der Reiter nur die Messwerte und "Training — keine Renndistanz"
- NEU: JSON-Handoff für PitBoss R3E (VR-Overlay): Der Coach schreibt die aktuelle Empfehlung (Tank, Verbrauch, Verschleiß, nachtanken, Reifen, Gründe, Zeitstempel) bei jedem Update in `r3e-coach-pitstop.json` neben die Config — Polling-Schnittstelle für die PitBoss-VR-Tafel
- 3 neue Tests (Practice-Verhalten, Practice-LiveFrame, Handoff-Felder)

## 1.0.0.0 (18.12.2026) — Rekorder 44 Spalten + Pitstop-Strategie

### Schritt A: Rekorder 44 Spalten
- `recorder.py`/`r3e_shared.py`: 20 neue Kanäle (Position/Orientierung, lap_distance, Runde, Fuel, Reifen-Grip/-Verschleiß, Abtrieb) für Streckenkarte, 3D-Replay und Boxenstopp-Strategie
- Alte 24-Spalten-Logs bleiben lesbar; Verbraucher müssen fehlende Spalten als "nicht vorhanden" behandeln
- `laps_total` und `session_minutes_left` als Frame-Attribute für die Live-Strategie
- Live verifiziert per Referenzfahrt Nürburgring GP (Audi R8 LMS Ultra)

### Schritt B: Pitstop-Reiter
- Neu: `strategy.py` — Qt-freie Strategie-Engine aus dem Prototyp `r3e_pitstop.py`
  - Verbrauch je Runde per Eigenmessung aus den Fuel-Werten der Rundenanfänge; der Spiel-Schätzer (`fuel_per_lap`) ist nur Fallback (live verifiziert: Spiel meldete 3,19 L, echt waren 1,95 L)
  - Reifen: Bestwert des Restgrips je Runde als Verschleiß-Referenz (kalte Reifen und Stillstand zählen nicht)
- GUI-Reiter 4 "Pitstop" mit eigenem 1-Hz-Poll: Tank, Verbrauch, Verschleiß je Ecke, Empfehlung (nachtanken/Reifen) mit Begründung
- Neu: `tests/test_strategy.py` mit 17 Tests

## 0.9.4.0 — Aero-Beratung
- Front-/Heckflügel auf dem Setup-Zettel
