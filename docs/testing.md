# Tests and release checks

Offline suite:

```sh
python -m pip install -e '.[test]'
pytest -q tests
ruff check .
ruff format --check .
mypy
```

Native HA suite (Linux recommended):

```sh
python -m pip install -e '.[test,ha-test]'
pytest -q tests tests_ha
```

Fixtures identify original ComEd source URLs/checksums. Tests cover October,
November and December 2026, signs, units, service classes, taxes, dates, revisions,
malformed PDFs, ambiguity, missing data, HTTP failures/timeouts/cache, manual values,
durable transitions, month rollover, migration, HA config/options, setup/reload,
concurrent refresh, failed storage saves and wholesale availability/freshness.
ZIP tests cover the bundled directory, invalid/out-of-state ZIPs, ZIP+4, multiple
suggestions, local-area confirmation/correction, outside-city exclusion, missing
directory files and preservation of legacy options. No geocoding API is required.
Source requests in HA tests are mocked; no normal CI tariff downloads.

Current HA test harnesses require Linux-only modules; use Linux or WSL for the
Python 3.13/3.14 matrix. The older Python 3.12 compatibility harness (0.13.205,
HA 2025.1.4) can run natively on Windows. Its conftest permits the loopback socketpair
needed by Windows asyncio and uses a Windows-compatible DNS resolver; external
test connections remain blocked.

CI includes Ruff, formatting, type analysis for independent modules, offline tests,
native HA tests, hassfest and HACS validation. The pinned Python 3.13 harness
0.13.236 depends on HA 2025.4.4; the Python 3.14 leg follows the latest compatible
harness to reveal future HA changes. Matrix fail-fast is disabled so one failure
does not cancel the other version's results.

Editable installation is part of validation. `custom_components` must be a regular
package with real filesystem scan roots: a setuptools implicit namespace can add
an `__editable__...__path_hook__` entry that HA tries to enumerate as a directory.
`tests/test_packaging.py` exercises this discovery contract, and setuptools
namespace discovery is disabled for this package. HACS still installs the domain
folder normally; the development package marker is not needed in the release ZIP.

Optional live-source check, deliberately separate from routine CI:

```sh
python -m tools.verify_sources --period 2026-12
```

This discovers the official current ratebook, downloads and parses it, and prints
a complete breakdown with municipal/franchise values explicitly zero by default.
Pass `--municipality "Arlington Heights"` to verify automatic city lookup instead. It does not
modify HA, approve a candidate or publish a release. A live failure is diagnostic,
not a reason to rewrite an offline expected value from unverified data.

Before release, inspect changed source layouts and dated applicability, run all
checks, confirm the selected municipality's automatic lookup, and compare an actual installation
against the migration guide. Publish this repository under the documented GitHub
owner/name and tag a release for HACS use. Update manifest URLs if publishing
elsewhere. This implementation does not push, create a remote repository or make
changes to a connected HA installation.
