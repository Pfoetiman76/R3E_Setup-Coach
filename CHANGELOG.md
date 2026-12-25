# Changelog

## 1.8.2.0 (25.12.2026) — Fenster frei skalierbar (wie PitBoss)

- NEU Das Fenster ist beliebig in der Groesse veraenderbar (Ecke ziehen), Minimalgroesse 680x460
- Die zuletzt gewaehlte Fenstergroesse wird in der Config gespeichert (window_width/window_height) und beim naechsten Start wiederhergestellt
- Inhalt waechst mit dem Fenster: Analysetext, Setup-Tabelle, Pitstop-Gruende, Karte und Speed-Graph fuellen die Flaeche aus

## 1.8.1.3 (24.12.2026) — Fix: gui.py war im Build abgeschnitten (Start-Absturz)

- FIX Seit 1.8.1.0 stuerzte die App direkt nach dem Start ab ("cannot import name 'main_gui' from 'r3e_coach.gui'"): die gui.py im Repository war bei einem frueheren Datei-Upload bei ~64 KB abgeschnitten worden - alles dahinter fehlte (inklusive main_gui), der Build kompilierte die unvollstaendige GUI mit
- gui.py ist wieder vollstaendig (2034 Zeilen) - damit sind Profil-Datenbank (1.8.1.0), Entry-Umbenennung (1.8.1.1) und mock-Engine-Fix (1.8.1.2) erstmals wirklich in der ausgelieferten App
- NEU Regressionstest test_gui_source.py: prueft per ast.parse, dass gui.py vollstaendig geparst werden kann und main_gui definiert ist - ein abgeschnittener Upload faellt sofort in den Tests auf

## 1.8.1.2 (23.12.2026) — Fix: TTS waehlte die stumme mock-Engine

- FIX Die Sprachausgabe blieb stumm, obwohl der Engine-Scan jetzt Stimmen fand: Qts Test-Engine 'mock' meldet immer 2 Fake-Stimmen und wurde als erste Engine mit Stimmen gewaehlt — sie erzeugt aber keinen Ton. Die mock-Engine wird jetzt uebersprungen (im Log vermerkt), es gewinnt sapi oder winrt mit echten Stimmen.

## 1.8.1.1 (23.12.2026) — Fix: Absturz beim Start (Entry-Script-Kollision)

- FIX Die App stürzte nach der Installation beim Start ab ("cannot import name 'main_gui' from 'r3e_coach_gui'"): PyInstaller normalisiert das Entry-Script r3e-coach-gui.py zum Modulnamen r3e_coach_gui, der mit dem Paket-Modul r3e_coach.gui kollidiert — bei aktuellen PyInstaller-Versionen überschattete das Entry-Script das echte gui-Modul
- Das Entry-Script heisst jetzt coach_gui_entry.py (kollidierungsfrei mit allen r3e_coach-Modulen); Workflows und build_exe.bat umgestellt

## 1.8.1.0 (23.12.2026) — Profil-Datenbank: gelernte Reifen-Warmwerte

- NEU Der Coach lernt aus jeder analysierten Session die Reifen-Warmwerte je Auto (letzte 30 % der Session, nur rollende Samples, Vorder-/Hinterachse getrennt) und speichert sie in tyre_profiles.json neben den anderen Dateien
- Ab 3 Sessionen je Auto ersetzt das gelernte Achs-Fenster das feste Kalibrierungsfenster — der Reifen-Check bewertet dann gegen deine eigenen Warmwerte (Meldung: "Ziel X–Y °C (gelernt aus N eigenen Sessionen)")
- Vorder- und Hinterachse bekommen getrennte Fenster (bei Fronttrieblern wie dem Clio lag das alte Sammelfenster deshalb so weit auseinander)
- Zu uneinheitliche Sessionen (Streuung der Achs-Mittel > 12 °C) verhindern ein gelerntes Fenster — dann bleibt das Festfenster
- Ohne Fahrzeugname im Log oder bei zu kurzen Sessionen passiert nichts (Festfenster bleibt)

## 1.8.0.7 (23.12.2026) — TTS-Fix: Qt-6.8-API

- FIX Sprachausgabe fand nie Stimmen: ab Qt 6.8 heißt die Methode voices() nicht mehr so, sondern availableVoices() (locale-gefiltert) bzw. allVoices() — der Engine-Scan rief die alte Methode auf und brach bei jeder Engine mit AttributeError ab (im r3e-coach-error.log sichtbar)
- Der Scan nutzt jetzt availableVoices() mit Fallback auf voices()/allVoices(), setzt bevorzugt ein deutsches Locale und wählt weiterhin die deutsche Stimme

## 1.8.0.6 (23.12.2026) — Mikrofon-Auswahl + TTS-Diagnose

- NEU Dropdown „Mikrofon:" im Pitstop-Reiter: Eingabegerät fest wählbar (z. B. VR-Headset statt „Virtual Desktop Audio TTS", das sich als Windows-Standard setzt) — Auswahl wird gespeichert und beim Start wieder angewendet
- Statuszeile zeigt das gewählte Mikrofon
- TTS-Engines schreiben jetzt Diagnose in r3e-coach-error.log (verfügbare Engines, Stimmenzahl je Engine, Fehlergrund) — falls die Sprachausgabe stumm bleibt, steht die Ursache im Log

## 1.8.0.5 (23.12.2026) — Update-Suche im Hintergrund

- NEU Der Coach sucht jetzt alle 30 Minuten im Hintergrund nach Updates — der „Update installieren"-Button erscheint von selbst, ohne die App vorher schließen und neu starten zu müssen
- Der Download läuft weiterhin im Hintergrund; nur für den eigentlichen Tausch der Exe startet die App kurz automatisch neu (Windows sperrt laufende Exe-Dateien)

## 1.8.0.4 (23.12.2026) — TTS: Stimmen-Scan über alle Engines

- FIX Sprachausgabe stumm trotz „TTS: sapi, 0 Stimmen": der Coach probiert jetzt alle TTS-Engines (sapi, winrt, …) und nimmt die erste mit Stimmen — die winrt-Engine sieht die modernen Windows-OneCore-Stimmen, die der alten sapi-Engine fehlen
- Deutsche Stimme wird bevorzugt, Lautstärke auf 100 %
- Neue klare Meldung, wenn Windows wirklich gar keine Stimme hat: „TTS: keine Stimme gefunden - Windows: Einstellungen, Zeit und Sprache, Sprache Deutsch, Sprachoptionen, Stimme hinzufügen"

## 1.8.0.3 (22.12.2026) — Titel: „AI generated"

- CHANGE Fenstertitel jetzt „R3E Setup-Coach <Version> – AI generated" (statt „AI modified") auf Marcels Wunsch

## 1.8.0.2 (22.12.2026) — Mikro-Test-Crash diagnostizierbar + stummer Sprach-Bugfix

- FIX Crash beim Mikro-Test-Button (Programm schloss sich ohne Meldung): Mikro-Test komplett abgesichert — jede Exception wird protokolliert und als Meldung angezeigt statt die App zu beenden
- NEU Fehler-Log `r3e-coach-error.log` neben der Config: schreibt ab jetzt auch bei NATIVEN Abstürzen (PortAudio/VOSK/Qt) einen Traceback aller Threads (faulthandler) — die Ursache ist nachlesbar statt nur „Programm weg“
- NEU Audio-/VOSK-Fehler in voice.py (Aufnahme starten/schließen, Erkennung) landen im selben Log statt still zu verschwinden
- FIX Sprach-Antworten bei unverstandenem Befehl blieben STILL: `t`-Variable wurde vor ihrer Definition benutzt (NameError, vom Callback verschluckt) — jetzt kommt hörbar „Sprachbefehl nicht verstanden“ wie beabsichtigt

## 1.8.0.1 (22.12.2026) — Reifendruck in kPa + Sprachsteuerung hörbar diagnostizierbar

- FIX Reifendruck jetzt überall in **kPa** wie im R3E-Setup-Bildschirm (intern bleibt bar gespeichert, Anzeige ×100, z. B. „173 kPa → 163 kPa, senken um 10 kPa")
- FIX Sprachsteuerung „passiert nichts": unverstandene/leere Eingabe war STILL (nur unsichtbarer Text im Reiter) — jetzt per TTS hörbar: „Sprachbefehl nicht verstanden — bitte wiederholen" bzw. „Nichts gehört — Mikrofon prüfen"
- NEU Button „Mikro-Test": nimmt 3 Sekunden auf und liest den erkannten Text vor — damit hörst du sofort, ob das Mikrofon (VR!) überhaupt ankommt
- Statuszeile zeigt das Windows-Standard-Eingabegerät („— Mikro: <Name>") — wenn dort nicht dein VR-Mikro steht, ist das die Ursache
- Ursachen-Verdacht aus der Ferne: Piep kam an (Ausgabe OK), aber die Erkennung lieferte nichts — vermutlich nimmt der Coach das falsche Eingabegerät auf

## 1.8.0.0 (21.12.2026) — 3-Stufen-Modell: Auto → Klasse → sicherer Fallback

- NEU Fahrzeugklassen-Eintrag GT3/GTR3 aus Setup-Screenshots (Ford Mustang GT3 EVO DTM): Stabi, Sturz, Reifendruck, Bremsbalance, Bodenfreiheit vorn/hinten, Heckflügel und Elektronik (TC/ABS) einstellbar — KEIN Frontflügel (Feld wird gefiltert)
- NEU Klassen-Eintrag STCC/Super Touring: alles einstellbar, keine Filterung (Marcels Angabe)
- NEU universeller Fallback für unbekannte Autos: nur noch Sturz und Reifendruck (bei praktisch jedem R3E-Auto einstellbar) — der Coach schlägt nie Parameter vor, die das Auto nicht hat
- Recherche-Ergebnis eingebaut: Die einstellbaren Setup-Optionen sind in keiner lesbaren Spieldatei hinterlegt (Shared Memory: keine, GameData .jca: verschlüsselt, r3e-data.json: nur Namen/IDs, gespeicherte .svm-Setups: verschlüsselt, Entropie 7,96 Bit/Byte) — die Tabelle ist damit die einzige belastbare Quelle

## 1.7.0.2 (21.12.2026) — Nur Vorschläge, die das Auto auch erlaubt

- NEU Auto-spezifische Whitelist der einstellbaren Setup-Parameter (aus Marcels Clio-Setup-Screenshots): Der Coach schlägt beim Clio nur noch Stabi vorn/hinten, Sturz, Reifendruck und Bodenfreiheit hinten vor
- FIX beim Clio werden keine Vorschläge mehr gemacht, die im Spiel gar nicht einstellbar sind: Bremsbalance (fix!), Flügel, Federraten, Dämpfer, Gangübersetzungen
- Andere Autos ohne bekannte Whititelist laufen wie bisher (keine Einschränkung)
- GUI und CLI geben das Fahrzeug aus dem Coachlog an die Advice-Logik durch

## 1.7.0.1 (21.12.2026) — Reifen-Fenster nach dem großen R3E-Update kalibriert

- KALIBRIERT Reifen-Temperatur-Fenster an die Realität nach dem Historic Update (21.10.2026): Patch-Note „GT3 tyres heat up less and cool down faster" — Community-Telemetrie zeigt settelnde 60–72 °C statt des angezeigten 85-°C-Optimums
- GT3/GTR3-Fenster von 80–105 °C auf 60–85 °C korrigiert, GT4 auf 60–90 °C, DTM auf 70–105 °C, Cup-Klassen auf 60–95 °C
- Clio-Fenster aus echten Coachlogs kalibriert (Portimão/Dijon, Warmrunden): Front 61–87 °C, Heck 35–54 °C (FWD-üblich) → Fenster 40–95 °C; normale Clio-Runden lösen KEINE Reifen-Meldungen mehr aus
- Untergrenzen generell gesenkt: gemeldet wird nur noch bei wirklich abnorm kalten (oder heißen) Reifen statt bei normalem Kaltlauf der Heckachse

## 1.7.0.0 (21.12.2026) — Auto-spezifische Analyse stattimmergleicher Vorschläge

- NEU die Analyse kennt jetzt das Fahrzeug aus dem Coachlog (Meta `vehicle`) und passt das Reifen-Temperatur-Zielfenster pro Auto an (z. B. Clio/MX-5 65–90 °C, GT3/GTR3 80–105 °C, DTM 85–110 °C; Standard 75–100 °C)
- FIX „immer dieselben Vorschläge": Front-Reifen heißer als Heck ist bei Fronttrieblern (Clio, MX-5, Golf …) normal und wird nur noch als Hinweis gezeigt — ohne Stabi-/Druck-Empfehlung
- FIX Links/rechts-Temperatur-Schere ist Streckengeometrie (Kurvenrichtungen) — jetzt Hinweis ohne „Druck auf der heißeren Seite senken"-Standardvorschlag
- Relative Schwellen statt fixer Werte: Achs-Schere erst ab max(5 °C, 8 % des Temperaturniveaus), Seite ab max(4 °C, 6 %)
- Alte Logs ohne Fahrzeugname laufen mit Standardfenster weiter

## 1.6.2.0 (21.12.2026) — Audio-Diagnose: Piep/TTS sichtbar testen

- NEU Button „Audio-Test" im Pitstop-Reiter: spielt den Piepston UND spricht einen TTS-Testsatz — du hörst sofort, ob beides ankommt
- Statuszeile zeigt jetzt die TTS-Diagnose: welche Engine und wie viele Stimmen gefunden wurden (z. B. „TTS: sapi, 3 Stimmen" oder „TTS: keine Stimme gefunden")
- Piep-Fehler werden nicht mehr still schluckt: landen sichtbar in der Statuszeile („Piep fehlgeschlagen: …")
- Falls TTS keine Stimme findet: Meldung „TTS nicht verfügbar — keine Stimme gefunden"

## 1.6.1.0 (21.12.2026) — Piepston bei PTT + Wiederholung des Gesagten

- NEU kurzer Bestätigungston (880 Hz, 90 ms) sobald Push-to-Talk startet — man hört sofort, dass die Aufnahme läuft (sounddevice, Hintergrund-Thread; Fallback: System-Beep)
- NEU der Coach spricht das erkannte Kommando per TTS zurück, bevor die Antwort kommt — so hörst du sofort, ob die Erkennung stimmt

## 1.6.0.0 (21.12.2026) — Wheel-/Buttonbox-Button als Push-to-Talk

- NEU Button „Lernen …" neben dem PTT-Tastenfeld: 10 Sekunden lang die gewünschte Taste ODER einen Wheel-/Buttonbox-Button drücken — der Coach merkt sich beides (Tastatur via keyboard, Gamepad-Buttons via pygame/SDL)
- Wheel-Buttons kommen bei den meisten Rädern/Buttonboxen als DirectInput/Gamepad an, nicht als Tastatur — deshalb zusätzliches pygame-Polling (30 ms, GUI-Thread), das auch in VR funktioniert
- Belegung wird als „joy:<Gerät>:<Button>" gespeichert (oder wie bisher als Tastenname z. B. f9); pygame ist optional und im Installer gebündelt

## 1.5.3.1 (21.12.2026) — Start-Crash-Fix 1.5.3.0

- FIX: 1.5.3.0 startete nicht („'CoachGui' object has no attribute 'pit_menu_ctrl'") — der Pitstop-Reiter liest die MFD-Tasten-Felder aus pit_menu_ctrl, das aber erst nach dem Tab-Bau angelegt wurde. Controller wird jetzt vor dem Tab-Bau erzeugt.

## 1.5.3.0 (21.12.2026) — MFD-Tasten konfigurierbar (wie im Spiel hinterlegbar)

- NEU Gruppe „MFD-Tasten (wie im Spiel belegt)" im Pitstop-Reiter: 6 Felder (MFD an/aus, Auswählen, Hoch, Runter, Links, Rechts) analog zur Push-to-Talk-Taste
- Wer im Spiel andere Tasten als u/j/Pfeile belegt hat, trägt sie hier ein — die Tasten gelten für den Trockenlauf UND die echte Ausführung
- Gespeichert in der Config (pit_menu_keys), leer lassen = bisherige Standardbelegung (u, j, up, down, left, right)

## 1.5.2.1 (21.12.2026) — Trockenlauf-Protokoll sichtbar + als Datei

- NEU Trockenlauf-Protokoll im Pitstop-Reiter: nach „Boxenstopp vorbereiten …“ (Trockenlauf) zeigt ein read-only-Feld die geplante Tastenfolge nummeriert mit Taste und Grund (z. B. „1. U — MFD öffnen“, „9. up — Tankmenge +5 L (Schritt 2/4)“)
- Dieselbe Liste wird als r3e-coach-pitmenu-dryrun.log neben die Config-Datei geschrieben
- Damit ist endlich sichtbar, was der Trockenlauf plant, bevor der Haken „Pit-Menü automatisch einstellen“ scharf schaltet

## 1.5.2.0 (20.12.2026) — Push-to-Talk-Taste systemweit + klarere Sprachmodul-Meldung

- NEU konfigurierbare Push-to-Talk-Taste im Pitstop-Reiter (Feld „Push-to-Talk-Taste (systemweit, z. B. Buttonbox-Taste)"): beliebige Taste (z. B. f9, space, pause, scroll lock) wird global abgefragt — funktioniert auch, wenn das Coach-Fenster im Hintergrund oder in VR ist; Python-Bibliothek `keyboard` (optional, wird mit dem Installer gebündelt)
- Push-to-Talk läuft threadsicher über eine Qt-Signal-Brücke (keyboard ruft aus eigenem Thread, GUI reagiert im GUI-Thread)
- Leer lassen = nur der „Sprechen (gedrückt halten)"-Button, wie bisher
- KLARERE Statusmeldungen: „Sprachmodul (VOSK) fehlt in dieser Installation — bitte die aktuelle Version installieren" (VOSK fehlt) vs. „Sprachmodell-Ordner fehlt — Installer ab 1.5.1.0 legt ihn automatisch mit" (Modell fehlt); Tippfehler „sounddate" behoben
- NEU Erklärtext im Pitstop-Reiter: Pit-Menü = Boxen-Menü im Spiel (Tankmenge, Reifen); Trockenlauf (Standard) plant/protokolliert die Tastenfolge nur, es geht nichts ans Spiel — erst mit gesetztem Haken wird die Sequenz wirklich ins Spiel getippt

## 1.5.1.0 (20.12.2026) — VOSK-Sprachmodell direkt im Installer

- Das deutsche VOSK-Modell (vosk-model-small-de-0.15, ~45 MB, Apache-2.0) wird vom Release-Workflow heruntergeladen und dem App-Ordner beigelegt — Zip-Bundle UND Installer enthalten ihn, das manuelle Herunterladen und Entpacken entfällt komplett
- Nach der Installation liegt der Modellordner automatisch neben der Exe und die Sprachsteuerung ist sofort bereit
- Lizenzhinweis: Modell von alphacephei.com/vosk/models, Apache-2.0

## 1.5.0.0 (20.12.2026) — Sprachmodul direkt in der Exe (VOSK + sounddevice im Build)

- FIX: `pip install vosk sounddevice` hilft bei der installierten Exe nicht — die Pakete müssen in den Build. `vosk` + `sounddevice` sind jetzt Teil des Build-Extras (`pip install .[exe]`) und PyInstaller packt beide mit (`--collect-all vosk --collect-all sounddevice`), damit libvosk und PortAudio in der onedir-Exe landen
- `find_vosk_model`: keine Laufwerks-Enumeration mehr (war unnötig langsam); Modellordner neben der Setup-Coach-Exe wird gefunden, Fallbacks Home und Documents
- Einrichtung beim Anwender: deutsches VOSK-Modell (z. B. vosk-model-small-de-0.15, ~45 MB) von alphacephei.com/vosk/models herunterladen, ZIP entpacken und den Modellordner neben die R3E-Setup-Coach.exe legen — die Sprachsteuerung zeigt dann „bereit"
- Ohne Modellordner startet die App unverändert, die Statusmeldung im Pitstop-Reiter sagt, was fehlt

## 1.4.0.1 (20.12.2026) — KI-Hinweis im Fenstertitel + PayPal-Spende-Button

- NEU KI-Hinweis im Fenstertitel: „R3E Setup-Coach <Version> – AI modified" (die App ist KI-unterstützt gebaut/angepasst; analog PitBoss)
- NEU „Spende ☕"-Button in der Statusleiste (neben „Update installieren") öffnet https://www.paypal.me/MWijnandts im Browser
- Beide Funktionen waren als PR #32/#33 bereits gemergt, sind aber beim 1.2.0.0-Viewer-Patch verloren gegangen (der Patch basierte auf einem gui.py-Stand ohne sie) — jetzt wiederhergestellt und dauerhaft im Hauptstand verankert

## 1.4.0.0 (20.12.2026) — Sprachsteuerung Push-to-Talk + M3 Pit-Menü-Automatik

- NEU Reiter 4, Gruppe **„Sprachsteuerung (Push-to-Talk)"**: Button gedrückt halten, sprechen, loslassen — offline erkennnt mit VOSK (deutsch, ~45 MB, CPU, optional: `pip install r3e-setup-coach[voice]`), deutscher vosk-model-Ordner einfach neben die App legen. Ohne VOSK startet und läuft der Coach unverändert weiter (Statusmeldung zeigt, was fehlt)
- Befehlssatz (deutsch): „Wie viel Sprit habe ich noch?" / „Tank Status", „Reifenstatus", „Empfehlung vorlesen", **„Boxenstopp vorbereiten X Liter (und Reifen wechseln)"**, „Pflichtboxenstop an/aus", „Abbrechen"; Zahlen als Ziffern oder ausgeschrieben (fünfzehn, zweiundzwanzig). Antworten als Text im Reiter und per Sprachausgabe (Qt-TextToSpeech, wenn im System verfügbar)
- NEU `r3e_coach/pitmenu.py` (M3): Pit-Menü-Automatik über die von Marcel in R3E zugewiesenen MFD-Tasten (U = MFD, J = Auswählen, Pfeiltasten = Navigation); Pit-Request und Begrenzer bleiben auf der Buttonbox. Sequenz (MFD öffnen → Pit-Register → Reifen → Tanken in 5-L-Schritten → bestätigen) datengetrieben als Plan, **standardmäßig Trockenlauf**: „Boxenstopp vorbereiten" plant und protokolliert die Tastensequenz, ohne etwas zu senden; der Schalter „Pit-MFD automatisch einstellen" schaltet scharf (pydirectinput, im Hintergrund-Thread, Speicherung in der Config). Vor dem ersten Live-Einsatz Trockenlauf verifizieren
- Tastendrücke über injizierbaren Treiber (`_LoggingDriver` Trockenlauf / `PyDirectInputDriver` echt) — pydirectinput ist keine Pflichtabhängigkeit, pitmenu.py importiert auch ohne es sauber
- `voice.py`: reiner Text-Parser (Qt-frei, vollständig getestet) getrennt von der Audio-Engine; Umlaute werden bei der Normalisierung transliteriert (ä→ae, ü→ue …), damit „fünfzehn" aus VOSK verlässlich als 15 Liter erkannt wird
- 15 neue Tests (test_voice.py); ohne VOSK im Test-Umfeld läuft die Engine passiv (begin_utterance liefert False, wirft nie)

## 1.3.0.0 (20.12.2026) — Viewer P3: 3D-Replay als eigenständige HTML exportieren

- NEU Knopf **„3D-Replay exportieren"** im Viewer-Reiter: erzeugt aus dem geladenen Coachlog und der gewählten Runde (A) plus Referenzrunde (B = schnellste gültige Runde, orange Ghost) eine vollständig eigenständige Offline-HTML-Datei `<name>_3d-replay.html` neben der Aufzeichnung und öffnet sie im Browser — keine Installation, kein Server, kein Three.js, läuft auch offline auf jedem Rechner (P3 der Viewer-Roadmap)
- NEU `r3e_coach/replay3d.py`: eingebettete, um Platzhalter erweiterte Vorlage des 3D-Replay-Design-Previews (Canvas-2D-3D-Projektion): Play/Pause, variable Rate, Follow-Cam, Kanal-Toggles, Minimap, Höhenprofil, HUD, Gap-Graph, Balance-Färbung, Doppelwände in Farbpaaren (dunkel = Runde A, hell = Runde B)
- Gap = kumulative Zeitdifferenz beim Passieren gleicher lap_distance (t_A − t_B, >0 = A langsamer) — wie im Rundenauswahl-Design festgelegt
- `viewer.py`: optionale Replay-Kanäle pos_y (Höhe), throttle, brake, steer, g_lat (Fallback 0); FIX im Index-Mapping, damit pos_y aus 44-Spalten-Logs tatsächlich geladen wird
- Daten reduziert gerundet (Zeit ms, Speed 0,1 km/h, Kanäle 2 Dezimalen), nan durch letzten endlichen Wert ersetzt; unersetzte Platzhalter werfen einen Fehler statt eine kaputte Seite zu schreiben
- 6 neue Tests (test_replay3d.py); Echtdaten-Verifikation: Nürburgring GP Clio Runde 6 (102,05 s) vs. Runde 10 (100,99 s, Referenz), 349 KB HTML, Höhendaten 82,9–116,0 m korrekt

## 1.2.0.0 (20.12.2026) — Viewer P1.1: Streckenkarte und Speed-Graph mit Klick-Sync

- NEU Reiter "5) Viewer (Karte & Graph)": lädt ein 44-Spalten-Coachlog und zeigt Streckenkarte (pos_x/pos_z) und Speed-Graph (Speed über lap_distance) nebeneinander — Karte oder Graph anklicken setzt denselben Marker synchron in beiden Ansichten (Klick-Sync, P1.1 der Viewer-Roadmap)
- NEU `r3e_coach/viewer.py` (Qt-frei): Runden-Segmentierung mit Gültigkeitsregel — nur Runden mit lap_distance-Reset an der Ziellinie (Start ≤ 50 m) und voller Distanz werden bewertet; Standstart-Fenster-Artefakte (Start bei 322 m) und am Datenende abgeschnittene letzte Runden sind ungültig
- Rundenauswahl wie im Viewer-Design festgelegt: Runde A per Dropdown (jede Runde, ungültige markiert), Referenzrunde B = automatisch die schnellste gültige Runde der Session (orange eingezeichnet); Vorauswahl ist die Referenzrunde
- Rundenzeit bevorzugt aus dem lap_time-Kanal am Rundenende, Fallback Zeitdifferenz über die Runde (10 % Toleranz)
- Alte 24-Spalten-Logs ohne Positionsdaten werden mit klarer Meldung abgelehnt
- 10 neue Tests (test_viewer.py); Echtdaten-Verifikation an der Nürburgring-Clio-Session (R4 ungültig per Standstart, R5 101,75 s als gültige Referenz, abgeschnittene letzte Runde wird korrekt verworfen)


## 1.1.0.3 (20.12.2026) — Stabi-Redundanz in den priorisierten Schritten behoben

- FIX Redundanz in "Empfohlene nächste Schritte": Band-Findings desselben Signals (z. B. Untersteuern in Langsam- UND Mittelkurven) mappten auf dieselbe Änderung, sodass "Stabi vorne eine Stufe weicher" (und ebenso "Stabi hinten weicher") mehrfach in der Liste stand (Live-Beispiel Clio-Session: doppelt arb_front, doppelt arb_rear). `build_advice()` entdoppelt jetzt: Jedes Setup-Feld (Stabi, Flügel, Druck Achse, Bremsbalance, Fahrhöhe, Sturz) erscheint genau einmal — die erste, d. h. wichtigste Nennung gewinnt; widersprüchliche Zweit-Empfehlungen am selben Feld entfallen damit ebenfalls. Freitext-Hinweise ohne Feld (Druck je Seite) werden über den Wortlaut entdoppelt. Die Fundstellen selbst bleiben unverändert alle sichtbar, nur die Schrittliste ist sauber
- Betrifft GUI-Schrittliste, Setup-Zettel, JSON-Export und Bericht gleichermaßen (zentral in `advice.py`)



## 1.1.0.2 (20.12.2026) — PitBoss-Handoff: Pflichtboxenstop-Status

- NEU Feld `mandatory_pitstop` (bool) in der PitBoss-Handoff-JSON (`r3e-coach-pitstop.json`): PitBoss kann den Pflichtboxenstop aus Coach 1.0.0.2 jetzt auf der VR-Tafel anzeigen — das Flag wird aus der Strategie-Empfehlung abgeleitet (Grund "Pflichtboxenstop: mindestens 2 Reifen wechseln" in `reasons`). Abwärtskompatibel: PitBoss-Versionen ohne das Feld laufen unverändert weiter
- Test: Handoff enthält `mandatory_pitstop` korrekt False/True je nach Pflichtboxenstop-Einstellung



## 1.1.0.1 (20.12.2026) — Reifen-Hinweise: Widersprüche und Richtungsfehler behoben

- FIX `tyre_wear_axle` (Vorderachse): Text-Empfehlung war invertiert — "Balance-Arbeit nach vorne verlagern" (en: "shift balance work forward") bedeutet mehr Frontlast; korrekt ist **nach hinten** (en: rearward). Der konkrete Advice (Stabi vorne weicher) war bereits richtig. Zusätzlicher Hinweis, dass Rest-Grip auch den Temperatureffekt enthält
- FIX `tyre_temp_window`: Fenster wird jetzt **pro Achse** und nur über die **letzten 30 % der Session** bewertet statt als Gesamt-Ø über die ganze Session. Bisher zogen Warmfahrrunden und die kältere andere Achse (bei Fronttrieblern das Heck) den Ø unter das Fenster — Ergebnis war "Reifen insgesamt zu kalt → Druck rundum erhöhen" direkt neben "Vorderreifen heißer → Druck vorne senken", und vorne hoben sich beide auf
- FIX `tyre_temp_balance` (Front heißer): Deutung "zu viel Grip vorne / Schlupf hinten" ersetzt durch die realistische Ursache (Vorderachse leistet mehr Arbeit: Traktion, Bremsen, Lenken; bei Fronttrieblern normal). Flügel-Advice ("Frontflügel zurück oder Heckflügel hoch") entfernt — kollidierte mit der Untersteuer-Empfehlung "Frontflügel hoch" und ist für Autos ohne Aero-Setup nutzlos; stattdessen Stabi vorne weicher / Bremsbalance nach hinten. Heck-heißer-Zweig analog ohne Flügel
- FIX `rule_consistency`: bewertet nur noch vollständige Runden (lap_time direkt vor dem lap_no-Wechsel, >30 s, lap_distance >500 m). Bisher lieferten Fenster-Artefakte der lap_time-Spur (Reset mitten in der Runde, Standstart-Reste) Phantomen-Rundenzeiten wie "Best 10,000 s → 464,9 % Streuung". Alte Logs ohne lap_no/lap_distance nutzen den Fallback mit 30-s-Untergrenze
- `advice.py`: Druck-Fenster-Advice achsenspezifisch (nur die betroffene Achse, nicht mehr rundum)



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
