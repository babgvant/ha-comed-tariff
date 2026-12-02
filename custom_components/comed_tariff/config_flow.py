"""Short household setup, with optional features and expert controls kept separate."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .config import DEFAULTS, validate_options
from .const import DOMAIN, SERVICE_CLASSES


def home_schema(values: dict[str, Any]) -> vol.Schema:
    heat = (
        vol.Required("service_class", default=values["service_class"])
        if "service_class" in values
        else vol.Required("service_class")
    )
    return vol.Schema(
        {
            heat: selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(SERVICE_CLASSES), translation_key="service_class"
                )
            ),
            vol.Optional(
                "municipality", default=values.get("municipality", "")
            ): selector.TextSelector(),
        }
    )


def sensor_schema(values: dict[str, Any], keys: tuple[str, ...]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                key, description={"suggested_value": values[key]} if values.get(key) else {}
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="sensor"))
            for key in keys
        }
    )


def advanced_schema(values: dict[str, Any]) -> vol.Schema:
    result: dict[Any, Any] = {
        vol.Required("refresh_hours", default=values["refresh_hours"]): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=1,
                max=168,
                step=1,
                mode=selector.NumberSelectorMode.BOX,
                unit_of_measurement="h",
            )
        ),
        vol.Required("require_approval", default=values["require_approval"]): bool,
        vol.Required("local_tax_mode", default=values["local_tax_mode"]): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=["automatic", "excluded", "manual"], translation_key="local_tax_mode"
            )
        ),
    }
    for key in (
        "material_change",
        "ratebook_url",
        "overrides",
        "fallback",
        "municipal_rates",
        "franchise_rates",
    ):
        result[vol.Optional(key, default=values[key])] = selector.TextSelector(
            selector.TextSelectorConfig(
                multiline=key in ("overrides", "fallback", "municipal_rates", "franchise_rates")
            )
        )
    return vol.Schema(result)


def home_values(previous: dict[str, Any], user_input: dict[str, Any]) -> dict[str, Any]:
    result = {**previous, **user_input}
    city = " ".join(result.get("municipality", "").split())
    if city != previous.get("municipality", ""):
        result["local_tax_mode"] = "automatic" if city else "excluded"
    result["municipality"] = city
    return validate_options(result)


class ComedTariffConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors = {}
        if user_input is not None:
            try:
                values = home_values({"local_tax_mode": "excluded"}, user_input)
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_home"
            else:
                return self.async_create_entry(title="ComEd Tariff", data=values)
        return self.async_show_form(
            step_id="user", data_schema=home_schema(user_input or {}), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return ComedTariffOptionsFlow()


class ComedTariffOptionsFlow(config_entries.OptionsFlow):
    @property
    def settings(self) -> dict[str, Any]:
        return {**DEFAULTS, **self.config_entry.data, **self.config_entry.options}

    async def async_step_init(self, user_input=None):
        return self.async_show_menu(
            step_id="init", menu_options=["home", "pricing", "usage", "advanced"]
        )

    async def async_step_home(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                values = home_values(self.settings, user_input)
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_home"
            else:
                return self.async_create_entry(title="", data=values)
        return self.async_show_form(
            step_id="home", data_schema=home_schema(user_input or self.settings), errors=errors
        )

    async def async_step_pricing(self, user_input=None):
        keys = ("current_source", "estimated_source")
        if user_input is not None:
            values = validate_options(
                {**self.settings, **{key: user_input.get(key, "") for key in keys}}
            )
            return self.async_create_entry(title="", data=values)
        return self.async_show_form(
            step_id="pricing", data_schema=sensor_schema(self.settings, keys)
        )

    async def async_step_usage(self, user_input=None):
        values = self.settings
        if user_input is not None:
            values = validate_options(
                {
                    **values,
                    "monthly_consumption": user_input.get("monthly_consumption", ""),
                    "tax_tier": int(user_input["tax_tier"]),
                }
            )
            return self.async_create_entry(title="", data=values)
        fields = dict(sensor_schema(values, ("monthly_consumption",)).schema)
        fields[vol.Required("tax_tier", default=str(values["tax_tier"]))] = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[str(n) for n in range(10)],
                translation_key="tax_tier",
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        )
        return self.async_show_form(step_id="usage", data_schema=vol.Schema(fields))

    async def async_step_advanced(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                values = validate_options(
                    {
                        **self.settings,
                        **user_input,
                        "refresh_hours": int(user_input["refresh_hours"]),
                    }
                )
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_configuration"
            else:
                return self.async_create_entry(title="", data=values)
        return self.async_show_form(
            step_id="advanced",
            data_schema=advanced_schema({**self.settings, **(user_input or {})}),
            errors=errors,
        )
