"""Unit tests for the integrity detector."""

from __future__ import annotations

from sandbox.core.engine import CLEAN_CODE_CHECKSUM, CLEAN_MODULES
from sandbox.core.events import EventType, GameEvent, IntegrityReport
from sandbox.detectors.base import Verdict
from sandbox.detectors.integrity import IntegrityDetector


def _report(tick: int, *, checksum: str = CLEAN_CODE_CHECKSUM, modules=CLEAN_MODULES, debugger=False):
    payload = IntegrityReport(
        tick=tick,
        t=tick / 64.0,
        player_id="p1",
        code_checksum=checksum,
        loaded_modules=tuple(modules),
        debugger_present=debugger,
    )
    return GameEvent(EventType.INTEGRITY, tick, tick / 64.0, "p1", payload)


def test_clean_integrity_is_clean():
    det = IntegrityDetector()
    [result] = det.analyze([_report(0), _report(64)], ["p1"])
    assert result.verdict is Verdict.CLEAN
    assert not result.signals


def test_blocked_module_flags_cheating():
    det = IntegrityDetector()
    bad_modules = (*CLEAN_MODULES, "x_overlay.dll")
    [result] = det.analyze([_report(0, modules=bad_modules)], ["p1"])
    assert result.verdict is Verdict.CHEATING
    assert any("Block-listed" in s.summary for s in result.signals)


def test_checksum_mismatch_flags_cheating():
    det = IntegrityDetector()
    [result] = det.analyze([_report(0, checksum="0badc0de" * 4)], ["p1"])
    assert result.verdict is Verdict.CHEATING
    assert any("checksum mismatch" in s.summary.lower() for s in result.signals)
