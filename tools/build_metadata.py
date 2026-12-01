"""Regenerate English UI strings and the canonical sorted manifest."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components/comed_tariff"
fields = {
    "service_class": "Residential service classification",
    "tax_tier": "Tax tier (0=A, 9=J)",
    "refresh_hours": "Refresh interval (hours)",
    "municipal_rates": "Municipal tax rates A-J (JSON, USD/kWh)",
    "franchise_rates": "Franchise rates A-J (JSON, USD/kWh)",
    "overrides": "Manual coefficient overrides (JSON)",
    "fallback": "Initial fallback dataset (JSON)",
    "ratebook_url": "Optional official ratebook URL override",
    "current_source": "Existing current wholesale price sensor",
    "estimated_source": "Existing estimated hourly wholesale price sensor",
    "require_approval": "Require approval for material changes",
    "material_change": "Material adder change threshold (USD/kWh)",
}
description = (
    "ComEd Hourly Pricing marginal import adder. Choose your billing-month consumption tax tier. "
    "Municipal/franchise arrays contain ten USD/kWh rates for tiers A-J; zeros explicitly mean no such charge. "
    "Verify these local rates from your municipality/tariff. No Evanston default is applied. "
    "Tariffs are checked after setup; existing validated data survives source failures. See the repository documentation "
    "for fallback and override formats. Wholesale inputs must report USD/kWh or cents/kWh."
)
form = {"title": "ComEd Tariff", "description": description, "data": fields}
strings = {
    "title": "ComEd Tariff",
    "config": {
        "step": {"user": form},
        "error": {
            "invalid_configuration": "Invalid configuration. Check JSON, rates, tier and official HTTPS source URL."
        },
        "abort": {
            "already_configured": "ComEd Tariff is already configured. Use Configure to change its options."
        },
    },
    "options": {
        "step": {"init": form},
        "error": {
            "invalid_configuration": "Invalid configuration. Check JSON, rates, tier and source URL."
        },
    },
    "selector": {
        "service_class": {
            "options": {
                "single_family_electric_heat": "Single family with electric space heat",
                "single_family_no_electric_heat": "Single family without electric space heat",
            }
        }
    },
    "entity": {"sensor": {}, "binary_sensor": {}, "button": {}},
    "issues": {
        "source_failed": {
            "title": "ComEd tariff needs attention",
            "description": "The current billing period could not be verified or an update awaits approval. The last validated adder remains available. Inspect the update failed entity and integration diagnostics; verify local tax options, refresh, and review any pending material change.",
        }
    },
}
for key, label in {
    "grid_adder": "Grid adder",
    "hpea": "HPEA",
    "carbon_free": "Carbon free",
    "distribution": "Distribution",
    "transmission": "Transmission",
    "supply_adjustments": "Supply adjustments",
    "delivery_adjustments": "Delivery adjustments",
    "taxes": "Taxes",
    "effective_date": "Effective date",
    "last_checked": "Last checked",
    "last_updated": "Last updated",
    "last_successful_retrieval": "Last successful retrieval",
    "current_grid_price": "Current grid price",
    "estimated_hourly_grid_price": "Estimated hourly grid price",
}.items():
    strings["entity"]["sensor"][key] = {"name": label}
for key, label in {
    "stale": "Stale",
    "update_failed": "Update failed",
    "approval_pending": "Approval pending",
}.items():
    strings["entity"]["binary_sensor"][key] = {"name": label}
for key, label in {"refresh": "Refresh", "approve_update": "Approve update"}.items():
    strings["entity"]["button"][key] = {"name": label}
for path in (ROOT / "strings.json", ROOT / "translations/en.json"):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(strings, indent=2) + "\n", encoding="utf-8")
manifest = json.loads((ROOT / "manifest.json").read_text())
manifest = {
    "domain": manifest.pop("domain"),
    "name": manifest.pop("name"),
    **dict(sorted(manifest.items())),
}
(ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
