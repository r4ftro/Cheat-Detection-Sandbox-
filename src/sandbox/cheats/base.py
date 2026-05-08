"""Base classes shared by all cheat simulators."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - typing-only imports
    import random

    from sandbox.core.events import InputSample, PlayerSnapshot
    from sandbox.core.world import WorldRules


@dataclass
class CheatContext:
    """Mutable context passed to cheats each tick."""

    tick: int
    t: float
    rules: WorldRules
    rng: random.Random
    self_snapshot: PlayerSnapshot
    others: list[PlayerSnapshot] = field(default_factory=list)


class CheatProfile(ABC):
    """Base class for a cheat applied to one player.

    Each cheat exposes hooks the engine calls in a fixed order:

    * ``modify_input`` — adjust the player's input sample (aimbot, triggerbot,
      macro patterns).
    * ``modify_movement`` — adjust the next movement vector (speedhack).
    * ``leak_metadata`` — return integrity-report deltas (memory tamper).
    * ``influence_packet`` — mutate outgoing packet metadata (packet replay).
    """

    name: str = "cheat"
    description: str = ""

    def modify_input(self, ctx: CheatContext, sample: InputSample) -> InputSample:
        return sample

    def modify_movement(
        self, ctx: CheatContext, velocity: Vector3  # noqa: F821 - forward ref OK
    ) -> Vector3:  # noqa: F821
        return velocity

    def leak_metadata(self, ctx: CheatContext) -> dict[str, object]:
        return {}

    def influence_packet(self, ctx: CheatContext, seq: int) -> int:
        return seq

    @abstractmethod
    def educational_summary(self) -> str:
        """One-paragraph explanation of what this cheat *does* in real games."""
