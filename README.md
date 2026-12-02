# ComEd Tariff for Home Assistant

An auditable marginal **import** electricity adder for residential ComEd Hourly
Pricing (BESH). It runs within Home Assistant, retrieves official public tariffs,
and keeps the last validated adder available when ComEd is unreachable or a new
billing period has no validated rates. No account credentials or separate server.

Supports single-family homes with and without electric space heat. Complements
[HA's ComEd Hourly Pricing integration](https://www.home-assistant.io/integrations/comed_hourly_pricing/).
It does not control chargers or alter existing automations.

## Install

Minimum Home Assistant 2025.3. Add `https://github.com/babgvant/ha-comed-tariff` to
HACS **Custom repositories**, category **Integration**, install and restart HA.
This local repository must first be published at that address for HACS downloads;
no publication is performed by the implementation tools.
Alternatively copy `custom_components/comed_tariff` to your HA configuration's
`custom_components` directory, then restart.

Choose **Settings → Devices & services → Add integration → ComEd Tariff**.
Setup asks **what heats your home** and **your ZIP code**. Confirm the suggested
local area, then the integration looks up ComEd's rates and local charges automatically.
ZIP lookup uses a bundled Illinois directory, without sending your ZIP to another
service. Confirmation handles postal names that differ from municipal boundaries.
No bill coefficients, tax tiers or JSON are needed. Leaving ZIP blank on a new
installation explicitly excludes local charges from the estimate.

After installation, Configure offers **Your home**, **Connect price sensors**,
**Electricity use (optional)** and **Advanced settings**. The default tax estimate
uses the first 2,000 kWh per month. Select an existing monthly-use sensor to adjust
consumption-based taxes automatically; no bill interpretation is required.
Existing manual settings are preserved when upgrading. See [configuration](docs/configuration.md).

Optionally select existing current and estimated wholesale price sensors.
The integration recognizes USD/kWh and cents/kWh and adds no wholesale API polling.
Those two calculated prices become unavailable when their wholesale input is
missing, invalid, unknown-unit or at least 180 seconds old. The tariff adder stays
available from its durable snapshot. A source must actually report updates;
consider the polling cadence of your selected sensor.

## Entities

One device groups grid adder, HPEA, carbon free, distribution, transmission, supply
adjustments, delivery adjustments, taxes, effective date, last checked, last updated
and last successful retrieval sensors. Stale, update failed and approval pending
binary sensors expose health. Refresh and approve update buttons provide controls.
Optional current grid price and estimated hourly grid price sensors appear when
wholesale sources are selected. HA assigns collision-safe entity IDs.

The effective date represents a **named monthly billing period**, displayed as its
first day. Calendar-month selection estimates that billing month's rate; it cannot
infer your account's meter-read cycle or split a bill's service days automatically.
No validated snapshot and no explicit fallback means the adder is unavailable.

## Calculation and limits

`grid_adder = distribution + transmission + HPEA + carbon_free + supply_adjustments + delivery_adjustments + taxes`

Uses Decimal arithmetic, retains full component precision and rounds the final
adder to five decimal places. The supplied November 2026 electric-heat
fixture returns **0.05332 USD/kWh**, including in legacy intermediate-rounding mode.
The same formula using verified December 2026 rates and explicit zero municipal
charges returns **0.03099 USD/kWh**. These are conditional examples, not defaults.

This is an incremental kWh estimate. Customer, meter, LID and capacity charges are
excluded. Peak consumption may affect future capacity obligations; that economic
effect cannot be represented by a universal flat kWh rate. Imported energy, average
billed cost and solar export compensation are distinct.

The optional wholesale-plus-adder sensors preserve the requested installation's
model. BESH billed hourly energy also applies loss/uncollectible factors to LMP.
These sensors do not reproduce full bill settlement. See the [interpretation notes](docs/tariff-sources.md).

## Reliability and operation

Daily refresh by default, plus a local midnight check and manual refresh. Conditional
HTTP requests and hashes reuse unchanged extracted tables. PDF extraction runs in
an executor; no OCR or LLM is used. A complete snapshot is activated only after all
required components pass validation. A failed retrieval/parser update never clears
the active snapshot. Current-period failure raises diagnostics and a Repairs issue.
Optional material-change approval quarantines valid changes for explicit review.

Versioned HA `Store` preserves the active dataset, up to 36 historical revisions,
24 future snapshots and current document metadata/extracted tables. Diagnostics
include source URL, sheet, units, raw/normalized values, checksum, timestamps,
parser version and manual flags. Routine sensor attributes remain small.

Current automation uses the ratebook: ComEd's individual-sheet links sometimes lag
behind its ratebook and many distribution sheets are absent from the public index.
Unexpected formats fail closed. Public website API endpoints are not contractual;
an endpoint change may require an integration update. See [architecture](docs/architecture.md).

## Guides and development

- [Migration and rollback](docs/migration.md)
- [Configuration, overrides and fallback](docs/configuration.md)
- [Source research and unresolved interpretation](docs/tariff-sources.md)
- [Dashboard](examples/dashboard.yaml) and [notifications](examples/notifications.yaml)
- [Testing and release validation](docs/testing.md)

```sh
python -m venv .venv
# Activate the environment using your shell, then:
python -m pip install -e '.[test]'
pytest -q tests
ruff check .
ruff format --check .
mypy
# Optional live verification, separate from offline CI:
python -m tools.verify_sources --period 2026-12
```

MIT-licensed integration code. Source excerpts remain attributable to ComEd; see
[fixture provenance](tests/fixtures/README.md). This project is unaffiliated with ComEd.

The bundled Illinois ZIP/place directory is derived from GeoNames under CC BY 4.0;
see [data attribution](custom_components/comed_tariff/data/README.md).
