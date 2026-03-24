"""Multifamily input collection."""
import json


DEFAULTS = {
    "vacancy_rate": 0.07,
    "opex_ratio": 0.40,
    "rent_growth": 0.03,
    "acquisition_costs_pct": 0.015,
    "capex_reserve_per_unit": 250,
    "other_income_pct": 0.05,
    "loss_to_lease_pct": 0.0,
    "value_add_units": 0,
    "value_add_rent_bump": 0.0,
    "value_add_cost_per_unit": 0.0,
    "renovation_timeline_years": 1,
    "io_period": 0,
}


def _prompt(label, default=None, cast=str):
    suffix = f" [{default}]" if default is not None else ""
    raw = input(f"  {label}{suffix}: ").strip()
    if raw == "" and default is not None:
        return default
    return cast(raw)


def _prompt_optional(label, cast=float):
    """Returns None if user enters blank with no default."""
    raw = input(f"  {label} (press Enter to skip): ").strip()
    if raw == "":
        return None
    return cast(raw)


def collect_cli():
    print("\n--- Multifamily Inputs ---")
    data = {}
    data["property_name"] = _prompt("Property name")
    data["address"] = _prompt("Address")
    data["purchase_price"] = _prompt("Purchase price ($)", cast=float)
    data["year_built"] = _prompt("Year built", cast=int)
    data["num_units"] = _prompt("Number of units", cast=int)

    print("  Unit mix — enter each unit type (blank line to finish):")
    print("    Format: <count>x<bed>bd @ $<rent>  e.g.  10x1bd @ $950")
    unit_mix = []
    while True:
        line = input("    > ").strip()
        if not line:
            break
        try:
            left, right = line.split("@")
            count_bed = left.strip()
            rent_str = right.strip().lstrip("$")
            count, bed_part = count_bed.split("x")
            bed = bed_part.replace("bd", "").strip()
            unit_mix.append({
                "count": int(count),
                "bed": bed,
                "rent": float(rent_str.replace(",", "")),
            })
        except Exception:
            print("    Could not parse that line — skipping.")
    data["unit_mix"] = unit_mix

    data["vacancy_rate"] = _prompt("Vacancy rate", default=DEFAULTS["vacancy_rate"], cast=float)
    data["opex_ratio"] = _prompt("OpEx ratio (% of EGI)", default=DEFAULTS["opex_ratio"], cast=float)
    data["rent_growth"] = _prompt("Annual rent growth", default=DEFAULTS["rent_growth"], cast=float)
    data["loss_to_lease_pct"] = _prompt(
        "Loss to lease (% of GPR, in-place vs market)", default=DEFAULTS["loss_to_lease_pct"], cast=float
    )
    data["other_income_pct"] = _prompt(
        "Other income (parking/laundry/fees, % of GPR)", default=DEFAULTS["other_income_pct"], cast=float
    )
    data["exit_cap_rate"] = _prompt("Exit cap rate assumption", cast=float)

    print("\n--- CapEx & Reserves ---")
    data["capex_reserve_per_unit"] = _prompt(
        "CapEx reserve ($/unit/year)", default=DEFAULTS["capex_reserve_per_unit"], cast=float
    )

    print("\n--- Value-Add (press Enter to skip if stabilized) ---")
    data["value_add_units"] = _prompt("Units to renovate", default=DEFAULTS["value_add_units"], cast=int)
    if data["value_add_units"] > 0:
        data["value_add_rent_bump"] = _prompt("Rent bump per unit/month after reno ($)", cast=float)
        data["value_add_cost_per_unit"] = _prompt("Renovation cost per unit ($)", cast=float)
        data["renovation_timeline_years"] = _prompt(
            "Renovation timeline (years)", default=DEFAULTS["renovation_timeline_years"], cast=int
        )
    else:
        data["value_add_rent_bump"] = 0.0
        data["value_add_cost_per_unit"] = 0.0
        data["renovation_timeline_years"] = 1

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
