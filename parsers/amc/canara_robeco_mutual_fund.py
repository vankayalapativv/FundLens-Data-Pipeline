"""
parsers/amc/canara_robeco_mutual_fund.py
─────────────────────────────────────────
Parser for Canara Robeco Mutual Fund Excel files.

Dual storage mode (mirrors the scraper's dual-mode):

  Mode 1 — Consolidated (pre-Aug 2021):
      storage/canara_robeco_mutual_fund/{year}/
          canara_robeco_mutual_fund_{Month}_{Year}.{ext}
      File is multi-sheet: each sheet = one equity fund

  Mode 2 — Per-fund (post-Aug 2021):
      storage/canara_robeco_mutual_fund/{fund_slug}/{year}/
          canara_robeco_mutual_fund_{fund_slug}_{Month}_{Year}.{ext}
      Single-sheet file for one fund

Type: A (consolidated) or B (per-fund) depending on era
"""

import os
import re
from parsers import base_parser as bp


AMC_SLUG  = "canara_robeco_mutual_fund"
AMC_LABEL = "Canara Robeco Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    amc_dir = os.path.join(storage_root, AMC_SLUG)
    if not os.path.isdir(amc_dir):
        print(f"[CanaraRobeco] Storage dir not found: {amc_dir}")
        return []

    all_records = []
    file_count  = 0
    hold_count  = 0

    for entry in sorted(os.listdir(amc_dir)):
        entry_path = os.path.join(amc_dir, entry)

        if os.path.isdir(entry_path):
            # Could be a year folder (Mode 1) or a fund_slug folder (Mode 2)
            if re.match(r"^\d{4}$", entry):
                # Year folder → consolidated files
                recs, fc, hc = _parse_year_folder(entry_path, entry)
            else:
                # Fund slug folder → per-fund files
                recs, fc, hc = _parse_fund_folder(entry_path, entry)
            all_records.extend(recs)
            file_count  += fc
            hold_count  += hc

    print(f"[CanaraRobeco] Total: {file_count} files, {hold_count} holdings")
    return all_records


# ── Mode 1: year-level folder (consolidated pre-2021) ─────────────────────────

def _parse_year_folder(year_dir: str, year: str) -> tuple:
    records, fc, hc = [], 0, 0
    for fname in sorted(os.listdir(year_dir)):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in (".xlsx", ".xls", ".xlsb"):
            continue
        month, yr = bp.parse_storage_filename(fname)
        if not month or not yr:
            continue
        fpath = os.path.join(year_dir, fname)
        recs = _parse_consolidated_file(fpath, month, yr)
        records.extend(recs)
        fc += 1
        hc += len(recs)
        print(f"  [CR] {month} {yr} (consolidated): {len(recs)} holdings")
    return records, fc, hc


def _parse_consolidated_file(path: str, month: str, year: str) -> list:
    """Multi-sheet consolidated file — each sheet is one equity fund."""
    try:
        sheets = bp.load_sheets(path)
    except Exception as e:
        print(f"  [CR] Load error {os.path.basename(path)}: {e}")
        return []

    records = []
    for sheet_name, rows in sheets.items():
        # Fund name is in the sheet data (row 0, col 1 typically)
        fund_name = _get_fund_name_from_sheet(rows, sheet_name)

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


def _get_fund_name_from_sheet(rows: list, sheet_name: str) -> str:
    """
    Try to read fund name from row 0, col 1.
    Falls back to sheet_name converted to title case.
    """
    if rows and len(rows[0]) > 1:
        val = rows[0][1]
        if isinstance(val, str) and len(val.strip()) > 3:
            # Strip "CANARA ROBECO " prefix (common in old files)
            name = re.sub(r"^CANARA\s+ROBECO\s+", "Canara Robeco ", val.strip(), flags=re.IGNORECASE)
            return name
    return " ".join(w.capitalize() for w in sheet_name.split())


# ── Mode 2: fund-slug folder (per-fund post-2021) ─────────────────────────────

def _parse_fund_folder(fund_dir: str, fund_slug: str) -> tuple:
    records, fc, hc = [], 0, 0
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
                continue
            fpath = os.path.join(year_dir, fname)
            recs = _parse_per_fund_file(fpath, fund_slug, month, yr)
            records.extend(recs)
            fc += 1
            hc += len(recs)
            if recs:
                print(f"  [CR] {fund_slug} {month} {yr}: {len(recs)} holdings")
    return records, fc, hc


def _parse_per_fund_file(path: str, fund_slug: str, month: str, year: str) -> list:
    """Single-sheet per-fund file."""
    try:
        sheets = bp.load_sheets(path)
    except Exception as e:
        print(f"  [CR] Load error {os.path.basename(path)}: {e}")
        return []

    records = []
    for sheet_name, rows in sheets.items():
        # Fund name from row 0, col 1
        fund_name = _get_fund_name_from_sheet(rows, fund_slug)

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
