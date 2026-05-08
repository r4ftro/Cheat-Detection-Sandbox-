"""Wallhack / ESP simulator.

A wallhack does not necessarily change inputs — it lets the player *know*
where opponents are even when occluded, then adjust their aim accordingly.
This simulator nudges yaw toward occluded enemies before they peek.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from sandbox.cheats.base import CheatContext, CheatProfile
from sandbox.core.events import InputSample
from sandbox.core.world import line_of_sight


@dataclass
class WallhackCheat(CheatProfile):
    name: str = "wallhack"
    description: str = "Pre-aims toward enemies even while line-of-sight is blocked."
    track_strength: float = 0.35  # fraction of the angle closed each tick
    max_range: float = 50.0

    def educational_summary(self) -> str:
        return (
            "Wallhacks render or otherwise expose occluded enemies to the cheater. "
            "Behavioral detectors look for evidence the player is tracking targets "
            "they cannot legally see — for instance, aim adjustments that correlate "
            "with hidden enemy positions, or a high rate of pre-fired shots through "
            "geometry that resolve into hits."
        )

    def modify_input(self, ctx: CheatContext, sample: InputSample) -> InputSample:
        best = None
        best_d = self.max_range
        for other in ctx.others:
            if other.player_id == ctx.self_snapshot.player_id:
                continue
            dx = other.position.x - ctx.self_snapshot.position.x
            dz = other.position.z - ctx.self_snapshot.position.z
            d = math.sqrt(dx * dx + dz * dz)
            if d < best_d and not line_of_sight(
                ctx.self_snapshot.position, other.position, ctx.rules.occluders
            ):
                best_d = d
                best = other
        if best is None:
            return sample
        target_yaw = math.atan2(
            best.position.x - ctx.self_snapshot.position.x,
            best.position.z - ctx.self_snapshot.position.z,
        )
        d_yaw = (target_yaw - ctx.self_snapshot.yaw + math.pi) % (2 * math.pi) - math.pi
        sample.mouse_dx += d_yaw * self.track_strength
        return sample
