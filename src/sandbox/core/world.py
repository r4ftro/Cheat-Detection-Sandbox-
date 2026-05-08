"""Simple 3D world model used by the simulation.

The world is intentionally minimalist: a flat plane plus axis-aligned bounding
boxes that act as occluders. This is enough to demonstrate the detection
techniques (line-of-sight checks, max-velocity validation, jump-height limits)
without dragging in a full physics engine.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Vector3:
    """Immutable 3D vector with the small handful of ops we need."""

    x: float
    y: float
    z: float

    def __add__(self, other: Vector3) -> Vector3:
        return Vector3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: Vector3) -> Vector3:
        return Vector3(self.x - other.x, self.y - other.y, self.z - other.z)

    def __mul__(self, scalar: float) -> Vector3:
        return Vector3(self.x * scalar, self.y * scalar, self.z * scalar)

    __rmul__ = __mul__

    def length(self) -> float:
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def length_xz(self) -> float:
        """Horizontal-plane length, useful for ground speed checks."""
        return math.sqrt(self.x * self.x + self.z * self.z)

    def normalized(self) -> Vector3:
        n = self.length()
        if n == 0:
            return Vector3(0.0, 0.0, 0.0)
        return Vector3(self.x / n, self.y / n, self.z / n)

    def dot(self, other: Vector3) -> float:
        return self.x * other.x + self.y * other.y + self.z * other.z

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)


@dataclass(frozen=True)
class AABB:
    """Axis-aligned bounding box used as an occluder."""

    min: Vector3
    max: Vector3

    def contains(self, p: Vector3) -> bool:
        return (
            self.min.x <= p.x <= self.max.x
            and self.min.y <= p.y <= self.max.y
            and self.min.z <= p.z <= self.max.z
        )

    def ray_intersects(self, origin: Vector3, direction: Vector3, t_max: float) -> bool:
        """Slab method ray/AABB intersection over the segment [0, t_max]."""
        tmin = 0.0
        tmax = t_max
        for o, d, lo, hi in (
            (origin.x, direction.x, self.min.x, self.max.x),
            (origin.y, direction.y, self.min.y, self.max.y),
            (origin.z, direction.z, self.min.z, self.max.z),
        ):
            if abs(d) < 1e-9:
                if o < lo or o > hi:
                    return False
                continue
            inv = 1.0 / d
            t1 = (lo - o) * inv
            t2 = (hi - o) * inv
            if t1 > t2:
                t1, t2 = t2, t1
            tmin = max(tmin, t1)
            tmax = min(tmax, t2)
            if tmin > tmax:
                return False
        return True


@dataclass(frozen=True)
class WorldRules:
    """Server-authoritative limits the detectors validate against."""

    tick_rate_hz: float = 64.0
    max_run_speed: float = 7.5  # m/s, ground plane
    max_sprint_speed: float = 9.5  # m/s, with sprint modifier
    max_air_speed: float = 12.0  # m/s, mid-air absolute cap
    max_jump_height: float = 1.6  # m
    gravity: float = 9.81  # m/s^2
    map_extent: float = 80.0  # +/- bounds on x/z
    occluders: tuple[AABB, ...] = field(
        default_factory=lambda: (
            # Crate / pillar at half-court that the wallhack scenario aims through.
            AABB(Vector3(8.0, 0.0, 3.0), Vector3(13.0, 4.0, 6.0)),
            # Far corner walls -- visible from spawn but block specific angles.
            AABB(Vector3(15.0, 0.0, -25.0), Vector3(25.0, 5.0, -15.0)),
            AABB(Vector3(-25.0, 0.0, 15.0), Vector3(-15.0, 5.0, 25.0)),
        )
    )

    @property
    def tick_dt(self) -> float:
        return 1.0 / self.tick_rate_hz


WORLD_RULES = WorldRules()


def line_of_sight(
    origin: Vector3, target: Vector3, occluders: Iterable[AABB] = WORLD_RULES.occluders
) -> bool:
    """Return ``True`` if no occluder blocks the segment from ``origin`` to ``target``."""
    delta = target - origin
    dist = delta.length()
    if dist < 1e-9:
        return True
    direction = Vector3(delta.x / dist, delta.y / dist, delta.z / dist)
    return not any(box.ray_intersects(origin, direction, dist) for box in occluders)
