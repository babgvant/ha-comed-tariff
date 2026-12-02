"""Short household setup, with optional features and expert controls kept separate."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .config import DEFAULTS, validate_options
from .const import DOMAIN, SERVICE_CLASSES
from .postal import ZipCodeError, lookup_zip, normalize_zip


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
            vol.Optional("zip_code", default=values.get("zip_code", "")): selector.TextSelector(),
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


async def resolve_home(hass, previous: dict[str, Any], user_input: dict[str, Any]):
    values = {**previous, **user_input}
    code = normalize_zip(user_input.get("zip_code", ""))
    old_code = normalize_zip(previous.get("zip_code", ""))
    values["zip_code"] = code
    if code:
        places = await hass.async_add_executor_job(lookup_zip, code)
        if code != old_code:
            values.update(municipality="", local_tax_mode="automatic")
        return values, places
    if not code and old_code:
        values.update(municipality="", local_tax_mode="excluded")
    # Legacy entries without ZIP codes retain their existing local-charge settings.
    return home_values(previous, values), ()


class ZipLocationFlow:
    """Confirm postal suggestions without assuming municipal boundaries."""

    _pending_home: dict[str, Any]
    _places: tuple[str, ...]

    async def async_step_location(self, user_input=None):
        errors = {}
        if user_input is not None:
            area = user_input["local_area"].strip()
            values = {
                **self._pending_home,
                "municipality": "" if area == "__outside__" else area,
                "local_tax_mode": "excluded"
                if area == "__outside__"
                else "manual"
                if area == self._pending_home.get("municipality")
                and self._pending_home.get("local_tax_mode") == "manual"
                else "automatic",
            }
            try:
                values = validate_options(values)
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_home"
            else:
                return self.async_create_entry(
                    title="" if isinstance(self, config_entries.OptionsFlow) else "ComEd Tariff",
                    data=values,
                )
        previous = self._pending_home.get("municipality", "")
        places = tuple(dict.fromkeys((*self._places, *([previous] if previous else []))))
        options = [{"value": p, "label": p} for p in places]
        options.append(
            {"value": "__outside__", "label": "Outside city/village limits — exclude local charges"}
        )
        return self.async_show_form(
            step_id="location",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "local_area",
                        default="__outside__"
                        if self._pending_home.get("local_tax_mode") == "excluded"
                        else previous or self._places[0],
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options,
                            custom_value=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
            errors=errors,
            description_placeholders={"zip_code": self._pending_home["zip_code"]},
        )


class ComedTariffConfigFlow(ZipLocationFlow, config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors = {}
        if user_input is not None:
            try:
                values, places = await resolve_home(
                    self.hass, {"local_tax_mode": "excluded"}, user_input
                )
            except ZipCodeError as err:
                errors["zip_code"] = err.code
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_home"
            else:
                if places:
                    self._pending_home, self._places = values, places
                    return await self.async_step_location()
                return self.async_create_entry(title="ComEd Tariff", data=values)
        return self.async_show_form(
            step_id="user", data_schema=home_schema(user_input or {}), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return ComedTariffOptionsFlow()


class ComedTariffOptionsFlow(ZipLocationFlow, config_entries.OptionsFlow):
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
                values, places = await resolve_home(self.hass, self.settings, user_input)
            except ZipCodeError as err:
                errors["zip_code"] = err.code
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_home"
            else:
                if places:
                    self._pending_home, self._places = values, places
                    return await self.async_step_location()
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
