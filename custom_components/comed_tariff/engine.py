"""Auditable marginal-import arithmetic. This module has no HA dependency."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, replace
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from typing import Any

from .const import (
    ALL_KEYS,
    FACTOR_KEYS,
    OPTIONAL_KEYS,
    PARSER_VERSION,
    REQUIRED_KEYS,
    SERVICE_CLASSES,
)

D = Decimal
PRECISION = D("0.00001")


class ValidationError(ValueError):
    """A candidate is incomplete, ambiguous, or invalid."""


def decimal(value: Any) -> Decimal:
    """Reject nonfinite values, including JSON NaN and infinities."""
    try:
        result = D(str(value))
    except (InvalidOperation, ValueError) as err:
        raise ValidationError(f"Invalid numeric value: {value!r}") from err
    if not result.is_finite():
        raise ValidationError("Nonfinite rate")
    return result


def normalize(raw: str, units: str) -> Decimal:
    value = decimal(raw.strip().replace("(", "-").replace(")", ""))
    if units in ("cents/kWh", "%"):
        return value / 100
    if units in ("USD/kWh", "factor"):
        return value
    raise ValidationError(f"Unknown units: {units}")


def month(value: str) -> date:
    """A billing period must explicitly identify a month."""
    try:
        result = date.fromisoformat(value + "-01" if len(value) == 7 else value)
    except (ValueError, TypeError) as err:
        raise ValidationError(f"Invalid billing period: {value}") from err
    if result.day != 1:
        raise ValidationError("Billing period must begin on day 1")
    return result


@dataclass(frozen=True)
class Component:
    key: str
    value: Decimal
    valid_from: date
    valid_to: date | None
    source_url: str
    sheet: str
    raw_value: str
    original_units: str
    retrieved_at: str
    checksum: str
    published: str | None = None
    filed_effective: str | None = None
    parser_version: str = PARSER_VERSION
    manual: bool = False

    def applies(self, period: date) -> bool:
        return self.valid_from <= period and (self.valid_to is None or period <= self.valid_to)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.update(
            value=str(self.value),
            valid_from=self.valid_from.isoformat(),
            valid_to=self.valid_to.isoformat() if self.valid_to else None,
        )
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Component:
        data = dict(data)
        data["value"] = decimal(data["value"])
        data["valid_from"] = month(data["valid_from"])
        data["valid_to"] = month(data["valid_to"]) if data.get("valid_to") else None
        result = cls(**data)
        validate_component(result)
        return result


def validate_component(c: Component) -> None:
    if c.key not in ALL_KEYS or not c.value.is_finite():
        raise ValidationError(f"Unknown/nonfinite component: {c.key}")
    if c.valid_to and c.valid_to < c.valid_from:
        raise ValidationError("Reversed effective interval")
    expected = (
        ("factor", "%") if c.key in (*FACTOR_KEYS, *OPTIONAL_KEYS) else ("USD/kWh", "cents/kWh")
    )
    if c.original_units not in expected or normalize(c.raw_value, c.original_units) != c.value:
        raise ValidationError(f"Unit/value mismatch: {c.key}")
    if not c.source_url or not c.sheet or not c.retrieved_at or not c.checksum:
        raise ValidationError(f"Missing provenance: {c.key}")
    if (
        c.key in ("distribution_base", "iedt_base", "state_tax", "municipal_tax", "franchise")
        and c.value < 0
    ):
        raise ValidationError(f"Unexpected negative {c.key}")


@dataclass(frozen=True)
class Snapshot:
    period: date
    service_class: str
    components: tuple[Component, ...]

    @property
    def identity(self) -> str:
        # Retrieval timestamps do not make an unchanged rate a new activation.
        data = [
            (
                c.key,
                str(c.value),
                c.checksum,
                c.manual,
                c.valid_from.isoformat(),
                str(c.valid_to),
                c.sheet,
                c.source_url,
            )
            for c in sorted(self.components, key=lambda x: x.key)
        ]
        return hashlib.sha256(
            json.dumps([str(self.period), self.service_class, data]).encode()
        ).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return {
            "period": self.period.isoformat(),
            "service_class": self.service_class,
            "components": [c.to_dict() for c in self.components],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Snapshot:
        return make_snapshot(
            month(data["period"]),
            data["service_class"],
            [Component.from_dict(c) for c in data["components"]],
        )


def make_snapshot(period: date, service_class: str, components: list[Component]) -> Snapshot:
    if service_class not in SERVICE_CLASSES:
        raise ValidationError("Unsupported service classification")
    month(period.isoformat())
    selected: dict[str, Component] = {}
    for c in components:
        validate_component(c)
        if c.applies(period):
            if c.key in selected:
                raise ValidationError(f"Duplicate/ambiguous component: {c.key}")
            selected[c.key] = c
    if missing := REQUIRED_KEYS - selected.keys():
        raise ValidationError(
            f"Missing required fields for {period:%Y-%m}: {', '.join(sorted(missing))}"
        )
    return Snapshot(period, service_class, tuple(selected[k] for k in sorted(selected)))


def calculate(snapshot: Snapshot, *, legacy_rounding: bool = False) -> dict[str, Decimal]:
    """Fixed charges and capacity obligation deliberately do not enter this equation.

    Round only the final adder normally. Legacy mode reproduces the supplied
    template's separate five-place distribution/IEDT rounding.
    """
    v = {c.key: c.value for c in snapshot.components}
    if not REQUIRED_KEYS <= v.keys() or v.keys() - ALL_KEYS:
        raise ValidationError("Incomplete snapshot")
    distribution = v["distribution_base"] * sum((v[k] for k in FACTOR_KEYS), D(0)) + v["dg_rebate"]
    iedt = v["iedt_base"] * (v["distribution_uncollectible"] + v["revenue_balancing"])
    if legacy_rounding:
        distribution = distribution.quantize(PRECISION, rounding=ROUND_HALF_EVEN)
        iedt = iedt.quantize(PRECISION, rounding=ROUND_HALF_EVEN)
    supply = v["procurement"]
    delivery = sum(
        (
            v[k]
            for k in (
                "environmental",
                "efficiency",
                "renewable_portfolio",
                "coal_solar",
                "zero_emission",
                "energy_transition",
            )
        ),
        D(0),
    )
    # Rider FCA sheet 251: only variable DFC and IEDT affect marginal cost;
    # customer/meter/rental fixed charges remain excluded.
    franchise = v["franchise"] + v.get("franchise_factor", D(0)) * (distribution + iedt)
    taxes = iedt + v["state_tax"] + v["municipal_tax"] + franchise
    result = {
        "distribution": distribution,
        "transmission": v["transmission"],
        "hpea": v["hpea"],
        "carbon_free": v["carbon_free"],
        "supply_adjustments": supply,
        "delivery_adjustments": delivery,
        "taxes": taxes,
    }
    result["grid_adder"] = sum(result.values(), D(0)).quantize(PRECISION, rounding=ROUND_HALF_EVEN)
    result["iedt"] = iedt
    result["franchise"] = franchise
    return result


def apply_overrides(
    components: list[Component], overrides: dict[str, Any], period: date, retrieved_at: str
) -> list[Component]:
    """Explicit UI overrides, in USD/kWh or decimal factor; missing stays missing."""
    if overrides.keys() - ALL_KEYS:
        raise ValidationError("Unknown override keys")
    result = [c for c in components if c.key not in overrides or not c.applies(period)]
    for key, value in overrides.items():
        units = "factor" if key in (*FACTOR_KEYS, *OPTIONAL_KEYS) else "USD/kWh"
        c = Component(
            key,
            decimal(value),
            period,
            period,
            "manual://options",
            "manual override",
            str(value),
            units,
            retrieved_at,
            hashlib.sha256(str(value).encode()).hexdigest(),
            manual=True,
        )
        validate_component(c)
        result.append(c)
    return result


def marginal_price(
    adder: Decimal | None,
    raw: Any,
    units: str | None,
    age_seconds: float,
    freshness_seconds: int = 180,
) -> Decimal | None:
    """Never coerce missing, unknown-unit, stale, or future wholesale data to zero."""
    if adder is None or not 0 <= age_seconds < freshness_seconds:
        return None
    unit_map = {
        "USD/kWh": "USD/kWh",
        "$/kWh": "USD/kWh",
        "¢/kWh": "cents/kWh",
        "c/kWh": "cents/kWh",
        "cents/kWh": "cents/kWh",
    }
    if units not in unit_map:
        return None
    try:
        return adder + normalize(str(raw), unit_map[units])
    except ValidationError:
        return None


def with_value(c: Component, value: Decimal) -> Component:
    """Used for selecting a configured consumption tax tier."""
    return replace(c, value=value, raw_value=str(value), original_units="USD/kWh")
