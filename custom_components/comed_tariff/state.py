"""Versioned, JSON-safe history and atomic last-known-good transitions."""

from __future__ import annotations

from copy import deepcopy
from datetime import date
from typing import Any

from .engine import Snapshot, ValidationError, calculate, month

SCHEMA_VERSION = 1


def empty_state() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "active": None,
        "history": [],
        "future": [],
        "documents": {},
        "last_checked": None,
        "last_updated": None,
        "last_successful_retrieval": None,
        "error": None,
        "source_error": None,
        "quarantine": None,
    }


def load_state(data: dict[str, Any] | None) -> dict[str, Any]:
    if data is None:
        return empty_state()
    version = data.get("schema_version", 0)
    if version == 0:
        # Explicit migration for development schema 0's last_good field.
        data = {**empty_state(), **data, "active": data.get("last_good"), "schema_version": 1}
        data.pop("last_good", None)
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ValidationError("Unsupported storage schema; refusing to overwrite it")
    result = {**empty_state(), **deepcopy(data)}
    for item in [result["active"], *result["history"], *result["future"]]:
        if item:
            Snapshot.from_dict(item)
    return result


def activate(
    state: dict[str, Any], candidates: list[Snapshot], period: date, now: str
) -> dict[str, Any]:
    """Return a new transaction; callers save before publishing it to entities."""
    result = deepcopy(state)
    result["last_checked"] = now
    result["last_successful_retrieval"] = now
    result["error"] = None
    result["quarantine"] = None
    history = list(result["history"])
    if result["active"]:
        history.append(result["active"])
    historical = [s for s in candidates if s.period < period]
    history.extend(s.to_dict() for s in historical)
    unique = {Snapshot.from_dict(s).identity: s for s in history}
    result["history"] = sorted(unique.values(), key=lambda s: s["period"])[-36:]
    future = {
        (s["period"], s["service_class"]): s
        for s in result["future"]
        if month(s["period"]) > period
    }
    future.update(
        {
            (s.period.isoformat(), s.service_class): s.to_dict()
            for s in candidates
            if s.period > period
        }
    )
    result["future"] = sorted(future.values(), key=lambda s: s["period"])[:24]
    eligible = [s for s in candidates if s.period <= period]
    if eligible:
        selected = max(eligible, key=lambda s: s.period)
        old = Snapshot.from_dict(result["active"]) if result["active"] else None
        # An old download must not replace a newer validated period.
        if old is None or selected.period >= old.period:
            if old is None or selected.identity != old.identity:
                result["active"] = selected.to_dict()
                result["last_updated"] = now
    if (
        not any(s.period == period for s in candidates)
        or result["active"] is None
        or result["active"]["period"][:7] != period.strftime("%Y-%m")
    ):
        result["error"] = "Current billing period has no complete validated dataset"
    return result


def failure(
    state: dict[str, Any], now: str, message: str, candidate: Snapshot | None = None
) -> dict[str, Any]:
    result = deepcopy(state)
    result["last_checked"] = now
    result["error"] = message
    result["quarantine"] = candidate.to_dict() if candidate else None
    return result


def stale(state: dict[str, Any], period: date, retrieval_failed: bool = False) -> bool:
    return (
        not state["active"]
        or state["active"]["period"][:7] != period.strftime("%Y-%m")
        or retrieval_failed
    )


def material_change(old: Snapshot | None, new: Snapshot, threshold: str) -> bool:
    from .engine import decimal

    return old is not None and abs(
        calculate(new)["grid_adder"] - calculate(old)["grid_adder"]
    ) >= decimal(threshold)
