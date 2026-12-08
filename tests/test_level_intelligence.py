"""Causal level catalog, constructed interactions, and the frozen H4 registry."""

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from backtester.experiments.protocol import FAMILY, Protocol, load_registry
from backtester.features import FeatureEngine
from backtester.level_intelligence.catalog import PRODUCER, build_catalog
from backtester.level_intelligence.demonstrations import START, demonstrations
from backtester.level_intelligence.interactions import (
    ConstructedSession, detect_events, label_outcomes, strip_events,
)
from backtester.level_intelligence.registry import LIE_ID, load_lie_registry
from backtester.data import Bar
from backtester.sessions import SessionCalendar


def day_bars(day, contract="NQH26", price=100):
    calendar = SessionCalendar()
    opened, closed, _, _ = calendar.bounds(day)
    stamp = opened
    bars = []
    while stamp < closed:
        if calendar.valid_bar(stamp, timedelta(minutes=1)):
            bars.append(Bar(stamp, price, price + 1, price - 1, price, 1, contract, "NQ", timedelta(minutes=1)))
        stamp += timedelta(minutes=1)
    return bars

UTC = timezone.utc
H4 = Path(__file__).resolve().parents[1] / "config/experiments/h4.synthetic.v1.toml"
LIE = Path(__file__).resolve().parents[1] / "config/experiments/lie.synthetic.v1.toml"


def _by_name(levels, name):
    matches = [level for level in levels if level.level_id.startswith(name + ":")]
    assert matches, name
    return matches[-1]


def test_catalog_uses_feature_engine_prices_and_freezes_overnight_until_rth():
    calendar = SessionCalendar()
    monday = day_bars(date(2026, 1, 5), contract="NQH26", price=100)
    tuesday = day_bars(date(2026, 1, 6), contract="NQH26", price=120)
    early = [bar for bar in tuesday if calendar.classify(bar.timestamp).session == "OVERNIGHT"][:3]
    developing = build_catalog(monday + early, early[-1].end, calendar)
    overnight = _by_name(developing, "overnight_high")
    assert overnight.completeness == "incomplete" and overnight.price is None
    previous = _by_name(developing, "previous_rth_high")
    assert previous.completeness == "complete" and previous.price == 101
    assert previous.contract == "NQH26"
    assert previous.producer == PRODUCER
    assert previous.coordinate_system == "raw_unadjusted_exact_contract"
    assert previous.source_session == "2026-01-05"
    rth = next(bar for bar in tuesday if calendar.classify(bar.timestamp).session == "RTH")
    frozen = build_catalog(monday + tuesday, rth.end, calendar)
    assert _by_name(frozen, "overnight_high").price == 121
    assert _by_name(frozen, "overnight_low").price == 119
    assert _by_name(frozen, "previous_rth_low").price == 99
    engine = FeatureEngine(calendar)
    values = None
    for bar in monday + tuesday:
        values = engine.update(bar)
        if bar.end == rth.end:
            break
    assert values["ONH"] == _by_name(frozen, "overnight_high").price
    assert values["PDH"] == _by_name(frozen, "previous_rth_high").price
    assert frozen[-1].cutoff == rth.end
    assert all(level.family != "vwap" for level in frozen)


def test_catalog_prefix_is_invariant_to_later_bars_and_missing_rth():
    calendar = SessionCalendar()
    monday = day_bars(date(2026, 1, 5), contract="NQH26")
    tuesday = day_bars(date(2026, 1, 6), contract="NQH26", price=110)
    cutoff = tuesday[10].end
    prefix = build_catalog(monday + tuesday[:11], cutoff, calendar)
    mutated = monday + tuesday[:11] + [replace(bar, open=900, high=901, low=899, close=900) for bar in tuesday[11:]]
    assert build_catalog(mutated, cutoff, calendar) == prefix
    gapped = [bar for bar in monday if bar.timestamp.astimezone(UTC).hour != 15]
    withheld = build_catalog(gapped + tuesday, tuesday[0].end, calendar)
    assert _by_name(withheld, "previous_rth_high").completeness == "incomplete"
    assert _by_name(withheld, "previous_rth_high").price is None


def test_catalog_isolates_contracts_and_session_expiration():
    calendar = SessionCalendar()
    first = day_bars(date(2026, 1, 5), contract="NQH26", price=100)
    second = day_bars(date(2026, 1, 6), contract="NQM26", price=140)
    levels = build_catalog(first + second, second[30].end, calendar)
    carried = [level for level in levels if level.contract == "NQM26" and level.price == 101]
    assert carried == []
    own = _by_name(levels, "previous_rth_high")
    assert own.contract == "NQM26" and own.completeness != "complete"
    monday_close = calendar.bounds(date(2026, 1, 5))[1]
    expired = build_catalog(first, first[-2].end, calendar)
    assert all(level.expires_at == monday_close for level in expired)
    assert all(level.available_at < level.expires_at for level in expired)


def test_interactions_match_the_constructed_demonstrations_and_reject_archives():
    found = demonstrations()
    rejection = found["rejection_from_below"]
    assert ("rejection", "previous_rth_high:NQH26:2026-03-02", "") in rejection["events"]
    assert ("first_contact", "previous_rth_high:NQH26:2026-03-02", "") in rejection["events"]
    assert rejection["labels"][0][1:] == ("rejection", True)
    continued = found["penetration_and_continuation"]
    assert any(kind == "penetration" for kind, _, _ in continued["events"])
    assert any(kind == "continuation" for kind, _, _ in continued["events"])
    assert continued["labels"][0][1] == "continuation"
    failed = found["failed_breakout"]
    assert any(kind == "failed_breakout" for kind, _, _ in failed["events"])
    assert failed["labels"][0][1] == "failed_breakout"
    repeat = found["repeat_contact"]
    assert sum(kind == "first_contact" for kind, _, _ in repeat["events"]) == 1
    assert any(kind == "repeat_contact" for kind, _, _ in repeat["events"])
    race = found["competing_target_first_passage"]
    winners = [item for item in race["labels"] if item[2]]
    assert len(winners) == 1 and winners[0][0].startswith("previous_rth_high")
    ambiguous = found["ambiguous_barriers"]
    assert any(kind == "intrabar_ambiguous" for kind, _, _ in ambiguous["events"])
    assert {label[1] for label in ambiguous["labels"]} == {"ambiguous"}
    assert found["censored_no_passage"]["labels"][0][1] == "censored"
    assert any(detail == "missing_data" for _, _, detail in found["missing_bar_censors"]["events"])
    assert found["other_contract_is_isolated"]["events"] == ()
    with pytest.raises(ValueError, match="constructed sessions only"):
        ConstructedSession("archive", "NQH26", (), START, provenance="historical_archive")


def test_event_prefix_dedup_and_replay_strip():
    from backtester.level_intelligence.demonstrations import _bar, _level, _session

    level = _level("previous_rth_high", 100)
    bars = [
        _bar(0, 99, high=99, low=98, close=99),
        _bar(1, 100, high=102, low=100, close=101),
        _bar(2, 102, high=103, low=101, close=102),
        _bar(3, 99, high=100, low=98, close=99),
    ]
    session = _session(bars)
    full = detect_events(session, (level,), session.closed_at, session_complete=True)
    assert sum(event.kind == "first_contact" for event in full) == 1
    early = bars[1].end
    assert detect_events(session, (level,), early, session_complete=False) == strip_events(full, early)
    assert all(event.bar_end <= early for event in strip_events(full, early))
    labels = label_outcomes(session, (level,), full)
    assert labels[0].outcome == "failed_breakout"
    assert "probability" not in labels[0].outcome


def test_lie_registry_does_not_change_h4_or_the_h1_h10_family():
    original = H4.read_bytes()
    registry = load_registry(H4)
    protocol = registry.get("H4", "1.0.0")
    assert registry.family == FAMILY == tuple(f"H{number}" for number in range(1, 11))
    assert protocol == Protocol()
    assert protocol.outside_ticks == 1 and protocol.opening_minutes == 30 and protocol.seed == 401
    assert H4.read_bytes() == original
    lie = load_lie_registry(LIE)
    assert lie.definition.id == LIE_ID
    assert lie.definition.id not in FAMILY
    assert lie.definition.stage == "synthetic"
    assert "LIE-001" not in original.decode()
