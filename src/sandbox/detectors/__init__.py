"""Detection modules consumed by the detection engine."""

from sandbox.detectors.base import Detector, DetectorResult, Signal, Verdict
from sandbox.detectors.behavioral import BehavioralDetector
from sandbox.detectors.engine import DetectionEngine
from sandbox.detectors.integrity import IntegrityDetector
from sandbox.detectors.kinematic import KinematicDetector
from sandbox.detectors.network import NetworkDetector
from sandbox.detectors.statistical import StatisticalAimDetector
from sandbox.detectors.timing import ReactionTimingDetector
from sandbox.detectors.visibility import VisibilityDetector

__all__ = [
    "BehavioralDetector",
    "DetectionEngine",
    "Detector",
    "DetectorResult",
    "IntegrityDetector",
    "KinematicDetector",
    "NetworkDetector",
    "ReactionTimingDetector",
    "Signal",
    "StatisticalAimDetector",
    "Verdict",
    "VisibilityDetector",
]
