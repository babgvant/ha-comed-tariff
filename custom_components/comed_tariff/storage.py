"""Use HA's atomic Store API; never manipulate .storage paths."""

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_VERSION
from .state import load_state


class TariffStorage:
    def __init__(self, hass: HomeAssistant, entry_id: str):
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")

    async def load(self) -> dict[str, Any]:
        return load_state(await self._store.async_load())

    async def save(self, state: dict[str, Any]) -> None:
        await self._store.async_save(state)
