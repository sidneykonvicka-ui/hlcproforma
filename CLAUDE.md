# HLC Pro Forma — Project Context

## Overview
A local Python CLI tool that generates formatted Excel pro formas for commercial real estate deals.

## Stack
- Python 3.10+
- openpyxl — Excel generation
- numpy-financial — IRR calculation
- No frontend, no database, no web server

## File Structure
```
hlcproforma/
├── main.py                  # CLI entry point; asset class selector
├── inputs/
│   ├── multifamily.py       # Multifamily input schema + CLI/JSON collection
│   ├── industrial.py        # Industrial input schema + CLI/JSON collection
│   └── nnn.py               # NNN Retail input schema + CLI/JSON collection
├── models/
│   └── proforma.py          # NOI, cash flow, IRR, equity multiple calculations
├── excel/
│   └── builder.py           # openpyxl Excel workbook generation (2 tabs)
├── outputs/                 # Generated .xlsx files land here
├── requirements.txt
└── CLAUDE.md
```

## Usage

### Interactive (CLI prompts)
```bash
python main.py
```

### JSON input file (skips prompts)
```bash
python main.py --json path/to/inputs.json --asset-class multifamily
```

### Flags
| Flag | Short | Description |
|------|-------|-------------|
| `--json FILE` | `-j` | Path to JSON input file |
| `--asset-class` | `-a` | `multifamily`, `industrial`, or `nnn` |
| `--output-dir DIR` | `-o` | Output directory (default: `./outputs`) |

## Asset Classes & Key Defaults
| Field | Multifamily | Industrial | NNN Retail |
|-------|-------------|------------|------------|
| Vacancy | 7% | 5% | 0% |
| OpEx ratio | 40% of EGI | 15% of EGI | 5% of EGI |
| Rent growth | 3% | 2.5% | user-specified |
| Acquisition costs | 1.5% of PP | 1.5% of PP | 1.5% of PP |

## Excel Output
- **Tab 1 — Quick Snapshot**: Single-page summary (acquisition, Year 1 ops, loan terms, returns)
- **Tab 2 — 5-Year Hold**: Year-by-year cash flows + exit analysis + returns summary box
- Font: Calibri 11
- Header rows: Navy (#1B2A4A) fill, white bold text
- Alternating row shading: white / #F5F7FA
- Returns summary: green (#E8F5E9) fill

## JSON Input Format Examples

### Multifamily
```json
{
  "property_name": "Maple Grove Apartments",
  "address": "123 Main St, Austin TX 78701",
  "purchase_price": 5000000,
  "year_built": 2005,
  "num_units": 48,
  "unit_mix": [
    {"count": 24, "bed": "1", "rent": 1100},
    {"count": 16, "bed": "2", "rent": 1450},
    {"count": 8,  "bed": "3", "rent": 1800}
  ],
  "vacancy_rate": 0.07,
  "opex_ratio": 0.40,
  "rent_growth": 0.03,
  "exit_cap_rate": 0.055,
  "loan_amount": 3500000,
  "interest_rate": 0.065,
  "amortization": 30,
  "loan_term": 10,
  "acquisition_costs_pct": 0.015
}
```

### Industrial
```json
{
  "property_name": "Southpark Distribution Center",
  "address": "500 Industrial Blvd, Dallas TX 75201",
  "purchase_price": 8500000,
  "year_built": 2012,
  "rentable_sf": 75000,
  "lease_rate": 6.50,
  "tenant_name": "XYZ Logistics",
  "lease_expiration": "2030-06",
  "vacancy_rate": 0.05,
  "opex_ratio": 0.15,
  "rent_growth": 0.025,
  "exit_cap_rate": 0.06,
  "loan_amount": 5950000,
  "interest_rate": 0.0625,
  "amortization": 25,
  "loan_term": 10,
  "acquisition_costs_pct": 0.015
}
```

### NNN Retail
```json
{
  "property_name": "Dollar General — Pflugerville",
  "address": "789 Commerce Dr, Pflugerville TX 78660",
  "purchase_price": 2100000,
  "year_built": 2019,
  "rentable_sf": 9100,
  "lease_rate": 14.50,
  "tenant_name": "Dollar General",
  "credit_rating": "Investment Grade",
  "lease_term_remaining": 12,
  "rent_bump_type": "flat",
  "rent_growth": 0.10,
  "vacancy_rate": 0.0,
  "opex_ratio": 0.05,
  "exit_cap_rate": 0.065,
  "loan_amount": 1575000,
  "interest_rate": 0.0675,
  "amortization": 25,
  "loan_term": 10,
  "acquisition_costs_pct": 0.015
}
```

## Development Notes
- All financial math lives in `models/proforma.py`; keep Excel logic separate in `excel/builder.py`
- IRR uses `numpy_financial.irr()` on equity cash flows: `[-equity, cf1, ..., cf_n + net_sale_proceeds]`
- Exit value = NOI Year 6 / exit cap rate
- Loan payoff uses standard amortization formula at month `hold_years * 12`

## Agent Instructions
- This is a Python CLI pro forma tool for CRE underwriting
- Asset classes: multifamily, industrial, NNN retail
- Stack: Python, openpyxl, numpy-financial
- Output goes to `./outputs/`
- **Always preserve existing Excel formatting rules when modifying `excel/builder.py`** — do not change colors, fonts, fill patterns, number formats, or column width logic unless explicitly asked
