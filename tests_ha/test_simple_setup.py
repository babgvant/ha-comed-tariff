import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.comed_tariff.const import DOMAIN
from custom_components.comed_tariff.engine import Snapshot, calculate
from custom_components.comed_tariff.source import Document, RetrievalError


async def test_install_without_city_is_explicit_statewide_estimate(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    with patch("custom_components.comed_tariff.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"service_class": "single_family_no_electric_heat"}
        )
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"]["local_tax_mode"] == "excluded"
    assert result["data"]["refresh_hours"] == 24
    assert result["data"]["tax_tier"] == 0


async def test_home_options_preserve_existing_manual_rates_and_overrides(hass, loaded):
    options = {"municipal_rates": "[0.001,0,0,0,0,0,0,0,0,0]", "overrides": '{"hpea":"0.02"}'}
    with patch("custom_components.comed_tariff._async_reload", return_value=None):
        hass.config_entries.async_update_entry(loaded, options=options)
        await hass.async_block_till_done()
        flow = await hass.config_entries.options.async_init(loaded.entry_id)
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"next_step_id": "home"}
        )
        flow = await hass.config_entries.options.async_configure(
            flow["flow_id"], {"service_class": "single_family_no_electric_heat", "municipality": ""}
        )
        await hass.async_block_till_done()
    assert flow["type"] == FlowResultType.CREATE_ENTRY
    assert loaded.options["municipal_rates"] == options["municipal_rates"]
    assert loaded.options["overrides"] == options["overrides"]
    assert loaded.options["local_tax_mode"] == "manual"


async def test_automatic_city_charges_reach_native_price_sensor(hass, loaded, source_document):
    local = json.loads(
        (Path(__file__).parents[1] / "tests/fixtures/local_charges_2026.json").read_text(
            encoding="utf-8"
        )
    )
    document = Document(
        source_document.url,
        None,
        {**source_document.metadata, "pages": source_document.metadata["pages"] + local["pages"]},
    )
    coordinator = loaded.runtime_data
    coordinator.settings.update(municipality="Chicago", local_tax_mode="automatic")
    with patch.object(coordinator.client, "ratebook", return_value=(document, {})):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    assert coordinator.data["error"] is None
    assert float(hass.states.get("sensor.comed_tariff_grid_adder").state) == pytest.approx(0.05750)
    assert coordinator.data["active_context"]["local_tax_mode"] == "automatic"
    old = coordinator.data["active"]
    coordinator.settings["municipality"] = "Unknown city"
    with patch.object(coordinator.client, "ratebook", return_value=(document, {})):
        await coordinator.async_refresh()
    assert coordinator.data["active"] == old
    assert "not found" in coordinator.data["error"]


async def test_usage_sensor_changes_tier_without_http_and_recovers(hass, loaded, freezer):
    hass.states.async_set("sensor.monthly_use", "1999", {"unit_of_measurement": "kWh"})
    hass.config_entries.async_update_entry(
        loaded, options={"monthly_consumption": "sensor.monthly_use"}
    )
    await hass.async_block_till_done()
    coordinator = loaded.runtime_data
    original_retrieval = coordinator.data["last_successful_retrieval"]
    original_checked = coordinator.data["last_checked"]
    with patch.object(
        coordinator.client,
        "ratebook",
        new=AsyncMock(side_effect=AssertionError("tier change must not poll")),
    ) as fetch:
        freezer.tick(30)
        hass.states.async_set("sensor.monthly_use", "2000", {"unit_of_measurement": "kWh"})
        await hass.async_block_till_done()
        assert coordinator.data["selected_tax_tier"] == 1
        assert float(
            calculate(Snapshot.from_dict(coordinator.data["active"]))["grid_adder"]
        ) == pytest.approx(0.04581)
        assert coordinator.data["last_successful_retrieval"] == original_retrieval
        assert coordinator.data["last_checked"] == original_checked
        good = coordinator.data["active"]
        hass.states.async_set("sensor.monthly_use", "unavailable", {"unit_of_measurement": "kWh"})
        await hass.async_block_till_done()
        assert coordinator.data["active"] == good
        assert coordinator.data["error"] is not None
        hass.states.async_set("sensor.monthly_use", "2001", {"unit_of_measurement": "kWh"})
        await hass.async_block_till_done()
        assert coordinator.data["error"] is None
        fetch.assert_not_awaited()


async def test_usage_recalculation_does_not_hide_source_failure(hass, loaded):
    coordinator = loaded.runtime_data
    with patch.object(coordinator.client, "ratebook", side_effect=RetrievalError("offline")):
        await coordinator.async_refresh()
    coordinator.settings["tax_tier"] = 1
    data = await coordinator._async_update_data(use_cached=True)
    assert data["error"] == "offline"
    assert data["source_error"] == "offline"
