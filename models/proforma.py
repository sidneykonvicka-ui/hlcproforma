"""Pro forma financial calculations: NOI, cash flows, IRR, equity multiple."""
import math
import numpy_financial as npf
from dataclasses import dataclass, field
from typing import List, Optional, Dict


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
    """Remaining principal after years_elapsed years of amortizing payments."""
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


def _base_gpr(inputs: dict, asset_class: str) -> float:
    if asset_class == "multifamily":
        return multifamily_gpr(inputs)
    return sf_gpr(inputs)


# ---------------------------------------------------------------------------
# Per-year projection
# ---------------------------------------------------------------------------

@dataclass
class YearResult:
    year: int
    gpr: float
    loss_to_lease: float
    other_income: float
    vacancy_loss: float
    egi: float
    opex: float
    noi: float
    capex_reserve: float
    ti_leasing_costs: float
    refi_proceeds: float
    debt_service: float
    cash_flow: float
    unlevered_cash_flow: float
    loan_balance: float
    cumulative_cash_flow: float = 0.0


def project_years(inputs: dict, asset_class: str, hold_years: int = 5) -> List[YearResult]:
    gpr_base = _base_gpr(inputs, asset_class)
    vacancy_rate = inputs.get("vacancy_rate", 0.0)
    opex_ratio = inputs.get("opex_ratio", 0.0)
    rent_growth = inputs.get("rent_growth", 0.0)

    # Loan state — mutates if refi occurs
    loan_state = {
        "amount": inputs["loan_amount"],
        "rate": inputs["interest_rate"],
        "amort": inputs["amortization"],
        "io_remaining": inputs.get("io_period", 0),
        "amort_years_elapsed": 0,
    }
    refi_year = inputs.get("refi_year")

    results = []
    cumulative = 0.0

    for yr in range(1, hold_years + 1):
        # ------------------------------------------------------------------
        # GPR — adjust base for industrial post-expiry
        # ------------------------------------------------------------------
        effective_base = gpr_base
        if asset_class == "industrial":
            expiry_yr = inputs.get("lease_expiry_hold_year")
            if expiry_yr and yr > expiry_yr:
                effective_base = gpr_base * inputs.get("post_expiry_new_rate_pct", 0.95)

        gpr = effective_base * (1 + rent_growth) ** (yr - 1)

        # ------------------------------------------------------------------
        # Loss to lease (MF only) — fades as leases roll to market over 3 yrs
        # ------------------------------------------------------------------
        if asset_class == "multifamily":
            ltl_pct = inputs.get("loss_to_lease_pct", 0.0)
            ltl_yr = ltl_pct * max(0.0, 1.0 - (yr - 1) / 3.0)
            loss_to_lease = gpr * ltl_yr
        else:
            loss_to_lease = 0.0

        # ------------------------------------------------------------------
        # Other income (MF only) — parking, laundry, pet fees
        # ------------------------------------------------------------------
        if asset_class == "multifamily":
            other_income = gpr * inputs.get("other_income_pct", 0.0)
        else:
            other_income = 0.0

        # ------------------------------------------------------------------
        # Vacancy loss — standard + extra (value-add reno or lease-up)
        # ------------------------------------------------------------------
        effective_gpr = gpr - loss_to_lease
        std_vacancy = effective_gpr * vacancy_rate

        extra_vacancy = 0.0
        if asset_class == "multifamily":
            va_units = inputs.get("value_add_units", 0)
            reno_yrs = inputs.get("renovation_timeline_years", 1)
            if va_units > 0 and yr <= reno_yrs:
                num_units = inputs.get("num_units", 1)
                avg_rent_annual = gpr_base / num_units if num_units > 0 else 0
                extra_vacancy = va_units * avg_rent_annual
        elif asset_class == "industrial":
            expiry_yr = inputs.get("lease_expiry_hold_year")
            if expiry_yr and yr == expiry_yr:
                downtime = inputs.get("post_expiry_downtime_months", 6)
                extra_vacancy = effective_gpr * (downtime / 12.0)

        vacancy_loss = std_vacancy + extra_vacancy

        # ------------------------------------------------------------------
        # Value-add income boost (MF) — post-renovation rent premium
        # ------------------------------------------------------------------
        if asset_class == "multifamily":
            va_units = inputs.get("value_add_units", 0)
            reno_yrs = inputs.get("renovation_timeline_years", 1)
            if va_units > 0 and yr > reno_yrs:
                other_income += va_units * inputs.get("value_add_rent_bump", 0.0) * 12

        # ------------------------------------------------------------------
        # EGI → NOI
        # ------------------------------------------------------------------
        egi = effective_gpr - vacancy_loss + other_income
        opex = egi * opex_ratio
        noi = egi - opex

        # ------------------------------------------------------------------
        # CapEx reserves
        # ------------------------------------------------------------------
        if asset_class == "multifamily":
            capex = inputs.get("capex_reserve_per_unit", 250) * inputs.get("num_units", 0)
        else:
            capex = inputs.get("capex_reserve_per_sf", 0.15) * inputs.get("rentable_sf", 0)

        # ------------------------------------------------------------------
        # TI / leasing commissions (industrial / NNN at renewal year)
        # ------------------------------------------------------------------
        ti_lc = 0.0
        renewal_yr = inputs.get("renewal_year")
        if renewal_yr and yr == renewal_yr and asset_class != "multifamily":
            ti_per_sf = inputs.get("ti_per_sf", 0.0)
            commission_pct = inputs.get("lease_commission_pct", 0.0)
            rsf = inputs.get("rentable_sf", 0)
            renewal_term = inputs.get("renewal_lease_term", 5)
            ti_lc = (ti_per_sf * rsf) + (commission_pct * inputs.get("lease_rate", 0) * rsf * renewal_term)

        # ------------------------------------------------------------------
        # Debt service (IO period aware)
        # ------------------------------------------------------------------
        if loan_state["io_remaining"] > 0:
            ds = loan_state["amount"] * loan_state["rate"]
            loan_state["io_remaining"] -= 1
            loan_balance_eoy = loan_state["amount"]
        else:
            ds = annual_debt_service(loan_state["amount"], loan_state["rate"], loan_state["amort"])
            loan_state["amort_years_elapsed"] += 1
            loan_balance_eoy = remaining_balance(
                loan_state["amount"], loan_state["rate"], loan_state["amort"],
                loan_state["amort_years_elapsed"],
            )

        # ------------------------------------------------------------------
        # Refinance (end-of-year event)
        # ------------------------------------------------------------------
        refi_proceeds = 0.0
        if refi_year and yr == refi_year:
            yr1_noi_est = gpr_base * (1 - vacancy_rate) * (1 - opex_ratio)
            going_in_cap = yr1_noi_est / inputs["purchase_price"] if inputs["purchase_price"] > 0 else 0.05
            refi_value = noi / going_in_cap if going_in_cap > 0 else inputs["purchase_price"]
            new_loan = refi_value * inputs.get("refi_ltv", 0.65)
            refi_proceeds = max(0.0, new_loan - loan_balance_eoy)
            loan_state = {
                "amount": new_loan,
                "rate": inputs.get("refi_rate", loan_state["rate"]),
                "amort": inputs.get("refi_amort", loan_state["amort"]),
                "io_remaining": inputs.get("refi_io_period", 0),
                "amort_years_elapsed": 0,
            }
            loan_balance_eoy = new_loan

        # ------------------------------------------------------------------
        # Cash flows
        # ------------------------------------------------------------------
        cf = noi - ds - capex - ti_lc + refi_proceeds
        unlevered_cf = noi - capex - ti_lc
        cumulative += cf

        results.append(YearResult(
            year=yr,
            gpr=gpr,
            loss_to_lease=loss_to_lease,
            other_income=other_income,
            vacancy_loss=vacancy_loss,
            egi=egi,
            opex=opex,
            noi=noi,
            capex_reserve=capex,
            ti_leasing_costs=ti_lc,
            refi_proceeds=refi_proceeds,
            debt_service=ds,
            cash_flow=cf,
            unlevered_cash_flow=unlevered_cf,
            loan_balance=loan_balance_eoy,
            cumulative_cash_flow=cumulative,
        ))

    return results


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
    irr: float
    unlevered_irr: float
    equity_multiple: float
    total_cash_flow: float
    exit_value: float
    loan_payoff: float
    net_sale_proceeds: float
    total_return: float
    break_even_occupancy: float
    lp_irr: Optional[float] = None
    gp_irr: Optional[float] = None


def compute_returns(inputs: dict, years: List[YearResult], asset_class: str) -> ReturnsSummary:
    hold_years = len(years)

    # Equity invested at Year 0 (includes reno cost for value-add)
    acq_costs = inputs["purchase_price"] * inputs.get("acquisition_costs_pct", 0.015)
    reno_cost = inputs.get("value_add_units", 0) * inputs.get("value_add_cost_per_unit", 0.0)
    equity_invested = (inputs["purchase_price"] - inputs["loan_amount"]) + acq_costs + reno_cost

    # Exit value: Year (hold+1) NOI / exit cap
    rent_growth = inputs.get("rent_growth", 0.0)
    opex_ratio = inputs.get("opex_ratio", 0.0)
    vacancy_rate = inputs.get("vacancy_rate", 0.0)
    gpr_base = _base_gpr(inputs, asset_class)
    gpr_y6 = gpr_base * (1 + rent_growth) ** hold_years
    egi_y6 = gpr_y6 * (1 - vacancy_rate)
    noi_y6 = egi_y6 * (1 - opex_ratio)

    exit_cap = inputs["exit_cap_rate"]
    exit_value = noi_y6 / exit_cap if exit_cap > 0 else 0.0

    # Loan payoff from last year's tracked balance
    loan_payoff = years[-1].loan_balance
    net_sale_proceeds = exit_value - loan_payoff

    # Levered IRR
    cash_flows = [-equity_invested]
    for i, yr in enumerate(years):
        if i < len(years) - 1:
            cash_flows.append(yr.cash_flow)
        else:
            cash_flows.append(yr.cash_flow + net_sale_proceeds)
    irr_val = npf.irr(cash_flows)

    # Unlevered IRR (no debt)
    total_cost = inputs["purchase_price"] + acq_costs + reno_cost
    unlevered_cfs = [-total_cost]
    for i, yr in enumerate(years):
        if i < len(years) - 1:
            unlevered_cfs.append(yr.unlevered_cash_flow)
        else:
            unlevered_cfs.append(yr.unlevered_cash_flow + exit_value)
    unlevered_irr = npf.irr(unlevered_cfs)

    total_cf = sum(yr.cash_flow for yr in years)
    total_return = total_cf + net_sale_proceeds
    equity_multiple = (equity_invested + total_return) / equity_invested if equity_invested > 0 else 0.0

    # Break-even occupancy (Year 1): occupancy where NOI = DS + CapEx
    yr1 = years[0]
    required_noi = yr1.debt_service + yr1.capex_reserve
    gpr_yr1 = yr1.gpr
    if gpr_yr1 > 0 and (1 - opex_ratio) > 0:
        # GPR * occ * (1 - opex_ratio) = required_noi  →  occ = required_noi / (GPR * (1-opex))
        break_even_occ = required_noi / (gpr_yr1 * (1 - opex_ratio))
    else:
        break_even_occ = 0.0

    # Preferred return / waterfall (optional)
    lp_irr, gp_irr = None, None
    if inputs.get("lp_equity_pct") and inputs.get("preferred_return"):
        lp_irr, gp_irr = _compute_waterfall(inputs, years, equity_invested, net_sale_proceeds)

    return ReturnsSummary(
        equity_invested=equity_invested,
        irr=float(irr_val) if irr_val is not None and not math.isnan(irr_val) else 0.0,
        unlevered_irr=float(unlevered_irr) if unlevered_irr is not None and not math.isnan(unlevered_irr) else 0.0,
        equity_multiple=equity_multiple,
        total_cash_flow=total_cf,
        exit_value=exit_value,
        loan_payoff=loan_payoff,
        net_sale_proceeds=net_sale_proceeds,
        total_return=total_return,
        break_even_occupancy=break_even_occ,
        lp_irr=lp_irr,
        gp_irr=gp_irr,
    )


def _compute_waterfall(inputs: dict, years: List[YearResult], equity_invested: float, net_sale_proceeds: float):
    """Simple preferred return waterfall: LP pref first, then LP/GP promote split."""
    pref = inputs.get("preferred_return", 0.08)
    lp_pct = inputs.get("lp_equity_pct", 0.90)
    gp_pct = 1.0 - lp_pct
    lp_promote = inputs.get("lp_promote_split", 0.70)
    gp_promote = 1.0 - lp_promote

    lp_equity = equity_invested * lp_pct
    gp_equity = equity_invested * gp_pct

    lp_cfs = [-lp_equity]
    gp_cfs = [-gp_equity]
    lp_pref_unpaid = 0.0

    for i, yr in enumerate(years):
        cf = yr.cash_flow + (net_sale_proceeds if i == len(years) - 1 else 0)

        lp_pref_due = lp_equity * pref
        lp_pref_unpaid += lp_pref_due

        if cf >= lp_pref_unpaid:
            above_pref = cf - lp_pref_unpaid
            lp_gets = lp_pref_unpaid + above_pref * lp_promote
            gp_gets = above_pref * gp_promote
            lp_pref_unpaid = 0.0
        elif cf > 0:
            lp_gets = min(cf, lp_pref_unpaid)
            gp_gets = max(0.0, cf - lp_gets)
            lp_pref_unpaid -= lp_gets
        else:
            lp_gets = cf * lp_pct
            gp_gets = cf * gp_pct

        lp_cfs.append(lp_gets)
        gp_cfs.append(gp_gets)

    lp_irr = npf.irr(lp_cfs)
    gp_irr = npf.irr(gp_cfs)
    return (
        float(lp_irr) if lp_irr is not None and not math.isnan(lp_irr) else None,
        float(gp_irr) if gp_irr is not None and not math.isnan(gp_irr) else None,
    )


# ---------------------------------------------------------------------------
# Sensitivity analysis
# ---------------------------------------------------------------------------

def sensitivity_table(inputs: dict, years: List[YearResult], asset_class: str) -> Dict:
    """
    5×5 IRR and equity multiple sensitivity grids.
    Rows = exit cap rate ± 100 bps in 25 bp steps.
    Cols = rent growth ± 100 bps in 50 bp steps.
    Returns dict with keys: cap_rates, rent_growths, irr_matrix, em_matrix.
    """
    base_cap = inputs["exit_cap_rate"]
    base_rg = inputs.get("rent_growth", 0.03)

    cap_rates = [round(base_cap + s, 4) for s in (-0.010, -0.005, 0.0, 0.005, 0.010)]
    rent_growths = [round(base_rg + s, 4) for s in (-0.010, -0.005, 0.0, 0.005, 0.010)]

    irr_matrix = []
    em_matrix = []

    for cap in cap_rates:
        irr_row = []
        em_row = []
        for rg in rent_growths:
            mod = dict(inputs)
            mod["exit_cap_rate"] = cap
            mod["rent_growth"] = rg
            mod_years = project_years(mod, asset_class, len(years))
            mod_returns = compute_returns(mod, mod_years, asset_class)
            irr_row.append(mod_returns.irr)
            em_row.append(mod_returns.equity_multiple)
        irr_matrix.append(irr_row)
        em_matrix.append(em_row)

    return {
        "cap_rates": cap_rates,
        "rent_growths": rent_growths,
        "irr_matrix": irr_matrix,
        "em_matrix": em_matrix,
        "base_cap": base_cap,
        "base_rg": base_rg,
    }
