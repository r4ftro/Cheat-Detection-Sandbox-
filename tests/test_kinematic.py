"""Unit tests for the kinematic detector."""

from __future__ import annotations

from sandbox.core.events import EventType, GameEvent, PlayerSnapshot
from sandbox.core.world import Vector3, WorldRules
from sandbox.detectors.base import Verdict
from sandbox.detectors.kinematic import KinematicDetector


def _snapshot(tick: int, t: float, x: float) -> GameEvent:
    snap = PlayerSnapshot(
        tick=tick,
        t=t,
        player_id="p1",
        position=Vector3(x, 0.0, 0.0),
        velocity=Vector3(0.0, 0.0, 0.0),
        yaw=0.0,
        pitch=0.0,
    )
    return GameEvent(EventType.SNAPSHOT, tick, t, "p1", snap)


def test_clean_movement_is_clean():
    rules = WorldRules()
    det = KinematicDetector(rules=rules)
    events = [_snapshot(i, i * rules.tick_dt, i * rules.tick_dt * 5.0) for i in range(64)]
    [result] = det.analyze(events, ["p1"])
    assert result.verdict is Verdict.CLEAN
    assert not result.signals


def test_sustained_speed_gets_flagged():
    rules = WorldRules()
    det = KinematicDetector(rules=rules, sustain_ticks=3)
    # Move 0.4 m per tick (~25.6 m/s, far above the 12 m/s air cap).
    events = [_snapshot(i, i * rules.tick_dt, i * 0.4) for i in range(20)]
    [result] = det.analyze(events, ["p1"])
    assert result.verdict is Verdict.CHEATING
    assert any("over-budget" in s.summary for s in result.signals)
