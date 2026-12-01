"""Development helper to inspect relevant tariff sheets."""

import re
from pathlib import Path

s = Path("tmp/research/ratebook.txt").read_text(encoding="utf-8")
pages = {int(p.splitlines()[0]): p for p in re.split(r"(?m)^PAGE ", s)[1:]}
for i in (59, 60, 403, 786, 787, 789, 795, 817, 820, 821, 822, 826):
    print(pages[i])
