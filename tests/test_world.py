"""Tests for the geometry primitives in :mod:`sandbox.core.world`."""

from __future__ import annotations

import math

from sandbox.core.world import AABB, Vector3, WorldRules, line_of_sight


def test_vector_arithmetic():
    a = Vector3(1.0, 2.0, 3.0)
    b = Vector3(4.0, 5.0, 6.0)
    assert (a + b).as_tuple() == (5.0, 7.0, 9.0)
    assert (b - a).as_tuple() == (3.0, 3.0, 3.0)
    assert (a * 2.0).as_tuple() == (2.0, 4.0, 6.0)
    assert math.isclose(a.length(), math.sqrt(14))
    assert math.isclose(a.length_xz(), math.sqrt(10))


def test_vector_normalized_zero():
    assert Vector3(0.0, 0.0, 0.0).normalized().as_tuple() == (0.0, 0.0, 0.0)


def test_aabb_ray_intersects():
    box = AABB(Vector3(-1, -1, -1), Vector3(1, 1, 1))
    assert box.ray_intersects(Vector3(-5, 0, 0), Vector3(1, 0, 0), t_max=10)
    assert not box.ray_intersects(Vector3(-5, 5, 0), Vector3(1, 0, 0), t_max=10)


def test_line_of_sight_through_open_air():
    assert line_of_sight(Vector3(20, 1.6, 30), Vector3(30, 1.6, 30), occluders=())


def test_line_of_sight_blocked_by_box():
    rules = WorldRules()
    a = Vector3(0.0, 1.6, 4.5)
    b = Vector3(20.0, 1.6, 4.5)
    # The default world places a half-court pillar between these two points so
    # the segment must be blocked by an occluder.
    assert not line_of_sight(a, b, rules.occluders)
