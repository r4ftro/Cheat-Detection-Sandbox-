"""Kinematic detector — flags movement that breaks server-side physics."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

from sandbox.core.events import EventType, GameEvent, PlayerSnapshot
from sandbox.core.world import WorldRules
from sandbox.detectors.base import Detector, DetectorResult, Signal, Verdict


@dataclass
class KinematicDetector(Detector):
    name: str = "kinematic"
    description: str = "Validates per-tick movement against server-authoritative speed limits."
    rules: WorldRules | None = None
    speed_tolerance: float = 1.05  # 5% headroom for floating-point math
    sustain_ticks: int = 3  # how many over-budget ticks in a row before flagging

    def educational_summary(self) -> str:
        return (
            "Kinematic detection compares the position delta between two server "
            "snapshots against the maximum movement budget the player's class is "
            "allowed. A small instantaneous overage might be jitter or a state "
            "rollback; sustained overages are physically impossible and indicate a "
            "speedhack or a teleport exploit."
        )

    def _analyze_player(self, snapshots: list[PlayerSnapshot]) -> DetectorResult:
        rules = self.rules or WorldRules()
        max_speed = rules.max_air_speed * self.speed_tolerance
        signals: list[Signal] = []
        consecutive = 0
        max_observed = 0.0
        for prev, curr in pairwise(snapshots):
            dt = max(curr.t - prev.t, 1e-6)
            dx = curr.position.x - prev.position.x
            dz = curr.position.z - prev.position.z
            speed = (dx * dx + dz * dz) ** 0.5 / dt
            max_observed = max(max_observed, speed)
            if speed > max_speed:
                consecutive += 1
                if consecutive == self.sustain_ticks:
                    signals.append(
                        Signal(
                            detector=self.name,
                            player_id=curr.player_id,
                            tick=curr.tick,
                            t=curr.t,
                            severity=min(1.0, (speed / max_speed - 1.0) + 0.5),
                            summary=f"Sustained over-budget movement: {speed:.2f} m/s",
                            explanation=(
                                f"Player exceeded the {max_speed:.2f} m/s ceiling for "
                                f"{self.sustain_ticks} ticks in a row. Real movement at "
                                "this speed is impossible without a speedhack or a "
                                "broken physics interpolator."
                            ),
                            evidence={
                                "observed_m_s": round(speed, 3),
                                "limit_m_s": round(max_speed, 3),
                                "sustain_ticks": self.sustain_ticks,
                            },
                        )
                    )
            else:
                consecutive = 0

        verdict = Verdict.CLEAN
        confidence = 0.0
        if signals:
            verdict = Verdict.CHEATING
            confidence = min(1.0, 0.6 + 0.05 * len(signals))
        elif max_observed > rules.max_run_speed * 1.4:
            verdict = Verdict.SUSPICIOUS
            confidence = 0.4
        return DetectorResult(
            detector=self.name,
            player_id=snapshots[0].player_id if snapshots else "",
            verdict=verdict,
            confidence=confidence,
            signals=signals,
        )

    def analyze(self, events: list[GameEvent], player_ids: list[str]) -> list[DetectorResult]:
        by_player: dict[str, list[PlayerSnapshot]] = {pid: [] for pid in player_ids}
        for ev in events:
            if ev.type is EventType.SNAPSHOT and ev.player_id in by_player:
                by_player[ev.player_id].append(ev.payload)
        return [self._analyze_player(snapshots) for snapshots in by_player.values()]
