"""Macro / scripted-input simulator.

Macros replay fixed action sequences (e.g. recoil-control patterns, repeated
build sequences). They show up as suspiciously periodic event timings.
"""

from __future__ import annotations

from dataclasses import dataclass

from sandbox.cheats.base import CheatContext, CheatProfile
from sandbox.core.events import InputSample


@dataclass
class MacroCheat(CheatProfile):
    name: str = "macro"
    description: str = "Replays a fixed click pattern at a precise interval."
    period_ticks: int = 6  # one click every 6 ticks (= 93.75 ms at 64 hz)
    jitter_ticks: int = 0  # 0 = perfectly periodic

    def educational_summary(self) -> str:
        return (
            "Mouse/keyboard macros (often dispatched from programmable peripherals or "
            "AutoHotkey) replay click patterns with sub-millisecond precision. "
            "Behavioral detectors compute the histogram of inter-click intervals — "
            "real humans produce a wide log-normal distribution; macros produce a "
            "narrow spike."
        )

    def modify_input(self, ctx: CheatContext, sample: InputSample) -> InputSample:
        # The macro fully owns the trigger schedule. Replacing (rather than OR-ing
        # with) the baseline fire flag is what makes the inter-click intervals
        # collapse onto a single value -- exactly what behavioural detectors flag.
        offset = ctx.rng.randint(-self.jitter_ticks, self.jitter_ticks) if self.jitter_ticks else 0
        sample.fire = ((ctx.tick + offset) % self.period_ticks) == 0
        return sample
