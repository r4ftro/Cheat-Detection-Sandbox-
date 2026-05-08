"""Smoke tests for the simulation engine."""

from __future__ import annotations

from sandbox.core.events import EventType
from sandbox.scenarios import load_scenario


def test_clean_baseline_produces_events():
    sim = load_scenario("clean_baseline", seed=7)
    assert sim.event_count > 0
    snaps = sim.events_by_type(EventType.SNAPSHOT)
    inputs = sim.events_by_type(EventType.INPUT)
    integrity = sim.events_by_type(EventType.INTEGRITY)
    assert len(snaps) > 100
    assert len(inputs) > 100
    assert len(integrity) > 0
    # Hero exists in every scenario.
    assert any(e.player_id == "hero" for e in snaps)


def test_simulation_is_deterministic():
    a = load_scenario("aimbot", seed=42)
    b = load_scenario("aimbot", seed=42)
    assert a.event_count == b.event_count
    # Compare a few sample events.
    for ea, eb in list(zip(a.events, b.events, strict=False))[:200]:
        assert ea.type == eb.type
        assert ea.tick == eb.tick
        assert ea.player_id == eb.player_id
