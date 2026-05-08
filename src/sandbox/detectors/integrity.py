"""Client-integrity detector.

In real anti-cheat agents this corresponds to module enumeration, code-section
hashing, and debugger detection. The sandbox simulates it via integrity beacons
the engine emits once per second.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sandbox.core.engine import CLEAN_CODE_CHECKSUM, CLEAN_MODULES
from sandbox.core.events import EventType, GameEvent, IntegrityReport
from sandbox.detectors.base import Detector, DetectorResult, Signal, Verdict

_DEFAULT_BLOCKLIST = (
    "x_overlay.dll",
    "memhack32.dll",
    "speed_proxy.dll",
)


@dataclass
class IntegrityDetector(Detector):
    name: str = "integrity"
    description: str = "Validates client checksums, module list, and debugger flag."
    expected_checksum: str = CLEAN_CODE_CHECKSUM
    allowed_modules: tuple[str, ...] = CLEAN_MODULES
    module_blocklist: tuple[str, ...] = field(default_factory=lambda: _DEFAULT_BLOCKLIST)

    def educational_summary(self) -> str:
        return (
            "Client integrity checks are the first line of defense for unauthenticated "
            "code paths. The agent hashes its own code sections, enumerates loaded "
            "modules, and watches for debuggers. Mismatches don't always mean a cheat "
            "— mods, overlays, accessibility tools — so production systems combine "
            "these signals with behavioral evidence before banning."
        )

    def _analyze_player(self, reports: list[IntegrityReport]) -> DetectorResult:
        signals: list[Signal] = []
        for report in reports:
            if report.code_checksum != self.expected_checksum:
                signals.append(
                    Signal(
                        detector=self.name,
                        player_id=report.player_id,
                        tick=report.tick,
                        t=report.t,
                        severity=0.9,
                        summary="Client code-section checksum mismatch",
                        explanation=(
                            "The hash of the client's executable code does not match "
                            "the build the server expected. This indicates an in-memory "
                            "patch (e.g. CheatEngine, Detours hook) or a tampered "
                            "binary on disk."
                        ),
                        evidence={
                            "expected": self.expected_checksum,
                            "observed": report.code_checksum,
                        },
                    )
                )
            blocked = sorted(set(report.loaded_modules) & set(self.module_blocklist))
            unknown = [
                m for m in report.loaded_modules
                if m not in self.allowed_modules and m not in self.module_blocklist
            ]
            if blocked:
                signals.append(
                    Signal(
                        detector=self.name,
                        player_id=report.player_id,
                        tick=report.tick,
                        t=report.t,
                        severity=0.95,
                        summary=f"Block-listed module loaded: {', '.join(blocked)}",
                        explanation=(
                            "One or more modules on the cheat-tooling block-list are "
                            "loaded into the game process. In production this would "
                            "trigger an automatic kick and a server-side incident."
                        ),
                        evidence={"modules": blocked},
                    )
                )
            if unknown:
                signals.append(
                    Signal(
                        detector=self.name,
                        player_id=report.player_id,
                        tick=report.tick,
                        t=report.t,
                        severity=0.4,
                        summary=f"Unknown module(s): {', '.join(unknown[:3])}",
                        explanation=(
                            "Modules outside the expected baseline were observed in "
                            "the loader list. These are often benign (overlays, "
                            "drivers) but warrant correlation with other signals."
                        ),
                        evidence={"modules": unknown},
                    )
                )
            if report.debugger_present:
                signals.append(
                    Signal(
                        detector=self.name,
                        player_id=report.player_id,
                        tick=report.tick,
                        t=report.t,
                        severity=0.85,
                        summary="Debugger attached to the game process",
                        explanation=(
                            "The integrity beacon reports an attached debugger. Outside "
                            "of QA builds this is highly suspicious — debuggers are how "
                            "cheat developers iterate on memory edits and hooks."
                        ),
                        evidence={"debugger_present": True},
                    )
                )

        verdict = Verdict.CLEAN
        confidence = 0.0
        if signals:
            severity = max(s.severity for s in signals)
            confidence = min(1.0, 0.5 + 0.1 * len(signals) + 0.3 * severity)
            verdict = Verdict.CHEATING if severity >= 0.8 else Verdict.SUSPICIOUS
        return DetectorResult(
            self.name,
            reports[0].player_id if reports else "",
            verdict,
            confidence,
            # Deduplicate signals by summary so we don't spam the report with a
            # repeated checksum mismatch at every beacon.
            list({(s.summary, s.player_id): s for s in signals}.values()),
        )

    def analyze(self, events: list[GameEvent], player_ids: list[str]) -> list[DetectorResult]:
        by_player: dict[str, list[IntegrityReport]] = {pid: [] for pid in player_ids}
        for ev in events:
            if ev.type is EventType.INTEGRITY and ev.player_id in by_player:
                by_player[ev.player_id].append(ev.payload)
        results = []
        for pid in player_ids:
            res = self._analyze_player(by_player[pid])
            res.player_id = pid
            results.append(res)
        return results
