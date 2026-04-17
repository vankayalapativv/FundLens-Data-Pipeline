"""
parsers/amc/edelweiss_mutual_fund.py
─────────────────────────────────────
Parser for Edelweiss Mutual Fund Excel files.

Storage structure:
    storage/edelweiss_mutual_fund/{year}/edelweiss_mutual_fund_{Month}_{Year}.xlsx

File layout (Type A — multi-sheet with Index):
    Sheet 0  "Index"  — rows: (fund_code, fund_name, ...)
    Sheets 1..N       — per-fund data sheets, keyed by fund_code

Each fund sheet:
    Row 0  → "PORTFOLIO STATEMENT OF EDELWEISS {FUND NAME} AS ON {DATE}"
    Row 1  → description (open-ended equity scheme, ...)
    Row 2  → empty
    Row 3  → header: Name of the Instrument, ISIN, Rating/Industry, Qty, Value, %, YTM
    Row 4  → empty
    Row 5  → "Equity & Equity related"
    Row 6  → "(a)Listed / Awaiting listing..."
    Row 7+ → holding rows
"""

import os
from parsers import base_parser as bp


AMC_SLUG  = "edelweiss_mutual_fund"
AMC_LABEL = "Edelweiss Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    amc_dir = os.path.join(storage_root, AMC_SLUG)
    if not os.path.isdir(amc_dir):
        print(f"[Edelweiss] Storage dir not found: {amc_dir}")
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
                print(f"  [Edelweiss] Unparseable filename: {fname}")
                continue

            fpath = os.path.join(year_dir, fname)
            records = _parse_file(fpath, month, yr)
            all_records.extend(records)
            file_count += 1
            hold_count += len(records)
            print(f"  [Edelweiss] {month} {yr}: {len(records)} equity holdings")

    print(f"[Edelweiss] Total: {file_count} files, {hold_count} holdings")
    return all_records


def _parse_file(path: str, month: str, year: str) -> list:
    try:
        sheets = bp.load_sheets(path)
    except Exception as e:
        print(f"  [Edelweiss] Load error {os.path.basename(path)}: {e}")
        return []

    # Build fund-code → fund-name from Index sheet
    index_map = bp.build_index_map(sheets)

    records = []
    for sheet_name, rows in sheets.items():
        if sheet_name.lower() == "index":
            continue

        # Resolve fund name
        fund_name = index_map.get(sheet_name)
        if not fund_name:
            # Fallback: row 0 contains fund name in cell 0
            fund_name = _name_from_title_row(rows, sheet_name)

        # Layer-1 filter
        if not bp.is_equity_fund(fund_name):
            continue

        header_idx, col_map = bp.find_header_row(rows)
        if header_idx is None:
            continue

        holdings = bp.extract_equity_holdings(rows, col_map, header_idx)
        for h in holdings:
            records.append({
                "amc":       AMC_LABEL,
                "fund_name": fund_name,
                "month":     month,
                "year":      year,
                **h,
            })

    return records


def _name_from_title_row(rows: list, fallback: str) -> str:
    """
    Edelweiss row 0 looks like:
      'PORTFOLIO STATEMENT OF EDELWEISS ELSS TAX SAVER FUND AS ON MARCH 31, 2026'
    Extract the fund name from it.
    """
    import re
    if rows and len(rows[0]) > 0:
        title = str(rows[0][0] or "").strip()
        # Pattern: "PORTFOLIO STATEMENT OF {FUND NAME} AS ON {DATE}"
        m = re.search(r"PORTFOLIO STATEMENT OF (.+?) AS ON", title, re.IGNORECASE)
        if m:
            return m.group(1).strip().title()
        # Fallback: strip "PORTFOLIO STATEMENT OF" prefix
        title = re.sub(r"PORTFOLIO STATEMENT OF\s+", "", title, flags=re.IGNORECASE)
        title = re.sub(r"\s+AS ON.*$", "", title, flags=re.IGNORECASE)
        if title:
            return title.strip().title()
    return fallback
