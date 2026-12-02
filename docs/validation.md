# Local validation record

Validated December 1, 2026 in the Windows workspace and Ubuntu through WSL.

- **113 offline tests passed**, including 26 native HA tests, after editable installation
  in each of three environments:
  - Windows: Python 3.12 / HA 2025.1.4 / harness 0.13.205 (compatibility check).
  - Ubuntu: Python 3.13.16 / HA 2025.4.4 / harness 0.13.236 (pinned CI leg).
  - Ubuntu: Python 3.14.8 / HA 2026.10.4 / harness 0.13.375 (current CI harness).
- Ruff lint and formatting checks passed for all Python files.
- Mypy passed for the seven independent calculation/parser/source/state/config/municipal/postal modules.
- `pip check` found no broken installed dependencies.
- The end-to-end live verifier discovered, fetched, extracted and validated the
  current December 2026 billing-period snapshot without any manual rate overrides
  apart from explicit zero municipal/franchise configuration.
- Live original ratebook SHA-256:
  `fda05d82b1eea66f92821d2d462801455543cae588cb884f828eba6bada134ff`.
- Live electric-heat example: HPEA −0.02346, CFRA −0.00457, adder **0.03099 USD/kWh**
  with zero municipal/franchise charges. November's explicit local-tax example
  independently reproduces **0.05332 USD/kWh**.
- Historical HPEA and CFRA table pages were rendered and visually inspected
  against their extracted values. No OCR or LLM runtime parsing was used.
- `dist/comed_tariff-0.3.0.zip` packages the integration, ZIP-directory attribution and MIT license for manual
  installation; it excludes tests, source PDFs, environment data and repository files.

[GitHub run 46783623732](https://github.com/babgvant/ha-comed-tariff/actions/runs/46783623732)
passed core, hassfest and HACS checks. Its Python 3.14 HA job failed before integration
setup because setuptools' editable namespace hook appeared in HA's directory scan;
the Python 3.13 sibling was cancelled by matrix fail-fast. The corrected regular
package layout was reproduced and verified locally against both Linux CI harnesses.
A hosted rerun after committing/pushing the correction is still required. No live
Home Assistant configuration was modified.

Version 0.3.0 replaces the city input with ZIP code and local-area confirmation.
The GeoNames-derived directory contains 1,575 Illinois ZIP codes, is CC BY 4.0
attributed inside the integration package, and needs no runtime API. ZIP+4,
multiple suggestions, corrections, outside-city exclusion and legacy settings
are tested. A ZIP does not itself establish the municipality used for local taxes.

Version 0.2.0 adds city-based automatic municipal/franchise lookup, the optional
monthly-use sensor, a two-field install form and grouped settings. The end-to-end
live December check for Arlington Heights returned **0.03847 USD/kWh**, including
its 0.628¢/kWh municipal tax and 3.738% franchise addition on variable distribution
and IEDT. The default usage estimate remains the first 2,000 kWh/month unless a
monthly-use sensor or a different usage range is configured.

Scope limits are explicit: named billing-month estimate rather than account-cycle
settlement, wholesale-plus-adder rather than full BESH loss-factor billing, and no solar export
valuation. See source research and
configuration documentation before cutting over an existing automation.
