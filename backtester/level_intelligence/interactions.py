"""Causal interaction events and separate offline outcome labels.

Detection uses only bars and levels available at the bar close. Outcome labels
are a second pass over a finished constructed session. Neither pass estimates
a probability or reads a market archive.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .catalog import LevelSnapshot, active_levels

_KINDS = (
    "first_contact",
    "repeat_contact",
    "approach",
    "penetration",
    "rejection",
    "continuation",
    "failed_breakout",
    "competing_first_passage",
    "censored",
    "intrabar_ambiguous",
)


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class ConstructedSession:
    session_id: str
    contract: str
    bars: tuple
    closed_at: datetime
    provenance: str = "synthetic_constructed"

    def __post_init__(self):
        if self.provenance != "synthetic_constructed":
            raise ValueError("level interactions accept constructed sessions only")
        if not self.session_id or not self.contract:
            raise ValueError("constructed session identity is required")
        object.__setattr__(self, "closed_at", _utc(self.closed_at))
        bars = tuple(self.bars)
        previous = None
        for bar in bars:
            if bar.contract != self.contract:
                raise ValueError("a constructed session contains one contract")
            if previous and bar.timestamp < previous.end:
                raise ValueError("constructed bars must be chronological")
            previous = bar
        object.__setattr__(self, "bars", bars)


@dataclass(frozen=True)
class InteractionEvent:
    kind: str
    level_id: str
    contract: str
    bar_end: datetime
    approach: str | None = None
    detail: str = ""

    def __post_init__(self):
        if self.kind not in _KINDS:
            raise ValueError("unknown interaction event")
        object.__setattr__(self, "bar_end", _utc(self.bar_end))


@dataclass(frozen=True)
class OutcomeLabel:
    level_id: str
    outcome: str
    first_passage: bool
    competing_level_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if self.outcome not in {
            "rejection", "continuation", "failed_breakout", "censored", "ambiguous", "no_passage",
        }:
            raise ValueError("unknown outcome label")


@dataclass
class _State:
    contacts: int = 0
    approach: str | None = None
    penetrated: bool = False
    side: str | None = None
    resolved: bool = False
    continued: bool = False
    ambiguous: bool = False
    censored: bool = False
    passage: bool = False


def _approach(previous_close, price) -> str:
    if previous_close is None:
        return "unknown"
    if previous_close < price:
        return "up"
    if previous_close > price:
        return "down"
    return "flat"


def _straddle(bar, price) -> bool:
    return bar.low < price < bar.high


def _beyond(side, close, price) -> bool:
    return (side == "up" and close > price) or (side == "down" and close < price)


def _returned(side, close, price) -> bool:
    return (side == "up" and close < price) or (side == "down" and close > price)


def _emit(events, seen, kind, level, bar, approach, detail=""):
    key = (kind, level.level_id, bar.end)
    if key in seen:
        return
    seen.add(key)
    events.append(InteractionEvent(kind, level.level_id, level.contract, bar.end, approach, detail))


def detect_events(session: ConstructedSession, levels, cutoff, *, session_complete=False) -> tuple[InteractionEvent, ...]:
    """Events implied by the bars whose close is at or before ``cutoff``."""
    cutoff = _utc(cutoff)
    if session_complete and cutoff < session.closed_at:
        raise ValueError("a session cannot be complete before its close")
    levels = tuple(levels)
    if any(not isinstance(level, LevelSnapshot) for level in levels):
        raise ValueError("events require level snapshots")
    events: list[InteractionEvent] = []
    seen: set[tuple] = set()
    state = {level.level_id: _State() for level in levels}
    passage_open = True
    previous_close = None
    previous_end = None
    considered = [bar for bar in session.bars if bar.end <= cutoff]
    for bar in considered:
        missing = bar.coverage_state == "UNKNOWN" or (previous_end is not None and bar.timestamp != previous_end)
        if missing:
            for level in active_levels(levels, bar.end, session.contract):
                row = state[level.level_id]
                if not row.censored:
                    row.censored = True
                    _emit(events, seen, "censored", level, bar, row.approach, "missing_data")
            previous_end = bar.end
            previous_close = None
            continue
        if bar.bar_state != "TRADED":
            previous_end = bar.end
            continue
        eligible = active_levels(levels, bar.end, session.contract)
        touched = [level for level in eligible if level.price is not None and bar.low <= level.price <= bar.high]
        competing = len(touched) >= 2
        for level in touched:
            row = state[level.level_id]
            if row.censored:
                continue
            approach = _approach(previous_close, level.price)
            straddles = _straddle(bar, level.price)
            if row.contacts == 0:
                _emit(events, seen, "first_contact", level, bar, approach)
            else:
                _emit(events, seen, "repeat_contact", level, bar, approach)
            _emit(events, seen, "approach", level, bar, approach)
            row.contacts += 1
            row.approach = approach
            if competing or straddles:
                row.ambiguous = True
                detail = "competing_targets" if competing else "bar_straddles_level"
                _emit(events, seen, "intrabar_ambiguous", level, bar, approach, detail)
                if competing and passage_open:
                    row.censored = True
                    _emit(events, seen, "censored", level, bar, approach, "ambiguous_first_passage")
                continue
            if passage_open and row.contacts == 1:
                row.passage = True
                passage_open = False
                others = tuple(item.level_id for item in eligible if item.level_id != level.level_id)
                _emit(events, seen, "competing_first_passage", level, bar, approach, ",".join(others))
            if row.resolved or approach in {"unknown", "flat"}:
                continue
            if not row.penetrated and _beyond(approach, bar.close, level.price):
                row.penetrated = True
                row.side = approach
                _emit(events, seen, "penetration", level, bar, approach)
            elif not row.penetrated and _returned(approach, bar.close, level.price):
                row.resolved = True
                _emit(events, seen, "rejection", level, bar, approach)
        if not competing:
            for level in eligible:
                row = state[level.level_id]
                if row.censored or row.resolved or not row.penetrated or row.side is None:
                    continue
                if any(event.level_id == level.level_id and event.bar_end == bar.end and event.kind == "penetration"
                       for event in events):
                    continue
                if _straddle(bar, level.price):
                    row.ambiguous = True
                    _emit(events, seen, "intrabar_ambiguous", level, bar, row.approach, "bar_straddles_level")
                    continue
                if _beyond(row.side, bar.close, level.price):
                    if not row.continued:
                        row.continued = True
                        _emit(events, seen, "continuation", level, bar, row.side)
                elif _returned(row.side, bar.close, level.price):
                    row.resolved = True
                    _emit(events, seen, "failed_breakout", level, bar, row.side)
        previous_close = bar.close
        previous_end = bar.end
    if session_complete and any(bar.end == session.closed_at for bar in considered):
        bar = considered[-1]
        for level in levels:
            if level.contract != session.contract or level.completeness != "complete":
                continue
            row = state[level.level_id]
            if row.contacts == 0 and not row.censored:
                _emit(events, seen, "censored", level, bar, None, "no_passage")
            elif row.penetrated and not row.resolved and not row.continued and not row.censored:
                _emit(events, seen, "censored", level, bar, row.approach, "unresolved_after_penetration")
    return tuple(events)


def strip_events(events, cutoff) -> tuple[InteractionEvent, ...]:
    """Drop events that were not knowable at ``cutoff``."""
    cutoff = _utc(cutoff)
    return tuple(event for event in events if event.bar_end <= cutoff)


def label_outcomes(session: ConstructedSession, levels, events) -> tuple[OutcomeLabel, ...]:
    """Offline labels. This function does not discover events."""
    if session.provenance != "synthetic_constructed":
        raise ValueError("outcome labels require a constructed session")
    by_level: dict[str, list[InteractionEvent]] = {}
    for event in events:
        by_level.setdefault(event.level_id, []).append(event)
    labels = []
    for level in levels:
        if level.contract != session.contract or level.completeness != "complete":
            continue
        rows = by_level.get(level.level_id, [])
        kinds = {row.kind for row in rows}
        passage = "competing_first_passage" in kinds
        competitors = tuple(row.detail for row in rows if row.kind == "competing_first_passage" and row.detail)
        if "intrabar_ambiguous" in kinds and not ({"rejection", "continuation", "failed_breakout"} & kinds):
            outcome = "ambiguous"
        elif "failed_breakout" in kinds:
            outcome = "failed_breakout"
        elif "continuation" in kinds:
            outcome = "continuation"
        elif "rejection" in kinds:
            outcome = "rejection"
        elif "censored" in kinds:
            outcome = "censored"
        elif not rows:
            outcome = "no_passage"
        else:
            outcome = "censored"
        labels.append(OutcomeLabel(level.level_id, outcome, passage, competitors))
    return tuple(labels)
