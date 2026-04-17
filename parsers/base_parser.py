"""
parsers/base_parser.py
─────────────────────
Shared utilities for all AMC Excel parsers.

Responsibilities:
  • Load workbooks of any format (.xlsx, .xls, .xlsb)
  • Iterate rows uniformly across formats
  • Find the header row and map column indices
  • Detect and extract the "Equity & Equity related" section
  • Filter non-equity funds by name
  • Write CSV output
"""

import os
import re
import csv


# ── Output CSV columns (fixed schema) ─────────────────────────────────────────
CSV_COLUMNS = [
    "amc",
    "fund_name",
    "month",
    "year",
    "instrument_name",
    "isin",
    "industry",
    "quantity",
    "market_value_lacs",
    "pct_to_nav",
]


# ── Fund-name exclusion keywords (pure non-equity funds) ──────────────────────
# A fund is excluded if its name matches any of these AND has no equity keyword.
_EXCLUDE_KEYWORDS = [
    "liquid",
    "overnight",
    "money market",
    "gilt",
    "credit risk",
    "ultra short",
    "floater",
    "banking and psu",
    "arbitrage",
    "fixed maturity",
    " fmp",
    "treasury",
    "corporate bond",
    "medium duration",
    "long duration",
    "low duration",
    "short duration",
    "dynamic bond",
    "income fund",
    "short term income",
    "conservative hybrid",
    "regular return",
    "capro",        # BOI close-ended debt schemes
    "gold etf",
    "gold and silver",
    "silver etf",
    "bharat bond",
    "government securities",
    "psu bond",
    "bond etf",
    "bond fof",
    "bond fund",
    "sdl",          # State Development Loans (debt)
    "crisil-ibx",   # Bond index funds
    "crisil ibx",
]

_EQUITY_KEYWORDS = [
    "equity",
    "elss",
    "tax saver",
    "taxsaver",
    "flexi cap",
    "flexicap",
    "large cap",
    "mid cap",
    "small cap",
    "multi cap",
    "multicap",
    "focused",
    "value fund",
    "contra",
    "bluechip",
    "blue chip",
    "dividend yield",
    "infrastructure",
    "manufacturing",
    "banking and financial",
    "pharma",
    "consumer",
    "technology",
    "nifty 50",
    "nifty 500",
    "sensex",
    "balanced advantage",
    "thematic",
    "sectoral",
    "business cycle",
    "momentum",
    "quant",
    "emerging",
    "diversified",
    "growth",
    "tax advantage",
]


def is_equity_fund(fund_name: str) -> bool:
    """
    Layer-1 filter: return True if the fund is equity-oriented.

    Logic:
      1. If any EQUITY keyword is present → True
      2. Else if any EXCLUDE keyword is present → False
      3. Else → True (unknown; let the row-level filter handle it)
    """
    name = fund_name.lower()
    for kw in _EQUITY_KEYWORDS:
        if kw in name:
            return True
    for kw in _EXCLUDE_KEYWORDS:
        if kw in name:
            return False
    return True  # Unknown → include; row filter will yield 0 rows if no equity section


# ── Workbook loader ────────────────────────────────────────────────────────────

def load_sheets(path: str) -> dict:
    """
    Load all sheets from an Excel file regardless of format.

    Returns:
        {sheet_name: list_of_rows}
        where each row is a list of Python values (str, float, int, None).
    """
    ext = os.path.splitext(path)[1].lower()

    if ext in (".xlsx", ".xlsm"):
        return _load_openpyxl(path)
    elif ext == ".xls":
        return _load_xlrd(path)
    elif ext == ".xlsb":
        return _load_pyxlsb(path)
    else:
        raise ValueError(f"Unsupported extension '{ext}' for file: {path}")


def _load_openpyxl(path: str) -> dict:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    result = {}
    for name in wb.sheetnames:
        ws = wb[name]
        result[name] = [list(row) for row in ws.iter_rows(values_only=True)]
    wb.close()
    return result


def _load_xlrd(path: str) -> dict:
    import xlrd, io
    try:
        wb = xlrd.open_workbook(path)
    except xlrd.biffh.XLRDError as e:
        # Some .xls files are actually xlsx format mislabelled (PK magic bytes).
        # openpyxl rejects them by path extension, but accepts raw bytes.
        err = str(e).lower()
        if "xlsx" in err or "not supported" in err:
            with open(path, "rb") as fh:
                data = fh.read()
            import openpyxl
            wb2 = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            result = {}
            for name in wb2.sheetnames:
                ws = wb2[name]
                result[name] = [list(row) for row in ws.iter_rows(values_only=True)]
            wb2.close()
            return result
        raise
    result = {}
    for ws in wb.sheets():
        result[ws.name] = [ws.row_values(i) for i in range(ws.nrows)]
    return result


def _load_pyxlsb(path: str) -> dict:
    import pyxlsb
    result = {}
    with pyxlsb.open_workbook(path) as wb:
        for sheet_name in wb.sheets:
            rows = []
            with wb.get_sheet(sheet_name) as ws:
                for row in ws.rows():
                    rows.append([c.v for c in row])
            result[sheet_name] = rows
    return result


# ── Header / column detection ─────────────────────────────────────────────────

# Regexes to recognise each column by header cell text
_COL_PATTERNS = {
    "name":    re.compile(r"name.*instrument|instrument.*name", re.IGNORECASE),
    "isin":    re.compile(r"\bisin\b", re.IGNORECASE),
    "industry":re.compile(r"industry|rating|sector", re.IGNORECASE),
    "qty":     re.compile(r"\bquan", re.IGNORECASE),
    "value":   re.compile(r"market.*value|fair.*value|value.*lacs?", re.IGNORECASE),
    "pct":     re.compile(r"%\s*to\s*(net\s*)?assets|%\s*to\s*nav|%\s*nav", re.IGNORECASE),
}


def find_header_row(rows: list) -> tuple:
    """
    Scan rows for the header row.

    Returns:
        (row_idx, col_map) where col_map = {'name': int, 'isin': int, ...}
        Returns (None, None) if not found.
    """
    for i, row in enumerate(rows):
        col_map = {}
        for j, cell in enumerate(row):
            if not isinstance(cell, str):
                continue
            for col_key, pat in _COL_PATTERNS.items():
                if col_key not in col_map and pat.search(cell):
                    col_map[col_key] = j
        # Need at least name + isin to be useful
        if "name" in col_map and "isin" in col_map:
            return i, col_map
    return None, None


# ── Equity section detection ───────────────────────────────────────────────────

_EQUITY_SECTION_RE = re.compile(
    r"equity\s*[&and]*\s*equity\s*related", re.IGNORECASE
)

# Signals that we've left the equity section
_SECTION_END_PATTERNS = [
    re.compile(r"^(II|B)\b[.\s]", re.IGNORECASE),      # "II. Debt", "B. Other"
    re.compile(r"\bdebt\s+instru", re.IGNORECASE),
    re.compile(r"\bmutual\s+fund", re.IGNORECASE),       # "Other Mutual Fund Units"
    re.compile(r"\brepo\b", re.IGNORECASE),
    re.compile(r"\btreps?\b", re.IGNORECASE),
    re.compile(r"\bcash\s+and\s+cash", re.IGNORECASE),
    re.compile(r"\bnet\s+current\s+assets", re.IGNORECASE),
    re.compile(r"^grand\s+total", re.IGNORECASE),
    re.compile(r"^total\b", re.IGNORECASE),              # "Total" standalone
]


def _is_section_end(cell_text: str) -> bool:
    """Return True if this cell text marks the end of the equity section."""
    for pat in _SECTION_END_PATTERNS:
        if pat.search(cell_text):
            return True
    return False


def _is_equity_section_header(row: list) -> bool:
    """Return True if this row announces the equity section."""
    for cell in row:
        if isinstance(cell, str) and _EQUITY_SECTION_RE.search(cell):
            return True
    return False


def _cell_str(val) -> str:
    """Safely convert cell value to string."""
    if val is None:
        return ""
    return str(val).strip()


def _is_valid_isin(val) -> bool:
    """Return True if val looks like an Indian ISIN (or non-empty string ISIN)."""
    s = _cell_str(val)
    # ISINs start with country code (IN for India) + 10 alphanumeric chars
    return bool(re.match(r"^[A-Z]{2}[A-Z0-9]{10}$", s))


# ── Core extraction ───────────────────────────────────────────────────────────

def extract_equity_holdings(rows: list, col_map: dict, header_row_idx: int) -> list:
    """
    Extract equity holdings from a sheet's rows.

    Scans rows AFTER header_row_idx:
      • Waits for "Equity & Equity related" section header
      • Collects rows that have a valid ISIN in the ISIN column
      • Stops at section-end signals (Total, Debt, Repo, etc.)

    Returns list of dicts:
        {instrument_name, isin, industry, quantity, market_value_lacs, pct_to_nav}
    """
    name_col  = col_map.get("name")
    isin_col  = col_map.get("isin")
    ind_col   = col_map.get("industry")
    qty_col   = col_map.get("qty")
    val_col   = col_map.get("value")
    pct_col   = col_map.get("pct")

    if name_col is None or isin_col is None:
        return []

    holdings = []
    in_equity_section = False

    for row in rows[header_row_idx + 1:]:
        # Pad short rows
        padded = list(row) + [None] * max(0, max(c for c in col_map.values() if c is not None) + 1 - len(row))

        name_val = padded[name_col] if len(padded) > name_col else None
        isin_val = padded[isin_col] if len(padded) > isin_col else None
        name_str = _cell_str(name_val)

        # Detect equity section start
        if not in_equity_section:
            if _is_equity_section_header(padded):
                in_equity_section = True
            continue

        # Check for section end (scan name cell + all other cells in row)
        section_ended = name_str and _is_section_end(name_str)
        if not section_ended:
            for cell in padded:
                cs = _cell_str(cell)
                if cs and cs != name_str and _is_section_end(cs):
                    section_ended = True
                    break

        if section_ended:
            break

        # Row is still in equity section — collect if it has a valid ISIN
        if _is_valid_isin(isin_val):
            ind_val = padded[ind_col]  if ind_col  is not None and len(padded) > ind_col  else None
            qty_val = padded[qty_col]  if qty_col  is not None and len(padded) > qty_col  else None
            val_raw = padded[val_col]  if val_col  is not None and len(padded) > val_col  else None
            pct_raw = padded[pct_col]  if pct_col  is not None and len(padded) > pct_col  else None

            # Normalise % — some files store 0.0786 (fraction), others store 7.86
            pct_final = None
            if pct_raw is not None:
                try:
                    pct_float = float(pct_raw)
                    # If < 1 and looks like a fraction, convert to %
                    pct_final = round(pct_float * 100, 4) if abs(pct_float) < 1 else round(pct_float, 4)
                except (ValueError, TypeError):
                    pct_final = _cell_str(pct_raw) or None

            qty_final = None
            if qty_val is not None:
                try:
                    qty_final = int(float(qty_val))
                except (ValueError, TypeError):
                    qty_final = qty_val

            val_final = None
            if val_raw is not None:
                try:
                    val_final = round(float(val_raw), 4)
                except (ValueError, TypeError):
                    val_final = val_raw

            holdings.append({
                "instrument_name":   name_str,
                "isin":              _cell_str(isin_val),
                "industry":          _cell_str(ind_val),
                "quantity":          qty_final,
                "market_value_lacs": val_final,
                "pct_to_nav":        pct_final,
            })

    return holdings


# ── Fund name from Index sheet ────────────────────────────────────────────────

def build_index_map(sheets: dict) -> dict:
    """
    Build {sheet_name/code → fund_name} from an "Index" sheet if present.

    Handles both:
      • (code, name, ...) rows — first col is code, second is name
      • Falls back to sheet_name → sheet_name if no Index
    """
    if "Index" not in sheets:
        return {}

    mapping = {}
    for row in sheets["Index"]:
        if not row or len(row) < 2:
            continue
        code = _cell_str(row[0])
        name = _cell_str(row[1])
        if code and name and code.lower() not in ("scheme code", "fund id", "index"):
            # Strip parenthetical descriptions (e.g. "(An open ended equity scheme...)")
            name = re.sub(r"\s*\(.*", "", name).strip()
            # Strip newlines
            name = re.sub(r"\s+", " ", name).strip()
            mapping[code] = name
    return mapping


# ── Filename parser ────────────────────────────────────────────────────────────

_MONTH_TO_NUM = {
    "january": "01", "february": "02", "march": "03", "april": "04",
    "may": "05", "june": "06", "july": "07", "august": "08",
    "september": "09", "october": "10", "november": "11", "december": "12",
}


def parse_storage_filename(filename: str) -> tuple:
    """
    Extract (month, year) from storage filenames like:
        amc_slug_Month_Year.xlsx
        amc_slug_fund_slug_Month_Year.xlsx

    Returns (month_str, year_str) e.g. ("March", "2026") or (None, None).
    """
    stem = os.path.splitext(filename)[0]   # drop extension
    parts = stem.split("_")

    # Year is last token, month is second-to-last
    if len(parts) >= 2:
        year_part  = parts[-1]
        month_part = parts[-2]
        if re.match(r"^20\d{2}$", year_part) and month_part.lower() in _MONTH_TO_NUM:
            return month_part, year_part
    return None, None


# ── CSV writer ────────────────────────────────────────────────────────────────

def save_csv(records: list, output_path: str):
    """
    Save a list of record dicts to a CSV file.
    Creates parent directories as needed.
    Appends if file already exists (so multiple calls can accumulate data).
    """
    if not records:
        return

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    file_exists = os.path.exists(output_path)

    with open(output_path, "a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        if not file_exists:
            writer.writeheader()
        writer.writerows(records)


def init_csv(output_path: str):
    """Create (or truncate) the CSV with just the header row."""
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()


# ── Generic flat-AMC parser ───────────────────────────────────────────────────

def _fund_name_from_sheet(rows: list, sheet_name: str) -> str:
    """
    Best-effort fund name extraction:
      1. Row 0, col 1 — most files put fund_name there
      2. Row 0, col 0
      3. Fallback: sheet name (capitalised)
    """
    if rows:
        for col in (1, 0):
            if len(rows[0]) > col:
                val = rows[0][col]
                if isinstance(val, str) and len(val.strip()) > 3:
                    # Strip common prefixes: "PORTFOLIO STATEMENT OF ..."
                    name = re.sub(r"^PORTFOLIO\s+STATEMENT\s+OF\s+", "", val.strip(), flags=re.IGNORECASE)
                    name = re.sub(r"\s+AS\s+ON\s+.*$", "", name, flags=re.IGNORECASE)
                    # Strip parenthetical descriptions
                    name = re.sub(r"\s*\(.*", "", name).strip()
                    name = re.sub(r"\s+", " ", name).strip()
                    if len(name) > 3:
                        return name
    return " ".join(w.capitalize() for w in sheet_name.split())


def parse_flat_amc(
    amc_slug: str,
    amc_label: str,
    storage_root: str = "storage",
    verbose: bool = True,
) -> list:
    """
    Generic parser for AMCs that store one multi-sheet Excel file per month:
        storage/{amc_slug}/{year}/{amc_slug}_{Month}_{Year}.{ext}

    Each sheet in the file corresponds to one fund.
    Fund name is resolved via:
      1. Index sheet (build_index_map)
      2. Row 0, col 1 of the sheet itself
      3. Fallback: sheet name

    Returns list of CSV record dicts.
    """
    amc_dir = os.path.join(storage_root, amc_slug)
    if not os.path.isdir(amc_dir):
        if verbose:
            print(f"[{amc_slug}] Storage dir not found: {amc_dir}")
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

            month, yr = parse_storage_filename(fname)
            if not month or not yr:
                continue

            fpath = os.path.join(year_dir, fname)
            records = _parse_flat_file(fpath, amc_label, month, yr)
            all_records.extend(records)
            file_count += 1
            hold_count += len(records)
            if verbose:
                print(f"  [{amc_slug}] {month} {yr}: {len(records)} equity holdings")

    if verbose:
        print(f"[{amc_slug}] Total: {file_count} files, {hold_count} holdings")
    return all_records


def _parse_flat_file(path: str, amc_label: str, month: str, year: str) -> list:
    """Parse one multi-sheet file for a flat AMC."""
    try:
        sheets = load_sheets(path)
    except Exception as e:
        print(f"  [parser] Load error {os.path.basename(path)}: {e}")
        return []

    index_map = build_index_map(sheets)
    records   = []

    for sheet_name, rows in sheets.items():
        if sheet_name.lower() == "index":
            continue

        fund_name = index_map.get(sheet_name) or _fund_name_from_sheet(rows, sheet_name)

        if not is_equity_fund(fund_name):
            continue

        header_idx, col_map = find_header_row(rows)
        if header_idx is None:
            continue

        holdings = extract_equity_holdings(rows, col_map, header_idx)
        for h in holdings:
            records.append({
                "amc":       amc_label,
                "fund_name": fund_name,
                "month":     month,
                "year":      year,
                **h,
            })

    return records


def parse_per_fund_amc(
    amc_slug: str,
    amc_label: str,
    storage_root: str = "storage",
    verbose: bool = True,
) -> list:
    """
    Generic parser for AMCs that store one file per fund per month:
        storage/{amc_slug}/{fund_slug}/{year}/{amc_slug}_{fund_slug}_{Month}_{Year}.{ext}

    Returns list of CSV record dicts.
    """
    amc_dir = os.path.join(storage_root, amc_slug)
    if not os.path.isdir(amc_dir):
        if verbose:
            print(f"[{amc_slug}] Storage dir not found: {amc_dir}")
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

                month, yr = parse_storage_filename(fname)
                if not month or not yr:
                    continue

                fpath = os.path.join(year_dir, fname)

                try:
                    sheets = load_sheets(fpath)
                except Exception as e:
                    print(f"  [{amc_slug}] Load error {fname}: {e}")
                    continue

                for sheet_name, rows in sheets.items():
                    fund_name = _fund_name_from_sheet(rows, fund_slug)
                    if not is_equity_fund(fund_name):
                        continue
                    header_idx, col_map = find_header_row(rows)
                    if header_idx is None:
                        continue
                    holdings = extract_equity_holdings(rows, col_map, header_idx)
                    for h in holdings:
                        all_records.append({
                            "amc":       amc_label,
                            "fund_name": fund_name,
                            "month":     month,
                            "year":      yr,
                            **h,
                        })
                    if holdings and verbose:
                        print(f"  [{amc_slug}] {fund_slug} {month} {yr}: {len(holdings)} holdings")
                    file_count += 1
                    hold_count += len(holdings)

    if verbose:
        print(f"[{amc_slug}] Total: {file_count} files, {hold_count} holdings")
    return all_records
