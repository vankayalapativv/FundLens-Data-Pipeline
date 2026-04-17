"""
parsers/amc/baroda_bnp_paribas_mutual_fund.py
──────────────────────────────────────────────
Parser for Baroda BNP Paribas Mutual Fund Excel files.

Storage: storage/baroda_bnp_paribas_mutual_fund/{year}/{amc_slug}_{Month}_{Year}.xlsx
         OR non-standard filenames like YR53_17565.xlsx (base driver fallback)

Type: A (multi-sheet)

Note: Column layout has an extra empty column between Name and ISIN.
      base_parser handles this automatically via pattern matching.
"""

import os
import re
from parsers import base_parser as bp


AMC_SLUG  = "baroda_bnp_paribas_mutual_fund"
AMC_LABEL = "Baroda BNP Paribas Mutual Fund"

_DATE_RE = re.compile(
    r"as\s+on\s+(\w+)\s+\d+[,\s]+(\d{4})|"   # "as on March 31, 2026"
    r"as\s+on\s+\d+\s+(\w+)\s+(\d{4})",       # "as on 31 March 2026"
    re.IGNORECASE,
)

_MONTH_MAP = {
    "january": "January", "february": "February", "march": "March",
    "april": "April", "may": "May", "june": "June",
    "july": "July", "august": "August", "september": "September",
    "october": "October", "november": "November", "december": "December",
    "jan": "January", "feb": "February", "mar": "March",
    "apr": "April", "jun": "June", "jul": "July",
    "aug": "August", "sep": "September", "oct": "October",
    "nov": "November", "dec": "December",
}


def parse(storage_root: str = "storage") -> list:
    amc_dir = os.path.join(storage_root, AMC_SLUG)
    if not os.path.isdir(amc_dir):
        print(f"[BarodaBNP] Storage dir not found: {amc_dir}")
        return []

    all_records = []
    file_count  = 0
    hold_count  = 0

    # Walk both year-subfolders (standard) and root level (non-standard names)
    entries = []
    for entry in os.listdir(amc_dir):
        full = os.path.join(amc_dir, entry)
        if os.path.isdir(full) and entry.isdigit():
            for fname in os.listdir(full):
                entries.append((os.path.join(full, fname), fname))
        elif os.path.isfile(full) and os.path.splitext(entry)[1].lower() in (".xlsx", ".xls", ".xlsb"):
            entries.append((full, entry))

    for fpath, fname in sorted(entries):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in (".xlsx", ".xls", ".xlsb"):
            continue

        # Try standard filename first
        month, yr = bp.parse_storage_filename(fname)

        records = _parse_file(fpath, month, yr)
        all_records.extend(records)
        file_count += 1
        hold_count += len(records)
        if records:
            print(f"  [BarodaBNP] {fname}: {len(records)} equity holdings")

    print(f"[BarodaBNP] Total: {file_count} files, {hold_count} holdings")
    return all_records


def _parse_file(path: str, month_hint: str, year_hint: str) -> list:
    try:
        sheets = bp.load_sheets(path)
    except Exception as e:
        print(f"  [BarodaBNP] Load error {os.path.basename(path)}: {e}")
        return []

    records = []
    for sheet_name, rows in sheets.items():
        if sheet_name.lower() in ("half yearly portfolio", "index"):
            continue

        fund_name = bp._fund_name_from_sheet(rows, sheet_name)

        if not bp.is_equity_fund(fund_name):
            continue

        # Get date from sheet content if filename doesn't carry it
        month, year = month_hint, year_hint
        if not month or not year:
            month, year = _extract_date_from_rows(rows)

        if not month or not year:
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


def _extract_date_from_rows(rows: list) -> tuple:
    """
    Scan rows 0–5 for a cell containing 'as on {Month} {DD}, {YYYY}'.
    Returns (month_canonical, year_str) or (None, None).
    """
    for row in rows[:6]:
        for cell in row:
            if not isinstance(cell, str):
                continue
            m = _DATE_RE.search(cell)
            if m:
                # Alternative 1: "as on March 31, 2026" → groups (1, 2)
                if m.group(1) and m.group(2):
                    mon = _MONTH_MAP.get(m.group(1).lower())
                    if mon:
                        return mon, m.group(2)
                # Alternative 2: "as on 31 March 2026" → groups (3, 4)
                if m.group(3) and m.group(4):
                    mon = _MONTH_MAP.get(m.group(3).lower())
                    if mon:
                        return mon, m.group(4)
    return None, None
