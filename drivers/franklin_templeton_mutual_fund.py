"""
drivers/franklin_templeton_mutual_fund.py
─────────────────────────────────────────
Scraper for Franklin Templeton Mutual Fund Monthly Portfolio Disclosures.

Website: https://www.franklintempletonindia.com/reports

Page structure (Angular SPA):
  Left  → #scroll-bar-report > #v-pills-tab  button.nav-link × 27
  Right → #report-tabs > ft-document-panel > .accordion > table > tbody > tr > td > a[href]

Strategy:
  1. Wait for page to finish loading (load + sleep — Angular keeps network busy)
  2. Wait for #scroll-bar-report to appear (confirms the correct sub-page rendered)
  3. Click "Monthly Portfolio Disclosure" button in the left sidebar
  4. Wait for #report-tabs to populate with download links
  5. Scrape all <a href> tags from #report-tabs
  6. Resolve relative URLs → https://www.franklintempletonindia.com/{href}
  7. Percent-encode spaces (some old filenames contain literal spaces)
  8. Parse month + year from link text; fall back to href filename
  9. Deduplicate by (month, year) — site has occasional duplicate entries
  10. Download via requests.get()

Link text formats seen on the page:
  "ISIN as on 31 March 2026"                    → March 2026
  "ISIN Report - March 2018 ( Uploaded on ... )" → March 2018
  "ISIN Report - August 2021 (Uploaded on ...)"  → August 2021
  "ISIN Report - January 2018 (Uploaded on 09-Feb-18)" → January 2018

Storage:
  storage/franklin_templeton_mutual_fund/{year}/
      franklin_templeton_mutual_fund_{Month}_{Year}.{ext}
"""

import os
import re
import time
import requests
from core.base_driver import BaseAMCDriver

TARGET_YEARS = [str(y) for y in range(2018, 2027)]

BASE_URL = "https://www.franklintempletonindia.com"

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


def _parse_month_year(text: str):
    """
    Extract (month_canonical, year_str) from strings like:
      'ISIN as on 31 March 2026'
      'ISIN Report - March 2018 ( Uploaded on 10 April 2018 )'
      'ISIN Report - January 2018 (Uploaded on 09-Feb-18)'
    Picks the FIRST year (≥2000) and the FIRST month in the string.
    Returns (None, None) if either cannot be found.
    """
    year_m = re.search(r'\b(20\d{2})\b', text)
    if not year_m:
        return None, None

    month_m = _MONTH_RE.search(text)
    if not month_m:
        return None, None

    month = MONTH_MAP.get(month_m.group(1).lower())
    return month, year_m.group(1)


class SiteDriver(BaseAMCDriver):

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 1 — click Monthly Portfolio Disclosure tab, scrape download links
    # ──────────────────────────────────────────────────────────────────────────
    def get_files(self):
        """
        Returns list of dicts: {url, month, year, ext}
        """
        print("[FT] Starting extraction...")
        files   = []
        seen    = set()   # (month, year) pairs — avoid duplicates

        try:
            # ── Step 1: Wait for Angular to finish rendering ──────────────────
            print("[FT] Waiting for page load...")
            self.page.wait_for_load_state("load", timeout=60000)
            time.sleep(5)
            print("[FT] ✓ Initial load complete.")

            # ── Step 2: Confirm the reports sidebar is present ────────────────
            # The sidebar (#scroll-bar-report) only appears on the correct page.
            # If we're on a generic SPA shell it may not be visible yet.
            try:
                self.page.wait_for_selector(
                    '#scroll-bar-report', timeout=15000
                )
                print("[FT] ✓ Reports sidebar visible.")
            except Exception:
                # Angular may still be routing — give it more time
                time.sleep(5)
                if not self.page.query_selector('#scroll-bar-report'):
                    print("[FT] ⚠ Sidebar not found — screenshot saved.")
                    self.page.screenshot(path="ft_error_no_sidebar.png")
                    return []

            # ── Step 3: Click "Monthly Portfolio Disclosure" button ───────────
            # Buttons are plain <button class="nav-link"> with leading/trailing
            # whitespace inside the text.  Playwright's has_text matches
            # substring so "Monthly Portfolio Disclosure" will match.
            tab_btn = self.page.locator(
                '#v-pills-tab button.nav-link',
                has_text='Monthly Portfolio Disclosure'
            )

            if tab_btn.count() == 0:
                # Broader fallback: any nav-link anywhere on the page
                tab_btn = self.page.locator(
                    'button.nav-link',
                    has_text='Monthly Portfolio Disclosure'
                )

            tab_btn.first.scroll_into_view_if_needed()
            tab_btn.first.click()
            print("[FT] ✓ 'Monthly Portfolio Disclosure' tab clicked.")

            # ── Step 4: Wait for the right-side content panel to populate ─────
            # After clicking the button, Angular fetches and renders the table
            # inside #report-tabs (NOT inside a Bootstrap .tab-pane).
            try:
                self.page.wait_for_selector(
                    '#report-tabs a[href]',
                    timeout=20000
                )
                print("[FT] ✓ Download links appeared in #report-tabs.")
            except Exception:
                # Angular sometimes renders slowly; one more sleep and retry
                time.sleep(5)
                if not self.page.query_selector('#report-tabs a[href]'):
                    print("[FT] ⚠ No links found in #report-tabs after wait.")
                    self.page.screenshot(path="ft_error_no_links.png")
                    return []

            # ── Step 5: Scrape every <a href> from the content panel ──────────
            raw = self.page.evaluate("""
                () => {
                    const panel = document.querySelector('#report-tabs');
                    if (!panel) return [];
                    return Array.from(panel.querySelectorAll('a[href]')).map(a => ({
                        href: (a.getAttribute('href') || '').trim(),
                        text: a.innerText.trim()
                    }));
                }
            """)

            print(f"[FT] {len(raw)} anchor tags found in #report-tabs.")

            for item in raw:
                href = item['href'].strip()
                text = item['text'].strip()

                if not href:
                    continue

                # ── Extension filter (.xls / .xlsx / .xlsb) ──────────────────
                # Some hrefs have spaces e.g. "ISIN as on 31 Oct 2018-xxx.xlsx"
                # Strip spaces for the extension check, then encode them later.
                ext_m = re.search(r'\.(xls[xb]?)$', href, re.IGNORECASE)
                if not ext_m:
                    continue
                ext = ext_m.group(1).lower()

                # ── Resolve to full URL ───────────────────────────────────────
                # hrefs are relative without leading slash:
                #   "download/en-in/monthly-portfolio-dsclr/{uuid}/{file}.xlsx"
                if href.startswith('http'):
                    full_url = href
                elif href.startswith('/'):
                    full_url = BASE_URL + href
                else:
                    full_url = BASE_URL + '/' + href

                # Percent-encode spaces (some old filenames contain them)
                full_url = full_url.replace(' ', '%20')

                # ── Parse month + year from link text, fall back to URL ───────
                month, year = _parse_month_year(text)
                if not month or not year:
                    month, year = _parse_month_year(href)
                if not month or not year:
                    # Empty-text links are icon-only duplicates — skip silently.
                    if text:
                        print(f"  [skip] Cannot parse date → text='{text[:60]}'")
                    continue

                # ── Year filter ───────────────────────────────────────────────
                if year not in TARGET_YEARS:
                    continue

                # ── Deduplicate by (month, year) ──────────────────────────────
                # The site has some duplicate entries (two Jan-2018 rows, etc.)
                key = (month, year)
                if key in seen:
                    continue
                seen.add(key)

                files.append({'url': full_url, 'month': month, 'year': year, 'ext': ext})

            # Sort chronologically for a readable log
            _MONTH_ORDER = [
                "January", "February", "March", "April", "May", "June",
                "July", "August", "September", "October", "November", "December"
            ]
            files.sort(key=lambda x: (x['year'], _MONTH_ORDER.index(x['month'])
                                      if x['month'] in _MONTH_ORDER else 99))
            print(f"\n[FT] {len(files)} files in target years (2018–2026):")
            for f in files:
                print(f"  {f['month']:<12} {f['year']}  →  {f['url'].split('/')[-1]}")

            return files

        except Exception as e:
            print(f"[!] Franklin Templeton extraction error: {e}")
            self.page.screenshot(path="ft_error.png")
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 2 — download each file via requests
    # ──────────────────────────────────────────────────────────────────────────
    def download_selected_files(self, files, amc_slug):
        """
        Downloads each file with requests.get().

        Storage structure:
            storage/franklin_templeton_mutual_fund/{year}/
                franklin_templeton_mutual_fund_{Month}_{Year}.{ext}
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
            "Referer": "https://www.franklintempletonindia.com/",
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
                    print(f"  [!] HTML response for {month} {year} (likely 404 page) — skipping.")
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
            f"\n[FT] Done — {downloaded} new files saved, "
            f"{skipped} skipped, {failed} failed."
        )
