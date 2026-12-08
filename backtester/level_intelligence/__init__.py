"""Causal level catalog and constructed-session interaction labels.

Prices come from the existing feature engine. This package does not refit
VWAP, estimate historical probabilities, or read sealed market archives.
"""

from .catalog import (
    COORDINATE_SYSTEM,
    METHODOLOGY_VERSION,
    PRODUCER,
    LevelSnapshot,
    build_catalog,
)
from .interactions import (
    ConstructedSession,
    InteractionEvent,
    OutcomeLabel,
    detect_events,
    label_outcomes,
    strip_events,
)
from .registry import LIE_ID, LIE_REVISION, load_lie_registry

__all__ = [
    "COORDINATE_SYSTEM",
    "LIE_ID",
    "LIE_REVISION",
    "METHODOLOGY_VERSION",
    "PRODUCER",
    "ConstructedSession",
    "InteractionEvent",
    "LevelSnapshot",
    "OutcomeLabel",
    "build_catalog",
    "detect_events",
    "label_outcomes",
    "load_lie_registry",
    "strip_events",
]
