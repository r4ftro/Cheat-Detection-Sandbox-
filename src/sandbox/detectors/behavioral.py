"""Behavioral detector — flags macro-like input periodicity and low entropy."""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from itertools import pairwise

from sandbox.core.events import EventType, GameEvent, InputSample
from sandbox.detectors.base import Detector, DetectorResult, Signal, Verdict


@dataclass
class BehavioralDetector(Detector):
    name: str = "behavioral"
    description: str = "Flags macro-like periodicity and unnaturally low input entropy."
    min_clicks: int = 10
    max_cv_for_macro: float = 0.05  # coefficient of variation
    min_entropy_bits: float = 1.5  # for inter-click intervals

    def educational_summary(self) -> str:
        return (
            "Macros generate inter-click intervals with near-zero variance. We "
            "compute the coefficient of variation and the Shannon entropy of "
            "discretized intervals — both collapse to ~0 for a perfect macro and "
            "stay non-trivial for a human."
        )

    def _entropy(self, intervals: list[int]) -> float:
        if not intervals:
            return 0.0
        counts: dict[int, int] = {}
        for i in intervals:
            counts[i] = counts.get(i, 0) + 1
        total = sum(counts.values())
        return -sum((c / total) * math.log2(c / total) for c in counts.values())

    def _analyze_player(self, inputs: list[InputSample]) -> DetectorResult:
        click_ticks = [s.tick for s in inputs if s.fire]
        if len(click_ticks) < self.min_clicks:
            return DetectorResult(self.name, "", Verdict.CLEAN, 0.0, [])
        intervals = [b - a for a, b in pairwise(click_ticks)]
        if not intervals:
            return DetectorResult(self.name, "", Verdict.CLEAN, 0.0, [])
        mean = statistics.mean(intervals)
        if mean == 0:
            return DetectorResult(self.name, "", Verdict.CLEAN, 0.0, [])
        cv = statistics.pstdev(intervals) / mean
        entropy = self._entropy(intervals)
        signals: list[Signal] = []
        if cv <= self.max_cv_for_macro and entropy <= self.min_entropy_bits:
            signals.append(
                Signal(
                    detector=self.name,
                    player_id=inputs[0].player_id,
                    tick=click_ticks[-1],
                    t=inputs[-1].t,
                    severity=min(1.0, 0.7 + (self.max_cv_for_macro - cv) * 5),
                    summary=f"Periodic clicking: CV={cv:.3f}, H={entropy:.2f} bits",
                    explanation=(
                        "The interval between consecutive clicks has near-zero "
                        "variance and very low Shannon entropy. Human clicking "
                        "produces a wide log-normal distribution (CV typically "
                        "0.2-0.6) — values this tight indicate a programmable "
                        "mouse macro or external automation."
                    ),
                    evidence={
                        "coefficient_of_variation": round(cv, 4),
                        "entropy_bits": round(entropy, 3),
                        "click_count": len(click_ticks),
                        "median_interval_ticks": statistics.median(intervals),
                    },
                )
            )
        verdict = Verdict.CLEAN
        confidence = 0.0
        if signals:
            confidence = 0.8
            verdict = Verdict.CHEATING
        return DetectorResult(
            self.name,
            inputs[0].player_id if inputs else "",
            verdict,
            confidence,
            signals,
        )

    def analyze(self, events: list[GameEvent], player_ids: list[str]) -> list[DetectorResult]:
        inputs: dict[str, list[InputSample]] = {pid: [] for pid in player_ids}
        for ev in events:
            if ev.type is EventType.INPUT and ev.player_id in inputs:
                inputs[ev.player_id].append(ev.payload)
        results = []
        for pid in player_ids:
            res = self._analyze_player(inputs[pid])
            res.player_id = pid
            results.append(res)
        return results
