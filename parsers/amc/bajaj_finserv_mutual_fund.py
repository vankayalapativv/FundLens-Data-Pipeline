"""
parsers/amc/bajaj_finserv_mutual_fund.py
─────────────────────────────────────────
Parser for Bajaj Finserv Mutual Fund Excel files.

Storage: storage/bajaj_finserv_mutual_fund/{year}/bajaj_finserv_mutual_fund_{Month}_{Year}.xlsx
Type: A (multi-sheet; no Index — sheet codes like BFFLX, BFELSS; fund name in row 0 col 1)
"""

from parsers import base_parser as bp

AMC_SLUG  = "bajaj_finserv_mutual_fund"
AMC_LABEL = "Bajaj Finserv Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    return bp.parse_flat_amc(AMC_SLUG, AMC_LABEL, storage_root)
