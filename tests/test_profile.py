# -*- coding: utf-8 -*-
"""Tests fuer die 1.7.1-Profil-Datenbank (r3e_coach.profile)."""

from r3e_coach import profile


class FakeSession:
    """Minimal-Session: nur has/col/meta/__len__, wie die Analyse sie nutzt."""

    def __init__(self, n=600, front=80.0, rear=60.0, speed=120.0, vehicle="Clio Cup"):
        self.meta = {"vehicle": vehicle}
        self._cols = {
            "speed": [speed] * n,
            "tyre_temp_fl": [front - 5 + (i % 7) * 0.5 for i in range(n)],
            "tyre_temp_fr": [front + 5 - (i % 7) * 0.5 for i in range(n)],
            "tyre_temp_rl": [rear + 3 for i in range(n)],
            "tyre_temp_rr": [rear - 3 for i in range(n)],
        }

    def has(self, c):
        return c in self._cols

    def col(self, c):
        return self._cols.get(c, [])

    def __len__(self):
        return len(self._cols["speed"])


def test_warm_stats_basic():
    st = profile.warm_stats(FakeSession(front=80, rear=60))
    assert st is not None
    assert abs(st["front"] - 80.0) < 1.5
    assert abs(st["rear"] - 60.0) < 0.5


def test_warm_stats_needs_tyre_channels():
    class Empty:
        meta = {}
        def has(self, c):
            return False
        def col(self, c):
            return []
        def __len__(self):
            return 0
    assert profile.warm_stats(Empty()) is None


def test_windows_need_min_sessions(tmp_path):
    p = str(tmp_path / "profiles.json")
    assert profile.learn(FakeSession(front=80, rear=60), "Clio Cup", p)
    assert profile.learn(FakeSession(front=82, rear=61), "Clio Cup", p)
    assert profile.windows("Clio Cup", p) is None  # erst 2 Sessionen
    assert profile.learn(FakeSession(front=84, rear=59), "Clio Cup", p)
    w = profile.windows("clio cup", p)
    assert w is not None and w["sessions"] == 3
    assert w["front"] == (74.0, 90.0)  # Median 82 +/- 8
    assert w["rear"] == (52.0, 68.0)


def test_windows_reject_inconsistent(tmp_path):
    p = str(tmp_path / "profiles.json")
    for front, rear in ((80, 60), (81, 60), (82, 61)):
        assert profile.learn(FakeSession(front=front, rear=rear), "Clio Cup", p)
    assert profile.windows("Clio Cup", p) is not None
    assert profile.learn(FakeSession(front=100, rear=40), "Clio Cup", p)
    assert profile.windows("Clio Cup", p) is None  # Spread > 12 C


def test_learn_without_vehicle(tmp_path):
    p = str(tmp_path / "profiles.json")
    assert profile.learn(FakeSession(), "", p) is False


def test_rule_uses_learned_window():
    from r3e_coach import rules
    ctx = rules.Ctx(vehicle="Clio Cup", tyre_windows={
        "front": (74.0, 90.0), "rear": (52.0, 68.0), "sessions": 3})
    findings = rules.rule_tyre_temps(FakeSession(front=95, rear=66), ctx)
    wins = [f for f in findings if f.rule == "tyre_temp_window"]
    assert len(wins) == 1
    assert wins[0].data["learned"] is True
    assert "gelernt aus 3" in wins[0].text["de"]


def test_rule_falls_back_to_fixed_window():
    from r3e_coach import rules
    ctx = rules.Ctx(vehicle="Clio Cup")  # Festfenster (40, 95)
    findings = rules.rule_tyre_temps(FakeSession(front=95, rear=66), ctx)
    assert [f for f in findings if f.rule == "tyre_temp_window"] == []
