"""Refresh the bundled Illinois ZIP/place directory from GeoNames (development only)."""

import hashlib
import json
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

SOURCE = "https://download.geonames.org/export/zip/US.zip"
with urlopen(
    Request(SOURCE, headers={"User-Agent": "ha-comed-tariff data update"}), timeout=60
) as response:
    original = response.read(10 * 1024 * 1024 + 1)
if len(original) > 10 * 1024 * 1024:
    raise ValueError("Postal source exceeds size limit")
codes: dict[str, set[str]] = {}
with ZipFile(BytesIO(original)) as archive:
    for line in archive.read("US.txt").decode("utf-8").splitlines():
        fields = line.split("\t")
        if len(fields) < 12:
            raise ValueError("GeoNames postal schema changed")
        if fields[0] == "US" and fields[4] == "IL":
            code, city = fields[1], fields[2].strip()
            if len(code) != 5 or not code.isascii() or not code.isdigit() or not city:
                raise ValueError("Invalid Illinois postal record")
            codes.setdefault(code, set()).add(city)
if len(codes) < 1000:
    raise ValueError("Incomplete Illinois directory")
data = {
    "schema_version": 1,
    "source": SOURCE,
    "source_sha256": hashlib.sha256(original).hexdigest(),
    "retrieved_at": datetime.now(UTC).isoformat(),
    "attribution": "GeoNames, https://www.geonames.org/",
    "license": "CC BY 4.0",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
    "changes": "Illinois records only; retain ZIP codes and postal place names; omit coordinates and other fields.",
    "codes": {code: sorted(places) for code, places in sorted(codes.items())},
}
output = (
    Path(__file__).resolve().parents[1] / "custom_components/comed_tariff/data/zip_codes_il.json"
)
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"{len(codes)} Illinois ZIP codes written to {output}")
