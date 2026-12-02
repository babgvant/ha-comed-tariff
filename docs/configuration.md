# Setup and settings

Installation asks two everyday questions:

1. **What heats your home?** Choose electricity for a heat pump, electric furnace
   or electric baseboards; otherwise choose gas, propane, oil or another source.
   This release supports single-family homes on ComEd Hourly Pricing.
2. **ZIP code (optional).** Enter your five-digit Illinois ZIP code; ZIP+4 is also
   accepted. The bundled directory suggests the local area without a network request.
   Confirm the city or village in the next step, correct the postal name if necessary,
   or choose **Outside city/village limits** to exclude local charges. Multiple ZIP
   codes can suggest the same place; multiple place names are all offered.

Postal names do not establish municipal boundaries, so the lookup is a suggestion
that you confirm, not automatic proof of a tax jurisdiction. ComEd's official
ratebook still supplies the rates. Leaving ZIP blank on a new installation excludes
local charges. Unknown or malformed ZIP codes show a field error rather than
silently becoming another city or zero local tax.

The integration checks tariffs daily and keeps its last validated price adjustment
when an update fails. You do not need to read a bill or enter tariff coefficients.

## Settings after installation

Configure opens four small sections. Saving one section preserves the others.

| Section | Controls |
|---|---|
| Your home | Heating type and ZIP code, followed by local-area confirmation |
| Connect price sensors | Optional existing current and estimated hourly ComEd price sensors |
| Electricity use (optional) | Optional monthly-use sensor and a human-readable monthly usage estimate |
| Advanced settings | Refresh frequency, approval preferences and expert source/manual overrides |

Existing installations retain manual rates, fallback, overrides and selected sensors.
Entering a new ZIP and confirming a city switches local charges to automatic lookup.
Clearing a previously configured ZIP explicitly excludes local charges. Older entries
without ZIP codes retain their municipality/manual settings when you change only
the heating type. Reopening Your home lets you reconfirm an existing ZIP's local area.
Manual settings remain manual if you keep the same ZIP and confirmed municipality.

The local directory contains 1,575 Illinois ZIP codes and is derived from
[GeoNames](https://www.geonames.org/postal-codes/) under CC BY 4.0. It contains postal
names only, not verified service-territory or tax-boundary polygons. No location API
is contacted during setup, and the ZIP is not added to tariff download requests.

## Automatic local charges

The parser matches the city against the official municipal-tax tables and both
franchise mechanisms: per-kWh maintenance fees and percentage-based additions.
It uses ordinary TAX sheets 259–266, FCA sheet 249.1 and informational sheets 10–17.
For percentage-based franchise charges, ordinary FCA sheet 251 establishes the
calculation: the marginal portion applies to variable distribution and IEDT only;
fixed customer, meter and rental charges stay excluded.

Matching is case-insensitive with punctuation/space normalization. Nearby city
names are not interchangeable. Missing, duplicate, malformed or future-dated
selected rows reject the update and preserve the previous validated snapshot.
Zero for an unlisted charge is inferred only from a complete set of official tables
and only when the city is recognized in at least one local-charge table.

## Electricity use

Without a monthly-use sensor, the default estimate uses the first **2,000 kWh each
month**. This is an explicit estimation assumption, not detection of your usage.
For automatic consumption-based tax changes, select an existing sensor in
**Electricity use**. It must measure your monthly imported electricity in **kWh**
and reset each month. A monthly Utility Meter helper is one possible source.
The integration does not infer a billing cycle or create a consumption meter.

At 2,000 kWh it switches to the next tax range; later statutory boundaries are
50,000, 100,000, 500,000, 1 million, 3 million, 5 million, 10 million and 20 million
kWh. Sensor changes recalculate from cached tariff tables without network polling.
An unavailable/invalid selected usage sensor retains the last validated adder and
raises a diagnostic; it never becomes zero consumption. When the sensor recovers,
the calculation recovers automatically. Source failures remain visible separately.

The monthly usage estimate dropdown is a fallback when no sensor is selected.
It shows consumption ranges rather than A–J tariff categories. This is a marginal
next-kWh estimate, not an average across tiers or exact service-day bill proration.

## Expert settings

Most homes can leave Advanced settings unchanged. Refresh defaults to 24 hours,
with a local midnight check; manual refresh is also available.

Local-charge mode can be automatic, explicitly excluded, or manual. Manual municipal
and franchise arrays retain compatibility with earlier installations: ten USD/kWh
values in statutory tier order. These fields are available only under Advanced
settings and are not part of installation. Automatic percentage-based franchise
rates remain separate from flat per-kWh amounts in diagnostics.

Coefficient overrides are a JSON mapping to USD/kWh or decimal factors, for example
`{"hpea":"0.01193", "carbon_free":"-0.02503"}`. Supported keys are
`distribution_base`, `iedt_base`, `dg_rebate`, `transmission`, `procurement`, `hpea`,
`carbon_free`, `environmental`, `efficiency`, `renewable_portfolio`, `coal_solar`,
`zero_emission`, `energy_transition`, `state_tax`, `municipal_tax`, `franchise`, and
factors `distribution_uncollectible`, `delivery_reconciliation`, `deferred_tax`,
`total_plan`, `revenue_balancing`, plus optional `franchise_factor`.
Factors use decimal format: 6.1625% is `0.061625`; IDUF is a full multiplier.
The flat `franchise` value and optional `franchise_factor` add separate contributions.
Remove an override key to restore the official value on the next successful update.

Initial fallback is used only when no active snapshot exists. It must supply all
required coefficients; missing values never become zero. A legacy example:

```json
{
  "period":"2026-11",
  "rates":{
    "distribution_base":"0.02712", "iedt_base":"0.00124",
    "distribution_uncollectible":"1.0217", "delivery_reconciliation":"0.001391",
    "deferred_tax":"0", "total_plan":"0.029432", "revenue_balancing":"0.061625",
    "dg_rebate":"0.00062", "transmission":"0.01075", "procurement":"0.00226",
    "hpea":"0.01193", "carbon_free":"-0.02503", "environmental":"0.00007",
    "efficiency":"0.00369", "renewable_portfolio":"0.00516", "coal_solar":"0.00008",
    "zero_emission":"0.00069", "energy_transition":"0.00084", "state_tax":"0.00330",
    "municipal_tax":"0.00610", "franchise":"0.00130"
  }
}
```

This is a historical example with explicit test local charges, not a current rate
default. A future-only fallback is not used prematurely. Editing fallback does
not replace an existing active snapshot; use explicit overrides or refresh.

## Approval and rollback

Large changes can be legitimate. By default, every complete structurally validated
dataset is eligible. Enable material-change approval to quarantine a valid candidate
whose adder delta exceeds the configured threshold (default 0.05 USD/kWh).
Inspect it in diagnostics, then press Approve update. Ambiguous/malformed data
cannot be approved; it requires a parser correction or a verified explicit override.
Approval expires when its billing month is no longer current.

For coefficient rollback, export a historical snapshot from diagnostics to manual
overrides or restore an HA backup. History and source attribution remain available.
No direct editing of `.storage` files is supported. See [migration](migration.md)
for restoring an earlier template calculation.
