# Fixture provenance

`official_2026_10.json` contains minimal layout-preserving tariff table text from
ComEd's October-filed 2026 ratebook, retrieved December 1, 2026. It covers October
and November monthly factors and independently effective longer-lived components.

`official_2026_11.json` contains the corresponding tables from the ratebook linked
by ComEd's public rates index on December 1, 2026, including December HPEA/CFRA.
The changed carbon-free title spacing is an actual layout variation, not a simulated
rate. November's unchanged rates are cross-checked across the two revisions.

Each JSON records the original source URL, retrieval timestamp and **original PDF**
SHA-256. The checksum is not a hash of the excerpt JSON. Long notes are omitted;
layout spaces are preserved because column/header alignment matters to extraction.
All rates are factual tariff data with source attribution; these excerpts do not
purport to relicense ComEd's documents under the integration's MIT code license.
No source PDFs or third-party implementation code are redistributed here.

`local_charges_2026.json` retains Chicago and Arlington Heights rows plus the original
headers, units and dates from TAX 259–266, FCA 249.1 and informational 10–17.
Other city rows are omitted to keep the fixture minimal. This exercises flat
maintenance fees and percentage-based franchise additions, with the same original
ratebook URL/checksum. It is a test excerpt, not a bundled production city catalog;
production reads the complete current official tables on every changed ratebook.

Additional malformed/ambiguous-layout tests mutate copies of these excerpts.
No ordinary tests download current rates. The November municipal/franchise
example is explicit test configuration, never a universal production default.
