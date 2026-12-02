"""Local ZIP/place suggestions, separate from authoritative ComEd rate retrieval."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .engine import ValidationError


class ZipCodeError(ValidationError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def normalize_zip(value: str) -> str:
    value = str(value).strip()
    if not value:
        return ""
    if not re.fullmatch(r"[0-9]{5}(?:-[0-9]{4})?", value):
        raise ZipCodeError("invalid_zip")
    return value[:5]


@lru_cache(maxsize=1)
def _directory() -> dict[str, list[str]]:
    """Called in an executor by config flows; never perform filesystem IO on HA's loop."""
    try:
        data = json.loads(
            (Path(__file__).parent / "data/zip_codes_il.json").read_text(encoding="utf-8")
        )
        if data["schema_version"] != 1 or not isinstance(data["codes"], dict):
            raise ValueError("Invalid directory schema")
        return data["codes"]
    except (OSError, ValueError, KeyError) as err:
        raise ZipCodeError("zip_lookup_unavailable") from err


def lookup_zip(value: str) -> tuple[str, ...]:
    code = normalize_zip(value)
    places = _directory().get(code)
    if not places:
        raise ZipCodeError("unknown_zip")
    if not isinstance(places, list) or any(not isinstance(p, str) or not p.strip() for p in places):
        raise ZipCodeError("zip_lookup_unavailable")
    return tuple(sorted(set(places)))
