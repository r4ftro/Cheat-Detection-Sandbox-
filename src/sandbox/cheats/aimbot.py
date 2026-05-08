"""Aimbot simulator.

Real aimbots automate target acquisition by reading enemy positions out of
client memory and snapping (or smoothly interpolating) the camera onto them.
This simulator only adjusts the synthetic mouse delta the engine produces.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from sandbox.cheats.base import CheatContext, CheatProfile
from sandbox.core.events import InputSample


def _angle_to(self_pos, self_yaw_pitch, target_pos):
    yaw, pitch = self_yaw_pitch
    dx = target_pos.x - self_pos.x
    dy = target_pos.y - (self_pos.y + 1.6)  # eye height
    dz = target_pos.z - self_pos.z
    target_yaw = math.atan2(dx, dz)
    target_pitch = math.atan2(-dy, math.sqrt(dx * dx + dz * dz))
    d_yaw = (target_yaw - yaw + math.pi) % (2 * math.pi) - math.pi
    d_pitch = target_pitch - pitch
    return d_yaw, d_pitch


@dataclass
class AimbotCheat(CheatProfile):
    """Snap the player's view onto the nearest visible enemy when firing."""

    name: str = "aimbot"
    description: str = "Snaps view onto the closest enemy on the tick the player fires."
    snap_strength: float = 1.0  # 1.0 = perfect snap, 0.5 = half-correct
    headshot_bias: float = 0.85  # 0..1, how often the snap targets the head
    activation_radius: float = 60.0  # m

    def educational_summary(self) -> str:
        return (
            "Aimbots read enemy world positions (often via memory reads or DLL injection) "
            "and write back mouse deltas that align the camera with a target. The tell-tale "
            "signs are unnaturally large angular velocities at the moment of fire, "
            "perfectly straight or impossibly smooth aim curves, and headshot rates that "
            "exceed what the player's history supports."
        )

    def _pick_target(self, ctx: CheatContext):
        best = None
        best_d = self.activation_radius
        for snap in ctx.others:
            if snap.player_id == ctx.self_snapshot.player_id:
                continue
            dx = snap.position.x - ctx.self_snapshot.position.x
            dz = snap.position.z - ctx.self_snapshot.position.z
            d = math.sqrt(dx * dx + dz * dz)
            if d < best_d:
                best_d = d
                best = snap
        return best

    def modify_input(self, ctx: CheatContext, sample: InputSample) -> InputSample:
        if not sample.fire:
            return sample
        target = self._pick_target(ctx)
        if target is None:
            return sample
        head_offset = 1.55 if ctx.rng.random() < self.headshot_bias else 1.0
        target_pos = type(target.position)(
            target.position.x, target.position.y + head_offset, target.position.z
        )
        d_yaw, d_pitch = _angle_to(
            ctx.self_snapshot.position,
            (ctx.self_snapshot.yaw, ctx.self_snapshot.pitch),
            target_pos,
        )
        # Replace whatever input the player had with a near-perfect snap.
        sample.mouse_dx = d_yaw * self.snap_strength
        sample.mouse_dy = d_pitch * self.snap_strength
        return sample
