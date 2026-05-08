"""Statistical aim detector — flags impossible aim deltas at the moment of fire."""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

from sandbox.core.events import EventType, GameEvent, InputSample, ShotEvent
from sandbox.detectors.base import Detector, DetectorResult, Signal, Verdict


@dataclass
class StatisticalAimDetector(Detector):
    name: str = "statistical_aim"
    description: str = "Flags impossible mouse-flick velocities concentrated around fire events."
    snap_threshold_rad: float = math.radians(60.0)  # >60deg in 1/64 sec is super-human
    headshot_rate_threshold: float = 0.6  # >60% headshots is well above human baseline
    min_hits_for_headshot_signal: int = 8  # avoid flagging on tiny samples

    def educational_summary(self) -> str:
        return (
            "Aimbots show up in two statistical signatures. First, the angular "
            "velocity of the camera spikes massively in the tick the player fires "
            "(the 'snap'). Second, the headshot rate over a session sits well above "
            "what skill alone explains. We measure both and combine them."
        )

    def _analyze_player(
        self, inputs: list[InputSample], shots: list[ShotEvent]
    ) -> DetectorResult:
        if not inputs:
            return DetectorResult(self.name, "", Verdict.CLEAN, 0.0, [])
        signals: list[Signal] = []
        snap_velocities: list[float] = []
        for sample in inputs:
            mag = math.sqrt(sample.mouse_dx * sample.mouse_dx + sample.mouse_dy * sample.mouse_dy)
            if sample.fire:
                snap_velocities.append(mag)
                if mag > self.snap_threshold_rad:
                    signals.append(
                        Signal(
                            detector=self.name,
                            player_id=sample.player_id,
                            tick=sample.tick,
                            t=sample.t,
                            severity=min(1.0, mag / (self.snap_threshold_rad * 2)),
                            summary=f"{math.degrees(mag):.1f}deg snap on fire tick",
                            explanation=(
                                "On the same tick the player pressed fire, the camera "
                                f"rotated {math.degrees(mag):.1f}deg. Human flicks above "
                                f"{math.degrees(self.snap_threshold_rad):.0f}deg in a single "
                                "server tick are essentially impossible without aim assistance."
                            ),
                            evidence={
                                "angular_velocity_deg_per_tick": round(math.degrees(mag), 2),
                                "threshold_deg": round(
                                    math.degrees(self.snap_threshold_rad), 2
                                ),
                            },
                        )
                    )

        # Headshot rate signal.
        landed = [s for s in shots if s.hit]
        head_rate = (
            (sum(1 for s in landed if s.headshot) / len(landed)) if landed else 0.0
        )
        if (
            len(landed) >= self.min_hits_for_headshot_signal
            and head_rate >= self.headshot_rate_threshold
        ):
            signals.append(
                Signal(
                    detector=self.name,
                    player_id=shots[0].player_id,
                    tick=landed[-1].tick,
                    t=landed[-1].t,
                    severity=min(1.0, head_rate),
                    summary=f"Headshot rate {head_rate:.0%} over {len(landed)} hits",
                    explanation=(
                        "The fraction of landed shots that hit the head is well above "
                        "the human baseline (typically 18-35% in tactical shooters). "
                        "Combined with snap-velocity signals, this is highly indicative "
                        "of an aimbot with headshot bias."
                    ),
                    evidence={
                        "headshots": sum(1 for s in landed if s.headshot),
                        "hits": len(landed),
                        "rate": round(head_rate, 3),
                    },
                )
            )

        confidence = 0.0
        verdict = Verdict.CLEAN
        if signals:
            confidence = min(
                1.0,
                0.5 + 0.05 * len(signals) + 0.3 * max((s.severity for s in signals), default=0),
            )
            verdict = Verdict.CHEATING if confidence > 0.7 else Verdict.SUSPICIOUS
        elif snap_velocities and statistics.median(snap_velocities) > self.snap_threshold_rad / 3:
            verdict = Verdict.SUSPICIOUS
            confidence = 0.35
        return DetectorResult(
            detector=self.name,
            player_id=inputs[0].player_id,
            verdict=verdict,
            confidence=confidence,
            signals=signals,
        )

    def analyze(self, events: list[GameEvent], player_ids: list[str]) -> list[DetectorResult]:
        inputs: dict[str, list[InputSample]] = {pid: [] for pid in player_ids}
        shots: dict[str, list[ShotEvent]] = {pid: [] for pid in player_ids}
        for ev in events:
            if ev.type is EventType.INPUT and ev.player_id in inputs:
                inputs[ev.player_id].append(ev.payload)
            elif ev.type is EventType.SHOT and ev.player_id in shots:
                shots[ev.player_id].append(ev.payload)
        results = []
        for pid in player_ids:
            res = self._analyze_player(inputs[pid], shots[pid])
            res.player_id = pid
            results.append(res)
        return results
