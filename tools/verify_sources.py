"""Optional live-source verification; no HA configuration or activation changes.

Run from repo root: python -m tools.verify_sources [--period YYYY-MM]
"""

import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

import aiohttp

from custom_components.comed_tariff.engine import (
    ValidationError,
    apply_overrides,
    calculate,
    make_snapshot,
    month,
)
from custom_components.comed_tariff.municipal import local_components
from custom_components.comed_tariff.parser import extract_pdf, parse_pages
from custom_components.comed_tariff.source import SourceClient


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--period", default=datetime.now().strftime("%Y-%m"))
    parser.add_argument("--service-class", default="single_family_electric_heat")
    parser.add_argument("--save-extracts", type=Path)
    parser.add_argument("--municipality", default="")
    args = parser.parse_args()
    async with aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(resolver=aiohttp.ThreadedResolver())
    ) as session:
        document, _ = await SourceClient(session).ratebook({})
    pages = await asyncio.to_thread(extract_pdf, document.body)
    now = datetime.now(UTC).isoformat()
    period = month(args.period)
    if args.save_extracts:
        args.save_extracts.parent.mkdir(parents=True, exist_ok=True)
        args.save_extracts.write_text(
            json.dumps(
                {
                    "source_url": document.url,
                    "checksum": document.metadata["checksum"],
                    "retrieved_at": now,
                    "pages": pages,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    components = parse_pages(
        pages, document.url, document.metadata["checksum"], now, args.service_class
    )
    # Explicitly no municipal tax/franchise charge for this source verification.
    if args.municipality:
        components += local_components(
            pages,
            args.municipality,
            0,
            period,
            document.url,
            document.metadata["checksum"],
            now,
            args.service_class,
        )
    else:
        components = apply_overrides(
            components, {"municipal_tax": "0", "franchise": "0"}, period, now
        )
    snapshot = make_snapshot(period, args.service_class, components)
    print(
        json.dumps(
            {
                "period": args.period,
                "url": document.url,
                "checksum": document.metadata["checksum"],
                "breakdown": {k: str(v) for k, v in calculate(snapshot).items()},
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except ValidationError as err:
        raise SystemExit(f"LIVE VERIFICATION REJECTED: {err}") from err
