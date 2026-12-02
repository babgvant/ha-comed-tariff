import json
from decimal import Decimal
from pathlib import Path

import pytest

from custom_components.comed_tariff.config import consumption_tier
from custom_components.comed_tariff.engine import (
    Snapshot,
    ValidationError,
    calculate,
    make_snapshot,
    month,
)
from custom_components.comed_tariff.municipal import local_components, ordinary_sheet_id
from custom_components.comed_tariff.parser import sheet_id


@pytest.fixture
def local_source():
    return json.loads(
        (Path(__file__).parent / "fixtures/local_charges_2026.json").read_text(encoding="utf-8")
    )


def lookup(source, city, tier=0):
    return local_components(
        source["pages"],
        city,
        tier,
        month("2026-11"),
        source["source_url"],
        source["checksum"],
        source["retrieved_at"],
        "single_family_electric_heat",
    )


def test_flat_chicago_charges_are_looked_up(local_source, components):
    local = lookup(local_source, "chicago")
    assert {c.key: c.value for c in local} == {
        "municipal_tax": Decimal(".00628"),
        "franchise": Decimal(".00530"),
    }
    assert not any(c.manual for c in local)
    snapshot = make_snapshot(month("2026-11"), "single_family_electric_heat", components + local)
    assert calculate(snapshot)["grid_adder"] == Decimal(".05750")
    assert Snapshot.from_dict(snapshot.to_dict()) == snapshot
    assert {c.key: c.value for c in lookup(local_source, "Chicago", 1)} == {
        "municipal_tax": Decimal(".00412"),
        "franchise": Decimal(".00350"),
    }


def test_percentage_franchise_applies_only_to_variable_delivery(local_source, components):
    snapshot = make_snapshot(
        month("2026-11"),
        "single_family_electric_heat",
        components + lookup(local_source, "Arlington Heights"),
    )
    result = calculate(snapshot)
    assert result["franchise"] == (Decimal(".03083569376") + Decimal(".00134332300")) * Decimal(
        ".03738"
    )
    assert result["grid_adder"] == Decimal(".05340")
    assert Snapshot.from_dict(snapshot.to_dict()) == snapshot


@pytest.mark.parametrize("city", ["Not a real city", "North Chicago", "Chicago Heights", ""])
def test_unknown_city_never_substitutes_chicago_or_zero(local_source, city):
    with pytest.raises(ValidationError):
        lookup(local_source, city)


def test_incomplete_duplicate_and_changed_tables(local_source):
    pages = local_source["pages"]
    local_source["pages"] = [p for p in pages if ordinary_sheet_id(p) != "261"]
    with pytest.raises(ValidationError, match="incomplete"):
        lookup(local_source, "Chicago")
    local_source["pages"] = pages + [next(p for p in pages if sheet_id(p) == "10")]
    with pytest.raises(ValidationError, match="Duplicate"):
        lookup(local_source, "Arlington Heights")
    local_source["pages"] = [
        p.replace("0.628", "bad") if ordinary_sheet_id(p) == "259" else p for p in pages
    ]
    with pytest.raises(ValidationError, match="table changed"):
        lookup(local_source, "Chicago")


@pytest.mark.parametrize(
    ("usage", "tier"), [(0, 0), (1999, 0), (2000, 1), (49999, 1), (50000, 2), (20000000, 9)]
)
def test_usage_tiers_do_not_require_bill_interpretation(usage, tier):
    assert consumption_tier(usage) == tier


@pytest.mark.parametrize("usage", ["unknown", "unavailable", "NaN", -1])
def test_invalid_usage_never_becomes_zero(usage):
    with pytest.raises(ValidationError):
        consumption_tier(usage)
