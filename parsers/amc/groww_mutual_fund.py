"""
parsers/amc/groww_mutual_fund.py
─────────────────────────────────
Parser for Groww Mutual Fund Excel files.

Storage:
    storage/groww_mutual_fund/{year}/
        groww_mutual_fund_{Month}_{Year}.{ext}

File layout (Type A — multi-sheet; sheet name = fund name):
    Each sheet = one equity/debt fund portfolio
    Header row contains: Instrument Name, ISIN, Industry, Qty, Value, % to NAV

Range: March 2023 – present  (Groww MF launched 2023; no earlier data exists)
"""

from parsers import base_parser as bp

AMC_SLUG  = "groww_mutual_fund"
AMC_LABEL = "Groww Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    return bp.parse_flat_amc(AMC_SLUG, AMC_LABEL, storage_root)
