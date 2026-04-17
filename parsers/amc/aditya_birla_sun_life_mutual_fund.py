"""
parsers/amc/aditya_birla_sun_life_mutual_fund.py
─────────────────────────────────────────────────
Parser for Aditya Birla Sun Life Mutual Fund Excel files.

Storage: storage/aditya_birla_sun_life_mutual_fund/{year}/{amc_slug}_{Month}_{Year}.{ext}
Type: A (multi-sheet with Index sheet)
Formats: .xls (pre-2021), .xlsb (2018/2019), .xlsx (recent)
"""

from parsers import base_parser as bp

AMC_SLUG  = "aditya_birla_sun_life_mutual_fund"
AMC_LABEL = "Aditya Birla Sun Life Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    return bp.parse_flat_amc(AMC_SLUG, AMC_LABEL, storage_root)
