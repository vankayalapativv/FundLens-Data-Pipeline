import os
import re
import time
import requests
from core.base_driver import BaseAMCDriver

TARGET_YEARS = [str(y) for y in range(2018, 2027)]

# ── Month name → canonical form ───────────────────────────────────────────────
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

# ── Numeric month → canonical form (for DDMMYYYY compact labels) ──────────────
MONTH_NUM_MAP = {
    "01": "January",  "02": "February", "03": "March",
    "04": "April",    "05": "May",      "06": "June",
    "07": "July",     "08": "August",   "09": "September",
    "10": "October",  "11": "November", "12": "December",
}

_MONTH_RE = re.compile(
    r'\b(january|february|march|april|may|june|july|august|september|'
    r'october|november|december|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b',
    re.IGNORECASE,
)


def _parse_month_year(text: str):
    """
    Extract (month_canonical, year_str) from multiple label formats:

      Pass 1 — month name + 4-digit year (standard):
        'Monthly Portfolio - March 31, 2026'
        'Monthly Portfolio- October 31, 2019'   ← no space before dash
        'Monthly Portfolio ? January 31, 2019'  ← ? separator

      Pass 2 — compact DDMMYYYY (2018 legacy):
        'Portfolio Monthly 31012018'            → January 2018
        'FINAL Portfolio Monthly 31102018'      → October 2018

    Returns (None, None) if neither pass matches.
    """
    # Pass 1: month name present
    month_m = _MONTH_RE.search(text)
    year_m  = re.search(r'\b(20\d{2})\b', text)
    if month_m and year_m:
        month = MONTH_MAP.get(month_m.group(1).lower())
        if month:
            return month, year_m.group(1)

    # Pass 2: compact DDMMYYYY (e.g. "31012018" → day=31, month=01, year=2018)
    # Pattern: \b DD MM YYYY \b   where MM is captured, YYYY is captured
    compact = re.search(r'\b\d{2}(\d{2})(20\d{2})\b', text)
    if compact:
        month_num = compact.group(1)
        year      = compact.group(2)
        month     = MONTH_NUM_MAP.get(month_num)
        if month:
            return month, year

    return None, None


def _encode_url(url: str) -> str:
    """Encode spaces in Edelweiss URLs (they use spaces in file paths)."""
    return url.replace(' ', '%20')


class SiteDriver(BaseAMCDriver):

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 1 — Navigate Angular SPA tabs, iterate year dropdown, scrape links
    # ──────────────────────────────────────────────────────────────────────────
    def get_files(self):
        """
        Navigation steps (confirmed from HTML):
          1. Left sidebar  : .leftColDownloads ul.forLap li.tabmenu
                             → click 'Portfolio of scheme(s)'
          2. Inner tab     : #content_1 ul.flex.innerDownloadTabs li
                             → click 'Monthly Portfolio and Risk-o-Meter'
          3. Year dropdown : mat-select[placeholder='Select Year']
                             (Angular Material — opens CDK overlay with mat-option)
                             → iterate each year in TARGET_YEARS
          4. File list     : #content_1 ul.innerDownloadTabs li a[href]
                             → p.tabFontCss holds the display text

        Note: URLs contain spaces (e.g. '.../MONTHLY PORTFOLIO OF SCHEME/...')
              — they are percent-encoded before downloading.

        Returns list of dicts: {url, month, year, ext}
        """
        print("[Edelweiss] Starting extraction...")
        files = []
        seen  = set()

        try:
            # Angular app — wait for DOM + a key left-sidebar element
            self.page.wait_for_load_state("networkidle", timeout=30000)
            time.sleep(2)
            print("[Edelweiss] ✓ Page loaded.")

            # ── Step 1: Click "Portfolio of scheme(s)" left tab ───────────────
            self.page.locator(
                '.leftColDownloads ul.forLap li.tabmenu'
            ).filter(has_text="Portfolio of scheme(s)").first.click()
            print("[Edelweiss] ✓ Clicked 'Portfolio of scheme(s)' left tab.")
            time.sleep(1.5)

            # ── Step 2: Click "Monthly Portfolio and Risk-o-Meter" inner tab ──
            # The nav <ul> has classes 'flex innerDownloadTabs'; the file-list
            # <ul> has only 'innerDownloadTabs' — distinguish via the 'flex' class.
            self.page.locator(
                '#content_1 ul.flex li'
            ).filter(has_text="Monthly Portfolio and Risk-o-Meter").first.click()
            print("[Edelweiss] ✓ Clicked 'Monthly Portfolio and Risk-o-Meter' inner tab.")
            time.sleep(1.5)

            # ── Step 3: Read available years from the dropdown once ───────────
            year_dropdown = self.page.locator(
                'mat-select[placeholder="Select Year"]'
            )
            year_dropdown.click()
            time.sleep(0.8)
            self.page.wait_for_selector(
                '.cdk-overlay-container mat-option', timeout=8000
            )
            available_years = self.page.evaluate("""
                () => Array.from(
                    document.querySelectorAll('.cdk-overlay-container mat-option')
                ).map(o => o.innerText.trim()).filter(t => /^20\\d{2}$/.test(t))
            """)
            self.page.keyboard.press('Escape')
            time.sleep(0.5)

            years_to_scrape = [y for y in TARGET_YEARS if y in available_years]
            print(f"[Edelweiss] Dropdown years available : {available_years}")
            print(f"[Edelweiss] Years to scrape          : {years_to_scrape}")

            # ── Step 4: Iterate each year ─────────────────────────────────────
            for year in years_to_scrape:
                print(f"[Edelweiss] Processing year {year}...")

                # Open dropdown and select year
                year_dropdown.click()
                time.sleep(0.8)
                self.page.wait_for_selector(
                    '.cdk-overlay-container mat-option', timeout=8000
                )
                self.page.locator(
                    '.cdk-overlay-container mat-option'
                ).filter(has_text=year).first.click()
                time.sleep(1.5)  # Wait for Angular to re-render the file list

                # Scrape all Excel links for this year
                raw = self.page.evaluate("""
                    () => {
                        const results = [];
                        // ul.innerDownloadTabs li a[href] targets the file list;
                        // nav li items have no <a href> inside them.
                        document.querySelectorAll(
                            '#content_1 ul.innerDownloadTabs li a[href]'
                        ).forEach(a => {
                            const href = (a.getAttribute('href') || '').trim();
                            if (!href.match(/\\.(xls[xb]?)$/i)) return;
                            const p = a.querySelector('p.tabFontCss');
                            const text = p ? p.innerText.trim() : '';
                            if (href && text) results.push({ href, text });
                        });
                        return results;
                    }
                """)

                count = 0
                for entry in raw:
                    href = entry['href'].strip()
                    text = entry['text'].strip()

                    month, yr = _parse_month_year(text)
                    if not month or not yr:
                        print(f"  [skip] Unparseable: '{text}'")
                        continue

                    if yr not in TARGET_YEARS:
                        continue

                    # Deduplicate by URL
                    if href in seen:
                        continue
                    seen.add(href)

                    ext_m = re.search(r'\.(xls[xb]?)$', href, re.IGNORECASE)
                    ext   = ext_m.group(1).lower() if ext_m else 'xlsx'

                    files.append({
                        'url':   href,
                        'month': month,
                        'year':  yr,
                        'ext':   ext,
                    })
                    count += 1

                print(f"  {year}: {count} file(s).")

            print(f"[Edelweiss] {len(files)} total Excel files across target years.")
            return files

        except Exception as e:
            print(f"[!] Edelweiss extraction error: {e}")
            self.page.screenshot(path="edelweiss_error.png")
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 2 — Download each .xlsx directly via requests
    # ──────────────────────────────────────────────────────────────────────────
    def download_selected_files(self, files, amc_slug):
        """
        Downloads each Excel file directly (no ZIP involved).
        Spaces in Edelweiss URLs are percent-encoded before the request.

        Storage structure:
            storage/edelweiss_mutual_fund/{year}/
                edelweiss_mutual_fund_{Month}_{Year}.{ext}
        """
        base_storage = os.path.join("storage", amc_slug)
        downloaded   = 0
        skipped      = 0

        session = requests.Session()
        session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Referer": "https://www.edelweissmf.com/",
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
                encoded_url = _encode_url(url)
                resp = session.get(encoded_url, timeout=30)
                resp.raise_for_status()
                with open(save_path, 'wb') as fh:
                    fh.write(resp.content)
                print(f"  ✓ Saved → {filename}")
                downloaded += 1
                time.sleep(0.3)
            except Exception as e:
                print(f"  [!] Failed {month} {year}: {e}")
                continue

        print(f"\n[Edelweiss] Done — {downloaded} saved, {skipped} skipped.")
