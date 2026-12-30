import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent.parent
sys.path.insert(0, str(HERE))
import phones

STORIES = json.loads((HERE / "stories.json").read_text())


def test_every_story_has_a_reason_a_source_and_at_least_two_tests():
    assert [s["n"] for s in STORIES] == list(range(1, 13))
    for s in STORIES:
        assert s["why"] and s["from"] and len(s["tests"]) >= 2
        assert all(len(t) == 3 and all(t) for t in s["tests"])


def test_nobody_waits_longer_than_they_can_stand_and_nobody_rings_after_closing():
    log = phones.one_week("today", np.random.default_rng(3))
    assert all("08:30" <= c["time"] < "17:00" for c in log)
    assert max(c["attempt"] for c in log) <= 4


def test_with_nobody_ringing_twice_and_endless_staff_everyone_is_answered(monkeypatch):
    # three people on the phones and very few calls, so there should be almost no queue
    monkeypatch.setattr(phones, "CALLS_AN_HOUR", {h: 2 for h in range(8, 17)})
    log = phones.one_week("text and third person", np.random.default_rng(3))
    assert np.mean([c["answered"] == "yes" for c in log]) > 0.95


def test_the_texts_only_take_away_the_calls_they_can_deal_with():
    log = phones.one_week("text", np.random.default_rng(3), text_take_up=1)
    assert not {c["reason"] for c in log} & set(phones.BY_TEXT)
