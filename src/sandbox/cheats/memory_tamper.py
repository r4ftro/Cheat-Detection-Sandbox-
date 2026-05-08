"""Simulated memory-tampering / DLL-injection beacon.

In the real world, anti-cheat agents inspect the loaded module list, hash code
sections, and watch for debuggers attached to the game process. This cheat
simply mutates the synthetic integrity report so the integrity detector has
something to flag.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sandbox.cheats.base import CheatContext, CheatProfile

_SUSPICIOUS_MODULES = (
    "kernel32.dll",
    "user32.dll",
    "vulkan-1.dll",
    "client_helper64.dll",
    "x_overlay.dll",  # synthetic injected DLL name
)


@dataclass
class MemoryTamperCheat(CheatProfile):
    name: str = "memory_tamper"
    description: str = "Patches code in memory and loads an extra DLL."
    fake_checksum: str = "deadbeefcafebabe0000000000000000"
    extra_modules: tuple[str, ...] = field(default_factory=lambda: _SUSPICIOUS_MODULES)
    debugger: bool = True

    def educational_summary(self) -> str:
        return (
            "Memory tampering (CheatEngine-style code patches, DLL injection, hooked "
            "syscalls) shows up to client-side anti-cheat as a checksum mismatch on "
            "code pages, an unexpected module appearing in the loader list, or a "
            "debugger flag set on the process. Hardware-level cheats hide from "
            "ring-3 scanners, which is why kernel-mode anti-cheats exist."
        )

    def leak_metadata(self, ctx: CheatContext) -> dict[str, object]:
        return {
            "fake_checksum": self.fake_checksum,
            "extra_modules": self.extra_modules,
            "debugger": self.debugger,
        }
