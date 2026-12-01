from dataclasses import replace
from decimal import Decimal

import pytest

from custom_components.comed_tariff.config import validate_options
from custom_components.comed_tariff.engine import (
    Snapshot,
    ValidationError,
    apply_overrides,
    calculate,
    decimal,
    make_snapshot,
    marginal_price,
    month,
    normalize,
)


def test_november_legacy_exact(november):
    assert calculate(november, legacy_rounding=True)["grid_adder"] == Decimal("0.05332")
    result = calculate(november)
    assert result["grid_adder"] == Decimal("0.05332")
    assert result["distribution"] == Decimal("0.03083569376")
    assert result["iedt"] == Decimal("0.00134332300")
    assert result["supply_adjustments"] == Decimal("0.00226")


def test_historical_october(components):
    period = month("2026-10")
    snapshot = make_snapshot(
        period,
        "single_family_electric_heat",
        apply_overrides(components, {"municipal_tax": "0", "franchise": "0"}, period, "configured"),
    )
    # Independently computed from cited October primary-source coefficients.
    expected_distribution = Decimal("0.02712") * (
        Decimal("1.0217") + Decimal("0.006785") + Decimal("0.065510") + Decimal("0.069810")
    ) + Decimal("0.00062")
    expected_iedt = Decimal("0.00124") * (Decimal("1.0217") + Decimal("0.069810"))
    expected = (
        expected_distribution
        + expected_iedt
        + sum(
            map(
                Decimal,
                (
                    "0.01075",
                    "0.00226",
                    "-0.02296",
                    "-0.00115",
                    "0.00007",
                    "0.00369",
                    "0.00516",
                    "0.00008",
                    "0.00069",
                    "0.00084",
                    "0.00330",
                ),
            )
        )
    )
    assert calculate(snapshot)["grid_adder"] == expected.quantize(Decimal(".00001"))
    assert calculate(snapshot)["hpea"] < 0
    assert calculate(snapshot)["carbon_free"] != Decimal("-.02503")


@pytest.mark.parametrize(
    ("raw", "units", "expected"),
    [
        ("1.193", "cents/kWh", ".01193"),
        ("(2.503)", "cents/kWh", "-.02503"),
        ("6.1625", "%", ".061625"),
        ("1.0217", "factor", "1.0217"),
    ],
)
def test_units(raw, units, expected):
    assert normalize(raw, units) == Decimal(expected)


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", None, "unknown"])
def test_nonfinite(value):
    with pytest.raises(ValidationError):
        decimal(value)


def test_incomplete_duplicate_and_future(components):
    p = month("2026-11")
    with pytest.raises(ValidationError, match="Missing"):
        make_snapshot(p, "single_family_electric_heat", components)
    rates = apply_overrides(components, {"municipal_tax": "0", "franchise": "0"}, p, "configured")
    with pytest.raises(ValidationError, match="Duplicate"):
        make_snapshot(
            p,
            "single_family_electric_heat",
            rates + [next(c for c in rates if c.key == "hpea" and c.applies(p))],
        )
    with pytest.raises(ValidationError, match="Missing"):
        make_snapshot(month("2026-12"), "single_family_electric_heat", rates)


def test_provenance_roundtrip_and_manual(november):
    assert Snapshot.from_dict(november.to_dict()) == november
    rates = apply_overrides(
        list(november.components), {"hpea": "0.02"}, november.period, "explicit override"
    )
    override = make_snapshot(november.period, november.service_class, rates)
    assert next(c for c in override.components if c.key == "hpea").manual
    assert calculate(override)["grid_adder"] == Decimal(".06139")
    assert calculate(november)["hpea"] == Decimal(".01193")


def test_municipal_rates_and_tiers(november):
    options = validate_options({"tax_tier": 1, "municipal_rates": "[0.0061,0.004,0,0,0,0,0,0,0,0]"})
    assert options["tax_tier"] == 1
    for data in (
        {"tax_tier": 10},
        {"municipal_rates": "[0]"},
        {"overrides": '{"missing":1}'},
        {"material_change": "NaN"},
        {"ratebook_url": "https://attacker.test/rates.pdf"},
    ):
        with pytest.raises(ValueError):
            validate_options(data)
    bad = replace(november.components[0], original_units="USD/MWh")
    with pytest.raises(ValidationError):
        make_snapshot(november.period, november.service_class, [bad, *november.components[1:]])


@pytest.mark.parametrize(
    ("raw", "units", "age", "expected"),
    [
        ("2", "¢/kWh", 10, ".07332"),
        ("-.01", "USD/kWh", 179, ".04332"),
        ("0", "USD/kWh", 180, None),
        ("unknown", "USD/kWh", 0, None),
        ("unavailable", "USD/kWh", 0, None),
        ("3", "USD/MWh", 0, None),
        ("2", "¢/kWh", -1, None),
    ],
)
def test_wholesale_freshness_and_units(raw, units, age, expected):
    result = marginal_price(Decimal(".05332"), raw, units, age)
    assert result == (Decimal(expected) if expected else None)
    assert marginal_price(None, raw, units, age) is None


def test_invalid_month():
    with pytest.raises(ValidationError):
        month("2026-11-02")
