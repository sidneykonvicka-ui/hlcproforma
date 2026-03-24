"""Excel workbook builder using openpyxl."""
import os
from datetime import date
from typing import List, Dict, Optional

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from models.proforma import (
    YearResult, ReturnsSummary,
    monthly_payment, annual_debt_service, property_size,
    _base_gpr, project_years,
)

# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------
NAVY = "1B2A4A"
WHITE = "FFFFFF"
GRAY = "F5F7FA"
GREEN_BG = "E8F5E9"
YELLOW_BG = "FFF9C4"

navy_fill = PatternFill("solid", fgColor=NAVY)
gray_fill = PatternFill("solid", fgColor=GRAY)
white_fill = PatternFill("solid", fgColor=WHITE)
green_fill = PatternFill("solid", fgColor=GREEN_BG)
yellow_fill = PatternFill("solid", fgColor=YELLOW_BG)

FMT_CURRENCY = '$#,##0'
FMT_PCT = '0.0%'
FMT_PCT2 = '0.00%'
FMT_NUMBER = '#,##0'
FMT_2X = '0.00"x"'


# ---------------------------------------------------------------------------
# Style helpers
# ---------------------------------------------------------------------------

def _hdr_font(bold=True, color=WHITE, size=11):
    return Font(name="Calibri", bold=bold, color=color, size=size)


def _body_font(bold=False, color="000000", size=11):
    return Font(name="Calibri", bold=bold, color=color, size=size)


def _set_cell(ws, row, col, value, number_format=None, fill=None,
              font=None, alignment=None, bold=False):
    cell = ws.cell(row=row, column=col, value=value)
    if font:
        cell.font = font
    else:
        cell.font = _body_font(bold=bold)
    if fill:
        cell.fill = fill
    if number_format:
        cell.number_format = number_format
    if alignment:
        cell.alignment = alignment
    return cell


def _row_fill(row_idx):
    """Alternating fill: odd=white, even=gray."""
    return white_fill if row_idx % 2 == 1 else gray_fill


def _auto_fit(ws, min_width=12, max_width=40):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            try:
                length = len(str(cell.value)) if cell.value is not None else 0
                max_len = max(max_len, length)
            except Exception:
                pass
        ws.column_dimensions[col_letter].width = min(max(max_len + 2, min_width), max_width)


def _section_header(ws, row, title, col_span=4):
    ws.merge_cells(f"A{row}:{get_column_letter(col_span)}{row}")
    cell = ws.cell(row=row, column=1, value=title)
    cell.font = _hdr_font()
    cell.fill = navy_fill
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[row].height = 18


def _data_rows(ws, start_row, rows):
    for i, row_def in enumerate(rows):
        label, value, fmt = row_def
        fill = _row_fill(i)
        _set_cell(ws, start_row + i, 1, label, fill=fill, bold=True)
        _set_cell(ws, start_row + i, 2, value, number_format=fmt, fill=fill)
    return start_row + len(rows)


# ---------------------------------------------------------------------------
# Tab 1 — Quick Snapshot
# ---------------------------------------------------------------------------

def _build_snapshot(ws, inputs: dict, asset_class: str, years: List[YearResult], returns: ReturnsSummary):
    ws.sheet_view.showGridLines = False
    today = date.today().strftime("%B %d, %Y")
    yr1 = years[0]

    size_label, size_val = property_size(inputs, asset_class)
    pp = inputs["purchase_price"]
    price_per = pp / size_val if size_val else 0
    going_in_cap = yr1.noi / pp if pp else 0

    loan = inputs["loan_amount"]
    rate = inputs["interest_rate"]
    amort = inputs["amortization"]
    mp = monthly_payment(loan, rate, amort)
    ds = yr1.debt_service
    ltv = loan / pp if pp else 0
    dscr = yr1.noi / ds if ds else 0

    equity = returns.equity_invested
    coc = yr1.cash_flow / equity if equity else 0

    # ---- Header block ----
    r = 1
    ws.merge_cells(f"A{r}:D{r}")
    hdr = ws.cell(row=r, column=1, value="COMMERCIAL REAL ESTATE PRO FORMA — QUICK SNAPSHOT")
    hdr.font = _hdr_font(size=13)
    hdr.fill = navy_fill
    hdr.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[r].height = 22

    r = 2
    meta = [
        ("Property", inputs.get("property_name", "")),
        ("Address", inputs.get("address", "")),
        ("Asset Class", asset_class.title()),
        ("Date", today),
    ]
    for i, (lbl, val) in enumerate(meta):
        fill = _row_fill(i)
        _set_cell(ws, r + i, 1, lbl, fill=fill, bold=True)
        _set_cell(ws, r + i, 2, val, fill=fill)
    r += len(meta)

    # ---- Acquisition ----
    r += 1
    _section_header(ws, r, "ACQUISITION SUMMARY")
    r += 1
    acq_rows = [
        ("Purchase Price", pp, FMT_CURRENCY),
        (f"Price / {size_label}", price_per, FMT_CURRENCY),
        ("Going-in Cap Rate", going_in_cap, FMT_PCT),
        (f"Size ({size_label})", size_val, FMT_NUMBER),
        ("Year Built", inputs.get("year_built", ""), None),
        ("Equity Invested", equity, FMT_CURRENCY),
    ]
    r = _data_rows(ws, r, acq_rows)

    # ---- Year 1 Operating ----
    r += 1
    _section_header(ws, r, "YEAR 1 OPERATING PERFORMANCE")
    r += 1
    op_rows = [
        ("Gross Potential Rent", yr1.gpr, FMT_CURRENCY),
    ]
    if yr1.loss_to_lease:
        op_rows.append(("  Loss to Lease", yr1.loss_to_lease, FMT_CURRENCY))
    if yr1.other_income:
        op_rows.append(("  Other Income", yr1.other_income, FMT_CURRENCY))
    op_rows += [
        ("Vacancy Loss", yr1.vacancy_loss, FMT_CURRENCY),
        ("Effective Gross Income (EGI)", yr1.egi, FMT_CURRENCY),
        ("Operating Expenses", yr1.opex, FMT_CURRENCY),
        ("Net Operating Income (NOI)", yr1.noi, FMT_CURRENCY),
        ("CapEx Reserve", yr1.capex_reserve, FMT_CURRENCY),
    ]
    r = _data_rows(ws, r, op_rows)

    # ---- Loan Terms ----
    r += 1
    _section_header(ws, r, "LOAN TERMS")
    r += 1
    io_period = inputs.get("io_period", 0)
    loan_rows = [
        ("Loan Amount", loan, FMT_CURRENCY),
        ("LTV", ltv, FMT_PCT),
        ("Interest Rate", rate, FMT_PCT),
        ("Amortization", f"{amort} years", None),
        ("Loan Term", f"{inputs['loan_term']} years", None),
    ]
    if io_period:
        loan_rows.append(("Interest-Only Period", f"{io_period} years", None))
    loan_rows += [
        ("Monthly Payment (P&I)", mp, FMT_CURRENCY),
        ("Annual Debt Service", ds, FMT_CURRENCY),
    ]
    r = _data_rows(ws, r, loan_rows)

    # ---- Year 1 Returns ----
    r += 1
    _section_header(ws, r, "YEAR 1 RETURNS")
    r += 1
    ret_rows = [
        ("Year 1 Cash Flow After Debt Service", yr1.cash_flow, FMT_CURRENCY),
        ("Cash-on-Cash Return", coc, FMT_PCT),
        ("DSCR", round(dscr, 2), "0.00x"),
        ("Break-Even Occupancy", returns.break_even_occupancy, FMT_PCT),
    ]
    r = _data_rows(ws, r, ret_rows)

    _auto_fit(ws)
    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 18


# ---------------------------------------------------------------------------
# Tab 2 — 5-Year Hold
# ---------------------------------------------------------------------------

def _build_hold(ws, inputs: dict, asset_class: str, years: List[YearResult], returns: ReturnsSummary):
    ws.sheet_view.showGridLines = False
    hold = len(years)

    col_headers = ["", "Year 0"] + [f"Year {y}" for y in range(1, hold + 1)]
    n_cols = len(col_headers)

    r = 1
    ws.merge_cells(f"A{r}:{get_column_letter(n_cols)}{r}")
    hdr = ws.cell(row=r, column=1, value="5-YEAR HOLD ANALYSIS")
    hdr.font = _hdr_font(size=13)
    hdr.fill = navy_fill
    hdr.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[r].height = 22

    r = 2
    for ci, ch in enumerate(col_headers, start=1):
        cell = ws.cell(row=r, column=ci, value=ch)
        cell.font = _hdr_font()
        cell.fill = navy_fill
        cell.alignment = Alignment(horizontal="center" if ci > 1 else "left", vertical="center")
    ws.row_dimensions[r].height = 16

    r = 3
    equity = returns.equity_invested

    # Build row definitions — conditionally include optional lines
    row_defs = [
        ("Gross Potential Rent", [None] + [y.gpr for y in years], FMT_CURRENCY),
    ]
    if any(y.loss_to_lease for y in years):
        row_defs.append(("  Loss to Lease", [None] + [y.loss_to_lease for y in years], FMT_CURRENCY))
    if any(y.other_income for y in years):
        row_defs.append(("  Other Income", [None] + [y.other_income for y in years], FMT_CURRENCY))
    row_defs += [
        ("Vacancy Loss", [None] + [y.vacancy_loss for y in years], FMT_CURRENCY),
        ("Effective Gross Income", [None] + [y.egi for y in years], FMT_CURRENCY),
        ("Operating Expenses", [None] + [y.opex for y in years], FMT_CURRENCY),
        ("Net Operating Income", [None] + [y.noi for y in years], FMT_CURRENCY),
        ("CapEx Reserve", [None] + [y.capex_reserve for y in years], FMT_CURRENCY),
    ]
    if any(y.ti_leasing_costs for y in years):
        row_defs.append(("TI / Leasing Costs", [None] + [y.ti_leasing_costs for y in years], FMT_CURRENCY))
    row_defs.append(("Debt Service", [None] + [y.debt_service for y in years], FMT_CURRENCY))
    if any(y.refi_proceeds for y in years):
        row_defs.append(("Refi Proceeds", [None] + [y.refi_proceeds for y in years], FMT_CURRENCY))
    row_defs += [
        ("Cash Flow", [-equity] + [y.cash_flow for y in years], FMT_CURRENCY),
        ("Unlevered Cash Flow", [None] + [y.unlevered_cash_flow for y in years], FMT_CURRENCY),
        ("Cumulative Cash Flow", [None] + [y.cumulative_cash_flow for y in years], FMT_CURRENCY),
    ]

    for i, (label, values, fmt) in enumerate(row_defs):
        fill = _row_fill(i)
        cell = ws.cell(row=r + i, column=1, value=label)
        cell.font = _body_font(bold=True)
        cell.fill = fill
        for ci, val in enumerate(values, start=2):
            _set_cell(ws, r + i, ci, val, number_format=fmt, fill=fill)

    r = r + len(row_defs) + 1

    # ---- Year 5 Exit ----
    _section_header(ws, r, "YEAR 5 EXIT", col_span=n_cols)
    r += 1
    exit_rows = [
        ("Exit Value (NOI Yr6 / Exit Cap)", returns.exit_value, FMT_CURRENCY),
        ("Exit Cap Rate", inputs["exit_cap_rate"], FMT_PCT),
        ("Loan Payoff", returns.loan_payoff, FMT_CURRENCY),
        ("Net Sale Proceeds", returns.net_sale_proceeds, FMT_CURRENCY),
    ]
    for i, (label, value, fmt) in enumerate(exit_rows):
        fill = _row_fill(i)
        _set_cell(ws, r + i, 1, label, fill=fill, bold=True)
        _set_cell(ws, r + i, 2, value, number_format=fmt, fill=fill)
    r += len(exit_rows) + 1

    # ---- Returns Summary Box ----
    _section_header(ws, r, "RETURNS SUMMARY", col_span=n_cols)
    r += 1
    summary_rows = [
        ("Equity Invested", returns.equity_invested, FMT_CURRENCY),
        ("Levered IRR", returns.irr, FMT_PCT2),
        ("Unlevered IRR", returns.unlevered_irr, FMT_PCT2),
        ("Equity Multiple", returns.equity_multiple, FMT_2X),
        ("Total Cash Flow (Yrs 1-5)", returns.total_cash_flow, FMT_CURRENCY),
        ("Net Sale Proceeds", returns.net_sale_proceeds, FMT_CURRENCY),
        ("Total Return", returns.total_return, FMT_CURRENCY),
        ("Break-Even Occupancy", returns.break_even_occupancy, FMT_PCT),
    ]
    if returns.lp_irr is not None:
        summary_rows.append(("LP IRR", returns.lp_irr, FMT_PCT2))
    if returns.gp_irr is not None:
        summary_rows.append(("GP IRR", returns.gp_irr, FMT_PCT2))

    for i, (label, value, fmt) in enumerate(summary_rows):
        lbl_cell = ws.cell(row=r + i, column=1, value=label)
        lbl_cell.fill = green_fill
        lbl_cell.font = _body_font(bold=True)
        val_cell = ws.cell(row=r + i, column=2, value=value)
        val_cell.fill = green_fill
        val_cell.font = _body_font(bold=True)
        if fmt:
            val_cell.number_format = fmt

    _auto_fit(ws)
    ws.column_dimensions["A"].width = 34
    for ci in range(2, n_cols + 1):
        ws.column_dimensions[get_column_letter(ci)].width = 16


# ---------------------------------------------------------------------------
# Tab 3 — Sensitivity Analysis
# ---------------------------------------------------------------------------

def _build_sensitivity(ws, inputs: dict, sens: dict):
    ws.sheet_view.showGridLines = False

    cap_rates = sens["cap_rates"]
    rent_growths = sens["rent_growths"]
    irr_matrix = sens["irr_matrix"]
    em_matrix = sens["em_matrix"]
    base_cap = sens["base_cap"]
    base_rg = sens["base_rg"]

    def _write_table(ws, start_row, title, matrix, fmt, col_offset=0):
        r = start_row
        # Table title
        end_col = get_column_letter(1 + col_offset + 1 + len(rent_growths))
        ws.merge_cells(f"{get_column_letter(1 + col_offset)}{r}:{end_col}{r}")
        cell = ws.cell(row=r, column=1 + col_offset, value=title)
        cell.font = _hdr_font(size=13)
        cell.fill = navy_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[r].height = 22
        r += 1

        # Corner label
        corner = ws.cell(row=r, column=1 + col_offset, value="Exit Cap \\ Rent Growth →")
        corner.font = _hdr_font(size=10)
        corner.fill = navy_fill
        corner.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[r].height = 28

        # Rent growth column headers
        for ci, rg in enumerate(rent_growths):
            cell = ws.cell(row=r, column=2 + col_offset + ci, value=rg)
            cell.font = _hdr_font()
            cell.fill = navy_fill
            cell.number_format = FMT_PCT
            cell.alignment = Alignment(horizontal="center", vertical="center")
        r += 1

        # Data rows
        for ri, cap in enumerate(cap_rates):
            # Row header (exit cap)
            hdr_cell = ws.cell(row=r + ri, column=1 + col_offset, value=cap)
            hdr_cell.font = _hdr_font()
            hdr_cell.fill = navy_fill
            hdr_cell.number_format = FMT_PCT
            hdr_cell.alignment = Alignment(horizontal="center", vertical="center")

            for ci, rg in enumerate(rent_growths):
                val = matrix[ri][ci]
                is_base = (abs(cap - base_cap) < 1e-6 and abs(rg - base_rg) < 1e-6)
                cell = ws.cell(row=r + ri, column=2 + col_offset + ci, value=val)
                cell.number_format = fmt
                cell.alignment = Alignment(horizontal="center")
                cell.fill = yellow_fill if is_base else (_row_fill(ri))
                cell.font = _body_font(bold=is_base)
        return r + len(cap_rates) + 2

    r = 1
    ws.merge_cells("A1:L1")
    main_hdr = ws.cell(row=1, column=1, value="SENSITIVITY ANALYSIS")
    main_hdr.font = _hdr_font(size=14)
    main_hdr.fill = navy_fill
    main_hdr.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 24
    r = 3

    # IRR table (left)
    r_after = _write_table(ws, r, "LEVERED IRR  ·  Exit Cap Rate (rows) × Rent Growth (cols)",
                           irr_matrix, FMT_PCT2, col_offset=0)

    # Equity Multiple table (below)
    _write_table(ws, r_after, "EQUITY MULTIPLE  ·  Exit Cap Rate (rows) × Rent Growth (cols)",
                 em_matrix, FMT_2X, col_offset=0)

    # Note
    note_row = r_after + len(cap_rates) + 5
    note = ws.cell(row=note_row, column=1,
                   value="★ Yellow cell = base case assumptions")
    note.font = _body_font(bold=True)
    note.fill = yellow_fill

    # Column widths
    ws.column_dimensions["A"].width = 20
    for ci in range(2, 2 + len(rent_growths)):
        ws.column_dimensions[get_column_letter(ci)].width = 14


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def build_workbook(
    inputs: dict,
    asset_class: str,
    years: List[YearResult],
    returns: ReturnsSummary,
    sensitivity: Optional[Dict] = None,
    output_dir: str = "outputs",
) -> str:
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Quick Snapshot"
    ws2 = wb.create_sheet("5-Year Hold")

    _build_snapshot(ws1, inputs, asset_class, years, returns)
    _build_hold(ws2, inputs, asset_class, years, returns)

    if sensitivity:
        ws3 = wb.create_sheet("Sensitivity")
        _build_sensitivity(ws3, inputs, sensitivity)

    os.makedirs(output_dir, exist_ok=True)
    safe_name = inputs.get("property_name", "Property").replace(" ", "_").replace("/", "-")
    today = date.today().strftime("%Y-%m-%d")
    filename = f"{safe_name}_ProForma_{today}.xlsx"
    filepath = os.path.join(output_dir, filename)
    wb.save(filepath)
    return os.path.abspath(filepath)
