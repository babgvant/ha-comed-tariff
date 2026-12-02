"""Regenerate English UI strings and the canonical sorted manifest."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components/comed_tariff"
fields = {
    "service_class": "What heats your home?",
    "zip_code": "ZIP code (optional)",
    "local_area": "Local area",
    "monthly_consumption": "Monthly electricity use sensor (optional)",
    "tax_tier": "Monthly usage estimate when no sensor is selected",
    "local_tax_mode": "Local charges",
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
description = "For single-family homes on ComEd Hourly Pricing. Choose your heating type and enter your ZIP code. We'll look up the local area and electricity rates. Leave ZIP code blank to exclude local charges on a new installation."
form = {
    "title": "Your home",
    "description": description,
    "data": {k: fields[k] for k in ("service_class", "zip_code")},
    "data_description": {
        "service_class": "Choose electric heating if your main heat comes from a heat pump, electric furnace or electric baseboards.",
        "zip_code": "Five-digit Illinois ZIP code. Lookup works locally; no address or account is needed.",
    },
}
strings = {
    "title": "ComEd Tariff",
    "config": {
        "step": {
            "user": form,
            "location": {
                "title": "Confirm local area",
                "description": "For ZIP {zip_code}, confirm the city or village where your home is located. Postal areas can cross city boundaries. Choose outside city/village limits to exclude local charges, or enter the correct local area if the postal name differs.",
                "data": {"local_area": fields["local_area"]},
            },
        },
        "error": {
            "invalid_home": "Check your heating choice and local area.",
            "invalid_zip": "Enter a five-digit ZIP code or ZIP+4.",
            "unknown_zip": "This ZIP code was not found in the Illinois directory. Check the ZIP code or leave it blank.",
            "zip_lookup_unavailable": "The bundled ZIP directory could not be read. Reinstall or update the integration, or leave ZIP code blank.",
        },
        "abort": {
            "already_configured": "ComEd Tariff is already configured. Use Configure to change its options."
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "ComEd Tariff settings",
                "menu_options": {
                    "home": "Your home",
                    "pricing": "Connect price sensors",
                    "usage": "Electricity use (optional)",
                    "advanced": "Advanced settings",
                },
            },
            "home": form,
            "location": {
                "title": "Confirm local area",
                "description": "For ZIP {zip_code}, confirm the city or village where your home is located. Postal areas can cross city boundaries. Choose outside city/village limits to exclude local charges, or enter the correct local area if the postal name differs.",
                "data": {"local_area": fields["local_area"]},
            },
            "pricing": {
                "title": "Connect price sensors",
                "description": "Optional: choose existing ComEd price sensors to show your total electricity price. Leave these blank to use the tariff adjustments on their own.",
                "data": {k: fields[k] for k in ("current_source", "estimated_source")},
            },
            "usage": {
                "title": "Electricity use",
                "description": "The default estimate uses the first 2,000 kWh each month. If you already have a monthly electricity-use sensor, select it to adjust consumption-based taxes automatically. It must report kWh and reset each month.",
                "data": {k: fields[k] for k in ("monthly_consumption", "tax_tier")},
            },
            "advanced": {
                "title": "Advanced settings",
                "description": "Expert controls for troubleshooting and manual corrections. Most homes can leave these unchanged.",
                "data": {
                    k: v
                    for k, v in fields.items()
                    if k
                    not in (
                        "service_class",
                        "zip_code",
                        "local_area",
                        "monthly_consumption",
                        "tax_tier",
                        "current_source",
                        "estimated_source",
                    )
                },
            },
        },
        "error": {
            "invalid_configuration": "Invalid advanced setting. Check the values you changed.",
            "invalid_home": "Check your heating choice and local area.",
            "invalid_zip": "Enter a five-digit ZIP code or ZIP+4.",
            "unknown_zip": "This ZIP code was not found in the Illinois directory. Check the ZIP code or leave it blank.",
            "zip_lookup_unavailable": "The bundled ZIP directory could not be read. Reinstall or update the integration, or leave ZIP code blank.",
        },
    },
    "selector": {
        "service_class": {
            "options": {
                "single_family_electric_heat": "Electricity (heat pump, electric furnace or baseboards)",
                "single_family_no_electric_heat": "Gas, propane, oil or another source",
            }
        },
        "local_tax_mode": {
            "options": {
                "automatic": "Look up charges for my city",
                "excluded": "Exclude local charges",
                "manual": "Use manual rates",
            }
        },
        "tax_tier": {"options": {}},
    },
    "entity": {"sensor": {}, "binary_sensor": {}, "button": {}},
    "issues": {
        "source_failed": {
            "title": "ComEd tariff needs attention",
            "description": "The current billing period could not be verified or an update awaits approval. The last validated adder remains available. Inspect the update failed entity and integration diagnostics; verify local tax options, refresh, and review any pending material change.",
        }
    },
}
strings["selector"]["tax_tier"]["options"] = dict(
    zip(
        map(str, range(10)),
        [
            "Less than 2,000 kWh per month (default)",
            "2,000–49,999 kWh per month",
            "50,000–99,999 kWh per month",
            "100,000–499,999 kWh per month",
            "500,000–999,999 kWh per month",
            "1–3 million kWh per month",
            "3–5 million kWh per month",
            "5–10 million kWh per month",
            "10–20 million kWh per month",
            "20 million kWh or more per month",
        ],
        strict=True,
    )
)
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
