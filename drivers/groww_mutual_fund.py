"""
drivers/groww_mutual_fund.py
────────────────────────────
Scraper for Groww Mutual Fund Monthly Portfolio disclosures.

Website: https://growwmf.in/statutory-disclosure/portfolio

Page structure (React SPA):
  Dropdown  → .dropdown__trigger  (click to open)
              .se55DropdownPara × N  (FY options: "2025-2026", "2024- 2025", …)
  File grid → a.fileCard_anchorLink__qyGkD  (one per file)
              └─ .fileCard_name__Nl621  (filename label)

Strategy:
  1. Wait for page to load and the dropdown to appear
  2. Read all available FY options from the open dropdown
  3. For each FY option whose years overlap with TARGET_YEARS:
       a. Open the dropdown and click that option
       b. Wait for the file grid to re-render
       c. Scrape all file cards
       d. Keep only files whose name starts with "Monthly Portfolio"
          (reject all "Fortnightly"/"Fotnightly"/"Forthnightly" variants)
       e. Parse month + year from filename text
  4. Download each collected file via requests.get()

Filename patterns:
  "Monthly Portfolio- Sep 30, 2025.xls"      → September 2025
  "Monthly Portfolio- Oct 31 2025.xls"       → October 2025  (no comma)
  "Monthly Portfolio - Mar 31, 2026.xlsx"    → March 2026    (space before dash)

Storage:
  storage/groww_mutual_fund/{year}/
      groww_mutual_fund_{Month}_{Year}.{ext}
"""

import os
import re
import time
import requests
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
    Extract (month_canonical, year_str) from filename label such as:
      'Monthly Portfolio- Sep 30, 2025.xls'
      'Monthly Portfolio- Oct 31 2025.xls'
      'Monthly Portfolio - Mar 31, 2026.xlsx'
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


def _is_monthly_portfolio(name: str) -> bool:
    """
    Return True only for "Monthly Portfolio" files.
    Explicitly reject all fortnightly variants (typo-prone site):
      "Fortnightly", "Fotnightly", "Forthnightly", "Fortnightly_Portfolio"
    """
    n = name.strip().lower()
    return n.startswith("monthly portfolio")


class SiteDriver(BaseAMCDriver):

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 1 — iterate FY dropdown and collect Monthly Portfolio links
    # ──────────────────────────────────────────────────────────────────────────
    def get_files(self):
        """
        Returns list of dicts: {url, month, year, ext}
        """
        print("[Groww] Starting extraction...")
        files = []
        seen  = set()   # (month, year) pairs — avoid cross-FY duplicates

        try:
            # ── Step 1: Wait for page to load ─────────────────────────────────
            # React SPA — networkidle never fires; use load + sleep instead.
            print("[Groww] Waiting for page load...")
            self.page.wait_for_load_state("load", timeout=30000)
            time.sleep(4)
            print("[Groww] ✓ Page loaded.")

            # ── Step 2: Wait for the dropdown to appear ───────────────────────
            self.page.wait_for_selector('.dropdown__trigger', timeout=15000)

            # ── Step 3: Read all available FY options ─────────────────────────
            # Open the dropdown once to read the option list, then close.
            self.page.click('.dropdown__trigger')
            time.sleep(0.8)

            fy_options_raw = self.page.evaluate("""
                () => Array.from(
                    document.querySelectorAll('.se55DropdownPara')
                ).map(el => el.innerText.trim())
            """)

            # Normalise: remove all spaces → "2025-2026", "2024-2025", etc.
            fy_options = []
            for raw in fy_options_raw:
                normalised = re.sub(r'\s+', '', raw)   # "2024- 2025" → "2024-2025"
                fy_options.append((normalised, raw))   # (normalised, original_text)

            print(f"[Groww] FY options: {[f[0] for f in fy_options]}")

            # Close dropdown without selecting anything (press Escape)
            self.page.keyboard.press('Escape')
            time.sleep(0.5)

            # ── Step 4: For each FY option, select and scrape ─────────────────
            for fy_norm, fy_raw in fy_options:
                # Determine the two calendar years in this FY
                fy_years_m = re.findall(r'(20\d{2})', fy_norm)
                if not fy_years_m:
                    print(f"  [skip] Cannot parse years from FY '{fy_norm}'")
                    continue

                fy_years = set(fy_years_m)
                # Only process this FY if at least one of its years is in scope
                if not fy_years.intersection(TARGET_YEARS):
                    print(f"  [skip] FY {fy_norm} outside target range.")
                    continue

                print(f"\n[Groww] Selecting FY {fy_norm}...")

                # Open the dropdown and click the matching option
                self.page.click('.dropdown__trigger')
                time.sleep(0.8)

                # Find the option whose normalised text matches
                # (match by normalised text to handle inconsistent spacing)
                clicked = self.page.evaluate(f"""
                    () => {{
                        const paras = document.querySelectorAll('.se55DropdownPara');
                        for (const p of paras) {{
                            const norm = p.innerText.trim().replace(/\\s+/g, '');
                            if (norm === '{fy_norm}') {{
                                p.click();
                                return true;
                            }}
                        }}
                        return false;
                    }}
                """)

                if not clicked:
                    print(f"  [!] Could not click option for FY {fy_norm} — skipping.")
                    self.page.keyboard.press('Escape')
                    continue

                # Wait for the file grid to re-render with new content
                time.sleep(2)

                # ── Step 5: Scrape file cards for this FY ─────────────────────
                cards = self.page.evaluate("""
                    () => Array.from(
                        document.querySelectorAll('a.fileCard_anchorLink__qyGkD[href]')
                    ).map(a => ({
                        href: a.getAttribute('href') || '',
                        name: (a.querySelector('.fileCard_name__Nl621') || {}).innerText || ''
                    }))
                """)

                print(f"  {len(cards)} cards total for FY {fy_norm}.")

                monthly_count = 0
                for card in cards:
                    href = card['href'].strip()
                    name = card['name'].strip()

                    if not href or not name:
                        continue

                    # Keep only Monthly Portfolio files
                    if not _is_monthly_portfolio(name):
                        continue

                    # Extension check
                    ext_m = re.search(r'\.(xls[xb]?)$', href, re.IGNORECASE)
                    if not ext_m:
                        # Some hrefs end with a space before .xls → strip
                        href_clean = href.rstrip()
                        ext_m = re.search(r'\.(xls[xb]?)$', href_clean, re.IGNORECASE)
                        if not ext_m:
                            continue
                        href = href_clean
                    ext = ext_m.group(1).lower()

                    # Parse month + year from filename label
                    month, year = _parse_month_year(name)
                    if not month or not year:
                        # Fallback: try the URL path
                        month, year = _parse_month_year(href)
                    if not month or not year:
                        print(f"  [skip] Cannot parse date from: '{name}'")
                        continue

                    # Year filter
                    if year not in TARGET_YEARS:
                        continue

                    # Deduplicate
                    key = (month, year)
                    if key in seen:
                        continue
                    seen.add(key)

                    files.append({'url': href, 'month': month, 'year': year, 'ext': ext})
                    monthly_count += 1

                print(f"  → {monthly_count} Monthly Portfolio files kept for FY {fy_norm}.")

            # Sort chronologically
            files.sort(key=lambda x: (
                x['year'],
                _MONTH_ORDER.index(x['month']) if x['month'] in _MONTH_ORDER else 99
            ))

            print(f"\n[Groww] {len(files)} Monthly Portfolio files total (2018–2026):")
            for f in files:
                print(f"  {f['month']:<12} {f['year']}  →  {f['url'].split('/')[-1]}")

            return files

        except Exception as e:
            print(f"[!] Groww extraction error: {e}")
            self.page.screenshot(path="groww_error.png")
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 2 — download each file via requests
    # ──────────────────────────────────────────────────────────────────────────
    def download_selected_files(self, files, amc_slug):
        """
        Downloads each file with requests.get().

        Storage structure:
            storage/groww_mutual_fund/{year}/
                groww_mutual_fund_{Month}_{Year}.{ext}
        """
        base_storage = os.path.join("storage", amc_slug)
        downloaded   = 0
        skipped      = 0
        failed       = 0

        session = requests.Session()
        session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Referer": "https://growwmf.in/",
        })

        for file in files:
            url   = file['url']
            month = file['month']
            year  = file['year']
            ext   = file['ext']

            year_folder = os.path.join(base_storage, year)
            os.makedirs(year_folder, exist_ok=True)

            filename  = f"{amc_slug}_{month}_{year}.{ext}"
            save_path = os.path.join(year_folder, filename)

            if os.path.exists(save_path):
                print(f"  [skip] {month} {year} already exists.")
                skipped += 1
                continue

            try:
                print(f"  Downloading {month} {year} ...")
                resp = session.get(url, timeout=60, allow_redirects=True)
                resp.raise_for_status()

                # Guard: reject HTML error pages served with 200 status
                ct = resp.headers.get('Content-Type', '').lower()
                if 'html' in ct and len(resp.content) < 100_000:
                    print(f"  [!] HTML response for {month} {year} — skipping.")
                    failed += 1
                    continue

                with open(save_path, 'wb') as fh:
                    fh.write(resp.content)
                print(f"  ✓ Saved → {filename}  ({len(resp.content):,} bytes)")
                downloaded += 1
                time.sleep(0.4)

            except Exception as e:
                print(f"  [!] Failed {month} {year}: {e}")
                failed += 1

        print(
            f"\n[Groww] Done — {downloaded} new files saved, "
            f"{skipped} skipped, {failed} failed."
        )
