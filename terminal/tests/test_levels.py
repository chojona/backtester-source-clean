"""Descriptive level projection from synthetic terminal snapshots."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from terminal.api import app, continuous_store, store
from terminal.continuous import build
from terminal.levels import describe_levels
from terminal.tests.test_continuous_terminal import make_inputs

UTC = timezone.utc
FORBIDDEN = ("probability", "strength", "recommendation", "profit", "expectancy", "win_rate", "p_value")


def _walk(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item)
    elif isinstance(value, str):
        yield value


def _snapshot(**overrides):
    base = {
        "contract": "NQH26", "session": "2026-03-13", "timeframe": "1m", "display": "RTH",
        "as_of": "2026-03-13T15:00:00+00:00", "session_end": "2026-03-13T20:00:00+00:00",
        "boundaries": [1773412200, 1773412200, 1773435600],
        "previous": {"high": 100.0, "low": 99.5, "date": "2026-03-12"},
        "bars": [
            {"time": 1773412200, "open": 100, "high": 100.25, "low": 99.75, "close": 100,
             "volume": 1, "partial": False, "available_at": 1773412260, "source_count": 1},
            {"time": 1773412260, "open": 100, "high": 101, "low": 99.75, "close": 100.5,
             "volume": 1, "partial": False, "available_at": 1773412320, "source_count": 1},
        ],
    }
    base.update(overrides)
    return base


def test_projection_is_descriptive_and_replay_strips_later_touches():
    full = describe_levels(_snapshot())
    early_bars = [_snapshot()["bars"][0]]
    early = describe_levels(_snapshot(bars=early_bars, as_of="2026-03-13T14:31:00+00:00"))
    assert full["levels"][0]["price"] == early["levels"][0]["price"] == 100
    assert full["levels"][0]["touch_count"] > early["levels"][0]["touch_count"]
    assert early["levels"][0]["distance_from_last_close"] == 0
    assert full["levels"][0]["distance_from_last_close"] == 0.5
    assert full["clusters"] and full["clustering"] == "pairs within 1.00 point"
    assert early["levels"][0]["producer"] == "terminal.data.ResearchStore.previous_levels"
    blob = " ".join(str(item).lower() for item in _walk(full))
    assert not any(word in blob for word in FORBIDDEN)
    adjusted = describe_levels(_snapshot(contract="NQ1! Adjusted"))
    assert all(row["completeness"] == "unavailable" for row in adjusted["levels"])
    original = _snapshot()
    describe_levels(original)
    assert original["bars"][1]["close"] == 100.5


def test_globex_snapshot_does_not_relabel_previous_rth():
    view = describe_levels(_snapshot(display="Globex"))
    previous = [row for row in view["levels"] if row["family"] == "previous_rth"]
    assert all(row["price"] is None and row["completeness"] == "unavailable" for row in previous)


@pytest.fixture
def client(tmp_path, monkeypatch):
    release, cleaned = make_inputs(tmp_path, missing=True, extended=True)
    derived = tmp_path / "continuous"
    build(release, cleaned, derived)
    monkeypatch.setenv("NQ_DATA_ROOT", str(release))
    monkeypatch.setenv("NQ_CONTINUOUS_ROOT", str(derived))
    store.cache_clear()
    continuous_store.cache_clear()
    with TestClient(app) as api:
        yield api
    store.cache_clear()
    continuous_store.cache_clear()


def test_levels_endpoint_reuses_the_snapshot_and_keeps_candle_identity(client):
    params = {"contract": "NQH26", "session": "2026-03-13", "display": "RTH", "timeframe": "1m"}
    snapshot = client.get("/api/snapshot", params=params)
    levels = client.get("/api/levels", params=params)
    again = client.get("/api/snapshot", params=params)
    assert snapshot.status_code == levels.status_code == 200
    assert snapshot.json()["bars"] == again.json()["bars"]
    body = levels.json()
    assert body["as_of"] == snapshot.json()["as_of"]
    assert body["levels"][0]["price"] == snapshot.json()["previous"]["high"]
    assert body["levels"][0]["completeness"] == "complete"
    assert isinstance(body["levels"][0]["touch_count"], int)
    replay = client.get("/api/levels", params=params | {"cursor": 1})
    assert replay.status_code == 200
    assert replay.json()["as_of"] < body["as_of"]
    assert replay.json()["levels"][0]["price"] == body["levels"][0]["price"]
    assert replay.json()["levels"][0]["touch_count"] <= body["levels"][0]["touch_count"]
    assert not any(word in str(body).lower() for word in FORBIDDEN)
    assert datetime.fromisoformat(body["as_of"]).tzinfo is not None
