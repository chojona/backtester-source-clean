"""Deterministic constructed paths used to show the interaction rules.

Every path is invented. Nothing here is a market statistic.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backtester.data import Bar

from .catalog import COORDINATE_SYSTEM, METHODOLOGY_VERSION, PRODUCER, LevelSnapshot
from .interactions import ConstructedSession, detect_events, label_outcomes

UTC = timezone.utc
START = datetime(2026, 3, 2, 14, 30, tzinfo=UTC)


def _bar(index, price, *, high=None, low=None, close=None, coverage="UNVERIFIED", state="TRADED", contract="NQH26"):
    stamp = START + timedelta(minutes=index)
    close = price if close is None else close
    high = price if high is None else high
    low = price if low is None else low
    return Bar(stamp, price, high, low, close, 1, contract, "NQ", timedelta(minutes=1),
               bar_state=state, coverage_state=coverage)


def _level(name, price, *, contract="NQH26", expires=None):
    return LevelSnapshot(
        level_id=f"{name}:{contract}:2026-03-02",
        family="previous_rth" if name.startswith("previous") else "overnight",
        price=price,
        contract=contract,
        source_session="2026-03-02",
        producer=PRODUCER,
        methodology_version=METHODOLOGY_VERSION,
        available_at=START,
        expires_at=expires or START + timedelta(minutes=30),
        completeness="complete",
        coordinate_system=COORDINATE_SYSTEM,
        cutoff=START + timedelta(minutes=30),
    )


def _session(bars, contract="NQH26"):
    closed = bars[-1].end if bars else START
    return ConstructedSession("synthetic-demonstration", contract, tuple(bars), closed)


def _run(bars, levels, *, complete=True):
    session = _session(bars, bars[0].contract)
    cutoff = session.closed_at if complete else bars[0].end
    events = detect_events(session, levels, session.closed_at if complete else cutoff, session_complete=complete)
    labels = label_outcomes(session, levels, events)
    return {
        "events": tuple((event.kind, event.level_id, event.detail) for event in events),
        "labels": tuple((label.level_id, label.outcome, label.first_passage) for label in labels),
    }


def demonstrations():
    """Fixed paths. Keys are scenario names and values are event and label tuples."""
    level = _level("previous_rth_high", 100)
    rival = _level("overnight_high", 110)
    return {
        "rejection_from_below": _run([
            _bar(0, 98, high=98, low=97, close=98),
            _bar(1, 99, high=100, low=99, close=99),
        ], (level,)),
        "penetration_and_continuation": _run([
            _bar(0, 99, high=99, low=98, close=99),
            _bar(1, 100, high=102, low=100, close=101),
            _bar(2, 102, high=103, low=101, close=102),
        ], (level,)),
        "failed_breakout": _run([
            _bar(0, 99, high=99, low=98, close=99),
            _bar(1, 100, high=102, low=100, close=101),
            _bar(2, 99, high=100, low=98, close=99),
        ], (level,)),
        "repeat_contact": _run([
            _bar(0, 98, high=98, low=97, close=98),
            _bar(1, 99, high=100, low=99, close=99),
            _bar(2, 97, high=98, low=96, close=97),
            _bar(3, 99, high=100, low=99, close=99),
        ], (level,)),
        "competing_target_first_passage": _run([
            _bar(0, 98, high=98, low=97, close=98),
            _bar(1, 99, high=100, low=99, close=99),
            _bar(2, 105, high=106, low=104, close=105),
        ], (level, rival)),
        "ambiguous_barriers": _run([
            _bar(0, 105, high=111, low=99, close=105),
        ], (level, rival)),
        "censored_no_passage": _run([
            _bar(0, 80, high=81, low=79, close=80),
            _bar(1, 82, high=83, low=81, close=82),
        ], (level,)),
        "missing_bar_censors": _run([
            _bar(0, 98, high=98, low=97, close=98),
            _bar(2, 99, high=100, low=99, close=99, coverage="UNKNOWN"),
        ], (level,)),
        "other_contract_is_isolated": _run([
            _bar(0, 98, high=100, low=97, close=99),
        ], (_level("previous_rth_high", 100, contract="NQM26"),)),
    }
