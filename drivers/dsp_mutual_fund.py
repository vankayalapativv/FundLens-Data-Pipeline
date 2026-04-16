import os
import re
import time
import zipfile
import requests
from core.base_driver import BaseAMCDriver

# January 2022 to present
TARGET_YEARS = [str(y) for y in range(2022, 2027)]

BASE_URL = "https://www.dspim.com"

# ── Month name → canonical form ───────────────────────────────────────────────
MONTH_MAP = {
    "january":   "January",  "february": "February", "march":    "March",
    "april":     "April",    "may":      "May",       "june":     "June",
    "july":      "July",     "august":   "August",    "september":"September",
    "october":   "October",  "november": "November",  "december": "December",
    "jan": "January",  "feb": "February", "mar": "March",
    "apr": "April",    "jun": "June",     "jul": "July",
    "aug": "August",   "sep": "September","sept":"September",
    "oct": "October",  "nov": "November", "dec": "December",
}

# Regex that matches any full or abbreviated month name
_MONTH_RE = re.compile(
    r'\b(january|february|march|april|may|june|july|august|september|'
    r'october|november|december|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b',
    re.IGNORECASE,
)


def _parse_month_year(text: str):
    """
    Extract (month_canonical, year_str) from link text such as:
        'Portfolio Details as on March 31, 2026'
        'Portfolio Details as on Jan 31, 2019'
        'Portfolio Details as on Apr 30, 2014'
    Returns (None, None) for (temp) entries or unparseable text.
    """
    if '(temp)' in text.lower():
        return None, None

    year_m = re.search(r'\b(20\d{2})\b', text)
    if not year_m:
        return None, None
    year = year_m.group(1)

    month_m = _MONTH_RE.search(text)
    if not month_m:
        return None, None

    month = MONTH_MAP.get(month_m.group(1).lower())
    return month, year


class SiteDriver(BaseAMCDriver):

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 1 — Scrape all ZIP links from the Month End Portfolio section
    # ──────────────────────────────────────────────────────────────────────────
    def get_files(self):
        """
        Page structure (from HTML):
            .faux-row.w-row  ×N
                └─ <a href="...zip">  Portfolio Details as on {Month} {DD}, {YYYY}

        Strategy:
          - Scrape every .faux-row.w-row a[href$='.zip'] pair
          - Parse month + year from link text
          - Skip (temp) entries and entries outside 2022–present
          - Deduplicate by URL

        Returns list of dicts: {url, month, year}
        """
        print("[DSP] Starting extraction...")
        files = []
        seen  = set()

        try:
            # Webflow site has persistent background requests — networkidle never fires.
            # Use 'load' (HTML + critical resources parsed) + sleep for JS render.
            self.page.wait_for_load_state("load", timeout=30000)
            time.sleep(4)
            print("[DSP] ✓ Page loaded.")

            raw = self.page.evaluate("""
                () => {
                    const results = [];
                    document.querySelectorAll('.faux-row.w-row').forEach(row => {
                        const a = row.querySelector('a[href]');
                        if (!a) return;
                        const href = (a.getAttribute('href') || '').trim();
                        if (!href.toLowerCase().endsWith('.zip')) return;
                        const text = a.innerText.trim();
                        if (text) results.push({ href, text });
                    });
                    return results;
                }
            """)

            print(f"[DSP] Found {len(raw)} ZIP link rows in DOM.")

            for entry in raw:
                href = entry['href'].strip()
                text = entry['text'].strip()

                if not href or not text:
                    continue

                # Resolve relative URLs
                if href.startswith('/'):
                    href = BASE_URL + href

                # Parse month/year (also skips (temp) entries)
                month, year = _parse_month_year(text)
                if not month or not year:
                    if '(temp)' not in text.lower():
                        print(f"  [skip] Unparseable: '{text}'")
                    continue

                # Year filter
                if year not in TARGET_YEARS:
                    continue

                # Deduplicate by URL
                if href in seen:
                    continue
                seen.add(href)

                files.append({'url': href, 'month': month, 'year': year})

            # Summary
            print(f"[DSP] {len(files)} ZIPs in target range (Jan 2022 – present):")
            for f in sorted(files, key=lambda x: (x['year'], x['month'])):
                print(f"  {f['month']} {f['year']}")

            return files

        except Exception as e:
            print(f"[!] DSP extraction error: {e}")
            self.page.screenshot(path="dsp_error.png")
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 2 — Download ZIPs, extract equity file, delete ZIP
    # ──────────────────────────────────────────────────────────────────────────
    def download_selected_files(self, files, amc_slug):
        """
        For each entry:
          1. Download the ZIP via requests
          2. Find the equity Excel file inside (filename contains 'equity'
             but not 'debt'; falls back to anything that isn't debt)
          3. Rename and save; delete the ZIP

        Storage structure:
            storage/dsp_mutual_fund/{year}/
                dsp_mutual_fund_{Month}_{Year}.{ext}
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
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Referer": "https://www.dspim.com/",
        })

        for file in files:
            url   = file['url']
            month = file['month']
            year  = file['year']

            year_folder = os.path.join(base_storage, year)
            os.makedirs(year_folder, exist_ok=True)

            base_name = f"{amc_slug}_{month}_{year}"

            # Skip if already saved (any Excel variant)
            if any(
                os.path.exists(os.path.join(year_folder, f"{base_name}.{ext}"))
                for ext in ('xlsx', 'xls', 'xlsb')
            ):
                print(f"  [skip] {month} {year} already exists.")
                skipped += 1
                continue

            zip_path = os.path.join(year_folder, f"{base_name}.zip")

            try:
                print(f"  Downloading {month} {year} ...")
                resp = session.get(url, timeout=60)
                resp.raise_for_status()
                with open(zip_path, 'wb') as fh:
                    fh.write(resp.content)

                # Extract equity file
                equity_path = self._extract_equity(zip_path, year_folder, base_name)
                if equity_path:
                    print(f"  ✓ Saved → {os.path.basename(equity_path)}")
                    downloaded += 1
                else:
                    print(f"  [!] No equity file found in ZIP for {month} {year}")
                    failed += 1

            except Exception as e:
                print(f"  [!] Failed {month} {year}: {e}")
                failed += 1

            finally:
                # Always clean up the ZIP
                if os.path.exists(zip_path):
                    os.remove(zip_path)

            time.sleep(0.4)

        print(f"\n[DSP] Done — {downloaded} saved, {skipped} skipped, {failed} failed.")

    # ──────────────────────────────────────────────────────────────────────────
    # Helper — extract the equity Excel from a ZIP
    # ──────────────────────────────────────────────────────────────────────────
    @staticmethod
    def _extract_equity(zip_path, dest_folder, base_name):
        """
        Open the ZIP and find the equity Excel file:
          1. Files with 'equity' in the basename (case-insensitive)
          2. Fallback: any Excel file whose name does NOT contain 'debt'
        Extracts, renames to base_name.{ext}, and returns the saved path.
        Returns None if nothing suitable is found or the ZIP is corrupt.
        """
        try:
            with zipfile.ZipFile(zip_path, 'r') as zf:
                # Collect all real Excel members (skip MACOSX metadata)
                members = [
                    m for m in zf.namelist()
                    if not m.startswith('__MACOSX')
                    and not os.path.basename(m).startswith('.')
                    and re.search(r'\.(xls[xb]?)$', m, re.IGNORECASE)
                ]

                if not members:
                    print(f"    [!] No Excel files found in ZIP.")
                    return None

                # Pass 1: explicit 'equity' label
                equity_files = [
                    m for m in members
                    if 'equity' in os.path.basename(m).lower()
                ]

                # Pass 2: exclude anything labelled 'debt'
                if not equity_files:
                    equity_files = [
                        m for m in members
                        if 'debt' not in os.path.basename(m).lower()
                    ]

                if not equity_files:
                    print(f"    [!] Could not identify equity file. "
                          f"Contents: {[os.path.basename(m) for m in members]}")
                    return None

                member = equity_files[0]
                ext_m  = re.search(r'\.(xls[xb]?)$', member, re.IGNORECASE)
                ext    = ext_m.group(1).lower() if ext_m else 'xlsx'

                final_path = os.path.join(dest_folder, f"{base_name}.{ext}")
                with zf.open(member) as src, open(final_path, 'wb') as dst:
                    dst.write(src.read())

                return final_path

        except zipfile.BadZipFile:
            print(f"    [!] Corrupt ZIP: {os.path.basename(zip_path)}")
            return None
