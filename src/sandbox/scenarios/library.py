"""Pre-built scenarios so users have something to run out of the box.

Each scenario instantiates one shooter (potentially carrying cheats) and a
small group of moving targets. Scenarios are deterministic for a given seed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sandbox.cheats import (
    AimbotCheat,
    MacroCheat,
    MemoryTamperCheat,
    PacketReplayCheat,
    SpeedhackCheat,
    TriggerbotCheat,
    WallhackCheat,
)
from sandbox.core.engine import SimulationEngine, SimulationResult
from sandbox.core.player import PlayerProfile
from sandbox.core.world import Vector3, WorldRules
from sandbox.detectors import (
    BehavioralDetector,
    DetectionEngine,
    IntegrityDetector,
    KinematicDetector,
    NetworkDetector,
    ReactionTimingDetector,
    StatisticalAimDetector,
    VisibilityDetector,
)


@dataclass(frozen=True)
class Scenario:
    """Self-describing scenario entry point."""

    name: str
    summary: str
    builder: Callable[[int], SimulationEngine]
    expected_signals: tuple[str, ...] = ()


def _targets() -> list[PlayerProfile]:
    return [
        PlayerProfile(
            player_id="target_a",
            display_name="Bot A (Patrol)",
            skill=0.0,
            spawn=Vector3(20.0, 0.0, 8.0),
        ),
        PlayerProfile(
            player_id="target_b",
            display_name="Bot B (Patrol)",
            skill=0.0,
            spawn=Vector3(-15.0, 0.0, 18.0),
        ),
        PlayerProfile(
            player_id="target_c",
            display_name="Bot C (Patrol)",
            skill=0.0,
            spawn=Vector3(8.0, 0.0, -22.0),
        ),
    ]


def _build(scenario: str, shooter: PlayerProfile, seed: int) -> SimulationEngine:
    return SimulationEngine(
        players=[shooter, *_targets()],
        rules=WorldRules(),
        seed=seed,
        ticks=64 * 12,
        scenario=scenario,
    )


def _clean(seed: int) -> SimulationEngine:
    return _build(
        "clean_baseline",
        PlayerProfile(player_id="hero", display_name="Clean Player", skill=0.6),
        seed,
    )


def _aimbot(seed: int) -> SimulationEngine:
    return _build(
        "aimbot",
        PlayerProfile(
            player_id="hero",
            display_name="Aimbot User",
            skill=0.5,
            cheats=[AimbotCheat()],
        ),
        seed,
    )


def _speedhack(seed: int) -> SimulationEngine:
    return _build(
        "speedhack",
        PlayerProfile(
            player_id="hero",
            display_name="Speedhack User",
            skill=0.5,
            cheats=[SpeedhackCheat(multiplier=1.9)],
        ),
        seed,
    )


def _wallhack(seed: int) -> SimulationEngine:
    return _build(
        "wallhack",
        PlayerProfile(
            player_id="hero",
            display_name="Wallhack User",
            skill=0.55,
            cheats=[WallhackCheat()],
        ),
        seed,
    )


def _triggerbot(seed: int) -> SimulationEngine:
    return _build(
        "triggerbot",
        PlayerProfile(
            player_id="hero",
            display_name="Triggerbot User",
            skill=0.45,
            cheats=[TriggerbotCheat()],
        ),
        seed,
    )


def _macro(seed: int) -> SimulationEngine:
    return _build(
        "macro",
        PlayerProfile(
            player_id="hero",
            display_name="Macro User",
            skill=0.55,
            cheats=[MacroCheat()],
        ),
        seed,
    )


def _memory_tamper(seed: int) -> SimulationEngine:
    return _build(
        "memory_tamper",
        PlayerProfile(
            player_id="hero",
            display_name="Tampered Client",
            skill=0.55,
            cheats=[MemoryTamperCheat()],
        ),
        seed,
    )


def _packet_replay(seed: int) -> SimulationEngine:
    return _build(
        "packet_replay",
        PlayerProfile(
            player_id="hero",
            display_name="Replay Cheat",
            skill=0.55,
            cheats=[PacketReplayCheat()],
        ),
        seed,
    )


def _all_in_one(seed: int) -> SimulationEngine:
    targets = _targets()
    players = [
        PlayerProfile(player_id="clean_pro", display_name="Clean Pro", skill=0.85),
        PlayerProfile(
            player_id="aim_user",
            display_name="Aimbot User",
            skill=0.4,
            cheats=[AimbotCheat()],
        ),
        PlayerProfile(
            player_id="speed_user",
            display_name="Speedhack User",
            skill=0.4,
            cheats=[SpeedhackCheat(multiplier=1.7)],
        ),
        PlayerProfile(
            player_id="trigger_user",
            display_name="Triggerbot User",
            skill=0.4,
            cheats=[TriggerbotCheat()],
        ),
        PlayerProfile(
            player_id="macro_user",
            display_name="Macro User",
            skill=0.5,
            cheats=[MacroCheat()],
        ),
        PlayerProfile(
            player_id="tamper_user",
            display_name="Tampered Client",
            skill=0.5,
            cheats=[MemoryTamperCheat()],
        ),
        *targets,
    ]
    return SimulationEngine(
        players=players, rules=WorldRules(), seed=seed, ticks=64 * 14, scenario="all_in_one"
    )


SCENARIOS: dict[str, Scenario] = {
    "clean_baseline": Scenario(
        "clean_baseline",
        "Skilled but legitimate player. Should produce no signals.",
        _clean,
        expected_signals=(),
    ),
    "aimbot": Scenario(
        "aimbot",
        "Player with aim assistance that snaps to nearest enemy on fire.",
        _aimbot,
        expected_signals=("statistical_aim",),
    ),
    "speedhack": Scenario(
        "speedhack",
        "Movement velocity scaled above the rules' maximum.",
        _speedhack,
        expected_signals=("kinematic",),
    ),
    "wallhack": Scenario(
        "wallhack",
        "Player pre-aims through occluding geometry.",
        _wallhack,
        expected_signals=("visibility",),
    ),
    "triggerbot": Scenario(
        "triggerbot",
        "Auto-fires the moment the crosshair touches an enemy.",
        _triggerbot,
        expected_signals=("reaction_timing",),
    ),
    "macro": Scenario(
        "macro",
        "Perfectly periodic clicking via a macro.",
        _macro,
        expected_signals=("behavioral",),
    ),
    "memory_tamper": Scenario(
        "memory_tamper",
        "Client integrity beacon reports tampered code and unknown modules.",
        _memory_tamper,
        expected_signals=("integrity",),
    ),
    "packet_replay": Scenario(
        "packet_replay",
        "Client occasionally rewinds packet sequence numbers.",
        _packet_replay,
        expected_signals=("network",),
    ),
    "all_in_one": Scenario(
        "all_in_one",
        "Mixed lobby with one clean player and several distinct cheats.",
        _all_in_one,
        expected_signals=(
            "statistical_aim",
            "kinematic",
            "reaction_timing",
            "behavioral",
            "integrity",
        ),
    ),
}


def list_scenarios() -> list[Scenario]:
    return list(SCENARIOS.values())


def load_scenario(name: str, seed: int = 1337) -> SimulationResult:
    if name not in SCENARIOS:
        raise KeyError(
            f"Unknown scenario: {name}. Available: {sorted(SCENARIOS.keys())}"
        )
    return SCENARIOS[name].builder(seed).run()


def build_default_detection_engine() -> DetectionEngine:
    return DetectionEngine(
        [
            KinematicDetector(),
            StatisticalAimDetector(),
            VisibilityDetector(),
            ReactionTimingDetector(),
            BehavioralDetector(),
            IntegrityDetector(),
            NetworkDetector(),
        ]
    )
