"""Triggerbot simulator.

A triggerbot fires the moment the crosshair crosses an enemy. It produces
inhumanly low reaction times because the click is driven by a tight pixel/ray
test, not the human visual loop.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from sandbox.cheats.base import CheatContext, CheatProfile
from sandbox.core.events import InputSample
from sandbox.core.world import line_of_sight


@dataclass
class TriggerbotCheat(CheatProfile):
    name: str = "triggerbot"
    description: str = "Auto-fires the instant the crosshair touches a visible enemy."
    angular_tolerance_deg: float = 1.5
    cooldown_ticks: int = 4
    _last_fire_tick: int = -10_000

    def educational_summary(self) -> str:
        return (
            "Triggerbots hook the input subsystem and inject a click event when the "
            "player's view ray intersects an enemy hitbox. The dead giveaway is a "
            "reaction-time distribution that piles up well below the human floor "
            "(~150 ms) — many shots will fire within a single tick of target acquisition."
        )

    def modify_input(self, ctx: CheatContext, sample: InputSample) -> InputSample:
        # The triggerbot owns the trigger entirely. The cheat user does *not*
        # pull the trigger manually -- this is what makes the reaction-time
        # distribution collapse onto a tight spike and is the dead giveaway.
        sample.fire = False
        if ctx.tick - self._last_fire_tick < self.cooldown_ticks:
            return sample
        view = ctx.self_snapshot.view_dir()
        for other in ctx.others:
            if other.player_id == ctx.self_snapshot.player_id:
                continue
            to = other.position - ctx.self_snapshot.position
            d = to.length()
            if d < 1e-3 or d > 60.0:
                continue
            dot = max(-1.0, min(1.0, view.dot(to) / d))
            angle = math.degrees(math.acos(dot))
            if angle <= self.angular_tolerance_deg and line_of_sight(
                ctx.self_snapshot.position, other.position, ctx.rules.occluders
            ):
                sample.fire = True
                self._last_fire_tick = ctx.tick
                break
        return sample
