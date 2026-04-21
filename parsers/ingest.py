"""
parsers/ingest.py
─────────────────
Orchestrator for the FundLens parser layer.

Usage:
    # Parse ALL AMCs with data, write one CSV per AMC
    python parsers/ingest.py

    # Parse a specific AMC
    python parsers/ingest.py --amc bank_of_india_mutual_fund

    # Custom storage root and output directory
    python parsers/ingest.py --storage /path/to/storage --output /path/to/output

Output:
    parsed_output/
        bank_of_india_mutual_fund.csv
        bandhan_mutual_fund.csv
        canara_robeco_mutual_fund.csv
        ...
        all_amc_combined.csv  ← all AMCs combined

CSV columns:
    amc, fund_name, month, year, instrument_name, isin,
    industry, quantity, market_value_lacs, pct_to_nav
"""

import argparse
import importlib
import os
import sys
import time

# ── AMC registry ──────────────────────────────────────────────────────────────
# Only include AMCs that have actual data in storage (drivers implemented)
SUPPORTED_AMCS = [
    ("360_one_mutual_fund",                   "360 ONE Mutual Fund"),
    ("abakkus_mutual_fund",                   "Abakkus Mutual Fund"),
    ("aditya_birla_sun_life_mutual_fund",     "Aditya Birla Sun Life Mutual Fund"),
    ("bajaj_finserv_mutual_fund",             "Bajaj Finserv Mutual Fund"),
    ("bandhan_mutual_fund",                   "Bandhan Mutual Fund"),
    ("bank_of_india_mutual_fund",             "Bank of India Mutual Fund"),
    ("baroda_bnp_paribas_mutual_fund",        "Baroda BNP Paribas Mutual Fund"),
    ("canara_robeco_mutual_fund",             "Canara Robeco Mutual Fund"),
    ("capitalmind_mutual_fund",               "Capitalmind Mutual Fund"),
    ("dsp_mutual_fund",                       "DSP Mutual Fund"),
    ("edelweiss_mutual_fund",                 "Edelweiss Mutual Fund"),
    ("franklin_templeton_mutual_fund",        "Franklin Templeton Mutual Fund"),
    ("groww_mutual_fund",                     "Groww Mutual Fund"),
    ("iti_mutual_fund",                       "ITI Mutual Fund"),
]


def run(
    amc_filter:   str  = None,
    storage_root: str  = "storage",
    output_dir:   str  = "parsed_output",
    combined:     bool = True,
) -> dict:
    """
    Parse all (or selected) AMCs and save CSV files.

    Args:
        amc_filter:   If set, only parse this AMC slug.
        storage_root: Root folder for downloaded Excel files.
        output_dir:   Where to save CSV output.
        combined:     If True, also write all_amc_combined.csv.

    Returns:
        {amc_slug: record_count} summary dict.
    """
    os.makedirs(output_dir, exist_ok=True)

    combined_records = []
    summary          = {}

    for amc_slug, amc_label in SUPPORTED_AMCS:
        if amc_filter and amc_slug != amc_filter:
            continue

        print(f"\n{'='*60}")
        print(f"Parsing: {amc_label}")
        print(f"{'='*60}")

        # Dynamically load the AMC parser
        try:
            module = importlib.import_module(f"parsers.amc.{amc_slug}")
        except ImportError:
            print(f"  [skip] No parser module found for {amc_slug}")
            continue

        t0 = time.time()
        try:
            records = module.parse(storage_root=storage_root)
        except Exception as e:
            print(f"  [ERROR] {amc_slug}: {e}")
            records = []

        elapsed = time.time() - t0
        summary[amc_slug] = len(records)

        if records:
            # Per-AMC CSV
            out_path = os.path.join(output_dir, f"{amc_slug}.csv")
            from parsers.base_parser import init_csv, save_csv, CSV_COLUMNS
            init_csv(out_path)
            save_csv(records, out_path)
            print(f"  → Saved {len(records):,} records to {out_path}  ({elapsed:.1f}s)")

            if combined:
                combined_records.extend(records)
        else:
            print(f"  → No equity records found  ({elapsed:.1f}s)")

    # Combined CSV
    if combined and combined_records:
        from parsers.base_parser import init_csv, save_csv
        combined_path = os.path.join(output_dir, "all_amc_combined.csv")
        init_csv(combined_path)
        save_csv(combined_records, combined_path)
        print(f"\n{'='*60}")
        print(f"Combined: {len(combined_records):,} total records → {combined_path}")

    # Summary
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    total = 0
    for slug, count in summary.items():
        print(f"  {slug:<45} {count:>8,}")
        total += count
    print(f"  {'TOTAL':<45} {total:>8,}")

    return summary


def main():
    parser = argparse.ArgumentParser(
        description="FundLens Parser — extract equity holdings from AMC Excel files"
    )
    parser.add_argument(
        "--amc",
        default=None,
        help="Parse only this AMC slug (e.g. bank_of_india_mutual_fund). Default: all.",
    )
    parser.add_argument(
        "--storage",
        default="storage",
        help="Root folder for downloaded Excel files (default: storage/)",
    )
    parser.add_argument(
        "--output",
        default="parsed_output",
        help="Output directory for CSV files (default: parsed_output/)",
    )
    parser.add_argument(
        "--no-combined",
        action="store_true",
        help="Skip writing the all_amc_combined.csv file",
    )
    args = parser.parse_args()

    # Ensure parsers package is importable from project root
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    run(
        amc_filter=args.amc,
        storage_root=args.storage,
        output_dir=args.output,
        combined=not args.no_combined,
    )


if __name__ == "__main__":
    main()
