"""NNN Retail input collection."""
import json


DEFAULTS = {
    "vacancy_rate": 0.0,
    "opex_ratio": 0.05,
    "acquisition_costs_pct": 0.015,
    "capex_reserve_per_sf": 0.05,
    "io_period": 0,
    "ti_per_sf": 0.0,
    "lease_commission_pct": 0.0,
    "renewal_lease_term": 10,
}


def _prompt(label, default=None, cast=str):
    suffix = f" [{default}]" if default is not None else ""
    raw = input(f"  {label}{suffix}: ").strip()
    if raw == "" and default is not None:
        return default
    return cast(raw)


def _prompt_optional(label, cast=float):
    raw = input(f"  {label} (press Enter to skip): ").strip()
    if raw == "":
        return None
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
    data["credit_rating"] = _prompt("Tenant credit rating (1=Investment Grade, 2=Non-IG)")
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
        data["rent_growth"] = _prompt("CPI assumption (annual %)", default=0.03, cast=float)

    data["vacancy_rate"] = _prompt(
        "Vacancy assumption (0 during lease term)", default=DEFAULTS["vacancy_rate"], cast=float
    )
    data["opex_ratio"] = _prompt(
        "OpEx ratio (% of EGI, mgmt fee only)", default=DEFAULTS["opex_ratio"], cast=float
    )
    data["exit_cap_rate"] = _prompt("Exit cap rate assumption", cast=float)

    print("\n--- CapEx & Reserves ---")
    data["capex_reserve_per_sf"] = _prompt(
        "CapEx reserve ($/SF/year)", default=DEFAULTS["capex_reserve_per_sf"], cast=float
    )

    print("\n--- Lease Renewal Costs (press Enter to skip if not applicable) ---")
    renewal_year = _prompt_optional("Lease renewal hold year (e.g. 5 if lease renews in Year 5)", cast=int)
    if renewal_year:
        data["renewal_year"] = renewal_year
        data["ti_per_sf"] = _prompt("TI allowance ($/SF)", default=DEFAULTS["ti_per_sf"], cast=float)
        data["lease_commission_pct"] = _prompt(
            "Leasing commission (% of total lease value)", default=DEFAULTS["lease_commission_pct"], cast=float
        )
        data["renewal_lease_term"] = _prompt(
            "Renewal lease term (years, for commission calc)", default=DEFAULTS["renewal_lease_term"], cast=int
        )
    else:
        data["ti_per_sf"] = 0.0
        data["lease_commission_pct"] = 0.0
        data["renewal_lease_term"] = DEFAULTS["renewal_lease_term"]

    print("\n--- Financing ---")
    data["loan_amount"] = _prompt("Loan amount ($)", cast=float)
    data["interest_rate"] = _prompt("Interest rate (decimal, e.g. 0.065)", cast=float)
    data["amortization"] = _prompt("Amortization period (years)", cast=int)
    data["loan_term"] = _prompt("Loan term (years)", cast=int)
    data["io_period"] = _prompt(
        "Interest-only period (years)", default=DEFAULTS["io_period"], cast=int
    )
    data["acquisition_costs_pct"] = _prompt(
        "Acquisition costs (% of purchase price)", default=DEFAULTS["acquisition_costs_pct"], cast=float
    )

    print("\n--- Refinance Scenario (press Enter to skip) ---")
    refi_year = _prompt_optional("Refi year (e.g. 3 for Year 3 cash-out)", cast=int)
    if refi_year:
        data["refi_year"] = refi_year
        data["refi_ltv"] = _prompt("Refi LTV", default=0.65, cast=float)
        data["refi_rate"] = _prompt("Refi interest rate", default=data["interest_rate"], cast=float)
        data["refi_amort"] = _prompt("Refi amortization (years)", default=data["amortization"], cast=int)

    print("\n--- Equity Waterfall (press Enter to skip) ---")
    lp_pct = _prompt_optional("LP equity % (e.g. 0.90 for 90/10 split)", cast=float)
    if lp_pct:
        data["lp_equity_pct"] = lp_pct
        data["preferred_return"] = _prompt("Preferred return (e.g. 0.08)", default=0.08, cast=float)
        data["lp_promote_split"] = _prompt(
            "LP share above pref (e.g. 0.70 for 70/30 promote)", default=0.70, cast=float
        )

    return data


def collect_json(path):
    with open(path) as f:
        data = json.load(f)
    for key, val in DEFAULTS.items():
        data.setdefault(key, val)
    return data
