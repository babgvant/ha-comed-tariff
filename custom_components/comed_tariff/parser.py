"""Deterministic parsers for ComEd's identified tariff sheets.

Unsupported layouts fail closed. Page numbers are never rate selectors.
"""

from __future__ import annotations

import calendar
import re
from datetime import date
from io import BytesIO

from pypdf import PdfReader

from .engine import Component, ValidationError, normalize

NUM = r"\(?-?\d+\.\d+\)?"
DATE = re.compile(r"(" + "|".join(calendar.month_name[1:]) + r")\s+(\d{4})")
SHEETS = {
    "5": ("PJM SERVICES CHARGE", "transmission"),
    "6": ("MISCELLANEOUS PROCUREMENT", "procurement"),
    "7": ("HOURLY PURCHASED ELECTRICITY", "hpea"),
    "8": ("ENVIRONMENTAL COST RECOVERY", "environmental"),
    "9": ("DELIVERY RECONCILIATION", "delivery_reconciliation"),
    "18": ("REVENUE BALANCING", "revenue_balancing"),
    "20": ("UNCOLLECTIBLE COST FACTORS", "distribution_uncollectible"),
    "36": ("RENEWABLE ENERGY ADJUSTMENTS", "renewable_portfolio"),
    "36.1": ("CARBON-FREE RESOURCE", "carbon_free"),
    "37": ("ZERO EMISSION ADJUSTMENTS", "zero_emission"),
    "38": ("ENERGY EFFICIENCY ADJUSTMENTS", "efficiency"),
    "39": ("ENERGY TRANSITION ASSISTANCE", "energy_transition"),
    "56": ("REBATE ADJUSTMENTS", "dg_rebate"),
    "62": ("EXCESS DEFERRED INCOME TAX", "deferred_tax"),
    "63": ("COAL TO SOLAR", "coal_solar"),
    "64.1": ("DELIVERY SERVICE CHARGES", "distribution_base"),
    "65": ("TOTAL PLAN ADJUSTMENT", "total_plan"),
}


def sheet_id(text: str) -> str | None:
    header = "\n".join(text.splitlines()[:6])
    # Spaces inside a printed sheet identifier are PDF typesetting artifacts.
    m = re.search(r"(?:Original|Revised)\s+Informational\s+Sheet\s+No\.\s*([\d .]+)", header)
    return re.sub(r"\s", "", m[1]).rstrip(".") if m else None


def extract_pdf(data: bytes) -> list[str]:
    """Run in an executor. Decode only relevant pages with layout preservation."""
    if not data.startswith(b"%PDF-"):
        raise ValidationError("Response is not a PDF")
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted or len(reader.pages) > 1500:
            raise ValidationError("Encrypted/oversized ratebook")
        result = []
        from .municipal import local_page

        for page in reader.pages:
            plain = page.extract_text() or ""
            identifier = sheet_id(plain)
            # Tax sheet headers are sometimes spaced (26 0), so identify by title too.
            if (
                identifier in SHEETS
                or local_page(plain)
                or re.search(r"(?m)^\s*STATE TAX ADDITIONS\.", plain)
            ):
                result.append(page.extract_text(extraction_mode="layout"))
        if not result:
            raise ValidationError("No supported tariff sheets found")
        return result
    except ValidationError:
        raise
    except Exception as err:
        raise ValidationError("Malformed or unreadable PDF") from err


def dates(text: str) -> list[date]:
    return [date(int(m[2]), list(calendar.month_name).index(m[1]), 1) for m in DATE.finditer(text)]


def interval(text: str) -> tuple[date, date | None]:
    found = dates(text)
    if len(found) not in (1, 2):
        raise ValidationError(f"Ambiguous billing interval: {text.strip()[:160]}")
    start = found[0]
    end = (
        found[1]
        if len(found) == 2
        else (None if re.search(r"Beginning|beginning", text) else start)
    )
    if end and end < start:
        raise ValidationError("Reversed billing interval")
    return start, end


class SheetParser:
    def __init__(self, url: str, checksum: str, retrieved_at: str, service_class: str):
        self.url, self.checksum, self.retrieved_at = url, checksum, retrieved_at
        self.service_class = service_class

    def component(
        self,
        key: str,
        raw: str,
        units: str,
        window: tuple[date, date | None],
        identifier: str,
        text: str,
    ) -> Component:
        published = re.search(r"Filed with the Illinois Commerce Commission.*?\n([^\n]+)", text)
        effective = re.search(r"Date Effective:\s*([^\n]+)", text)
        return Component(
            key,
            normalize(raw, units),
            *window,
            self.url,
            identifier,
            raw,
            units,
            self.retrieved_at,
            self.checksum,
            published=published[1].strip() if published else None,
            filed_effective=effective[1].strip() if effective else None,
        )

    def parse(self, pages: list[str]) -> list[Component]:
        result: list[Component] = []
        seen: set[str] = set()
        for text in pages:
            identifier = sheet_id(text)
            if identifier not in SHEETS:
                if re.search(r"(?m)^\s*STATE TAX ADDITIONS\.", text):
                    result.extend(self.state_tax(text))
                continue
            if identifier in seen:
                raise ValidationError(f"Multiple revisions of informational sheet {identifier}")
            seen.add(identifier)
            title, key = SHEETS[identifier]
            if re.sub(r"\s", "", title) not in re.sub(r"\s", "", text):
                raise ValidationError(f"Sheet {identifier}: title changed")
            body = text.split("NOTES:")[0].split("NOTES :")[0]
            if identifier == "36.1":
                result.extend(self.carbon(body, text))
            elif identifier in ("18", "20", "56", "64.1"):
                result.extend(self.columns(identifier, body, text))
            else:
                result.extend(self.vertical(identifier, key, body, text))
        return result

    def vertical(self, identifier: str, key: str, body: str, text: str) -> list[Component]:
        """Sequential labelled billing intervals with scalar or residential-row values."""
        unit = "%" if identifier in ("9", "65") else "cents/kWh"
        token = "%" if unit == "%" else r"¢/kWh"
        if identifier == "62":
            # EDAF is explicitly a decimal factor, not a percentage.
            pattern = rf"(?m)^\s*({NUM})\s*$"
            unit = "factor"
        else:
            pattern = rf"(?P<raw>\(?-?\d+\.\d+(?:[ \t]+\d+)?\)?)[ \t]*{token}"
        result = []
        previous = 0
        current_window: tuple[date, date | None] | None = None
        for match in re.finditer(pattern, body):
            prefix = body[previous : match.start()]
            # Row-oriented sheets contain other customer groups with identical units.
            label = {
                "36": "All Retail Customers",
                "37": "All Other Residential Retail Customers",
                "38": "Residential",
            }.get(identifier)
            if found := dates(prefix):
                if len(found) not in (1, 2):
                    raise ValidationError(f"Ambiguous intervals on sheet {identifier}")
                current_window = interval(prefix)
            previous = match.end()
            if label and not re.search(
                r"(?m)^\s*" + re.escape(label) + r"\s*$",
                prefix.splitlines()[-1] if prefix.splitlines() else "",
            ):
                # Last line includes the customer label before the numeric rate.
                if label not in (prefix.splitlines()[-1] if prefix.splitlines() else ""):
                    continue
                if identifier == "38" and "Nonresidential" in prefix.splitlines()[-1]:
                    continue
            if current_window is None:
                raise ValidationError(f"Missing billing dates on sheet {identifier}")
            raw = re.sub(r"\s", "", match[1])
            result.append(self.component(key, raw, unit, current_window, identifier, text))
        if not result:
            raise ValidationError(f"No labelled rates on sheet {identifier}")
        return result

    def carbon(self, body: str, text: str) -> list[Component]:
        if body.count("¢/kWh") != 3:
            raise ValidationError("Carbon-free table units changed")
        result = []
        for line in body.splitlines():
            if not (m := DATE.search(line)):
                continue
            tokens = re.findall(NUM, line[m.end() :])
            if "TBD" in line or "Determined" in line:
                continue
            if len(tokens) != 3:
                raise ValidationError("Incomplete carbon-free row")
            values = [normalize(t, "cents/kWh") for t in tokens]
            if values[0] + values[1] != values[2]:
                raise ValidationError("Carbon-free reconciliation does not sum to total")
            period = dates(m[0])[0]
            result.append(
                self.component(
                    "carbon_free", tokens[2], "cents/kWh", (period, period), "36.1", text
                )
            )
        if not result:
            raise ValidationError("No completed carbon-free rows")
        return result

    def columns(self, identifier: str, body: str, text: str) -> list[Component]:
        if identifier == "20":
            label = "IDUFR"
            keys = [("distribution_uncollectible", label)]
            units = "factor"
        elif identifier == "56":
            keys = [("dg_rebate", "Residential Delivery Class")]
            units = "cents/kWh"
        elif identifier == "18":
            label = "Residential Single Family " + (
                "Without" if self.service_class.endswith("no_electric_heat") else "With Electric"
            )
            keys = [("revenue_balancing", label)]
            units = "%"
        else:
            label = "Residential Single Family " + (
                "Without" if self.service_class.endswith("no_electric_heat") else "With Electric"
            )
            # Restrict the DFC/IEDT rows to the selected classification block.
            sections = re.split(r"(?=Residential (?:Single|Multi) Family)", body)
            matching_sections = [s for s in sections if s.startswith(label)]
            if len(matching_sections) != 1:
                raise ValidationError("Missing/ambiguous residential classification")
            header = body[: body.index("Residential Single Family")]
            body = header + matching_sections[0]
            keys = [("distribution_base", "DFC ($/kWh)"), ("iedt_base", "IEDT ($/kWh)")]
            units = "USD/kWh"
        result = []
        for key, label in keys:
            rows = [line for line in body.splitlines() if line.strip().startswith(label)]
            if len(rows) != 1:
                raise ValidationError(f"Missing/ambiguous {label} row")
            row = rows[0]
            matches = list(re.finditer(r"\(?-?\d+\.\d+%?\)?", row))
            if len(matches) not in (2, 3):
                raise ValidationError(f"Unexpected column count: {identifier}")
            if units == "%" and any("%" not in m[0] for m in matches):
                raise ValidationError("Missing percentage unit")
            if units == "cents/kWh" and row.count("¢/kWh") != len(matches):
                raise ValidationError("DG rebate units changed")
            # Select each column's dates using the column centers, not page offsets.
            centers = [(m.start() + m.end()) // 2 for m in matches]
            boundaries = [max(len(label) + 2, centers[0] - (centers[1] - centers[0]) // 2)]
            boundaries += [(a + b) // 2 for a, b in zip(centers, centers[1:], strict=False)]
            boundaries.append(max(len(line) for line in body.splitlines()) + 1)
            header = body[: body.index(row)]
            for index, match in enumerate(matches):
                col = "\n".join(
                    line[boundaries[index] : boundaries[index + 1]] for line in header.splitlines()
                )
                window: tuple[date, date | None]
                if identifier == "64.1":
                    years = re.findall(r"\b20\d{2}\b", col)
                    if len(years) != 1:
                        raise ValidationError("Ambiguous delivery service year")
                    window = (date(int(years[0]), 1, 1), date(int(years[0]), 12, 1))
                else:
                    window = interval(col)
                result.append(
                    self.component(key, match[0].replace("%", ""), units, window, identifier, text)
                )
        return result

    def state_tax(self, text: str, tier: int = 0) -> list[Component]:
        rows = re.findall(
            r"for (?:the first|the next|all over)\s+[\d,]+\s+kWh used in a month\s+(\d+\.\d+)", text
        )
        if len(rows) != 10:
            raise ValidationError("State tax tier table changed")
        # No new date implied: this tax sheet has been effective since November 2021.
        if not re.search(r"Date Effective:\s*November\s+5,\s*2021", text):
            raise ValidationError("State tax effective date changed; review required")
        return [
            self.component(
                "state_tax", rows[tier], "cents/kWh", (date(2021, 12, 1), None), "TAX 258", text
            )
        ]


def parse_pages(
    pages: list[str],
    url: str,
    checksum: str,
    retrieved_at: str,
    service_class: str,
    tax_tier: int = 0,
) -> list[Component]:
    parser = SheetParser(url, checksum, retrieved_at, service_class)
    result = parser.parse(pages)
    if not 0 <= tax_tier <= 9:
        raise ValidationError("Tax tier must be A-J (0-9)")
    # Tax rates vary by tier; retain the source reference and selected raw rate.
    if tax_tier:
        result = [c for c in result if c.key != "state_tax"]
        for text in pages:
            if re.search(r"(?m)^\s*STATE TAX ADDITIONS\.", text):
                result.extend(parser.state_tax(text, tax_tier))
    return result
