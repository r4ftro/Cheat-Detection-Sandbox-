"""Wallhack / visibility detector.

The hypothesis: a clean player only reacts to what they can see. A wallhack
user reacts to occluded enemies, or fires through walls and lands the shot.
We measure both.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from sandbox.core.events import EventType, GameEvent, InputSample, PlayerSnapshot, ShotEvent
from sandbox.core.world import WorldRules, line_of_sight
from sandbox.detectors.base import Detector, DetectorResult, Signal, Verdict


@dataclass
class VisibilityDetector(Detector):
    name: str = "visibility"
    description: str = "Detects aim correlation with occluded enemies and shots through walls."
    rules: WorldRules | None = None
    wall_shot_threshold: int = 1  # one wall-bang hit is interesting; multiple is damning
    # mouse_dx is dominated by the player's pan direction. With a steady-pan
    # baseline the agreement ratio against hidden-enemy direction is roughly
    # 50/50; we only raise a tracking signal when it sits well above chance
    # so that the all-in-one demo doesn't flag clean players.
    tracking_correlation_threshold: float = 0.7

    def educational_summary(self) -> str:
        return (
            "Wallhacks let a cheater react to opponents the renderer should be hiding. "
            "Two telltales: shots that hit while the target is occluded by static "
            "geometry (impossible without seeing through it), and aim deltas that "
            "consistently align with hidden enemy directions before any line-of-sight "
            "is established."
        )

    def _analyze_player(
        self,
        pid: str,
        inputs: list[InputSample],
        shots: list[ShotEvent],
        snaps_by_player: dict[str, list[PlayerSnapshot]],
    ) -> DetectorResult:
        signals: list[Signal] = []
        rules = self.rules or WorldRules()

        # 1) Shots that hit through walls.
        wall_bangs = [s for s in shots if s.hit and not s.target_visible]
        if len(wall_bangs) >= self.wall_shot_threshold:
            example = wall_bangs[0]
            signals.append(
                Signal(
                    detector=self.name,
                    player_id=pid,
                    tick=example.tick,
                    t=example.t,
                    severity=min(1.0, 0.4 + 0.15 * len(wall_bangs)),
                    summary=f"{len(wall_bangs)} hits while target was occluded",
                    explanation=(
                        "The player landed shots on a target whose hitbox was not "
                        "visible from the shooter's eye position. Either the player "
                        "can see through walls, or there is a server-side hit-registration "
                        "bug. In production this would be cross-checked with replay data."
                    ),
                    evidence={
                        "wall_hit_count": len(wall_bangs),
                        "example_tick": example.tick,
                        "example_target": example.target_id,
                    },
                )
            )

        # 2) Tracking correlation: how often does the player's yaw move toward a hidden enemy?
        own_snaps = snaps_by_player.get(pid, [])
        if own_snaps and inputs:
            agreed = 0
            considered = 0
            input_by_tick = {s.tick: s for s in inputs}
            for snap in own_snaps:
                hidden_dirs: list[float] = []
                for opid, snaps in snaps_by_player.items():
                    if opid == pid:
                        continue
                    other_snap = next((s for s in snaps if s.tick == snap.tick), None)
                    if other_snap is None:
                        continue
                    if line_of_sight(snap.position, other_snap.position, rules.occluders):
                        continue
                    yaw_to = math.atan2(
                        other_snap.position.x - snap.position.x,
                        other_snap.position.z - snap.position.z,
                    )
                    d_yaw = (yaw_to - snap.yaw + math.pi) % (2 * math.pi) - math.pi
                    hidden_dirs.append(d_yaw)
                sample = input_by_tick.get(snap.tick)
                if not hidden_dirs or sample is None:
                    continue
                considered += 1
                target_sign = 1.0 if sum(hidden_dirs) > 0 else -1.0
                if abs(sample.mouse_dx) > 1e-3 and (sample.mouse_dx * target_sign) > 0:
                    agreed += 1
            ratio = (agreed / considered) if considered else 0.0
            if considered >= 30 and ratio >= self.tracking_correlation_threshold:
                signals.append(
                    Signal(
                        detector=self.name,
                        player_id=pid,
                        tick=own_snaps[-1].tick,
                        t=own_snaps[-1].t,
                        severity=min(1.0, ratio),
                        summary=f"{ratio:.0%} of aim deltas tracked occluded enemies",
                        explanation=(
                            "Across the session the player's mouse motion correlated "
                            "with the direction of enemies that were behind walls. "
                            "Clean players have no information about hidden targets, so "
                            "this correlation should hover near 50% (chance). High "
                            "values indicate the player is acting on information they "
                            "shouldn't have."
                        ),
                        evidence={
                            "correlation": round(ratio, 3),
                            "samples": considered,
                        },
                    )
                )

        verdict = Verdict.CLEAN
        confidence = 0.0
        if signals:
            confidence = min(1.0, 0.55 + 0.1 * len(signals))
            verdict = Verdict.CHEATING if confidence > 0.75 else Verdict.SUSPICIOUS
        return DetectorResult(self.name, pid, verdict, confidence, signals)

    def analyze(self, events: list[GameEvent], player_ids: list[str]) -> list[DetectorResult]:
        snaps_by_player: dict[str, list[PlayerSnapshot]] = {p: [] for p in player_ids}
        inputs_by_player: dict[str, list[InputSample]] = {p: [] for p in player_ids}
        shots_by_player: dict[str, list[ShotEvent]] = {p: [] for p in player_ids}
        for ev in events:
            if ev.type is EventType.SNAPSHOT and ev.player_id in snaps_by_player:
                snaps_by_player[ev.player_id].append(ev.payload)
            elif ev.type is EventType.INPUT and ev.player_id in inputs_by_player:
                inputs_by_player[ev.player_id].append(ev.payload)
            elif ev.type is EventType.SHOT and ev.player_id in shots_by_player:
                shots_by_player[ev.player_id].append(ev.payload)
        return [
            self._analyze_player(
                pid, inputs_by_player[pid], shots_by_player[pid], snaps_by_player
            )
            for pid in player_ids
        ]
