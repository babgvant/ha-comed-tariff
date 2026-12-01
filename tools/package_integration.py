"""Build a manual-install/HACS release zip without workspace or fixture data."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
output = root / "dist/comed_tariff-0.1.0.zip"
output.parent.mkdir(exist_ok=True)
with ZipFile(output, "w", ZIP_DEFLATED) as archive:
    for file in sorted((root / "custom_components/comed_tariff").rglob("*")):
        if file.is_file() and "__pycache__" not in file.parts and file.suffix != ".pyc":
            archive.write(file, file.relative_to(root))
    archive.write(root / "LICENSE", "LICENSE")
print(output)
