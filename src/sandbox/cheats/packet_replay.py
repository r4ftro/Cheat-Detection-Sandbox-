"""Packet replay / out-of-order packet cheat."""

from __future__ import annotations

from dataclasses import dataclass

from sandbox.cheats.base import CheatContext, CheatProfile


@dataclass
class PacketReplayCheat(CheatProfile):
    name: str = "packet_replay"
    description: str = "Occasionally rewinds packet sequence numbers to replay state."
    every_n_ticks: int = 23
    rewind_by: int = 4

    def educational_summary(self) -> str:
        return (
            "Some network cheats inject duplicated or rewound packets to replay a "
            "favorable game state, or to confuse server-side hit registration. "
            "Detectors track per-client sequence-number monotonicity and acceptable "
            "RTT bands — a sudden rewind is a strong signal."
        )

    def influence_packet(self, ctx: CheatContext, seq: int) -> int:
        if ctx.tick > 0 and ctx.tick % self.every_n_ticks == 0:
            return max(0, seq - self.rewind_by)
        return seq
