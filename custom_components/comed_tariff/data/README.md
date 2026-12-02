# Illinois ZIP directory

`zip_codes_il.json` is derived from the [GeoNames postal code dataset](https://www.geonames.org/postal-codes/),
downloaded from [US.zip](https://download.geonames.org/export/zip/US.zip).
GeoNames licenses this data under [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
See the [publisher's format and license notes](https://download.geonames.org/export/zip/readme.txt).
The integration's MIT code license does not replace this data license.

Changes: retain Illinois ZIP codes and associated postal place names, deduplicate
them, and omit coordinates, county fields and other data. Source checksum and
retrieval timestamp are embedded in the JSON. `tools/update_zip_codes.py` refreshes
this derived directory during development; it is never run by Home Assistant.

Postal names identify suggested local areas, not legal municipal boundaries or
ComEd eligibility. The setup flow asks the user to confirm the applicable local
area or explicitly exclude local charges. Rates still come exclusively from ComEd.
ZIP lookup is local; it does not contact a geocoding API or transmit the ZIP code.
