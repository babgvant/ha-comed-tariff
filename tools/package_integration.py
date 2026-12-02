"""Build a manual-install/HACS release zip without workspace or fixture data."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
version = json.loads((root / "custom_components/comed_tariff/manifest.json").read_text())["version"]
output = root / f"dist/comed_tariff-{version}.zip"
output.parent.mkdir(exist_ok=True)
with ZipFile(output, "w", ZIP_DEFLATED) as archive:
    for file in sorted((root / "custom_components/comed_tariff").rglob("*")):
        if file.is_file() and "__pycache__" not in file.parts and file.suffix != ".pyc":
            archive.write(file, file.relative_to(root))
    archive.write(root / "LICENSE", "LICENSE")
print(output)
