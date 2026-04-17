"""
parsers/amc/abakkus_mutual_fund.py
───────────────────────────────────
Parser for Abakkus Mutual Fund Excel files.

Storage: storage/abakkus_mutual_fund/{year}/abakkus_mutual_fund_{Month}_{Year}.{ext}
Type: A (multi-sheet or single-sheet)
"""

from parsers import base_parser as bp

AMC_SLUG  = "abakkus_mutual_fund"
AMC_LABEL = "Abakkus Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    return bp.parse_flat_amc(AMC_SLUG, AMC_LABEL, storage_root)
