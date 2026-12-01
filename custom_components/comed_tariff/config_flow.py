"""UI configuration and reversible options."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .config import DEFAULTS, validate_options
from .const import DOMAIN, SERVICE_CLASSES


def schema(values: dict[str, Any]) -> vol.Schema:
    values = {**DEFAULTS, **values}
    result: dict[Any, Any] = {
        vol.Required("service_class", default=values["service_class"]): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=list(SERVICE_CLASSES), translation_key="service_class"
            )
        ),
        vol.Required("tax_tier", default=values["tax_tier"]): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=9)
        ),
        vol.Required("refresh_hours", default=values["refresh_hours"]): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=168)
        ),
    }
    for key in (
        "municipal_rates",
        "franchise_rates",
        "overrides",
        "fallback",
        "ratebook_url",
        "material_change",
    ):
        result[vol.Optional(key, default=values[key])] = selector.TextSelector(
            selector.TextSelectorConfig(multiline=key in ("overrides", "fallback"))
        )
    for key in ("current_source", "estimated_source"):
        result[
            vol.Optional(key, description={"suggested_value": values[key]} if values[key] else {})
        ] = selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))
    result[vol.Required("require_approval", default=values["require_approval"])] = bool
    return vol.Schema(result)


class ComedTariffConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors = {}
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            try:
                values = validate_options(user_input)
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_configuration"
            else:
                return self.async_create_entry(title="ComEd Tariff", data=values)
        return self.async_show_form(
            step_id="user", data_schema=schema(user_input or {}), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return ComedTariffOptionsFlow()


class ComedTariffOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        errors = {}
        if user_input is not None:
            # Optional omitted entity fields explicitly clear previous selections.
            user_input = {
                **user_input,
                "current_source": user_input.get("current_source", ""),
                "estimated_source": user_input.get("estimated_source", ""),
            }
            try:
                values = validate_options(user_input)
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_configuration"
            else:
                return self.async_create_entry(title="", data=values)
        values = user_input or {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=schema(values), errors=errors)
