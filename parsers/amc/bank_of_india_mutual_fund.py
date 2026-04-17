"""
parsers/amc/bank_of_india_mutual_fund.py
────────────────────────────────────────
Parser for Bank of India Mutual Fund Excel files.

File formats encountered:
  • 2018–2021 .xls   — multi-sheet; NO Index sheet; sheet name = fund name
  • 2022      .xlsb  — multi-sheet; Index sheet (code → name); other sheets = fund data
  • 2022+     .xlsx  — same layout as xlsb

Storage structure:
    storage/bank_of_india_mutual_fund/{year}/bank_of_india_mutual_fund_{Month}_{Year}.{ext}

Type: A (multi-sheet per-AMC file)
"""

import os
from parsers import base_parser as bp


AMC_SLUG  = "bank_of_india_mutual_fund"
AMC_LABEL = "Bank of India Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    """
    Walk storage/bank_of_india_mutual_fund/{year}/ and parse each Excel file.

    Returns list of CSV record dicts.
    """
    amc_dir = os.path.join(storage_root, AMC_SLUG)
    if not os.path.isdir(amc_dir):
        print(f"[BOI] Storage dir not found: {amc_dir}")
        return []

    all_records = []
    file_count  = 0
    hold_count  = 0

    for year in sorted(os.listdir(amc_dir)):
        year_dir = os.path.join(amc_dir, year)
        if not os.path.isdir(year_dir) or not year.isdigit():
            continue

        for fname in sorted(os.listdir(year_dir)):
            ext = os.path.splitext(fname)[1].lower()
            if ext not in (".xlsx", ".xls", ".xlsb"):
                continue

            month, yr = bp.parse_storage_filename(fname)
            if not month or not yr:
                print(f"  [BOI] Unparseable filename: {fname}")
                continue

            fpath = os.path.join(year_dir, fname)
            records = _parse_file(fpath, month, yr)
            all_records.extend(records)
            file_count += 1
            hold_count += len(records)
            print(f"  [BOI] {month} {yr}: {len(records)} equity holdings")

    print(f"[BOI] Total: {file_count} files, {hold_count} holdings")
    return all_records


def _parse_file(path: str, month: str, year: str) -> list:
    """Parse one BOI monthly file → list of record dicts."""
    try:
        sheets = bp.load_sheets(path)
    except Exception as e:
        print(f"  [BOI] Load error {os.path.basename(path)}: {e}")
        return []

    # Build fund-code → fund-name mapping from Index sheet (if present)
    index_map = bp.build_index_map(sheets)

    records = []
    for sheet_name, rows in sheets.items():
        if sheet_name.lower() == "index":
            continue

        # Resolve fund name: Index sheet first, then row 0 of the sheet itself
        fund_name = index_map.get(sheet_name) or bp._fund_name_from_sheet(rows, sheet_name)

        # Layer-1 filter: skip pure debt / liquid funds
        if not bp.is_equity_fund(fund_name):
            continue

        header_idx, col_map = bp.find_header_row(rows)
        if header_idx is None:
            continue

        holdings = bp.extract_equity_holdings(rows, col_map, header_idx)
        for h in holdings:
            records.append({
                "amc":               AMC_LABEL,
                "fund_name":         fund_name,
                "month":             month,
                "year":              year,
                **h,
            })

    return records
