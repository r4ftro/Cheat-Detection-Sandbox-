"""Detection engine — fans events out to all detectors and aggregates verdicts."""

from __future__ import annotations

from dataclasses import dataclass, field

from sandbox.core.engine import SimulationResult
from sandbox.detectors.base import Detector, DetectorResult, Signal, Verdict


@dataclass
class PlayerSummary:
    player_id: str
    display_name: str
    declared_cheats: list[str]
    overall_verdict: Verdict
    risk_score: float  # 0..1
    detector_results: list[DetectorResult] = field(default_factory=list)
    signals: list[Signal] = field(default_factory=list)


@dataclass
class IncidentReport:
    scenario: str
    seed: int
    detectors: list[str]
    players: list[PlayerSummary]


_VERDICT_RANK = {Verdict.CLEAN: 0, Verdict.SUSPICIOUS: 1, Verdict.CHEATING: 2}


class DetectionEngine:
    """Run a list of detectors and produce a single :class:`IncidentReport`."""

    def __init__(self, detectors: list[Detector]):
        self.detectors = detectors

    def analyze(self, sim: SimulationResult) -> IncidentReport:
        player_ids = [p.player_id for p in sim.players]
        all_results: dict[str, list[DetectorResult]] = {pid: [] for pid in player_ids}
        for detector in self.detectors:
            for res in detector.analyze(sim.events, player_ids):
                all_results.setdefault(res.player_id, []).append(res)

        summaries: list[PlayerSummary] = []
        for player in sim.players:
            results = all_results.get(player.player_id, [])
            signals: list[Signal] = [s for r in results for s in r.signals]
            top_verdict = max(
                (r.verdict for r in results), default=Verdict.CLEAN, key=_VERDICT_RANK.get
            )
            risk = self._risk_score(results)
            summaries.append(
                PlayerSummary(
                    player_id=player.player_id,
                    display_name=player.display_name,
                    declared_cheats=player.cheat_names,
                    overall_verdict=top_verdict,
                    risk_score=risk,
                    detector_results=results,
                    signals=signals,
                )
            )

        return IncidentReport(
            scenario=sim.scenario,
            seed=sim.seed,
            detectors=[d.name for d in self.detectors],
            players=summaries,
        )

    @staticmethod
    def _risk_score(results: list[DetectorResult]) -> float:
        if not results:
            return 0.0
        # 1 - product(1 - confidence_i): noisy-OR aggregation, classic for risk fusion.
        product = 1.0
        for r in results:
            product *= 1.0 - max(0.0, min(1.0, r.confidence))
        return round(1.0 - product, 4)
