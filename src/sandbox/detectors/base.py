"""Detector contract and shared dataclasses."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum

from sandbox.core.events import GameEvent


class Verdict(str, Enum):
    """Coarse outcome bucket for a detector's analysis of a player."""

    CLEAN = "clean"
    SUSPICIOUS = "suspicious"
    CHEATING = "cheating"


@dataclass
class Signal:
    """A single piece of evidence raised by a detector.

    The textual ``explanation`` is intentionally first-class — this project is
    educational, so every signal must teach the reader why the pattern is
    suspicious.
    """

    detector: str
    player_id: str
    tick: int
    t: float
    severity: float  # 0..1
    summary: str
    explanation: str
    evidence: dict[str, object] = field(default_factory=dict)


@dataclass
class DetectorResult:
    """Per-player verdict produced by a single detector."""

    detector: str
    player_id: str
    verdict: Verdict
    confidence: float  # 0..1
    signals: list[Signal] = field(default_factory=list)


class Detector(ABC):
    """Base class. Implement :meth:`analyze`."""

    name: str = "detector"
    description: str = ""

    @abstractmethod
    def analyze(self, events: list[GameEvent], player_ids: list[str]) -> list[DetectorResult]:
        """Return one :class:`DetectorResult` per player in ``player_ids``."""

    def educational_summary(self) -> str:
        """Override to teach the reader what this detector looks for."""
        return self.description
