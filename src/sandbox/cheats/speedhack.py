"""Speedhack simulator.

Speedhacks accelerate either the game's clock or movement scaling so the
player travels further per tick than the rules allow. This simulator scales
the player's velocity by a multiplier each tick.
"""

from __future__ import annotations

from dataclasses import dataclass

from sandbox.cheats.base import CheatContext, CheatProfile
from sandbox.core.world import Vector3


@dataclass
class SpeedhackCheat(CheatProfile):
    name: str = "speedhack"
    description: str = "Scales movement velocity above the server-authoritative limit."
    multiplier: float = 1.8  # 1.0 = no boost, 2.0 = double speed

    def educational_summary(self) -> str:
        return (
            "Classic speedhacks hook timing primitives (QueryPerformanceCounter, "
            "GetTickCount) or scale the engine's delta time so movement integrates "
            "further per real-world second. Server-authoritative anti-cheats catch "
            "this by comparing the position delta between two snapshots against the "
            "movement budget allowed by the player's character class."
        )

    def modify_movement(self, ctx: CheatContext, velocity: Vector3) -> Vector3:
        return Vector3(velocity.x * self.multiplier, velocity.y, velocity.z * self.multiplier)
