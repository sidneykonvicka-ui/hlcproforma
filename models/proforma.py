"""Pro forma financial calculations: NOI, cash flows, IRR, equity multiple."""
import math
import numpy_financial as npf
from dataclasses import dataclass, field
from typing import List


# ---------------------------------------------------------------------------
# Mortgage helpers
# ---------------------------------------------------------------------------

def monthly_payment(loan_amount: float, annual_rate: float, amortization_years: int) -> float:
    """Standard amortizing monthly payment."""
    r = annual_rate / 12
    n = amortization_years * 12
    if r == 0:
        return loan_amount / n
    return loan_amount * r * (1 + r) ** n / ((1 + r) ** n - 1)


def annual_debt_service(loan_amount: float, annual_rate: float, amortization_years: int) -> float:
    return monthly_payment(loan_amount, annual_rate, amortization_years) * 12


def remaining_balance(loan_amount: float, annual_rate: float, amortization_years: int, years_elapsed: int) -> float:
    """Remaining principal after years_elapsed years of payments."""
    r = annual_rate / 12
    n = amortization_years * 12
    k = years_elapsed * 12
    if r == 0:
        return loan_amount * (1 - k / n)
    return loan_amount * ((1 + r) ** n - (1 + r) ** k) / ((1 + r) ** n - 1)


# ---------------------------------------------------------------------------
# Gross potential rent helpers
# ---------------------------------------------------------------------------

def multifamily_gpr(inputs: dict) -> float:
    """Annual gross potential rent for multifamily."""
    total = 0.0
    for unit in inputs.get("unit_mix", []):
        total += unit["count"] * unit["rent"] * 12
    return total


def sf_gpr(inputs: dict) -> float:
    """Annual gross potential rent for industrial / NNN (rate * SF)."""
    return inputs["lease_rate"] * inputs["rentable_sf"]


# ---------------------------------------------------------------------------
# Per-year projection
# ---------------------------------------------------------------------------

@dataclass
class YearResult:
    year: int
    gpr: float
    vacancy_loss: float
    egi: float
    opex: float
    noi: float
    debt_service: float
    cash_flow: float
    cumulative_cash_flow: float = 0.0


def project_years(inputs: dict, asset_class: str, hold_years: int = 5) -> List[YearResult]:
    gpr_base = _base_gpr(inputs, asset_class)
    vacancy_rate = inputs.get("vacancy_rate", 0.0)
    opex_ratio = inputs.get("opex_ratio", 0.0)
    rent_growth = inputs.get("rent_growth", 0.0)
    ds = annual_debt_service(
        inputs["loan_amount"], inputs["interest_rate"], inputs["amortization"]
    )

    results = []
    cumulative = 0.0
    for yr in range(1, hold_years + 1):
        gpr = gpr_base * (1 + rent_growth) ** (yr - 1)
        vacancy_loss = gpr * vacancy_rate
        egi = gpr - vacancy_loss
        opex = egi * opex_ratio
        noi = egi - opex
        cf = noi - ds
        cumulative += cf
        results.append(YearResult(
            year=yr,
            gpr=gpr,
            vacancy_loss=vacancy_loss,
            egi=egi,
            opex=opex,
            noi=noi,
            debt_service=ds,
            cash_flow=cf,
            cumulative_cash_flow=cumulative,
        ))
    return results


def _base_gpr(inputs: dict, asset_class: str) -> float:
    if asset_class == "multifamily":
        return multifamily_gpr(inputs)
    return sf_gpr(inputs)


# ---------------------------------------------------------------------------
# Size/count helper
# ---------------------------------------------------------------------------

def property_size(inputs: dict, asset_class: str):
    """Returns (size_label, size_value) — units for MF, SF otherwise."""
    if asset_class == "multifamily":
        return "Units", inputs.get("num_units", 1)
    return "SF", inputs.get("rentable_sf", 1)


# ---------------------------------------------------------------------------
# Returns summary
# ---------------------------------------------------------------------------

@dataclass
class ReturnsSummary:
    equity_invested: float
    irr: float               # decimal
    equity_multiple: float
    total_cash_flow: float
    exit_value: float
    loan_payoff: float
    net_sale_proceeds: float
    total_return: float


def compute_returns(inputs: dict, years: List[YearResult], asset_class: str) -> ReturnsSummary:
    hold_years = len(years)

    # Equity invested at Year 0
    acq_costs = inputs["purchase_price"] * inputs.get("acquisition_costs_pct", 0.015)
    equity_invested = (inputs["purchase_price"] - inputs["loan_amount"]) + acq_costs

    # Exit value: NOI Year (hold+1) / exit cap
    last_noi = years[-1].noi
    rent_growth = inputs.get("rent_growth", 0.0)
    opex_ratio = inputs.get("opex_ratio", 0.0)
    vacancy_rate = inputs.get("vacancy_rate", 0.0)

    # Year 6 NOI
    gpr_base = _base_gpr(inputs, asset_class)
    gpr_y6 = gpr_base * (1 + rent_growth) ** hold_years
    egi_y6 = gpr_y6 * (1 - vacancy_rate)
    noi_y6 = egi_y6 * (1 - opex_ratio)

    exit_cap = inputs["exit_cap_rate"]
    exit_value = noi_y6 / exit_cap if exit_cap > 0 else 0.0

    loan_payoff = remaining_balance(
        inputs["loan_amount"], inputs["interest_rate"],
        inputs["amortization"], hold_years
    )
    net_sale_proceeds = exit_value - loan_payoff

    # IRR cash flows: [-equity, cf1, cf2, ..., cf(n-1), cf_n + net_sale]
    cash_flows = [-equity_invested]
    for i, yr in enumerate(years):
        if i < len(years) - 1:
            cash_flows.append(yr.cash_flow)
        else:
            cash_flows.append(yr.cash_flow + net_sale_proceeds)

    irr_val = npf.irr(cash_flows)
    total_cf = sum(yr.cash_flow for yr in years)
    total_return = total_cf + net_sale_proceeds
    equity_multiple = (equity_invested + total_return) / equity_invested if equity_invested > 0 else 0.0

    return ReturnsSummary(
        equity_invested=equity_invested,
        irr=irr_val,
        equity_multiple=equity_multiple,
        total_cash_flow=total_cf,
        exit_value=exit_value,
        loan_payoff=loan_payoff,
        net_sale_proceeds=net_sale_proceeds,
        total_return=total_return,
    )
