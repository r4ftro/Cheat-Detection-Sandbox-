"""Reaction-time detector.

Triggerbots fire as soon as the crosshair touches an enemy hitbox. The
visual-cognitive-motor loop in humans bottoms out around 150 ms — many shots
firing within ~30 ms of target acquisition is impossible without automation.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

from sandbox.core.events import EventType, GameEvent, InputSample, PlayerSnapshot, ShotEvent
from sandbox.core.world import WorldRules, line_of_sight
from sandbox.detectors.base import Detector, DetectorResult, Signal, Verdict


@dataclass
class ReactionTimingDetector(Detector):
    name: str = "reaction_timing"
    description: str = "Detects sub-human reaction times between target acquisition and fire."
    rules: WorldRules | None = None
    floor_ms: float = 60.0
    fast_share_threshold: float = 0.5
    instant_share_threshold: float = 0.6
    min_on_target_fires: int = 4
    angular_tol_deg: float = 2.5

    def educational_summary(self) -> str:
        return (
            "We measure how long the player's view-ray was already on an enemy "
            "hitbox before they pulled the trigger. Humans need ~150-300 ms to "
            "see a target and react; triggerbots fire on the very first tick the "
            "ray test passes, which collapses that latency to ~0 ms."
        )

    def _is_on_target(
        self,
        snap: PlayerSnapshot,
        snaps_by_player: dict[str, list[PlayerSnapshot]],
        rules: WorldRules,
        angular_tol_rad: float,
    ) -> bool:
        view = snap.view_dir()
        for opid, others in snaps_by_player.items():
            if opid == snap.player_id:
                continue
            other = next((s for s in others if s.tick == snap.tick), None)
            if other is None:
                continue
            to = other.position - snap.position
            d = to.length()
            if d < 1e-3 or d > 60.0:
                continue
            dot = max(-1.0, min(1.0, view.dot(to) * (1.0 / d)))
            angle = math.acos(dot)
            if angle <= angular_tol_rad and line_of_sight(
                snap.position, other.position, rules.occluders
            ):
                return True
        return False

    def _streak_at(
        self,
        fire_tick: int,
        snaps_by_tick: dict[int, PlayerSnapshot],
        snaps_by_player: dict[str, list[PlayerSnapshot]],
        rules: WorldRules,
        angular_tol_rad: float,
    ) -> int:
        """Number of consecutive ticks ending at ``fire_tick`` where the
        player's view-ray was already on an enemy hitbox.
        """
        streak = 0
        tick = fire_tick
        while tick >= 0 and tick in snaps_by_tick:
            if not self._is_on_target(
                snaps_by_tick[tick], snaps_by_player, rules, angular_tol_rad
            ):
                break
            streak += 1
            tick -= 1
        return streak

    def _analyze_player(
        self,
        pid: str,
        inputs: list[InputSample],
        shots: list[ShotEvent],
        snaps: list[PlayerSnapshot],
        snaps_by_player: dict[str, list[PlayerSnapshot]],
    ) -> DetectorResult:
        rules = self.rules or WorldRules()
        angular_tol = math.radians(self.angular_tol_deg)
        snaps_by_tick = {s.tick: s for s in snaps}
        reactions_ms: list[float] = []
        signals: list[Signal] = []
        for shot in shots:
            streak = self._streak_at(
                shot.tick, snaps_by_tick, snaps_by_player, rules, angular_tol
            )
            if streak <= 0:
                continue
            reaction = max(0, streak - 1) * rules.tick_dt * 1000.0
            reactions_ms.append(reaction)

        if len(reactions_ms) >= self.min_on_target_fires:
            fast = [r for r in reactions_ms if r <= self.floor_ms]
            instant = [r for r in reactions_ms if r <= 1e-6]  # streak == 1
            fast_ratio = len(fast) / len(reactions_ms)
            instant_ratio = len(instant) / len(reactions_ms)
            if (
                instant_ratio >= self.instant_share_threshold
                or fast_ratio >= self.fast_share_threshold
            ):
                signals.append(
                    Signal(
                        detector=self.name,
                        player_id=pid,
                        tick=shots[-1].tick if shots else 0,
                        t=shots[-1].t if shots else 0.0,
                        severity=min(1.0, max(fast_ratio, instant_ratio)),
                        summary=(
                            f"{instant_ratio:.0%} of on-target shots fired in the same tick the "
                            f"crosshair acquired the enemy (n={len(reactions_ms)})"
                        ),
                        explanation=(
                            "A large share of shots happened on the very tick the player's "
                            "view-ray first intersected an enemy hitbox — well below the human "
                            "reaction-time floor (~150 ms). This is the characteristic "
                            "signature of a triggerbot."
                        ),
                        evidence={
                            "instant_count": len(instant),
                            "fast_count": len(fast),
                            "total_on_target": len(reactions_ms),
                            "median_ms": round(statistics.median(reactions_ms), 1),
                        },
                    )
                )

        verdict = Verdict.CLEAN
        confidence = 0.0
        if signals:
            confidence = min(1.0, 0.6 + 0.1 * len(signals))
            verdict = Verdict.CHEATING if confidence > 0.75 else Verdict.SUSPICIOUS
        return DetectorResult(self.name, pid, verdict, confidence, signals)

    def analyze(self, events: list[GameEvent], player_ids: list[str]) -> list[DetectorResult]:
        inputs: dict[str, list[InputSample]] = {pid: [] for pid in player_ids}
        shots: dict[str, list[ShotEvent]] = {pid: [] for pid in player_ids}
        snaps_by_player: dict[str, list[PlayerSnapshot]] = {pid: [] for pid in player_ids}
        for ev in events:
            if ev.type is EventType.INPUT and ev.player_id in inputs:
                inputs[ev.player_id].append(ev.payload)
            elif ev.type is EventType.SHOT and ev.player_id in shots:
                shots[ev.player_id].append(ev.payload)
            elif ev.type is EventType.SNAPSHOT and ev.player_id in snaps_by_player:
                snaps_by_player[ev.player_id].append(ev.payload)
        return [
            self._analyze_player(
                pid, inputs[pid], shots[pid], snaps_by_player[pid], snaps_by_player
            )
            for pid in player_ids
        ]
