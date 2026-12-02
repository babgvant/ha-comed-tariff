import asyncio
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.comed_tariff.const import DOMAIN
from custom_components.comed_tariff.diagnostics import async_get_config_entry_diagnostics
from custom_components.comed_tariff.source import RetrievalError


async def test_config_options_and_duplicate(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] == FlowResultType.FORM
    assert {field.schema for field in result["data_schema"].schema} == {
        "service_class",
        "zip_code",
    }
    bad = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"service_class": "single_family_electric_heat", "zip_code": "123"},
    )
    assert bad["errors"]["zip_code"] == "invalid_zip"
    with patch("custom_components.comed_tariff.async_setup_entry", return_value=True):
        values = {"service_class": "single_family_electric_heat", "zip_code": "60601"}
        result = await hass.config_entries.flow.async_configure(result["flow_id"], values)
        assert result["step_id"] == "location"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"local_area": "Chicago"}
        )
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY
    entry = result["result"]
    duplicate = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert duplicate["reason"] == "already_configured"
    options = await hass.config_entries.options.async_init(entry.entry_id)
    assert options["type"] == FlowResultType.MENU
    assert options["menu_options"] == ["home", "pricing", "usage", "advanced"]
    options = await hass.config_entries.options.async_configure(
        options["flow_id"], {"next_step_id": "advanced"}
    )
    with patch("custom_components.comed_tariff._async_reload", return_value=None):
        values = {field.schema: entry.data[field.schema] for field in options["data_schema"].schema}
        values["refresh_hours"] = 48
        options = await hass.config_entries.options.async_configure(options["flow_id"], values)
        await hass.async_block_till_done()
    assert options["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options["refresh_hours"] == 48
    assert entry.options["municipality"] == "Chicago"
    assert entry.options["zip_code"] == "60601"
    assert entry.options["local_tax_mode"] == "automatic"


async def test_setup_failure_keeps_price_and_diagnostics(hass, loaded, freezer):
    coordinator = loaded.runtime_data
    original = coordinator.data["active"]
    state = hass.states.get("sensor.comed_tariff_grid_adder")
    assert state is not None
    assert float(state.state) == pytest.approx(0.04592)
    freezer.move_to("2026-12-01T12:00:00+00:00")
    with patch.object(coordinator.client, "ratebook", side_effect=RetrievalError("offline")):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    assert coordinator.data["active"] == original
    assert hass.states.get("sensor.comed_tariff_grid_adder").state == state.state
    assert hass.states.get("binary_sensor.comed_tariff_stale").state == "on"
    assert hass.states.get("binary_sensor.comed_tariff_update_failed").state == "on"
    diagnostics = await async_get_config_entry_diagnostics(hass, loaded)
    assert diagnostics["active"]["components"]
    assert "pages" not in str(diagnostics["documents"])
    assert coordinator.last_update_success


async def test_first_failure_still_sets_up(hass, tariff_entry):
    with patch(
        "custom_components.comed_tariff.coordinator.SourceClient.ratebook",
        side_effect=RetrievalError("offline"),
    ):
        assert await hass.config_entries.async_setup(tariff_entry.entry_id)
        await hass.async_block_till_done()
    assert hass.states.get("sensor.comed_tariff_grid_adder").state == "unavailable"
    assert hass.states.get("button.comed_tariff_refresh") is not None
    await hass.config_entries.async_unload(tariff_entry.entry_id)


async def test_reload_uses_ha_storage_when_offline(hass, loaded):
    original = loaded.runtime_data.data["active"]
    with patch(
        "custom_components.comed_tariff.coordinator.SourceClient.ratebook",
        side_effect=RetrievalError("offline"),
    ):
        assert await hass.config_entries.async_reload(loaded.entry_id)
        await hass.async_block_till_done()
    assert loaded.runtime_data.data["active"] == original
    assert hass.states.get("sensor.comed_tariff_grid_adder").state != "unavailable"


async def test_overlapping_refresh_serialized(hass, loaded, source_document):
    coordinator = loaded.runtime_data
    in_flight = maximum = 0

    async def retrieve(*args):
        nonlocal in_flight, maximum
        in_flight += 1
        maximum = max(maximum, in_flight)
        await asyncio.sleep(0)
        in_flight -= 1
        return source_document, {}

    with patch.object(coordinator.client, "ratebook", side_effect=retrieve):
        await asyncio.gather(coordinator._async_update_data(), coordinator._async_update_data())
    assert maximum == 1


async def test_failed_atomic_save_does_not_publish(loaded):
    coordinator = loaded.runtime_data
    original = coordinator.data
    with patch.object(coordinator.storage, "save", side_effect=OSError("disk full")):
        await coordinator.async_refresh()
    assert coordinator.data is original
    assert coordinator.data["active"] == original["active"]


async def test_native_wholesale_sensor_expires(hass, loaded, freezer):
    from custom_components.comed_tariff.sensor import WholesaleSensor

    entity = WholesaleSensor(loaded.runtime_data, "current_grid_price", "sensor.wholesale")
    entity.hass = hass
    hass.states.async_set("sensor.wholesale", "2", {"unit_of_measurement": "¢/kWh"})
    assert entity.available
    assert float(entity.native_value) == pytest.approx(0.06592)
    freezer.tick(180)
    assert not entity.available
    hass.states.async_set("sensor.wholesale", "unavailable")
    assert entity.native_value is None


async def test_material_candidate_requires_explicit_approval(hass, loaded):
    coordinator = loaded.runtime_data
    original = coordinator.data["active"]
    coordinator.settings.update(
        require_approval=True, material_change="0.001", overrides='{"hpea":"0.03"}'
    )
    await coordinator.async_refresh()
    assert coordinator.data["active"] == original
    assert coordinator.data["quarantine"] is not None
    await coordinator.async_approve()
    assert coordinator.data["active"] != original
    assert coordinator.data["quarantine"] is None
    assert coordinator.data["error"] is None
    await coordinator.async_refresh()
    assert coordinator.data["quarantine"] is None


@pytest.mark.parametrize("require_approval", [False, True])
async def test_stored_future_offline_activation_and_approval(
    hass, loaded, freezer, require_approval
):
    from dataclasses import replace

    from custom_components.comed_tariff.engine import (
        Snapshot,
        apply_overrides,
        make_snapshot,
        month,
    )

    coordinator = loaded.runtime_data
    old = Snapshot.from_dict(coordinator.data["active"])
    december = month("2026-12")
    components = [replace(c, valid_from=december, valid_to=december) for c in old.components]
    future = make_snapshot(
        december,
        old.service_class,
        apply_overrides(components, {"hpea": "0.15"}, december, "manual test"),
    )
    coordinator._state["future"] = [future.to_dict()]
    coordinator.settings.update(require_approval=require_approval, material_change="0.001")
    previous_retrieval = coordinator.data["last_successful_retrieval"]
    freezer.move_to("2026-12-01T12:00:00+00:00")
    with patch.object(coordinator.client, "ratebook", side_effect=RetrievalError("offline")):
        await coordinator.async_refresh()
    assert coordinator.data["last_successful_retrieval"] == previous_retrieval
    if require_approval:
        assert coordinator.data["active"] == old.to_dict()
        assert coordinator.data["quarantine"] == future.to_dict()
        await coordinator.async_approve()
    assert coordinator.data["active"] == future.to_dict()


async def test_incomplete_current_source_is_failure_even_with_same_month_lkg(
    loaded, source_document
):
    from custom_components.comed_tariff.parser import sheet_id
    from custom_components.comed_tariff.source import Document

    coordinator = loaded.runtime_data
    original = coordinator.data["active"]
    metadata = {
        **source_document.metadata,
        "pages": [p for p in source_document.metadata["pages"] if sheet_id(p) != "6"],
    }
    with patch.object(
        coordinator.client,
        "ratebook",
        return_value=(Document(source_document.url, None, metadata), {}),
    ):
        await coordinator.async_refresh()
    assert coordinator.data["active"] == original
    assert coordinator.data["error"] is not None
