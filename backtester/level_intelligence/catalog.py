"""Point-in-time level snapshots from the existing causal feature engine.

The price of each level is the value FeatureEngine already publishes. This
module records identity, availability, and completeness. It does not compute
VWAP and it does not replace session_level.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math

from backtester.features import FeatureEngine
from backtester.sessions import SessionCalendar

METHODOLOGY_VERSION = "lie-catalog-v1"
PRODUCER = "backtester.features.FeatureEngine"
COORDINATE_SYSTEM = "raw_unadjusted_exact_contract"

_FIELDS = (
    ("previous_rth_high", "previous_rth", "PDH", "previous_day_complete"),
    ("previous_rth_low", "previous_rth", "PDL", "previous_day_complete"),
    ("overnight_high", "overnight", "ONH", "overnight_complete"),
    ("overnight_low", "overnight", "ONL", "overnight_complete"),
)


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("cutoff must be a timezone-aware timestamp")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class LevelSnapshot:
    level_id: str
    family: str
    price: float | None
    contract: str
    source_session: str
    producer: str
    methodology_version: str
    available_at: datetime
    expires_at: datetime
    completeness: str
    coordinate_system: str
    cutoff: datetime

    def __post_init__(self):
        if self.family not in {"previous_rth", "overnight"}:
            raise ValueError("unknown level family")
        if self.completeness not in {"complete", "incomplete", "unavailable"}:
            raise ValueError("unknown completeness state")
        if self.coordinate_system != COORDINATE_SYSTEM:
            raise ValueError("levels stay on the raw exact-contract coordinate")
        if not self.level_id or not self.contract or not self.producer or not self.methodology_version:
            raise ValueError("level identity, contract, and producer are required")
        if self.producer == "backtester.features.VWAP":
            raise ValueError("level catalog does not redefine VWAP")
        available, expires, cutoff = (_utc(self.available_at), _utc(self.expires_at), _utc(self.cutoff))
        object.__setattr__(self, "available_at", available)
        object.__setattr__(self, "expires_at", expires)
        object.__setattr__(self, "cutoff", cutoff)
        if not available <= cutoff:
            raise ValueError("level is not available at the cutoff")
        if not available < expires:
            raise ValueError("level expires at or before it becomes available")
        if self.completeness == "complete":
            if self.price is None or not math.isfinite(self.price):
                raise ValueError("a complete level needs a finite price")
        elif self.price is not None:
            raise ValueError("incomplete levels do not carry a price")


def _source_session(name: str, values: dict) -> str:
    if name.startswith("previous_rth"):
        return str(values.get("previous_trading_date") or "")
    trading_date = values.get("trading_date")
    return trading_date.isoformat() if trading_date is not None else ""


def _snapshot(name, family, price, contract, source_session, available, expires, completeness, cutoff):
    return LevelSnapshot(
        level_id=f"{name}:{contract}:{source_session}",
        family=family,
        price=price,
        contract=contract,
        source_session=source_session,
        producer=PRODUCER,
        methodology_version=METHODOLOGY_VERSION,
        available_at=available,
        expires_at=expires,
        completeness=completeness,
        coordinate_system=COORDINATE_SYSTEM,
        cutoff=cutoff,
    )


def build_catalog(bars, cutoff, calendar=None) -> tuple[LevelSnapshot, ...]:
    """Return levels whose availability is at or before ``cutoff``.

    Bars ending after the cutoff are ignored, so a later suffix cannot change
    an earlier result. Overnight extrema stay unpublished until that segment
    has closed; a developing overnight high is incomplete and has no price.
    """
    cutoff = _utc(cutoff)
    calendar = calendar or SessionCalendar()
    engine = FeatureEngine(calendar)
    published: dict[str, LevelSnapshot] = {}
    previous_contract = None
    for bar in bars:
        if bar.end > cutoff:
            continue
        info = calendar.classify(bar.timestamp)
        if info is None:
            raise ValueError("level catalog bars must lie inside a constructed session")
        reset = previous_contract is not None and bar.contract != previous_contract
        values = engine.update(bar, reset=reset)
        previous_contract = bar.contract
        overnight_closed = info.session != "OVERNIGHT"
        for name, family, field, flag in _FIELDS:
            source = _source_session(name, values)
            formed = values.get(field) is not None and bool(values.get(flag))
            if family == "overnight" and not overnight_closed:
                completeness, price = "incomplete", None
            elif formed:
                completeness, price = "complete", float(values[field])
            elif values.get(flag) is False:
                completeness, price = "incomplete", None
            else:
                completeness, price = "unavailable", None
            if bar.end >= info.close:
                continue
            snapshot = _snapshot(
                name, family, price, bar.contract, source, bar.end, info.close, completeness, cutoff,
            )
            current = published.get(snapshot.level_id)
            if current and (current.completeness, current.price) == (completeness, price):
                continue
            published[snapshot.level_id] = snapshot
    visible = [item for item in published.values() if item.available_at <= cutoff < item.expires_at]
    return tuple(sorted(visible, key=lambda item: (item.available_at, item.level_id)))


def active_levels(levels, at: datetime, contract: str) -> tuple[LevelSnapshot, ...]:
    """Levels that a bar ending at ``at`` is allowed to see."""
    moment = _utc(at)
    return tuple(
        level for level in levels
        if level.completeness == "complete"
        and level.contract == contract
        and level.available_at <= moment < level.expires_at
        and level.price is not None
    )
