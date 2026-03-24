#!/usr/bin/env python3
"""HLC Pro Forma — CLI entry point."""

import argparse
import sys
import json
import os


def _select_asset_class():
    print("\nHLC Pro Forma Generator")
    print("=" * 40)
    print("Asset class?")
    print("  (1) Multifamily")
    print("  (2) Industrial")
    print("  (3) NNN Retail")
    choice = input("Select [1/2/3]: ").strip()
    mapping = {"1": "multifamily", "2": "industrial", "3": "nnn"}
    if choice not in mapping:
        print("Invalid selection. Exiting.")
        sys.exit(1)
    return mapping[choice]


def _load_inputs(asset_class: str, json_path: str | None):
    if asset_class == "multifamily":
        from inputs.multifamily import collect_cli, collect_json
    elif asset_class == "industrial":
        from inputs.industrial import collect_cli, collect_json
    else:
        from inputs.nnn import collect_cli, collect_json

    if json_path:
        print(f"\nLoading inputs from {json_path} ...")
        return collect_json(json_path)
    return collect_cli()


def main():
    parser = argparse.ArgumentParser(
        description="HLC Pro Forma — Commercial Real Estate Underwriting Tool"
    )
    parser.add_argument(
        "--json", "-j",
        metavar="FILE",
        help="Path to JSON input file (skips interactive prompts)",
    )
    parser.add_argument(
        "--asset-class", "-a",
        choices=["multifamily", "industrial", "nnn"],
        help="Asset class (skips the menu prompt)",
    )
    parser.add_argument(
        "--output-dir", "-o",
        default="outputs",
        help="Directory to save the Excel file (default: ./outputs)",
    )
    args = parser.parse_args()

    # Determine asset class
    asset_class = args.asset_class or _select_asset_class()

    # Collect inputs
    inputs = _load_inputs(asset_class, args.json)

    # Run calculations
    print("\nRunning calculations ...")
    from models.proforma import project_years, compute_returns, sensitivity_table
    years = project_years(inputs, asset_class, hold_years=5)
    returns = compute_returns(inputs, years, asset_class)
    sens = sensitivity_table(inputs, years, asset_class)

    # Build Excel
    print("Building Excel workbook ...")
    from excel.builder import build_workbook
    filepath = build_workbook(inputs, asset_class, years, returns, sensitivity=sens, output_dir=args.output_dir)

    print(f"\n✓ Pro forma saved to:\n  {filepath}\n")


if __name__ == "__main__":
    main()
