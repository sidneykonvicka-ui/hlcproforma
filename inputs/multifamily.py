"""Multifamily input collection."""
import json


DEFAULTS = {
    "vacancy_rate": 0.07,
    "opex_ratio": 0.40,
    "rent_growth": 0.03,
    "acquisition_costs_pct": 0.015,
}


def _prompt(label, default=None, cast=str):
    suffix = f" [{default}]" if default is not None else ""
    raw = input(f"  {label}{suffix}: ").strip()
    if raw == "" and default is not None:
        return default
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
            # parse "10x1bd @ $950"
            left, right = line.split("@")
            count_bed = left.strip()          # "10x1bd"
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

    data["vacancy_rate"] = _prompt(
        "Vacancy rate", default=DEFAULTS["vacancy_rate"], cast=float
    )
    data["opex_ratio"] = _prompt(
        "OpEx ratio (% of EGI)", default=DEFAULTS["opex_ratio"], cast=float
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
    # apply defaults for any missing optional fields
    for key, val in DEFAULTS.items():
        data.setdefault(key, val)
    return data
