"""Descriptive level panel projected from an existing terminal snapshot.

The snapshot's bars, previous-session gate, and cutoff are reused. This module
does not query storage, estimate probabilities, or change candle identity.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backtester.data import Bar
from backtester.level_intelligence.catalog import METHODOLOGY_VERSION, PRODUCER, build_catalog

CLUSTER_BAND = 1.0
TERMINAL_PRODUCER = "terminal.data.ResearchStore.previous_levels"
_NAMES = (
    ("previous_rth_high", "Previous RTH high", "previous_rth"),
    ("previous_rth_low", "Previous RTH low", "previous_rth"),
    ("overnight_high", "Overnight high", "overnight"),
    ("overnight_low", "Overnight low", "overnight"),
)


def _iso(value):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("level timestamps need a timezone")
        return value.astimezone(timezone.utc).isoformat()
    return value


def _completed(snapshot):
    return [bar for bar in snapshot["bars"] if not bar.get("partial")]


def _touches(bars, price, available_at):
    if price is None:
        return None
    count = 0
    for bar in bars:
        if bar.get("available_at", bar["time"] + 60) < available_at:
            continue
        if bar["low"] <= price <= bar["high"]:
            count += 1
    return count


def _overnight(snapshot, completed):
    if snapshot.get("timeframe") != "1m" or snapshot["contract"].startswith("NQ1!"):
        return {}
    found = {}
    try:
        bars = []
        for bar in completed:
            if bar.get("source_count", 1) != 1:
                return {}
            stamp = datetime.fromtimestamp(bar["time"], timezone.utc)
            bars.append(Bar(
                stamp, bar["open"], bar["high"], bar["low"], bar["close"], bar["volume"],
                snapshot["contract"], "NQ", timedelta(minutes=1),
            ))
        if not bars:
            return {}
        cutoff = datetime.fromisoformat(snapshot["as_of"])
        for level in build_catalog(bars, cutoff):
            if level.family == "overnight":
                found[level.level_id.split(":", 1)[0]] = level
    except (ValueError, KeyError, OSError):
        return {}
    return found


def describe_levels(snapshot) -> dict:
    """Project the four initial levels from one causal snapshot."""
    bars = _completed(snapshot)
    last_close = bars[-1]["close"] if bars else None
    as_of = _iso(snapshot["as_of"])
    cutoff_epoch = int(datetime.fromisoformat(as_of).timestamp())
    session_start = snapshot["boundaries"][0]
    session_end = snapshot.get("session_end")
    previous = snapshot.get("previous") or {}
    rth = snapshot.get("display") == "RTH"
    exact = not str(snapshot.get("contract", "")).startswith("NQ1!")
    priced = (
        exact and rth and previous.get("date")
        and previous.get("high") is not None and previous.get("low") is not None
    )
    overnight = _overnight(snapshot, bars) if exact else {}
    minute_touches = snapshot.get("timeframe") == "1m" and exact
    rows = []
    for name, label, family in _NAMES:
        if family == "previous_rth":
            price = previous.get("high" if name.endswith("high") else "low") if priced else None
            completeness = "complete" if priced else "unavailable"
            producer = TERMINAL_PRODUCER
            source = str(previous.get("date") or "") if priced else ""
            available = session_start
        else:
            level = overnight.get(name)
            price = level.price if level and level.completeness == "complete" else None
            completeness = level.completeness if level else "unavailable"
            producer = PRODUCER
            source = level.source_session if level else ""
            available = int(level.available_at.timestamp()) if level else None
        distance = None if price is None or last_close is None else last_close - price
        rows.append({
            "name": label,
            "level_id": name,
            "family": family,
            "price": price,
            "distance_from_last_close": distance,
            "available_at": datetime.fromtimestamp(available, timezone.utc).isoformat() if available else None,
            "completeness": completeness,
            "producer": producer,
            "methodology_version": METHODOLOGY_VERSION,
            "touch_count": _touches(bars, price, available) if minute_touches and available else None,
            "source_session": source,
            "contract": snapshot["contract"] if exact else None,
            "coordinate_system": "raw_unadjusted_exact_contract" if exact else None,
        })
    complete = [row for row in rows if row["completeness"] == "complete" and row["price"] is not None]
    clusters = []
    assigned = {}
    for left in complete:
        for right in complete:
            if left["level_id"] >= right["level_id"]:
                continue
            if abs(left["price"] - right["price"]) <= CLUSTER_BAND:
                key = assigned.get(left["level_id"]) or assigned.get(right["level_id"]) or f"near-{len(clusters) + 1}"
                if key not in {item["cluster_id"] for item in clusters}:
                    clusters.append({"cluster_id": key, "band_points": CLUSTER_BAND, "level_ids": []})
                bucket = next(item for item in clusters if item["cluster_id"] == key)
                for row in (left, right):
                    if row["level_id"] not in bucket["level_ids"]:
                        bucket["level_ids"].append(row["level_id"])
                    assigned[row["level_id"]] = key
    if clusters:
        clustering = "pairs within 1.00 point"
    elif len(complete) >= 2:
        clustering = "no pair within 1.00 point"
    else:
        clustering = "unsupported"
    for row in rows:
        row["cluster_id"] = assigned.get(row["level_id"])
    return {
        "contract": snapshot.get("contract"),
        "session": snapshot.get("session"),
        "as_of": as_of,
        "cutoff": as_of,
        "cutoff_epoch": cutoff_epoch,
        "coordinate_system": "raw_unadjusted_exact_contract" if exact else None,
        "levels": rows,
        "clusters": clusters,
        "clustering": clustering,
        "session_end": _iso(session_end) if session_end else None,
        "note": "Descriptive geometry from the causal snapshot. Counts and distances only.",
    }
