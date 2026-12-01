"""Native Home Assistant fixtures; run on Linux in CI."""

import json
import socket
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.comed_tariff.config import validate_options
from custom_components.comed_tariff.const import DOMAIN
from custom_components.comed_tariff.source import Document

pytest_plugins = ["pytest_homeassistant_custom_component"]


if sys.platform == "win32":
    # HA's Linux-oriented harness allows AF_UNIX for asyncio. Windows' stdlib
    # socketpair uses loopback TCP instead. Permit only creation of that pair;
    # the harness's external connection restrictions remain in place.
    _socketpair = socket.socketpair
    _socket_type = socket.socket

    def _local_socketpair(*args, **kwargs):
        guarded = socket.socket
        socket.socket = _socket_type
        try:
            return _socketpair(*args, **kwargs)
        finally:
            socket.socket = guarded

    socket.socketpair = _local_socketpair


@pytest.fixture(autouse=True)
def custom_integrations(enable_custom_integrations):
    if sys.platform == "win32":
        from aiohttp.resolver import ThreadedResolver

        with patch("homeassistant.helpers.aiohttp_client.AsyncResolver", ThreadedResolver):
            yield
    else:
        yield


@pytest.fixture
def source_document():
    data = json.loads(
        (Path(__file__).parents[1] / "tests/fixtures/official_2026_10.json").read_text(
            encoding="utf-8"
        )
    )
    return Document(
        data["source_url"], None, {"pages": data["pages"], "checksum": data["checksum"]}
    )


@pytest.fixture
def tariff_entry(hass):
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=DOMAIN, title="ComEd Tariff", data=validate_options({}), version=1
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def loaded(hass, tariff_entry, source_document, freezer):
    freezer.move_to("2026-11-15T12:00:00+00:00")
    with patch(
        "custom_components.comed_tariff.coordinator.SourceClient.ratebook",
        new=AsyncMock(return_value=(source_document, {})),
    ):
        assert await hass.config_entries.async_setup(tariff_entry.entry_id)
        await hass.async_block_till_done()
        yield tariff_entry
        await hass.config_entries.async_unload(tariff_entry.entry_id)
        await hass.async_block_till_done()
