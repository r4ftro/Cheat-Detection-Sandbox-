"""Player profile — name, baseline skill, and any cheats they carry."""

from __future__ import annotations

from dataclasses import dataclass, field

from sandbox.cheats.base import CheatProfile
from sandbox.core.world import Vector3


@dataclass
class PlayerProfile:
    """Configuration for one simulated player.

    ``skill`` is a value in ``[0, 1]`` that scales clean human accuracy and
    reaction time. ``cheats`` is a (possibly empty) list of cheats applied to
    the player on top of their baseline behavior.
    """

    player_id: str
    display_name: str
    skill: float = 0.55
    spawn: Vector3 = field(default_factory=lambda: Vector3(0.0, 0.0, 0.0))
    yaw: float = 0.0
    pitch: float = 0.0
    cheats: list[CheatProfile] = field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        return not self.cheats

    @property
    def cheat_names(self) -> list[str]:
        return [c.name for c in self.cheats]
