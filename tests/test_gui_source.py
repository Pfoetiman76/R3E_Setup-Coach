import ast
from pathlib import Path

GUI = Path(__file__).resolve().parents[1] / "r3e_coach" / "gui.py"


def test_gui_source_complete():
    """1.8.1.3: gui.py muss vollstaendig parsen und main_gui definieren
    (ein bei ~64 KB abgeschnittener Upload wuerde hier sofort auffallen).
    """
    src = GUI.read_text(encoding="utf-8")
    tree = ast.parse(src)
    funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    classes = {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    assert "main_gui" in funcs
    assert "CoachGui" in classes


def test_gui_source_size():
    # Vollstaendige gui.py ist ~90 KB; abgeschnitten waere sie ~64 KB
    assert GUI.stat().st_size > 60000
