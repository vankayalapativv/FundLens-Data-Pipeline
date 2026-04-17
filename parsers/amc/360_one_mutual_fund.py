"""
parsers/amc/360_one_mutual_fund.py
──────────────────────────────────
Parser for 360 ONE Mutual Fund Excel files.

Storage: storage/360_one_mutual_fund/{year}/360_one_mutual_fund_{Month}_{Year}.{ext}
Type: A (multi-sheet per-AMC file, no Index sheet — sheet name = fund name)
"""

from parsers import base_parser as bp

AMC_SLUG  = "360_one_mutual_fund"
AMC_LABEL = "360 ONE Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    return bp.parse_flat_amc(AMC_SLUG, AMC_LABEL, storage_root)
