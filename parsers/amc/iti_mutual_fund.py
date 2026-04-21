"""
parsers/amc/iti_mutual_fund.py
───────────────────────────────
Parser for ITI Mutual Fund Excel files.

Storage:
    storage/iti_mutual_fund/{year}/
        iti_mutual_fund_{Month}_{Year}.{ext}

File layout (Type A — multi-sheet; sheet name = fund name):
    Each sheet = one equity/debt fund portfolio
    Header row contains: Instrument Name, ISIN, Industry, Qty, Value, % to NAV

Range: April 2019 – present
"""

from parsers import base_parser as bp

AMC_SLUG  = "iti_mutual_fund"
AMC_LABEL = "ITI Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    return bp.parse_flat_amc(AMC_SLUG, AMC_LABEL, storage_root)
