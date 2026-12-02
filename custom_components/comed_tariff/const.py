"""ComEd-specific identifiers; no rate defaults."""

DOMAIN = "comed_tariff"
SERVICE_CLASSES = ("single_family_electric_heat", "single_family_no_electric_heat")
RATE_UNIT = "USD/kWh"
PARSER_VERSION = "1.1.0"
STORAGE_VERSION = 1
DEFAULT_REFRESH_HOURS = 24
SOURCE_INDEX = (
    "https://eudapi.comed.com/content-api/api/content/products/other/pages"
    "?url=%2Fcurrent-rates-tariffs&environment=live"
)

MONEY_KEYS = (
    "distribution_base",
    "iedt_base",
    "dg_rebate",
    "transmission",
    "procurement",
    "hpea",
    "carbon_free",
    "environmental",
    "efficiency",
    "renewable_portfolio",
    "coal_solar",
    "zero_emission",
    "energy_transition",
    "state_tax",
    "municipal_tax",
    "franchise",
)
FACTOR_KEYS = (
    "distribution_uncollectible",
    "delivery_reconciliation",
    "deferred_tax",
    "total_plan",
    "revenue_balancing",
)
REQUIRED_KEYS = frozenset((*MONEY_KEYS, *FACTOR_KEYS))
OPTIONAL_KEYS = frozenset({"franchise_factor"})
ALL_KEYS = REQUIRED_KEYS | OPTIONAL_KEYS
PRICE_KEYS = (
    "grid_adder",
    "hpea",
    "carbon_free",
    "distribution",
    "transmission",
    "supply_adjustments",
    "delivery_adjustments",
    "taxes",
)
