"""Synthetic LIE-001 registration, kept outside the frozen H1–H10 family."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import tomllib

LIE_ID = "LIE-001"
LIE_REVISION = "1.0.0"
_FROZEN_FAMILY = tuple(f"H{number}" for number in range(1, 11))


@dataclass(frozen=True)
class LieDefinition:
    id: str
    revision: str
    stage: str
    title: str
    instrument: str
    coordinate_system: str
    families: tuple[str, ...]
    evidence: str


@dataclass(frozen=True)
class LieRegistry:
    schema_version: int
    definition: LieDefinition
    source_sha256: str


def load_lie_registry(path: Path) -> LieRegistry:
    content = path.read_bytes()
    raw = tomllib.loads(content.decode("utf-8"))
    if set(raw) != {"schema_version", "experiment"}:
        raise ValueError("Unexpected LIE registry fields")
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        raise ValueError("Unsupported LIE registry schema")
    entry = raw["experiment"]
    if not isinstance(entry, dict):
        raise ValueError("LIE experiment must be a table")
    families = tuple(entry.get("families") or ())
    definition = LieDefinition(
        id=str(entry.get("id") or ""),
        revision=str(entry.get("revision") or ""),
        stage=str(entry.get("stage") or ""),
        title=str(entry.get("title") or ""),
        instrument=str(entry.get("instrument") or ""),
        coordinate_system=str(entry.get("coordinate_system") or ""),
        families=families,
        evidence=str(entry.get("evidence") or ""),
    )
    if definition.id in _FROZEN_FAMILY or definition.id != LIE_ID or definition.revision != LIE_REVISION:
        raise ValueError("LIE registry must be LIE-001 and must not reuse H1–H10")
    if definition.stage != "synthetic" or definition.instrument != "NQ":
        raise ValueError("Only the synthetic NQ LIE definition is enabled")
    if definition.coordinate_system != "raw_unadjusted_exact_contract":
        raise ValueError("LIE coordinate system is the raw exact contract")
    if families != ("previous_rth_high", "previous_rth_low", "overnight_high", "overnight_low"):
        raise ValueError("LIE families are the four initial level names")
    if definition.evidence != "constructed_sessions_only":
        raise ValueError("LIE evidence is limited to constructed sessions")
    if not definition.title:
        raise ValueError("LIE title is required")
    return LieRegistry(1, definition, sha256(content).hexdigest())
