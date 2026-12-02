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

Windows needs a local TCP socketpair where HA's Linux-oriented test harness expects
AF_UNIX. The test conftest permits that local pair and uses a Windows-compatible
DNS resolver; production integration code is unchanged and external test connections
remain blocked. Python 3.12 can run an older compatibility harness (0.13.205,
HA 2025.1.4); the CI matrix validates supported HA with Python 3.13/3.14.

CI includes Ruff, formatting, type analysis for independent modules, offline tests,
native HA tests, hassfest and HACS validation. The pinned Python 3.13 harness
0.13.236 depends on HA 2025.4.4; the Python 3.14 leg follows the latest compatible
harness to reveal future HA changes. Workflow files being present does not mean
GitHub-hosted hassfest/HACS validation has already run.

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
