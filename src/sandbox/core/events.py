"""Event types produced by the simulation and consumed by detectors.

Events are deliberately plain dataclasses (not Pydantic models) so they are
cheap to construct in tight tick loops. Pydantic is used at the API boundary
to serialize them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from sandbox.core.world import Vector3


class EventType(str, Enum):
    """Discriminator for :class:`GameEvent` instances."""

    SNAPSHOT = "snapshot"
    INPUT = "input"
    SHOT = "shot"
    PACKET = "packet"
    INTEGRITY = "integrity"


@dataclass
class PlayerSnapshot:
    """Authoritative server-side snapshot for a single player on one tick."""

    tick: int
    t: float
    player_id: str
    position: Vector3
    velocity: Vector3
    yaw: float  # radians, horizontal
    pitch: float  # radians, vertical
    on_ground: bool = True

    def view_dir(self) -> Vector3:
        import math

        cp = math.cos(self.pitch)
        return Vector3(
            cp * math.sin(self.yaw),
            -math.sin(self.pitch),
            cp * math.cos(self.yaw),
        )


@dataclass
class InputSample:
    """One client input sample (mouse delta + button state)."""

    tick: int
    t: float
    player_id: str
    mouse_dx: float  # radians per tick (yaw delta)
    mouse_dy: float  # radians per tick (pitch delta)
    fire: bool = False
    move_forward: float = 0.0
    move_strafe: float = 0.0
    jump: bool = False


@dataclass
class ShotEvent:
    """A weapon discharge with its outcome."""

    tick: int
    t: float
    player_id: str
    target_id: str | None
    hit: bool
    headshot: bool
    aim_origin: Vector3
    aim_direction: Vector3
    target_visible: bool


@dataclass
class NetworkPacket:
    """Simulated client->server packet metadata."""

    tick: int
    t: float
    player_id: str
    seq: int
    kind: str
    rtt_ms: float
    payload_size: int = 0


@dataclass
class IntegrityReport:
    """Periodic client-integrity beacon."""

    tick: int
    t: float
    player_id: str
    code_checksum: str
    loaded_modules: tuple[str, ...]
    debugger_present: bool = False


@dataclass
class GameEvent:
    """Wrapper that lets us push heterogeneous events through one stream."""

    type: EventType
    tick: int
    t: float
    player_id: str
    payload: Any = field(default=None)
