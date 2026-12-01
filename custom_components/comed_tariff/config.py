"""Validate UI options without network access or implicit tariff coefficients."""

from __future__ import annotations

import json
from typing import Any

from .const import DEFAULT_REFRESH_HOURS, REQUIRED_KEYS, SERVICE_CLASSES
from .engine import ValidationError, apply_overrides, decimal, make_snapshot, month
from .source import official_url

DEFAULTS: dict[str, Any] = {
    "service_class": SERVICE_CLASSES[0],
    "refresh_hours": DEFAULT_REFRESH_HOURS,
    "tax_tier": 0,
    "municipal_rates": "[0,0,0,0,0,0,0,0,0,0]",
    "franchise_rates": "[0,0,0,0,0,0,0,0,0,0]",
    "overrides": "{}",
    "fallback": "",
    "ratebook_url": "",
    "current_source": "",
    "estimated_source": "",
    "require_approval": False,
    "material_change": "0.05",
}


def validate_options(data: dict[str, Any]) -> dict[str, Any]:
    result = {**DEFAULTS, **data}
    if result["service_class"] not in SERVICE_CLASSES:
        raise ValidationError("Unknown residential service class")
    if not 1 <= int(result["refresh_hours"]) <= 168 or not 0 <= int(result["tax_tier"]) <= 9:
        raise ValidationError("Refresh interval/tax tier out of range")
    for key in ("municipal_rates", "franchise_rates"):
        values = json.loads(result[key])
        if not isinstance(values, list) or len(values) != 10 or any(decimal(v) < 0 for v in values):
            raise ValidationError(f"{key} must contain ten nonnegative USD/kWh rates, tiers A-J")
    overrides = json.loads(result["overrides"])
    if not isinstance(overrides, dict) or overrides.keys() - REQUIRED_KEYS:
        raise ValidationError("Overrides must map known coefficient names to values")
    for value in overrides.values():
        decimal(value)
    if result["fallback"]:
        fallback = json.loads(result["fallback"])
        period = month(fallback["period"])
        make_snapshot(
            period,
            result["service_class"],
            apply_overrides([], fallback["rates"], period, "manual fallback"),
        )
    if result["ratebook_url"]:
        official_url(result["ratebook_url"])
    if decimal(result["material_change"]) <= 0:
        raise ValidationError("Material change threshold must be positive")
    return result
