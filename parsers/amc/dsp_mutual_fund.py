"""
parsers/amc/dsp_mutual_fund.py
───────────────────────────────
Parser for DSP Mutual Fund Excel files.

Storage: storage/dsp_mutual_fund/{year}/dsp_mutual_fund_{Month}_{Year}.xlsx
Type: A (multi-sheet; no Index — sheet name = fund name)
Range: Jan 2022 – present
"""

from parsers import base_parser as bp

AMC_SLUG  = "dsp_mutual_fund"
AMC_LABEL = "DSP Mutual Fund"


def parse(storage_root: str = "storage") -> list:
    return bp.parse_flat_amc(AMC_SLUG, AMC_LABEL, storage_root)
