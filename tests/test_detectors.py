"""End-to-end detector tests against scenario simulations."""

from __future__ import annotations

import pytest

from sandbox.detectors.base import Verdict
from sandbox.scenarios import build_default_detection_engine, load_scenario


def _run(scenario: str, seed: int = 1337):
    sim = load_scenario(scenario, seed=seed)
    return build_default_detection_engine().analyze(sim)


def _hero(report):
    return next(p for p in report.players if p.player_id == "hero")


def _player(report, player_id: str):
    return next(p for p in report.players if p.player_id == player_id)


def _has_signal_from(player, detector_name: str) -> bool:
    return any(s.detector == detector_name for s in player.signals)


def test_clean_baseline_has_no_strong_signals():
    report = _run("clean_baseline")
    hero = _hero(report)
    assert hero.overall_verdict is not Verdict.CHEATING
    # No "cheating" verdict from any detector for the clean player.
    for r in hero.detector_results:
        assert r.verdict is not Verdict.CHEATING, (
            f"clean baseline produced a CHEATING verdict from {r.detector}: "
            f"{[s.summary for s in r.signals]}"
        )


@pytest.mark.parametrize(
    "scenario,detector,player_id",
    [
        ("aimbot", "statistical_aim", "hero"),
        ("speedhack", "kinematic", "hero"),
        ("triggerbot", "reaction_timing", "hero"),
        ("macro", "behavioral", "hero"),
        ("memory_tamper", "integrity", "hero"),
        ("packet_replay", "network", "hero"),
    ],
)
def test_each_cheat_is_caught_by_its_detector(scenario, detector, player_id):
    report = _run(scenario)
    player = _player(report, player_id)
    assert _has_signal_from(player, detector), (
        f"{scenario} produced no {detector} signals: "
        f"{[s.detector + ':' + s.summary for s in player.signals]}"
    )
    assert player.overall_verdict in (Verdict.SUSPICIOUS, Verdict.CHEATING)
    assert player.risk_score > 0.3


def test_all_in_one_flags_multiple_players():
    report = _run("all_in_one")
    flagged = [p for p in report.players if p.overall_verdict is not Verdict.CLEAN]
    # We expect at least four cheaters to be flagged.
    assert len(flagged) >= 4
    # Targets are clean by construction.
    targets = [p for p in report.players if p.player_id.startswith("target")]
    for target in targets:
        assert target.overall_verdict is Verdict.CLEAN, (
            f"target {target.player_id} should not be flagged but produced "
            f"{[s.detector + ':' + s.summary for s in target.signals]}"
        )
