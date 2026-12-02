"""Look up a city in ComEd's official municipal-tax and franchise tables."""

from __future__ import annotations

import calendar
import re
from datetime import date

from .engine import Component, ValidationError
from .parser import NUM, SheetParser, interval, sheet_id

LOCAL_PERCENT_SHEETS = frozenset(str(n) for n in range(10, 18))
LOCAL_TAX_SHEETS = frozenset(str(n) for n in range(259, 267))


def ordinary_sheet_id(text: str) -> str | None:
    match = re.search(
        r"(?:Original|Revised)\s+Sheet\s+No\.\s*([\d. \t]+)", "\n".join(text.splitlines()[:6])
    )
    return re.sub(r"\s", "", match[1]).rstrip(".") if match else None


def local_page(text: str) -> bool:
    compact = "".join(text.split())
    return (
        "MUNICIPALANDSTATETAXADDITIONS" in compact
        or "FRANCHISECOSTPERCENTAGES" in compact
        or ordinary_sheet_id(text) == "249.1"
    )


def city_key(value: str) -> str:
    # Exact normalized names, never substring/fuzzy matching between nearby cities.
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _row(text: str, city: str) -> str | None:
    rows = []
    for line in text.splitlines():
        parts = re.split(r"\s{2,}", line.strip().lstrip("*").strip(), maxsplit=1)
        if len(parts) == 2 and city_key(parts[0]) == city_key(city):
            rows.append(line)
    if len(rows) > 1:
        raise ValidationError(f"Duplicate local-tax row for {city}")
    return rows[0] if rows else None


def _effective(text: str) -> date:
    match = re.search(r"Date Effective:\s*([A-Za-z ]+?)\s+(\d{1,2})\s*,\s*(20\s*\d\s*\d)", text)
    if not match:
        raise ValidationError("Local-tax sheet has no effective date")
    names = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
    name = match[1].replace(" ", "").lower()
    if name not in names:
        raise ValidationError("Unrecognized local-tax effective month")
    # Billing estimates use month labels; do not activate a future filing early.
    return date(int(re.sub(r"\s", "", match[3])), names[name], 1)


def local_components(
    pages: list[str],
    city: str,
    tier: int,
    period: date,
    url: str,
    checksum: str,
    retrieved_at: str,
    service_class: str,
) -> list[Component]:
    """Absence means zero only with a complete official table inventory.

    A malformed selected row must never turn into an inferred zero charge.
    Both a flat maintenance fee and a percentage may coexist during transitions.
    """
    if not city_key(city) or not 0 <= tier <= 9:
        raise ValidationError("Enter a city or village name")
    tax_pages: dict[str, str] = {}
    percent_pages: dict[str, str] = {}
    for page in pages:
        ordinary = ordinary_sheet_id(page)
        informational = sheet_id(page)
        target = (
            tax_pages
            if ordinary in LOCAL_TAX_SHEETS
            else percent_pages
            if informational in LOCAL_PERCENT_SHEETS
            else None
        )
        identifier = ordinary if ordinary in LOCAL_TAX_SHEETS else informational
        if target is not None and identifier is not None:
            if identifier in target:
                raise ValidationError("Duplicate local-charge sheet revision")
            target[identifier] = page
    flat_pages = [p for p in pages if ordinary_sheet_id(p) == "249.1"]
    if (
        not LOCAL_TAX_SHEETS <= tax_pages.keys()
        or not LOCAL_PERCENT_SHEETS <= percent_pages.keys()
        or len(flat_pages) != 1
    ):
        raise ValidationError("Local charge tables are incomplete; refresh the official ratebook")
    parser = SheetParser(url, checksum, retrieved_at, service_class)
    result = []
    found_city = False
    for key, tables in (("municipal_tax", tax_pages), ("franchise", {"249.1": flat_pages[0]})):
        matched = [
            (identifier, text, row)
            for identifier, text in tables.items()
            if (row := _row(text, city))
        ]
        if len(matched) > 1:
            raise ValidationError(f"Ambiguous {key} for {city}")
        if matched:
            found_city = True
            identifier, text, row = matched[0]
            if "¢/kWh" not in text and "¢/kWh" not in "".join(text.split()):
                raise ValidationError("Local charge units changed")
            tokens = re.findall(NUM, row)
            if len(tokens) != 10:
                raise ValidationError(f"Local charge table changed for {city}")
            start = _effective(text)
            if start > period:
                raise ValidationError(f"Local charges for {city} are future dated")
            result.append(
                parser.component(
                    key, tokens[tier], "cents/kWh", (start, None), f"{identifier}: {city}", text
                )
            )
        else:
            # Explicitly attributed absence from a complete tariff table, not a missing coefficient.
            result.append(
                parser.component(
                    key,
                    "0",
                    "USD/kWh",
                    (period, period),
                    f"{'TAX 259-266' if key == 'municipal_tax' else 'FCA 249.1'}: {city} not listed",
                    "",
                )
            )
    percent_rows = [
        (identifier, text, row)
        for identifier, text in percent_pages.items()
        if (row := _row(text, city))
    ]
    if len(percent_rows) > 1:
        raise ValidationError(f"Ambiguous franchise percentage for {city}")
    if percent_rows:
        found_city = True
        identifier, text, row = percent_rows[0]
        matches = list(re.finditer(r"\(?-?\d+\.\d+%\)?", row))
        if len(matches) != 2:
            raise ValidationError(f"Franchise percentage table changed for {city}")
        header = text[: text.index(row)]
        centers = [(m.start() + m.end()) // 2 for m in matches]
        split = sum(centers) // 2
        for index, match in enumerate(matches):
            col = "\n".join(
                line[max(0, centers[0] - (centers[1] - centers[0]) // 2) : split]
                if index == 0
                else line[split:]
                for line in header.splitlines()
            )
            window = interval(col)
            if window[0] <= period and (window[1] is None or period <= window[1]):
                result.append(
                    parser.component(
                        "franchise_factor",
                        match[0].replace("%", ""),
                        "%",
                        window,
                        f"{identifier}: {city}",
                        text,
                    )
                )
        if not any(c.key == "franchise_factor" for c in result):
            raise ValidationError(f"No current franchise percentage for {city}")
    if not found_city:
        raise ValidationError(
            f'City or village "{city}" was not found in ComEd’s local charge tables. Check the spelling in Home settings or leave the city blank to exclude local charges.'
        )
    return result
