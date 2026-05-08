"""Unit tests for the behavioral / macro detector."""

from __future__ import annotations

import random

from sandbox.core.events import EventType, GameEvent, InputSample
from sandbox.detectors.base import Verdict
from sandbox.detectors.behavioral import BehavioralDetector


def _input(tick: int, fire: bool) -> GameEvent:
    sample = InputSample(tick=tick, t=tick / 64.0, player_id="p1", mouse_dx=0.0, mouse_dy=0.0, fire=fire)
    return GameEvent(EventType.INPUT, tick, tick / 64.0, "p1", sample)


def test_periodic_clicks_are_flagged_as_macro():
    det = BehavioralDetector(min_clicks=8, max_cv_for_macro=0.05, min_entropy_bits=1.0)
    # One click every 6 ticks for 12 cycles.
    events = []
    for tick in range(0, 6 * 12):
        events.append(_input(tick, fire=(tick % 6 == 0)))
    [result] = det.analyze(events, ["p1"])
    assert result.verdict is Verdict.CHEATING
    assert result.signals
    sig = result.signals[0]
    assert sig.evidence["coefficient_of_variation"] == 0.0


def test_human_jitter_is_not_flagged():
    det = BehavioralDetector(min_clicks=8)
    rng = random.Random(0)
    events = []
    next_click = 12
    for tick in range(400):
        fire = tick == next_click
        events.append(_input(tick, fire=fire))
        if fire:
            next_click += rng.randint(8, 30)
    [result] = det.analyze(events, ["p1"])
    assert result.verdict is Verdict.CLEAN


def test_too_few_clicks_does_not_flag():
    det = BehavioralDetector(min_clicks=10)
    events = [_input(tick, fire=(tick in (0, 6, 12))) for tick in range(20)]
    [result] = det.analyze(events, ["p1"])
    assert result.verdict is Verdict.CLEAN
