"""Daily tariff retrieval and atomic activation; failures retain valid prices."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from datetime import date, datetime, timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .config import consumption_tier, validate_options
from .const import DOMAIN
from .engine import Snapshot, ValidationError, apply_overrides, make_snapshot, month
from .municipal import local_components
from .parser import extract_pdf, parse_pages
from .source import Document, RetrievalError, SourceClient
from .state import activate, empty_state, failure, material_change
from .storage import TariffStorage

_LOGGER = logging.getLogger(__name__)


class TariffCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, session: aiohttp.ClientSession):
        self.entry = entry
        self.settings = validate_options({**entry.data, **entry.options})
        self.storage = TariffStorage(hass, entry.entry_id)
        self.client = SourceClient(session)
        self._transaction_lock = asyncio.Lock()
        self._state = empty_state()
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=self.settings["refresh_hours"]),
        )

    @property
    def period(self) -> date:
        # This is a named billing-month estimate, not the customer's meter-read cycle.
        return dt_util.as_local(dt_util.utcnow()).date().replace(day=1)

    async def async_initialize(self) -> None:
        self._state = await self.storage.load()
        if self._state["active"] is None and self.settings["fallback"]:
            data = json.loads(self.settings["fallback"])
            period = month(data["period"])
            fallback = make_snapshot(
                period,
                self.settings["service_class"],
                apply_overrides([], data["rates"], period, dt_util.utcnow().isoformat()),
            )
            if period <= self.period:
                self._state = activate(
                    self._state, [fallback], self.period, dt_util.utcnow().isoformat()
                )
                await self.storage.save(self._state)
        # A first-ever network failure still sets up diagnostics and the refresh button.
        self.async_set_updated_data(self._state)
        await self.async_refresh()
        self.entry.async_on_unload(
            async_track_time_change(self.hass, self._async_midnight, hour=0, minute=0, second=0)
        )
        if self.settings["monthly_consumption"]:
            self.entry.async_on_unload(
                async_track_state_change_event(
                    self.hass, [self.settings["monthly_consumption"]], self._async_usage_changed
                )
            )

    def _usage_tier(self) -> int:
        entity_id = self.settings["monthly_consumption"]
        if not entity_id:
            return int(self.settings["tax_tier"])
        state = self.hass.states.get(entity_id)
        if state is None or state.attributes.get("unit_of_measurement") != "kWh":
            raise ValidationError("Monthly electricity use is unavailable or is not in kWh")
        return consumption_tier(state.state)

    async def _async_usage_changed(self, event) -> None:
        try:
            if self._usage_tier() == self.data.get("selected_tax_tier") and not self.data.get(
                "error"
            ):
                return
        except ValidationError:
            pass
        # Tier changes use the validated document cache, never another network poll.
        self.async_set_updated_data(await self._async_update_data(use_cached=True))

    async def _async_midnight(self, now: datetime) -> None:
        await self.async_request_refresh()

    async def _async_update_data(self, use_cached: bool = False) -> dict[str, Any]:
        async with self._transaction_lock:
            now = dt_util.utcnow().isoformat()
            settings_id = hashlib.sha256(
                json.dumps(
                    {
                        k: self.settings[k]
                        for k in (
                            "service_class",
                            "municipality",
                            "local_tax_mode",
                            "monthly_consumption",
                            "tax_tier",
                            "municipal_rates",
                            "franchise_rates",
                            "overrides",
                        )
                    },
                    sort_keys=True,
                ).encode()
            ).hexdigest()
            candidate: Snapshot | None = None
            # Previously validated future data can become current while offline.
            stored = [
                Snapshot.from_dict(s)
                for s in self._state["future"]
                if s["service_class"] == self.settings["service_class"]
                and self._state.get("settings_id") == settings_id
            ]
            due = [s for s in stored if s.period == self.period]
            old_active = (
                Snapshot.from_dict(self._state["active"]) if self._state["active"] else None
            )
            pending_due = (
                due[0]
                if due
                and self.settings["require_approval"]
                and material_change(old_active, due[0], self.settings["material_change"])
                else None
            )
            if pending_due:
                baseline = failure(
                    self._state, now, "Material change awaiting approval", pending_due
                )
            else:
                baseline = activate(self._state, due, self.period, now) if due else self._state
                if due:
                    baseline["last_successful_retrieval"] = self._state["last_successful_retrieval"]
            retrieving = False
            try:
                tier = self._usage_tier()
                cache = dict(self._state["documents"])
                if use_cached:
                    cached = [(url, meta) for url, meta in cache.items() if meta.get("pages")]
                    if len(cached) != 1:
                        raise ValidationError("Tariff cache is not ready; refresh tariffs first")
                    url, meta = cached[0]
                    document = Document(url, None, meta)
                else:
                    retrieving = True
                    if self.settings["local_tax_mode"] == "automatic":
                        # Old releases cached only statewide sheets; force one fresh PDF.
                        cache = {
                            url: meta
                            for url, meta in cache.items()
                            if not meta.get("pages")
                            or any(
                                "FRANCHISECOSTPERCENTAGES" in "".join(p.split())
                                for p in meta["pages"]
                            )
                        }
                    document, cache = await self.client.ratebook(
                        cache, self.settings["ratebook_url"]
                    )
                metadata = dict(document.metadata)
                if document.body is not None:
                    metadata["pages"] = await self.hass.async_add_executor_job(
                        extract_pdf, document.body
                    )
                if not metadata.get("pages"):
                    raise ValidationError("No cached extracted pages")
                components = await self.hass.async_add_executor_job(
                    parse_pages,
                    metadata["pages"],
                    document.url,
                    metadata["checksum"],
                    now,
                    self.settings["service_class"],
                    tier,
                )
                candidates: list[Snapshot] = []
                municipal = json.loads(self.settings["municipal_rates"])[tier]
                franchise = json.loads(self.settings["franchise_rates"])[tier]
                # Only attempt named months actually present in the monthly sources.
                periods = sorted(
                    {self.period, *(c.valid_from for c in components if c.key == "hpea")}
                )
                for period in periods:
                    period_tier = (
                        0
                        if self.settings["monthly_consumption"] and period != self.period
                        else tier
                    )
                    scoped = components
                    if period_tier != tier:
                        scoped = parse_pages(
                            metadata["pages"],
                            document.url,
                            metadata["checksum"],
                            now,
                            self.settings["service_class"],
                            period_tier,
                        )
                    if self.settings["local_tax_mode"] == "automatic":
                        scoped = scoped + await self.hass.async_add_executor_job(
                            local_components,
                            metadata["pages"],
                            self.settings["municipality"],
                            period_tier,
                            period,
                            document.url,
                            metadata["checksum"],
                            now,
                            self.settings["service_class"],
                        )
                    else:
                        scoped = apply_overrides(
                            scoped,
                            {
                                "municipal_tax": municipal
                                if self.settings["local_tax_mode"] == "manual"
                                else "0",
                                "franchise": franchise
                                if self.settings["local_tax_mode"] == "manual"
                                else "0",
                            },
                            period,
                            now,
                        )
                    scoped = apply_overrides(
                        scoped, json.loads(self.settings["overrides"]), period, now
                    )
                    try:
                        candidates.append(
                            make_snapshot(period, self.settings["service_class"], scoped)
                        )
                    except ValidationError:
                        continue
                candidate = next((s for s in candidates if s.period == self.period), None)
                old = Snapshot.from_dict(baseline["active"]) if baseline["active"] else None
                if candidate is None and pending_due:
                    new_state = failure(
                        baseline, now, "Material change awaiting approval", pending_due
                    )
                elif (
                    candidate
                    and self.settings["require_approval"]
                    and material_change(old, candidate, self.settings["material_change"])
                ):
                    new_state = failure(
                        baseline, now, "Material change awaiting approval", candidate
                    )
                else:
                    new_state = activate(baseline, candidates, self.period, now)
                cache[document.url] = metadata
                new_state["last_successful_retrieval"] = now
                new_state["selected_tax_tier"] = tier
                new_state["settings_id"] = settings_id
                if self._state.get("settings_id") != settings_id:
                    new_state["future"] = [
                        s.to_dict() for s in candidates if s.period > self.period
                    ]
                if not use_cached:
                    new_state["source_error"] = (
                        new_state["error"] if candidate is None and not pending_due else None
                    )
                elif new_state.get("source_error"):
                    new_state["error"] = new_state["source_error"]
                if new_state["active"] and any(
                    s.identity == Snapshot.from_dict(new_state["active"]).identity
                    for s in candidates
                ):
                    new_state["active_context"] = {
                        "municipality": self.settings["municipality"],
                        "local_tax_mode": self.settings["local_tax_mode"],
                        "tax_tier": tier,
                        "usage_basis": "monthly_sensor"
                        if self.settings["monthly_consumption"]
                        else "selected_range",
                    }
                # Persist compact extracted tables, not PDF bytes; keep only current index/book.
                new_state["documents"] = {
                    k: v for k, v in cache.items() if k == document.url or "pages?" in k
                }
            except (
                RetrievalError,
                ValidationError,
                aiohttp.ClientError,
                TimeoutError,
                ValueError,
                KeyError,
            ) as err:
                _LOGGER.warning("Tariff refresh rejected: %s", err)
                new_state = failure(baseline, now, str(err), pending_due)
                if retrieving:
                    new_state["source_error"] = str(err)
            if use_cached:
                new_state["last_checked"] = self._state["last_checked"]
                new_state["last_successful_retrieval"] = self._state["last_successful_retrieval"]
            # Store failure must not publish a transaction that was not durably committed.
            await self.storage.save(new_state)
            self._state = new_state
            self._update_repair()
            return self._state

    def _update_repair(self) -> None:
        issue_id = f"{self.entry.entry_id}_source"
        if self._state["error"]:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="source_failed",
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    async def async_approve(self) -> None:
        async with self._transaction_lock:
            if not self._state.get("quarantine"):
                return
            snapshot = Snapshot.from_dict(self._state["quarantine"])
            if snapshot.period != self.period:
                raise ValidationError("Approval expired: refresh the current billing period")
            new_state = activate(self._state, [snapshot], self.period, dt_util.utcnow().isoformat())
            new_state["last_successful_retrieval"] = self._state["last_successful_retrieval"]
            await self.storage.save(new_state)
            self._state = new_state
            self._update_repair()
            self.async_set_updated_data(new_state)
