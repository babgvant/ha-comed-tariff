# Local validation record

Validated December 1, 2026 in the Windows workspace.

- **63 offline tests passed**, including 11 native HA tests using the available
  Python 3.12 / HA 2025.1.4 / custom-component harness 0.13.205 compatibility setup.
  The supported-version Linux matrix (HA 2025.4.4 and latest compatible harness)
  is configured in GitHub Actions and has not been executed on GitHub here.
- Ruff lint and formatting checks passed for all Python files.
- Mypy passed for the five independent calculation/parser/source/state/config modules.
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
- `dist/comed_tariff-0.1.0.zip` packages the integration and MIT license for manual
  installation; it excludes tests, source PDFs, environment data and repository files.

Hassfest/HACS workflow definitions are included, but hosted validation and a tagged
HACS release remain pending repository publication. No remote repository was
created or pushed and no live Home Assistant configuration was modified.

Scope limits are explicit: named billing-month estimate rather than account-cycle
settlement, user-configured municipal/franchise rates and selected tax tier,
wholesale-plus-adder rather than full BESH loss-factor billing, and no solar export
valuation or consumption-sensor automatic tier changes. See source research and
configuration documentation before cutting over an existing automation.
