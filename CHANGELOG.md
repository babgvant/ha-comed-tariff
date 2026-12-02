# Changelog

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
