"""Cheat simulators (educational).

These classes do **not** implement working cheats. They produce synthetic
input/output deltas inside the sandbox so the detector pipeline has something
non-trivial to flag. They never touch a real game, real memory, or a real
network.
"""

from sandbox.cheats.aimbot import AimbotCheat
from sandbox.cheats.base import CheatContext, CheatProfile
from sandbox.cheats.macro import MacroCheat
from sandbox.cheats.memory_tamper import MemoryTamperCheat
from sandbox.cheats.packet_replay import PacketReplayCheat
from sandbox.cheats.speedhack import SpeedhackCheat
from sandbox.cheats.triggerbot import TriggerbotCheat
from sandbox.cheats.wallhack import WallhackCheat

__all__ = [
    "AimbotCheat",
    "CheatContext",
    "CheatProfile",
    "MacroCheat",
    "MemoryTamperCheat",
    "PacketReplayCheat",
    "SpeedhackCheat",
    "TriggerbotCheat",
    "WallhackCheat",
]
