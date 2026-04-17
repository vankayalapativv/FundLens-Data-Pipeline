"""
parsers/amc/bandhan_mutual_fund.py
──────────────────────────────────
Parser for Bandhan Mutual Fund Excel files.

Storage structure (per-fund):
    storage/bandhan_mutual_fund/{fund_slug}/{year}/
        bandhan_mutual_fund_{fund_slug}_{Month}_{Year}.xlsx

Type: B (one fund per file)

Sheet layout:
    Row 0  → (scheme_code, "Portfolio Statement as on {date}", ...)
    Row 1  → (None, fund_name, ...)
    Row 3  → header: Name of the Instrument, ISIN, Industry/Rating, Qty, Value, %, YTM
    Row 4  → "Equity & Equity related"
    Row 5  → "(a) Listed / awaiting listing..."
    Row 6+ → holding rows (ISIN in col 2)
"""

import os
from parsers import base_parser as bp


AMC_SLUG  = "bandhan_mutual_fund"
AMC_LABEL = "Bandhan Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    """
    Walk storage/bandhan_mutual_fund/{fund_slug}/{year}/ and parse each file.

    Returns list of CSV record dicts.
    """
    amc_dir = os.path.join(storage_root, AMC_SLUG)
    if not os.path.isdir(amc_dir):
        print(f"[Bandhan] Storage dir not found: {amc_dir}")
        return []

    all_records = []
    file_count  = 0
    hold_count  = 0

    for fund_slug in sorted(os.listdir(amc_dir)):
        fund_dir = os.path.join(amc_dir, fund_slug)
        if not os.path.isdir(fund_dir):
            continue

        for year in sorted(os.listdir(fund_dir)):
            year_dir = os.path.join(fund_dir, year)
            if not os.path.isdir(year_dir) or not year.isdigit():
                continue

            for fname in sorted(os.listdir(year_dir)):
                ext = os.path.splitext(fname)[1].lower()
                if ext not in (".xlsx", ".xls", ".xlsb"):
                    continue

                month, yr = bp.parse_storage_filename(fname)
                if not month or not yr:
                    print(f"  [Bandhan] Unparseable filename: {fname}")
                    continue

                fpath = os.path.join(year_dir, fname)
                records = _parse_file(fpath, fund_slug, month, yr)
                all_records.extend(records)
                file_count += 1
                hold_count += len(records)
                if records:
                    print(f"  [Bandhan] {fund_slug} {month} {yr}: {len(records)} holdings")

    print(f"[Bandhan] Total: {file_count} files, {hold_count} holdings")
    return all_records


def _parse_file(path: str, fund_slug: str, month: str, year: str) -> list:
    """Parse one Bandhan per-fund file → list of record dicts."""
    try:
        sheets = bp.load_sheets(path)
    except Exception as e:
        print(f"  [Bandhan] Load error {os.path.basename(path)}: {e}")
        return []

    # Only one data sheet per file
    records = []
    for sheet_name, rows in sheets.items():
        # Extract fund name from row 1 (cell index 1)
        fund_name = _extract_fund_name(rows, fund_slug)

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


def _extract_fund_name(rows: list, fallback_slug: str) -> str:
    """
    Try to get the fund name from row 1, cell 1.
    Falls back to the fund slug (underscores → title-case words).
    """
    if len(rows) > 1 and len(rows[1]) > 1:
        val = rows[1][1]
        if isinstance(val, str) and val.strip():
            return val.strip()

    # Convert slug back to a readable name
    return " ".join(w.capitalize() for w in fallback_slug.split("_"))
