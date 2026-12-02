from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.comed_tariff.const import DOMAIN
from custom_components.comed_tariff.postal import ZipCodeError


async def _begin(hass, code="60601"):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    return await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"service_class": "single_family_electric_heat", "zip_code": code}
    )


async def test_lookup_requires_confirmation_before_entry_is_created(hass):
    flow = await _begin(hass)
    assert flow["type"] == FlowResultType.FORM
    assert flow["step_id"] == "location"
    assert flow["description_placeholders"] == {"zip_code": "60601"}
    assert not hass.config_entries.async_entries(DOMAIN)
    with patch("custom_components.comed_tariff.async_setup_entry", return_value=True):
        flow = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {"local_area": "Chicago"}
        )
        await hass.async_block_till_done()
    assert flow["type"] == FlowResultType.CREATE_ENTRY
    assert flow["data"]["zip_code"] == "60601"
    assert flow["data"]["municipality"] == "Chicago"
    assert flow["data"]["local_tax_mode"] == "automatic"


async def test_outside_city_limits_explicitly_excludes_local_charges(hass):
    flow = await _begin(hass)
    with patch("custom_components.comed_tariff.async_setup_entry", return_value=True):
        flow = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {"local_area": "__outside__"}
        )
        await hass.async_block_till_done()
    assert flow["data"]["zip_code"] == "60601"
    assert flow["data"]["municipality"] == ""
    assert flow["data"]["local_tax_mode"] == "excluded"


async def test_postal_name_can_be_corrected_to_actual_municipality(hass):
    with patch(
        "custom_components.comed_tariff.config_flow.lookup_zip", return_value=("Mailing place",)
    ):
        flow = await _begin(hass)
    with patch("custom_components.comed_tariff.async_setup_entry", return_value=True):
        flow = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {"local_area": "Chicago"}
        )
        await hass.async_block_till_done()
    assert flow["data"]["municipality"] == "Chicago"


async def test_multiple_suggested_places_are_all_offered(hass):
    with patch(
        "custom_components.comed_tariff.config_flow.lookup_zip", return_value=("City A", "City B")
    ):
        flow = await _begin(hass)
    choices = next(iter(flow["data_schema"].schema.values())).config["options"]
    assert [o["value"] for o in choices] == ["City A", "City B", "__outside__"]


@pytest.mark.parametrize("code", ["00000", "90210"])
async def test_unknown_zip_error_does_not_create_an_entry(hass, code):
    flow = await _begin(hass, code)
    assert flow["step_id"] == "user"
    assert flow["errors"]["zip_code"] == "unknown_zip"
    assert not hass.config_entries.async_entries(DOMAIN)


async def test_missing_bundled_data_shows_recoverable_field_error(hass):
    with patch(
        "custom_components.comed_tariff.config_flow.lookup_zip",
        side_effect=ZipCodeError("zip_lookup_unavailable"),
    ):
        flow = await _begin(hass)
    assert flow["errors"]["zip_code"] == "zip_lookup_unavailable"


async def test_options_save_confirmed_zip_then_clear_it(hass, loaded):
    with patch("custom_components.comed_tariff._async_reload", return_value=None):
        flow = await hass.config_entries.options.async_init(loaded.entry_id)
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "home"}
        )
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"],
            {"service_class": "single_family_electric_heat", "zip_code": "60004-1234"},
        )
        assert flow["step_id"] == "location"
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"local_area": "Arlington Heights"}
        )
        await hass.async_block_till_done()
        assert loaded.options["zip_code"] == "60004"
        assert loaded.options["municipality"] == "Arlington Heights"
        flow = await hass.config_entries.options.async_init(loaded.entry_id)
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "home"}
        )
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"service_class": "single_family_electric_heat", "zip_code": ""}
        )
        await hass.async_block_till_done()
    assert loaded.options["municipality"] == ""
    assert loaded.options["local_tax_mode"] == "excluded"


async def test_existing_same_zip_can_reconfirm_area(hass, loaded):
    with patch("custom_components.comed_tariff._async_reload", return_value=None):
        hass.config_entries.async_update_entry(
            loaded,
            options={"zip_code": "60601", "municipality": "Chicago", "local_tax_mode": "automatic"},
        )
        await hass.async_block_till_done()
        flow = await hass.config_entries.options.async_init(loaded.entry_id)
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "home"}
        )
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"service_class": "single_family_electric_heat", "zip_code": "60601"}
        )
    assert flow["step_id"] == "location"


async def test_unchanged_zip_confirmation_preserves_manual_rates(hass, loaded):
    with patch("custom_components.comed_tariff._async_reload", return_value=None):
        hass.config_entries.async_update_entry(
            loaded,
            options={
                "zip_code": "60601",
                "municipality": "Chicago",
                "local_tax_mode": "manual",
                "municipal_rates": "[0.001,0,0,0,0,0,0,0,0,0]",
            },
        )
        await hass.async_block_till_done()
        flow = await hass.config_entries.options.async_init(loaded.entry_id)
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "home"}
        )
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"service_class": "single_family_electric_heat", "zip_code": "60601"}
        )
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"local_area": "Chicago"}
        )
        await hass.async_block_till_done()
    assert loaded.options["local_tax_mode"] == "manual"
    assert loaded.options["municipal_rates"] == "[0.001,0,0,0,0,0,0,0,0,0]"
