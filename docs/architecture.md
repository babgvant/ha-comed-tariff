# Architecture

`source.py` discovers the current ratebook from ComEd's public CMS page, then
downloads it through the HA-managed aiohttp session. Official HTTPS hosts only,
redirects disabled, three attempts with 1/2-second backoff for transient errors,
15-second connection, 45-second socket-read and 90-second total request limits.
Index and PDF size limits are 2 and 25 MiB. ETags, Last-Modified and SHA-256 avoid
redundant extraction. Unchanged pages survive restart in HA Store.

`parser.py` uses pypdf (pure Python, one runtime dependency besides HA's aiohttp).
PDF text extraction and deterministic parsing run in an HA executor. It finds
sheet headers, titles, residential labels, units and billing periods. Scalar
sheets use labelled date blocks; tables associate column headers with rate columns.
Only whitespace artifacts are normalized. Carbon-free base plus reconciliation
must equal the printed total. Duplicate revisions, ambiguous rows/intervals,
unknown units, invalid numbers and missing required coefficients fail closed.
No page number is used to select a rate. No OCR/LLM or third-party tariff API.

`municipal.py` matches the configured city against complete official municipal-tax
and franchise table inventories. It retains source units, dates and attribution for
flat and percentage charges. Percentage-based franchise additions use the variable
distribution plus IEDT basis established by ordinary FCA sheet 251; fixed costs
remain excluded. Unknown cities and malformed/duplicate tables fail closed.

`engine.py` has no HA imports. Components retain original and normalized values,
individual applicability windows and attribution. A complete `Snapshot` selects
exactly one applicable value for every required coefficient. Negative HPEA/CFRA
are legitimate. No broad historical-delta rejection suppresses legitimate changes.
Decimal calculations preserve intermediate precision and round the final adder.
Distribution includes DG rebate; IEDT is included once in taxes.

`state.py` builds new JSON-safe transactions without mutating the prior dataset.
`storage.py` saves them through HA's atomic `Store.async_save`, version 1. The
coordinator publishes only after the transaction is durably saved. The payload
also has an explicit schema version; development schema 0's `last_good` is migrated,
unknown newer schemas fail without overwriting. HA Store envelope version changes
must receive an explicit migration in a future release.

`coordinator.py` serializes refresh and approval with one asyncio lock. It persists
active, historical and validated future datasets, cache metadata, attempt/success
timestamps and rejection/quarantine state. A failure preserves active components
and attribution. Stored future data can activate at the matching named billing
month even if the network then fails. A local midnight callback triggers a refresh;
daily polling and manual refresh use the same transaction path. Histories retain
up to 36 distinct revisions (which may cover fewer than 36 months), future data 24.
No entire PDFs are stored or exposed in states.

Setup presents heating type and optional ZIP code, followed by local-area confirmation.
`postal.py` reads a bundled GeoNames-derived Illinois ZIP/place directory in an HA
executor. No runtime geocoding API is used, and postal names are not treated as
legal municipal boundaries. Confirmed municipality remains the rate lookup key,
so existing entries and stored snapshots remain compatible. Grouped options isolate price
sensors, optional electricity-use data and expert controls. A monthly imported-kWh
sensor can select tax ranges automatically; changes use cached tables in the same
serialized calculation path without extra HTTP requests or false retrieval timestamps.
Source errors remain visible after a local recalculation. A settings fingerprint
prevents stored future snapshots from activating after incompatible household or
manual-rate changes. Legacy manual options are preserved on upgrade.

Native config/options flow, `DataUpdateCoordinator`, `CoordinatorEntity`, device
grouping, translations, stable entry-based unique IDs, diagnostics and Repairs
form the HA boundary. Unit prices use `USD/kWh` and measurement state class; no
monetary device class is applied to a unit price. Timestamp/date entities use
their native classes. Health entities stay available; tariff sensors need an
active snapshot, regardless of the latest source refresh result. Optional wholesale
prices observe existing HA state and have a 15-second local expiry timer: a stopped
feed expires within 15 seconds of its 180-second freshness limit. Direct reads of
the price property enforce the limit exactly. No wholesale network requests.

Last reported time, rather than last changed time, treats repeated equal prices
as updates. A producer republishing old underlying data as fresh defeats this
check; select a source whose reporting timestamp means a real fresh observation.
The integration does not infer undocumented source-specific timestamp attributes.

HA APIs reviewed: [config flow](https://developers.home-assistant.io/docs/config_entries_config_flow_handler/),
[coordinator](https://developers.home-assistant.io/docs/integration_fetching_data/),
[diagnostics](https://developers.home-assistant.io/docs/core/integration_diagnostics/),
[storage implementation](https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/storage.py),
and [sensor entities](https://developers.home-assistant.io/docs/core/entity/sensor/).
Minimum supported HA is 2025.3; CI also exercises the latest compatible test harness.
