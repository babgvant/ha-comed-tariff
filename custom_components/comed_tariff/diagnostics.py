"""Small calculation breakdown and attribution; no source PDFs or entity IDs."""

from .engine import Snapshot, calculate


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = entry.runtime_data
    state = coordinator.data
    snapshot = Snapshot.from_dict(state["active"]) if state["active"] else None
    return {
        "schema_version": state["schema_version"],
        "active": state["active"],
        "breakdown": {k: str(v) for k, v in calculate(snapshot).items()} if snapshot else None,
        "last_checked": state["last_checked"],
        "last_updated": state["last_updated"],
        "last_successful_retrieval": state["last_successful_retrieval"],
        "error": state["error"],
        "source_error": state.get("source_error"),
        "quarantine": state["quarantine"],
        "history": state["history"],
        "future": state["future"],
        "documents": {
            url: {k: v for k, v in meta.items() if k not in ("pages", "text")}
            for url, meta in state["documents"].items()
        },
        "configured_service_class": coordinator.settings["service_class"],
        "tax_tier": coordinator.settings["tax_tier"],
        "local_tax_mode": coordinator.settings["local_tax_mode"],
        "active_context": state.get("active_context"),
    }
