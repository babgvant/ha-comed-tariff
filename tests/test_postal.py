import json
from pathlib import Path
from unittest.mock import patch

import pytest

from custom_components.comed_tariff import postal
from custom_components.comed_tariff.config import validate_options
from custom_components.comed_tariff.postal import ZipCodeError, lookup_zip, normalize_zip


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("60601", "60601"), (" 60004 ", "60004"), ("60601-1234", "60601"), ("", "")],
)
def test_zip_normalization(raw, expected):
    assert normalize_zip(raw) == expected


@pytest.mark.parametrize(
    "raw", ["6060", "606011", "60601/1234", "60601-123", "１２３４５", "Chicago", "60601?x=1"]
)
def test_invalid_zip_is_rejected(raw):
    with pytest.raises(ZipCodeError, match="invalid_zip"):
        normalize_zip(raw)


def test_zip_directory_is_local_and_many_codes_can_share_a_place():
    assert lookup_zip("60601") == ("Chicago",)
    assert lookup_zip("60004") == ("Arlington Heights",)
    assert lookup_zip("60201") == lookup_zip("60202")
    assert validate_options({"zip_code": "60601-1234"})["zip_code"] == "60601"


@pytest.mark.parametrize("code", ["00000", "90210"])
def test_unknown_or_out_of_state_zip(code):
    with pytest.raises(ZipCodeError, match="unknown_zip"):
        lookup_zip(code)


def test_multiple_postal_places_are_retained_not_first_selected():
    with patch.object(
        postal, "_directory", return_value={"60601": ["Chicago", "Another place", "Chicago"]}
    ):
        assert lookup_zip("60601") == ("Another place", "Chicago")


def test_data_has_license_and_source_attribution():
    data = json.loads(
        (Path(postal.__file__).parent / "data/zip_codes_il.json").read_text(encoding="utf-8")
    )
    assert data["license"] == "CC BY 4.0"
    assert data["source"].startswith("https://download.geonames.org/")
    assert len(data["source_sha256"]) == 64
    assert len(data["codes"]) >= 1000


def test_missing_directory_does_not_become_no_local_tax():
    postal._directory.cache_clear()
    with patch.object(Path, "read_text", side_effect=OSError("missing")):
        with pytest.raises(ZipCodeError, match="zip_lookup_unavailable"):
            lookup_zip("60601")
    postal._directory.cache_clear()
