"""
drivers/iti_mutual_fund.py
──────────────────────────
Scraper for ITI Mutual Fund Monthly Portfolio Disclosures.

Website: https://itimf.com  (Angular SPA — Portfolio Disclosures page)

Page structure:
  Three accordion expansion panels (.expansion-panel-data):
    [0]  .question-section a = " Half yearly "
    [1]  .question-section a = " Monthly "      ← target
    [2]  .question-section a = " Fortnightly "

  Monthly panel .answer-section:
    mat Year/Month dropdowns (both default to "All" — all rows pre-rendered)
    .file-list-section × N  (one per month)
      .file-list-section--name  → " Monthly Portfolio - March 2026 "
      file-download > a.file-download-link[href="javascript:void(0)"]
                      └─ img.icon_download.png

Download mechanism:
  href="javascript:void(0)" — Angular component handles the download event.
  Must use page.expect_download() to intercept the browser download.

Label formats seen on page:
  " Monthly Portfolio - March 2026 "        → March 2026    (space-dash-space)
  " Monthly Portfolio -December 2024 "      → December 2024 (no space after dash)
  " Monthly Portfolio-August 2024 "         → August 2024   (no spaces around dash)
  " Monthly Portfolio - Feb 2023 "          → February 2023 (abbreviated month)
  " Monthly Portfolio - Apr 2019 "          → April 2019    (abbreviated month)

Strategy:
  Phase 1 (get_files):
    1. wait_for_load_state("load") + time.sleep(4)  — Angular SPA
    2. Wait for .expansion-panel-data to appear
    3. Find Monthly panel by matching question-section text == "monthly"
    4. Scrape all .file-list-section rows from its .answer-section
    5. Parse month + year from .file-list-section--name; record DOM row_index
    6. Filter TARGET_YEARS (2018–2026)

  Phase 2 (download_selected_files):
    1. Re-locate Monthly panel + all row ElementHandles
    2. For each file: scroll row into view, click a.file-download-link
       inside page.expect_download() context
    3. Save with extension from download.suggested_filename

Storage:
  storage/iti_mutual_fund/{year}/
      iti_mutual_fund_{Month}_{Year}.{ext}
"""

import os
import re
import time
from core.base_driver import BaseAMCDriver

TARGET_YEARS = [str(y) for y in range(2018, 2027)]

# ── Month parsing ─────────────────────────────────────────────────────────────
MONTH_MAP = {
    "january":   "January",  "february":  "February", "march":     "March",
    "april":     "April",    "may":       "May",       "june":      "June",
    "july":      "July",     "august":    "August",    "september": "September",
    "october":   "October",  "november":  "November",  "december":  "December",
    "jan": "January",  "feb": "February", "mar": "March",
    "apr": "April",    "jun": "June",     "jul": "July",
    "aug": "August",   "sep": "September","sept": "September",
    "oct": "October",  "nov": "November", "dec": "December",
}

_MONTH_RE = re.compile(
    r'\b(january|february|march|april|may|june|july|august|september|'
    r'october|november|december|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b',
    re.IGNORECASE,
)

_MONTH_ORDER = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]


def _parse_month_year(text: str):
    """
    Extract (month_canonical, year_str) from labels like:
      'Monthly Portfolio - March 2026'
      'Monthly Portfolio-August 2024'
      'Monthly Portfolio - Feb 2023'
    Returns (None, None) if either part cannot be found.
    """
    year_m = re.search(r'\b(20\d{2})\b', text)
    if not year_m:
        return None, None
    month_m = _MONTH_RE.search(text)
    if not month_m:
        return None, None
    month = MONTH_MAP.get(month_m.group(1).lower())
    return month, year_m.group(1)


def _find_monthly_panel(page):
    """
    Returns the ElementHandle for the 'Monthly' .expansion-panel-data,
    or None if not found.  Matches by question-section anchor text == "monthly".
    """
    panels = page.query_selector_all('.expansion-panel-data')
    for panel in panels:
        heading_el = panel.query_selector('.question-section a')
        if heading_el:
            text = heading_el.inner_text().strip().lower()
            if text == 'monthly':
                return panel
    return None


class SiteDriver(BaseAMCDriver):

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 1 — scrape Monthly section rows
    # ──────────────────────────────────────────────────────────────────────────
    def get_files(self):
        """
        Returns list of dicts: {month, year, row_index}
        row_index = position within Monthly section's .file-list-section elements;
        used in Phase 2 to locate the correct download link without re-parsing.
        """
        print("[ITI] Starting extraction...")
        files = []

        try:
            # ── Step 1: Wait for Angular SPA to render ────────────────────────
            print("[ITI] Waiting for page load...")
            self.page.wait_for_load_state("load", timeout=60000)
            time.sleep(4)
            print("[ITI] ✓ Page loaded.")

            # ── Step 2: Wait for expansion panels ────────────────────────────
            self.page.wait_for_selector('.expansion-panel-data', timeout=15000)
            time.sleep(1)   # let Angular finish any post-load rendering

            # ── Step 3: Find the Monthly expansion panel ──────────────────────
            monthly_panel = _find_monthly_panel(self.page)
            if not monthly_panel:
                print("[ITI] ⚠ Monthly expansion panel not found.")
                self.page.screenshot(path="iti_error_no_panel.png")
                return []
            print("[ITI] ✓ Monthly panel found.")

            # ── Step 4: Scrape all .file-list-section rows ────────────────────
            # The Year and Month dropdowns default to "All" — every month is
            # pre-rendered in the DOM; no dropdown interaction needed.
            rows = monthly_panel.query_selector_all(
                '.answer-section .file-list-section'
            )
            print(f"[ITI] {len(rows)} rows found in Monthly section.")

            for idx, row in enumerate(rows):
                name_el = row.query_selector('.file-list-section--name')
                if not name_el:
                    continue
                name = name_el.inner_text().strip()

                month, year = _parse_month_year(name)
                if not month or not year:
                    print(f"  [skip] Cannot parse date from: '{name}'")
                    continue

                if year not in TARGET_YEARS:
                    continue

                files.append({'month': month, 'year': year, 'row_index': idx})

            # Sort chronologically
            files.sort(key=lambda x: (
                x['year'],
                _MONTH_ORDER.index(x['month']) if x['month'] in _MONTH_ORDER else 99
            ))

            print(f"\n[ITI] {len(files)} Monthly Portfolio files in target range (2018–2026):")
            for f in files:
                print(f"  {f['month']:<12} {f['year']}")

            return files

        except Exception as e:
            print(f"[!] ITI extraction error: {e}")
            self.page.screenshot(path="iti_error.png")
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 2 — download each file via browser-triggered download
    # ──────────────────────────────────────────────────────────────────────────
    def download_selected_files(self, files, amc_slug):
        """
        Clicks a.file-download-link inside the target row and captures the
        browser-triggered download via page.expect_download().

        Storage:
            storage/iti_mutual_fund/{year}/
                iti_mutual_fund_{Month}_{Year}.{ext}
        """
        base_storage = os.path.join("storage", amc_slug)
        downloaded   = 0
        skipped      = 0
        failed       = 0

        # Re-locate Monthly panel (DOM is still live — same SPA page)
        monthly_panel = _find_monthly_panel(self.page)
        if not monthly_panel:
            print("[ITI] ⚠ Monthly panel not found in download phase.")
            return

        rows = monthly_panel.query_selector_all(
            '.answer-section .file-list-section'
        )
        print(f"[ITI] {len(rows)} rows available for downloading.")

        for file in files:
            month     = file['month']
            year      = file['year']
            row_index = file['row_index']

            year_folder = os.path.join(base_storage, year)
            os.makedirs(year_folder, exist_ok=True)

            base_name = f"{amc_slug}_{month}_{year}"

            # Skip if any file variant already saved
            if any(
                os.path.exists(os.path.join(year_folder, f"{base_name}.{ext}"))
                for ext in ('xlsx', 'xls', 'xlsb', 'pdf')
            ):
                print(f"  [skip] {month} {year} already exists.")
                skipped += 1
                continue

            if row_index >= len(rows):
                print(f"  [!] Row index {row_index} out of range "
                      f"(total rows: {len(rows)}) for {month} {year}.")
                failed += 1
                continue

            row  = rows[row_index]
            link = row.query_selector('a.file-download-link')
            if not link:
                print(f"  [!] No a.file-download-link found in row {row_index} "
                      f"for {month} {year}.")
                failed += 1
                continue

            try:
                print(f"  Downloading {month} {year} (row {row_index}) ...")

                # Scroll into view so Playwright can interact reliably
                link.scroll_into_view_if_needed()
                time.sleep(0.3)

                with self.page.expect_download(timeout=60000) as dl_info:
                    link.click()

                download  = dl_info.value
                suggested = download.suggested_filename or f"{base_name}.xlsx"
                ext = suggested.rsplit('.', 1)[-1].lower() if '.' in suggested else 'xlsx'
                if ext not in ('xlsx', 'xls', 'xlsb', 'pdf'):
                    ext = 'xlsx'

                save_path = os.path.join(year_folder, f"{base_name}.{ext}")
                download.save_as(save_path)
                size = os.path.getsize(save_path)
                print(f"  ✓ Saved → {base_name}.{ext}  ({size:,} bytes)")
                downloaded += 1
                time.sleep(0.5)

            except Exception as e:
                print(f"  [!] Failed {month} {year}: {e}")
                failed += 1

        print(
            f"\n[ITI] Done — {downloaded} new files saved, "
            f"{skipped} skipped, {failed} failed."
        )
