import json
from pathlib import Path

import pytest

from custom_components.comed_tariff.engine import apply_overrides, make_snapshot, month
from custom_components.comed_tariff.parser import parse_pages


@pytest.fixture
def official():
    return json.loads(
        (Path(__file__).parent / "fixtures/official_2026_10.json").read_text(encoding="utf-8")
    )


@pytest.fixture
def components(official):
    return parse_pages(
        official["pages"],
        official["source_url"],
        official["checksum"],
        official["retrieved_at"],
        "single_family_electric_heat",
    )


@pytest.fixture
def november(components):
    period = month("2026-11")
    rates = apply_overrides(
        components, {"municipal_tax": "0.0061", "franchise": "0.0013"}, period, "configured"
    )
    return make_snapshot(period, "single_family_electric_heat", rates)
