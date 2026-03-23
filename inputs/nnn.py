"""NNN Retail input collection."""
import json


DEFAULTS = {
    "vacancy_rate": 0.0,
    "opex_ratio": 0.05,
    "acquisition_costs_pct": 0.015,
}


def _prompt(label, default=None, cast=str):
    suffix = f" [{default}]" if default is not None else ""
    raw = input(f"  {label}{suffix}: ").strip()
    if raw == "" and default is not None:
        return default
    return cast(raw)


def collect_cli():
    print("\n--- NNN Retail Inputs ---")
    data = {}
    data["property_name"] = _prompt("Property name")
    data["address"] = _prompt("Address")
    data["purchase_price"] = _prompt("Purchase price ($)", cast=float)
    data["year_built"] = _prompt("Year built", cast=int)
    data["rentable_sf"] = _prompt("Rentable SF", cast=float)
    data["lease_rate"] = _prompt("Lease rate ($/SF/yr NNN)", cast=float)
    data["tenant_name"] = _prompt("Tenant name")
    data["credit_rating"] = _prompt(
        "Tenant credit rating (1=Investment Grade, 2=Non-IG)"
    )
    data["credit_rating"] = (
        "Investment Grade" if data["credit_rating"] == "1" else "Non-Investment Grade"
    )
    data["lease_term_remaining"] = _prompt("Lease term remaining (years)", cast=float)

    print("  Rent bumps — type 'flat' for flat % or 'cpi' for CPI-linked:")
    bump_type = input("  > ").strip().lower()
    if bump_type == "flat":
        data["rent_bump_type"] = "flat"
        data["rent_growth"] = _prompt("Flat annual rent bump (%)", cast=float)
    else:
        data["rent_bump_type"] = "cpi"
        data["rent_growth"] = _prompt(
            "CPI assumption (annual %)", default=0.03, cast=float
        )

    data["vacancy_rate"] = _prompt(
        "Vacancy assumption (0 during lease term)",
        default=DEFAULTS["vacancy_rate"],
        cast=float,
    )
    data["opex_ratio"] = _prompt(
        "OpEx ratio (% of EGI, mgmt fee only)",
        default=DEFAULTS["opex_ratio"],
        cast=float,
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
