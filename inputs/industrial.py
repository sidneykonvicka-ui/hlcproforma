"""Industrial input collection."""
import json


DEFAULTS = {
    "vacancy_rate": 0.05,
    "opex_ratio": 0.15,
    "rent_growth": 0.025,
    "acquisition_costs_pct": 0.015,
}


def _prompt(label, default=None, cast=str):
    suffix = f" [{default}]" if default is not None else ""
    raw = input(f"  {label}{suffix}: ").strip()
    if raw == "" and default is not None:
        return default
    return cast(raw)


def collect_cli():
    print("\n--- Industrial Inputs ---")
    data = {}
    data["property_name"] = _prompt("Property name")
    data["address"] = _prompt("Address")
    data["purchase_price"] = _prompt("Purchase price ($)", cast=float)
    data["year_built"] = _prompt("Year built", cast=int)
    data["rentable_sf"] = _prompt("Rentable SF", cast=float)
    data["lease_rate"] = _prompt("Lease rate ($/SF/yr NNN)", cast=float)
    data["tenant_name"] = _prompt("Tenant name")
    data["lease_expiration"] = _prompt("Lease expiration (e.g. 2031-12)")
    data["vacancy_rate"] = _prompt(
        "Vacancy assumption", default=DEFAULTS["vacancy_rate"], cast=float
    )
    data["opex_ratio"] = _prompt(
        "OpEx ratio (% of EGI, mgmt/insurance only)",
        default=DEFAULTS["opex_ratio"],
        cast=float,
    )
    data["rent_growth"] = _prompt(
        "Annual rent growth", default=DEFAULTS["rent_growth"], cast=float
    )
    data["exit_cap_rate"] = _prompt("Exit cap rate assumption", cast=float)

    print("\n--- Financing ---")
    data["loan_amount"] = _prompt("Loan amount ($)", cast=float)
    data["interest_rate"] = _prompt("Interest rate (decimal, e.g. 0.065)", cast=float)
    data["amortization"] = _prompt("Amortization period (years)", cast=int)
    data["loan_term"] = _prompt("Loan term (years)", cast=int)
    data["acquisition_costs_pct"] = _prompt(
        "Acquisition costs (% of purchase price)",
        default=DEFAULTS["acquisition_costs_pct"],
        cast=float,
    )
    return data


def collect_json(path):
    with open(path) as f:
        data = json.load(f)
    for key, val in DEFAULTS.items():
        data.setdefault(key, val)
    return data
