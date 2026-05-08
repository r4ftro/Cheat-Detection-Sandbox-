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
    rearm_tolerance_deg: float = 4.0
    _armed: bool = True

    def educational_summary(self) -> str:
        return (
            "Triggerbots hook the input subsystem and inject a click event when the "
            "player's view ray intersects an enemy hitbox. The dead giveaway is a "
            "reaction-time distribution that piles up well below the human floor "
            "(~150 ms) — many shots will fire within a single tick of target acquisition."
        )

    def _closest_visible_angle_deg(self, ctx: CheatContext) -> float:
        view = ctx.self_snapshot.view_dir()
        best = 180.0
        for other in ctx.others:
            if other.player_id == ctx.self_snapshot.player_id:
                continue
            to = other.position - ctx.self_snapshot.position
            d = to.length()
            if d < 1e-3 or d > 60.0:
                continue
            dot = max(-1.0, min(1.0, view.dot(to) / d))
            angle = math.degrees(math.acos(dot))
            if angle < best and line_of_sight(
                ctx.self_snapshot.position, other.position, ctx.rules.occluders
            ):
                best = angle
        return best

    def modify_input(self, ctx: CheatContext, sample: InputSample) -> InputSample:
        # The triggerbot owns the trigger entirely. The cheat user does *not*
        # pull the trigger manually -- this is what makes the reaction-time
        # distribution collapse onto a tight spike and is the dead giveaway.
        # The cheat is *edge-triggered*: it fires once on the leading edge of
        # the "view-on-target" interval, then disarms until the view leaves a
        # wider rearm window. That mirrors how real triggerbots are built and
        # is what keeps the streak length at 1 for every fire.
        sample.fire = False
        angle = self._closest_visible_angle_deg(ctx)
        if self._armed and angle <= self.angular_tolerance_deg:
            sample.fire = True
            self._armed = False
        elif not self._armed and angle >= self.rearm_tolerance_deg:
            self._armed = True
        return sample
