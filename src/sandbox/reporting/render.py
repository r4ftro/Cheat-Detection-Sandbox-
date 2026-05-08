"""Render :class:`IncidentReport` instances to humans and machines."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from sandbox.detectors.base import Verdict
from sandbox.detectors.engine import IncidentReport, PlayerSummary

_VERDICT_COLORS = {
    Verdict.CLEAN: "\033[32m",      # green
    Verdict.SUSPICIOUS: "\033[33m", # yellow
    Verdict.CHEATING: "\033[31m",   # red
}
_RESET = "\033[0m"


def _verdict_label(v: Verdict, color: bool) -> str:
    label = v.value.upper()
    if not color:
        return label
    return f"{_VERDICT_COLORS[v]}{label}{_RESET}"


def _player_lines(p: PlayerSummary, color: bool) -> list[str]:
    lines: list[str] = []
    lines.append(
        f"  Player: {p.display_name} ({p.player_id}) — "
        f"{_verdict_label(p.overall_verdict, color)} "
        f"[risk={p.risk_score:.2f}]"
    )
    if p.declared_cheats:
        lines.append(f"    Declared cheats: {', '.join(p.declared_cheats)}")
    else:
        lines.append("    Declared cheats: (none — clean configuration)")
    for r in p.detector_results:
        if r.verdict is Verdict.CLEAN and not r.signals:
            continue
        lines.append(
            f"    [{r.detector}] {_verdict_label(r.verdict, color)} "
            f"confidence={r.confidence:.2f}"
        )
        for s in r.signals:
            lines.append(f"      - {s.summary}")
            lines.append(f"          {s.explanation}")
            if s.evidence:
                lines.append(f"          evidence={s.evidence}")
    return lines


def format_report_text(report: IncidentReport, color: bool = True) -> str:
    parts: list[str] = []
    parts.append(f"Scenario:  {report.scenario}  (seed={report.seed})")
    parts.append(f"Detectors: {', '.join(report.detectors)}")
    parts.append("")
    for player in report.players:
        parts.extend(_player_lines(player, color=color))
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def report_to_dict(report: IncidentReport) -> dict[str, Any]:
    return {
        "scenario": report.scenario,
        "seed": report.seed,
        "detectors": list(report.detectors),
        "players": [
            {
                "player_id": p.player_id,
                "display_name": p.display_name,
                "declared_cheats": list(p.declared_cheats),
                "overall_verdict": p.overall_verdict.value,
                "risk_score": p.risk_score,
                "detector_results": [
                    {
                        "detector": r.detector,
                        "verdict": r.verdict.value,
                        "confidence": r.confidence,
                        "signals": [asdict(s) for s in r.signals],
                    }
                    for r in p.detector_results
                ],
            }
            for p in report.players
        ],
    }
