"""
parsers/amc/capitalmind_mutual_fund.py
───────────────────────────────────────
Parser for Capitalmind Mutual Fund Excel files.

Storage (per-fund):
    storage/capitalmind_mutual_fund/{fund_slug}/{year}/
        capitalmind_mutual_fund_{fund_slug}_{Month}_{Year}.xlsx

Type: B (per-fund files)
Only fund: Capitalmind Flexi Cap Fund
"""

from parsers import base_parser as bp

AMC_SLUG  = "capitalmind_mutual_fund"
AMC_LABEL = "Capitalmind Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    return bp.parse_per_fund_amc(AMC_SLUG, AMC_LABEL, storage_root)
