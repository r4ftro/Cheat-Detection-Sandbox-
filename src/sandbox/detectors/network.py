"""Network anomaly detector — sequence-number rewinds and RTT outliers."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from itertools import pairwise

from sandbox.core.events import EventType, GameEvent, NetworkPacket
from sandbox.detectors.base import Detector, DetectorResult, Signal, Verdict


@dataclass
class NetworkDetector(Detector):
    name: str = "network"
    description: str = "Detects sequence rewinds, gaps, and RTT outliers in client packets."
    rewind_threshold: int = 1
    rtt_outlier_z: float = 4.0

    def educational_summary(self) -> str:
        return (
            "Per-client packet sequence numbers must be monotonically increasing in "
            "honest play. Rewinds indicate replay attacks or attempts to confuse "
            "server-side hit registration. Sustained RTT spikes are weaker evidence "
            "but combined with other signals can support a lag-switch verdict."
        )

    def _analyze_player(self, packets: list[NetworkPacket]) -> DetectorResult:
        if not packets:
            return DetectorResult(self.name, "", Verdict.CLEAN, 0.0, [])
        signals: list[Signal] = []
        rewinds = 0
        for prev, curr in pairwise(packets):
            if curr.seq <= prev.seq:
                rewinds += 1
        if rewinds >= self.rewind_threshold:
            signals.append(
                Signal(
                    detector=self.name,
                    player_id=packets[0].player_id,
                    tick=packets[-1].tick,
                    t=packets[-1].t,
                    severity=min(1.0, 0.5 + 0.1 * rewinds),
                    summary=f"{rewinds} packet sequence rewinds observed",
                    explanation=(
                        "The client's packet sequence numbers regressed multiple times. "
                        "Honest UDP clients monotonically increment their sequence; "
                        "rewinds suggest replay or duplicated packets aimed at "
                        "confusing server-side reconciliation."
                    ),
                    evidence={"rewinds": rewinds, "samples": len(packets)},
                )
            )

        rtts = [p.rtt_ms for p in packets]
        if len(rtts) > 16:
            mean = statistics.mean(rtts)
            stdev = statistics.pstdev(rtts) or 1.0
            outliers = [r for r in rtts if (r - mean) / stdev > self.rtt_outlier_z]
            if len(outliers) > len(rtts) * 0.05:
                signals.append(
                    Signal(
                        detector=self.name,
                        player_id=packets[0].player_id,
                        tick=packets[-1].tick,
                        t=packets[-1].t,
                        severity=0.5,
                        summary=f"{len(outliers)} RTT outliers (z>{self.rtt_outlier_z})",
                        explanation=(
                            "An unusual number of round-trip-time samples sit far "
                            "above the player's own baseline — a possible lag switch."
                        ),
                        evidence={
                            "outlier_count": len(outliers),
                            "samples": len(rtts),
                            "baseline_mean_ms": round(mean, 2),
                        },
                    )
                )

        verdict = Verdict.CLEAN
        confidence = 0.0
        if signals:
            confidence = min(1.0, 0.45 + 0.1 * len(signals))
            verdict = Verdict.CHEATING if rewinds >= 3 else Verdict.SUSPICIOUS
        return DetectorResult(self.name, packets[0].player_id, verdict, confidence, signals)

    def analyze(self, events: list[GameEvent], player_ids: list[str]) -> list[DetectorResult]:
        by_player: dict[str, list[NetworkPacket]] = {pid: [] for pid in player_ids}
        for ev in events:
            if ev.type is EventType.PACKET and ev.player_id in by_player:
                by_player[ev.player_id].append(ev.payload)
        results = []
        for pid in player_ids:
            res = self._analyze_player(by_player[pid])
            res.player_id = pid
            results.append(res)
        return results
