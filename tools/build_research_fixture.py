"""Create minimal offline source extracts from the locally researched ratebook."""

import hashlib
import json
import re
from pathlib import Path

from custom_components.comed_tariff.parser import SHEETS, sheet_id

source = Path("tmp/research/ratebook.txt").read_text(encoding="utf-8")
pages = []
for page in re.split(r"(?m)^PAGE \d+\n", source)[1:]:
    if sheet_id(page) in SHEETS or ("RIDER TAX" in page and "1st Revised Sheet No. 258" in page):
        # Preserve original layout for deterministic column tests, omit long notes.
        footer = re.search(r"Date Effective:\s*([^\n]+)", page)
        body = page.split("NOTES:")[0]
        if "STATE TAX ADDITIONS." in body:
            body = body.split("MUNICIPAL TAX ADDITIONS.")[0]
        pages.append(body.rstrip() + "\n" + (footer[0] if footer else "") + "\n")
data = {
    "source_url": "https://www.comed.com/cdn/assets/v3/assets/blt3ebb3fed6084be2a/blt86ebee5fe6ed02f8/6ad911e1630c34d7f475f5cd/2026_Ratebook.pdf",
    "checksum": hashlib.sha256(Path("tmp/research/ratebook.pdf").read_bytes()).hexdigest(),
    "retrieved_at": "2026-12-01T16:00:00+00:00",
    "pages": pages,
}
out = Path("tests/fixtures/official_2026_10.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print(len(pages), out)
