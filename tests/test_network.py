"""Unit tests for the network detector."""

from __future__ import annotations

from sandbox.core.events import EventType, GameEvent, NetworkPacket
from sandbox.detectors.base import Verdict
from sandbox.detectors.network import NetworkDetector


def _packet(tick: int, seq: int, rtt: float = 20.0):
    p = NetworkPacket(tick=tick, t=tick / 64.0, player_id="p1", seq=seq, kind="state", rtt_ms=rtt)
    return GameEvent(EventType.PACKET, tick, tick / 64.0, "p1", p)


def test_monotonic_sequence_is_clean():
    det = NetworkDetector()
    events = [_packet(i, i) for i in range(64)]
    [result] = det.analyze(events, ["p1"])
    assert result.verdict is Verdict.CLEAN
    assert not result.signals


def test_repeated_rewinds_flag_cheating():
    det = NetworkDetector(rewind_threshold=1)
    events = []
    seq = 0
    for tick in range(50):
        seq += 1
        if tick % 10 == 0 and tick > 0:
            seq -= 5
        events.append(_packet(tick, seq))
    [result] = det.analyze(events, ["p1"])
    assert result.verdict in (Verdict.SUSPICIOUS, Verdict.CHEATING)
    assert result.signals
