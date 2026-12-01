import json
from decimal import Decimal
from pathlib import Path

from custom_components.comed_tariff.engine import apply_overrides, calculate, make_snapshot, month
from custom_components.comed_tariff.parser import parse_pages


def test_official_december_and_revised_november():
    f = json.loads(
        (Path(__file__).parent / "fixtures/official_2026_11.json").read_text(encoding="utf-8")
    )
    components = parse_pages(
        f["pages"], f["source_url"], f["checksum"], f["retrieved_at"], "single_family_electric_heat"
    )
    p = month("2026-12")
    december = make_snapshot(
        p,
        "single_family_electric_heat",
        apply_overrides(components, {"municipal_tax": "0", "franchise": "0"}, p, "explicit"),
    )
    assert calculate(december)["hpea"] == Decimal("-.02346")
    assert calculate(december)["carbon_free"] == Decimal("-.00457")
    assert calculate(december)["grid_adder"] == Decimal(".03099")
    p = month("2026-11")
    november = make_snapshot(
        p,
        "single_family_electric_heat",
        apply_overrides(
            components, {"municipal_tax": ".0061", "franchise": ".0013"}, p, "explicit"
        ),
    )
    assert calculate(november)["grid_adder"] == Decimal(".05332")
