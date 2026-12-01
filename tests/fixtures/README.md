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

Additional malformed/ambiguous-layout tests mutate copies of these excerpts.
No ordinary tests download current rates. The November Evanston municipal/franchise
example is explicit test configuration, never a universal production default.
