import copy

import pytest
from pypdf import PdfWriter

from custom_components.comed_tariff.engine import (
    ValidationError,
    apply_overrides,
    make_snapshot,
    month,
)
from custom_components.comed_tariff.parser import extract_pdf, parse_pages, sheet_id


def parse(fixture, service="single_family_electric_heat", tier=0):
    return parse_pages(
        fixture["pages"],
        fixture["source_url"],
        fixture["checksum"],
        fixture["retrieved_at"],
        service,
        tier,
    )


def test_classification_and_percent_credits(official):
    result = parse(official, "single_family_no_electric_heat")
    assert (
        str(
            next(
                c for c in result if c.key == "distribution_base" and c.applies(month("2026-11"))
            ).value
        )
        == "0.05698"
    )
    assert (
        str(
            next(
                c for c in result if c.key == "revenue_balancing" and c.applies(month("2027-01"))
            ).value
        )
        == "-0.014386"
    )
    tier_b = parse(official, tier=1)
    assert str(next(c for c in tier_b if c.key == "state_tax").value) == "0.00319"


def test_future_not_completed_carbon(components):
    assert not any(c.key == "carbon_free" and c.applies(month("2026-12")) for c in components)
    assert any(c.key == "distribution_base" and c.applies(month("2027-01")) for c in components)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("1.193 ¢/kWh", "invalid ¢/kWh"),
        ("(2.503)", "(9.999)"),
        ("HOURLY PURCHASED ELECTRICITY", "UNEXPECTED TITLE"),
        ("¢/kWh", "$/MWh"),
    ],
)
def test_changed_layout_and_invalid_values(official, old, new):
    f = copy.deepcopy(official)
    # Avoid replacing a value on a different sheet: explicitly choose HPEA/CFRA.
    identifier = "36.1" if old == "(2.503)" else "7"
    f["pages"] = [
        page.replace(old, new) if sheet_id(page) == identifier else page for page in f["pages"]
    ]
    with pytest.raises(ValidationError):
        rates = parse(f)
        p = month("2026-11")
        make_snapshot(
            p,
            "single_family_electric_heat",
            apply_overrides(rates, {"municipal_tax": "0", "franchise": "0"}, p, "manual"),
        )


def test_duplicate_revision_rejected(official):
    official["pages"].append(next(p for p in official["pages"] if sheet_id(p) == "7"))
    with pytest.raises(ValidationError, match="Multiple revisions"):
        parse(official)


def test_municipal_tax_title_is_not_state_table(official):
    official["pages"].append(
        "Commonwealth ELECTRICITY\n14th Revised Sheet No. 260\nRIDER TAX\nMUNICIPAL AND STATE TAX ADDITIONS\nMunicipal tax table"
    )
    assert parse(official)


@pytest.mark.parametrize("data", [b"not a PDF", b"%PDF-1.4\ninvalid"])
def test_malformed_pdf(data):
    with pytest.raises(ValidationError):
        extract_pdf(data)


def test_real_pdf_extraction(tmp_path):
    # A deterministic empty PDF exercises the actual pypdf path without internet.
    file = tmp_path / "empty.pdf"
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.write(file)
    with pytest.raises(ValidationError, match="No supported"):
        extract_pdf(file.read_bytes())


def test_sheet_identifiers_not_page_offsets():
    assert (
        sheet_id("ILL. C.C. No. 10\nOriginal Informational Sheet No. 64. 17\nDelivery") == "64.17"
    )
    assert sheet_id("INDEX\nMention Informational Sheet No. 7 elsewhere") is None
