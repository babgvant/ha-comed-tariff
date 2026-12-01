"""Development-only source inventory; never used by Home Assistant."""

import json
from pathlib import Path
from urllib.request import Request, urlopen

OUT = Path("tmp/research")
OUT.mkdir(parents=True, exist_ok=True)


def get(url):
    with urlopen(Request(url, headers={"User-Agent": "ha-comed-tariff research"}), timeout=60) as r:
        return r.read()


for repo in (
    "cbetz/ratebook",
    "cbetz/ratebook-homeassistant",
    "PastaPastaPasta/comed-hourly-dashboard",
):
    meta = json.loads(get(f"https://api.github.com/repos/{repo}"))
    tree = json.loads(
        get(f"https://api.github.com/repos/{repo}/git/trees/{meta['default_branch']}?recursive=1")
    )
    prefix = repo.split("/")[-1]
    (OUT / f"{prefix}-meta.json").write_text(json.dumps(meta, indent=2))
    (OUT / f"{prefix}-tree.json").write_text(json.dumps(tree, indent=2))
    paths = [
        x["path"]
        for x in tree["tree"]
        if x["type"] == "blob"
        and (
            x["path"].endswith(
                ("README.md", "LICENSE", "coordinator.py", "config_flow.py", "manifest.json")
            )
            or "comed" in x["path"].lower()
        )
    ]
    print(repo, meta["default_branch"], meta["license"], paths[:40])
    for path in paths[:30]:
        try:
            data = get(f"https://raw.githubusercontent.com/{repo}/{meta['default_branch']}/{path}")
            (OUT / f"{prefix}-{path.replace('/', '_')}").write_bytes(data)
        except Exception as err:
            print(path, err)

url = "https://www.comed.com/MyAccount/MyBillUsage/Pages/CurrentRatesTariffs.aspx"
(OUT / "rates.html").write_bytes(get(url))
url = "https://www.comed.com/cdn/assets/v3/assets/blt3ebb3fed6084be2a/blt86ebee5fe6ed02f8/6ad911e1630c34d7f475f5cd/2026_Ratebook.pdf"
(OUT / "ratebook.pdf").write_bytes(get(url))
print("Downloaded ratebook")
