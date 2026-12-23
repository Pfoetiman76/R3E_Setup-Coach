# -*- coding: utf-8 -*-
"""Einstiegspunkt fuer die GUI-Exe (PyInstaller).

1.8.1.1: Neuer Name! Das alte Entry-Script hiess 'r3e-coach-gui.py' -
PyInstaller normalisiert es zum Modulnamen 'r3e_coach_gui', der mit dem
Paket-Modul r3e_coach.gui kollidiert: der Build lief mit aktuelleren
PyInstaller-Versionen durch, die App stürzte beim Start ab mit
"cannot import name 'main_gui' from 'r3e_coach_gui'". Ein Name ohne
Ueberschneidung mit r3e_coach-Modulen verhindert das dauerhaft.
"""

from r3e_coach.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["gui"]))
