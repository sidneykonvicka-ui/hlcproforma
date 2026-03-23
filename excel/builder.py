"""Excel workbook builder using openpyxl."""
import os
from datetime import date
from typing import List

from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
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

navy_fill = PatternFill("solid", fgColor=NAVY)
gray_fill = PatternFill("solid", fgColor=GRAY)
white_fill = PatternFill("solid", fgColor=WHITE)
green_fill = PatternFill("solid", fgColor=GREEN_BG)

FMT_CURRENCY = '$#,##0'
FMT_PCT = '0.0%'
FMT_NUMBER = '#,##0'
FMT_DATE = 'YYYY-MM-DD'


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

    # Going-in cap
    going_in_cap = yr1.noi / pp if pp else 0

    loan = inputs["loan_amount"]
    rate = inputs["interest_rate"]
    amort = inputs["amortization"]
    mp = monthly_payment(loan, rate, amort)
    ds = annual_debt_service(loan, rate, amort)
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

    # ---- Section: Acquisition ----
    r += 1
    _section_header(ws, r, "ACQUISITION SUMMARY")
    r += 1

    acq_rows = [
        ("Purchase Price", pp, FMT_CURRENCY),
        (f"Price / {size_label}", price_per, FMT_CURRENCY),
        ("Going-in Cap Rate", going_in_cap, FMT_PCT),
        (f"Size ({size_label})", size_val, FMT_NUMBER),
        ("Year Built", inputs.get("year_built", ""), None),
    ]
    r = _data_rows(ws, r, acq_rows)

    # ---- Section: Year 1 Operating ----
    r += 1
    _section_header(ws, r, "YEAR 1 OPERATING PERFORMANCE")
    r += 1

    op_rows = [
        ("Gross Potential Rent", yr1.gpr, FMT_CURRENCY),
        ("Vacancy Loss", yr1.vacancy_loss, FMT_CURRENCY),
        ("Effective Gross Income (EGI)", yr1.egi, FMT_CURRENCY),
        ("Operating Expenses", yr1.opex, FMT_CURRENCY),
        ("Net Operating Income (NOI)", yr1.noi, FMT_CURRENCY),
    ]
    r = _data_rows(ws, r, op_rows)

    # ---- Section: Loan Terms ----
    r += 1
    _section_header(ws, r, "LOAN TERMS")
    r += 1

    loan_rows = [
        ("Loan Amount", loan, FMT_CURRENCY),
        ("LTV", ltv, FMT_PCT),
        ("Interest Rate", rate, FMT_PCT),
        ("Amortization", f"{amort} years", None),
        ("Loan Term", f"{inputs['loan_term']} years", None),
        ("Monthly Payment", mp, FMT_CURRENCY),
        ("Annual Debt Service", ds, FMT_CURRENCY),
    ]
    r = _data_rows(ws, r, loan_rows)

    # ---- Section: Returns ----
    r += 1
    _section_header(ws, r, "YEAR 1 RETURNS")
    r += 1

    ret_rows = [
        ("Equity Invested", equity, FMT_CURRENCY),
        ("Year 1 Cash Flow After Debt Service", yr1.cash_flow, FMT_CURRENCY),
        ("Cash-on-Cash Return", coc, FMT_PCT),
        ("DSCR", round(dscr, 2), "0.00"),
    ]
    r = _data_rows(ws, r, ret_rows)

    _auto_fit(ws)
    ws.column_dimensions["A"].width = 36
    ws.column_dimensions["B"].width = 18


def _section_header(ws, row, title):
    ws.merge_cells(f"A{row}:D{row}")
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
# Tab 2 — 5-Year Hold
# ---------------------------------------------------------------------------

def _build_hold(ws, inputs: dict, asset_class: str, years: List[YearResult], returns: ReturnsSummary):
    ws.sheet_view.showGridLines = False
    hold = len(years)

    # Column headers: Year 0, Year 1 … Year N
    col_headers = ["", "Year 0"] + [f"Year {y}" for y in range(1, hold + 1)]

    r = 1
    ws.merge_cells(f"A{r}:{get_column_letter(len(col_headers))}{r}")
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

    row_defs = [
        ("Gross Potential Rent", [None] + [y.gpr for y in years], FMT_CURRENCY),
        ("Vacancy Loss", [None] + [y.vacancy_loss for y in years], FMT_CURRENCY),
        ("Effective Gross Income", [None] + [y.egi for y in years], FMT_CURRENCY),
        ("Operating Expenses", [None] + [y.opex for y in years], FMT_CURRENCY),
        ("Net Operating Income", [None] + [y.noi for y in years], FMT_CURRENCY),
        ("Debt Service", [None] + [y.debt_service for y in years], FMT_CURRENCY),
        ("Cash Flow", [-equity] + [y.cash_flow for y in years], FMT_CURRENCY),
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
    _section_header(ws, r, "YEAR 5 EXIT")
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
    _section_header(ws, r, "RETURNS SUMMARY")
    r += 1

    summary_rows = [
        ("Equity Invested", returns.equity_invested, FMT_CURRENCY),
        ("Levered IRR", returns.irr, FMT_PCT),
        ("Equity Multiple", returns.equity_multiple, "0.00x"),
        ("Total Cash Flow (Yrs 1-5)", returns.total_cash_flow, FMT_CURRENCY),
        ("Net Sale Proceeds", returns.net_sale_proceeds, FMT_CURRENCY),
        ("Total Return", returns.total_return, FMT_CURRENCY),
    ]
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
    for ci in range(2, len(col_headers) + 1):
        ws.column_dimensions[get_column_letter(ci)].width = 16


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def build_workbook(inputs: dict, asset_class: str, years: List[YearResult], returns: ReturnsSummary, output_dir: str = "outputs") -> str:
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Quick Snapshot"
    ws2 = wb.create_sheet("5-Year Hold")

    _build_snapshot(ws1, inputs, asset_class, years, returns)
    _build_hold(ws2, inputs, asset_class, years, returns)

    os.makedirs(output_dir, exist_ok=True)
    safe_name = inputs.get("property_name", "Property").replace(" ", "_").replace("/", "-")
    today = date.today().strftime("%Y-%m-%d")
    filename = f"{safe_name}_ProForma_{today}.xlsx"
    filepath = os.path.join(output_dir, filename)
    wb.save(filepath)
    return os.path.abspath(filepath)
