# Changelog

## Unreleased

- Fix editable-install integration discovery by making `custom_components` a regular Python package and disabling implicit namespace discovery.
- Add a regression check for HA's filesystem scan roots and let both HA CI matrix jobs finish independently.

## 0.3.0

- Replace the city input with ZIP code and a short local-area confirmation.
- Bundle 1,575 Illinois ZIP codes from GeoNames (CC BY 4.0); no runtime geocoding service or new dependency.
- Support ZIP+4, multiple postal suggestions, corrections to postal names, and explicit exclusion outside city/village limits.
- Preserve existing municipality/manual-rate settings until the user configures a ZIP code.

## 0.2.0

- Reduce installation to heating type and optional city/village; fetch local charges automatically.
- Separate household, price-sensor, electricity-use and advanced options.
- Read municipal consumption taxes, flat franchise fees and percentage-based franchise additions from the official ratebook.
- Adjust tax ranges from an optional monthly electricity-use sensor without extra HTTP polling.
- Preserve existing manual settings and last-known-good data; invalidate incompatible future snapshots after household changes.
- Replace setup jargon, tax sliders and JSON fields with plain-language labels.

## 0.1.0

- Retrieve the official current ratebook through ComEd's public content index.
- Parse BESH HPEA, carbon-free reconciliation and residential variable delivery,
  supply and state-tax components with separate billing-period validity.
- Decimal marginal-import calculations and November 2026 legacy compatibility.
- Native HA config/options flows, sensors, diagnostics, Repairs and buttons.
- Atomic HA storage, history, future datasets, manual fallback/overrides and
  explicit approval of material changes when enabled.
- Optional existing wholesale sensors with unit normalization and 180-second expiry.
- Offline source fixtures, tests, CI, examples and migration/rollback guide.
