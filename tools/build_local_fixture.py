"""Development helper: retain two cities' rows with original table headers."""

import json
import re
from pathlib import Path

from custom_components.comed_tariff.municipal import (
    LOCAL_PERCENT_SHEETS,
    LOCAL_TAX_SHEETS,
    ordinary_sheet_id,
)
from custom_components.comed_tariff.parser import sheet_id

source = Path("tmp/research/ratebook.txt").read_text(encoding="utf-8")
pages = []
for page in re.split(r"(?m)^PAGE \d+\n", source)[1:]:
    if (
        ordinary_sheet_id(page) not in LOCAL_TAX_SHEETS | {"249.1"}
        and sheet_id(page) not in LOCAL_PERCENT_SHEETS
    ):
        continue
    kept = []
    for line in page.splitlines():
        row = re.match(r"\s*\*?\s*([A-Za-z][A-Za-z .’'\-]+?)\s{2,}(?=\(?-?\d+\.)", line)
        if row and row[1].strip().casefold() not in {"chicago", "arlington heights"}:
            continue
        kept.append(line)
    pages.append("\n".join(kept))
original = json.loads(Path("tests/fixtures/official_2026_10.json").read_text(encoding="utf-8"))
original["pages"] = pages
Path("tests/fixtures/local_charges_2026.json").write_text(
    json.dumps(original, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print(len(pages), "local-charge table excerpts")
