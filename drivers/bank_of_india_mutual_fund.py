import os
import re
import time
import requests
from core.base_driver import BaseAMCDriver

TARGET_YEARS = [str(y) for y in range(2018, 2027)]

# Full month names checked first so "MARCH" wins over the abbrev "MAR"
MONTH_MAP = {
    "JANUARY": "January", "FEBRUARY": "February", "MARCH": "March",
    "APRIL": "April", "MAY": "May", "JUNE": "June",
    "JULY": "July", "AUGUST": "August", "SEPTEMBER": "September",
    "OCTOBER": "October",   "NOVEMBER": "November",  "DECEMBER": "December",
    "JAN": "January",  "FEB": "February", "MAR": "March",
    "APR": "April",    "JUN": "June",     "JUL": "July",
    "AUG": "August",   "SEP": "September","SEPT": "September",
    "OCT": "October",  "NOV": "November", "DEC": "December",
}

MONTH_KEYS_ORDERED = [
    "JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE",
    "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER",
    "JAN", "FEB", "MAR", "APR", "JUN", "JUL",
    "AUG", "SEP", "SEPT", "OCT", "NOV", "DEC",
]


def _parse_month(text: str):
    """Return canonical month name from upper-cased link text, or None."""
    t = text.upper()
    for key in MONTH_KEYS_ORDERED:
        if re.search(r'\b' + key + r'\b', t):
            return MONTH_MAP[key]
    return None


class SiteDriver(BaseAMCDriver):

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 1 — Scrape all Monthly Portfolio links directly from the DOM
    # ──────────────────────────────────────────────────────────────────────────
    def get_files(self):
        """
        Selects a broad date range, clicks the Search button inside the
        'Monthly Portfolio' (t2) panel, then extracts ALL result links from
        the DOM (pagination only toggles display:none — everything is present).

        Returns a list of dicts: {url, month, year, ext}
        """
        print("[BOI] Starting extraction...")
        try:
            # BOI has persistent background requests that prevent networkidle
            # from ever firing — use 'load' + a short sleep instead.
            print("[BOI] Waiting for page load...")
            self.page.wait_for_load_state("load", timeout=30000)
            time.sleep(3)  # Allow jQuery / datepicker to fully initialise

            # ── Step 1: Make sure the Monthly Portfolio tab (t2) is active ──
            # The tab link is <a href="#t2"> inside the tabs nav.
            try:
                tab = self.page.locator('a[href="#t2"]')
                tab.wait_for(state="visible", timeout=8000)
                tab.click()
                print("[BOI] ✓ Monthly Portfolio tab clicked.")
                time.sleep(1)
            except Exception:
                print("[BOI] Tab not found or already active — continuing.")

            # ── Step 2: Set date range via JS ────────────────────────────────
            # Both inputs are readonly jQuery datepickers; we bypass readonly
            # and set their values directly, then trigger the change event so
            # any bound jQuery listeners pick up the new values.
            today = time.strftime("%d/%m/%Y")
            self.page.evaluate(f"""
                () => {{
                    const panel = document.querySelector('[data-placeholder-label="t2"]')
                                  || document;
                    const from = panel.querySelector('.fromDate');
                    const to   = panel.querySelector('.toDate');
                    if (from) {{
                        from.removeAttribute('readonly');
                        from.value = '01/01/2018';
                        from.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                    if (to) {{
                        to.removeAttribute('readonly');
                        to.value = '{today}';
                        to.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                }}
            """)
            print(f"[BOI] ✓ Date range set: 01/01/2018 → {today}")
            time.sleep(0.5)

            # ── Step 3: Click the Search button inside the t2 panel ──────────
            search_btn = self.page.locator(
                '[data-placeholder-label="t2"] #SearchNoCategory'
            )
            # Fallback: bare ID selector if the panel wrapper isn't found
            if search_btn.count() == 0:
                search_btn = self.page.locator('#SearchNoCategory')
            search_btn.scroll_into_view_if_needed()
            search_btn.click()
            print("[BOI] ✓ Search button clicked — waiting for results...")
            time.sleep(3)  # Give the server time to return results

            # ── Step 4: Wait for at least one result row ─────────────────────
            self.page.wait_for_selector(
                'tbody#Documents tr',
                timeout=20000
            )
            print("[BOI] ✓ Table ready.")

            # Pull ALL <a> tags — hidden rows (display:none) are still in DOM.
            # Try the scoped panel first; fall back to document-level tbody.
            raw = self.page.evaluate("""
                () => {
                    const panel = document.querySelector(
                        '[data-placeholder-label="t2"]'
                    ) || document;
                    return Array.from(
                        panel.querySelectorAll('tbody#Documents tr td a')
                    ).map(a => ({
                        href: a.getAttribute('href') || '',
                        text: a.innerText.trim()
                    }));
                }
            """)
            print(f"[BOI] Found {len(raw)} total rows in DOM.")

            files = []
            for item in raw:
                href = item['href']
                text = item['text'].upper()

                # Keep only 'MONTHLY-PORTFOLIO' entries (skip factsheets, PDFs)
                if 'MONTHLY-PORTFOLIO' not in text.replace(' ', '-'):
                    continue

                # Strip query string before checking extension.
                # BOI URLs end with ?sfvrsn=... so a bare $ anchor would miss them.
                # e.g. https://www.boimf.in/docs/.../march-2026.xlsx?sfvrsn=51f25b7_5
                href_clean = href.split('?')[0]

                # Excel only (.xls / .xlsx / .xlsb)
                ext_m = re.search(r'\.(xls[xb]?)$', href_clean, re.IGNORECASE)
                if not ext_m:
                    continue
                ext = ext_m.group(1).lower()

                # Year filter
                year_m = re.search(r'\b(20\d{2})\b', text)
                if not year_m:
                    continue
                year = year_m.group(1)
                if year not in TARGET_YEARS:
                    continue

                # Month
                month = _parse_month(text)
                if not month:
                    print(f"  [!] Could not parse month from: '{item['text']}'")
                    continue

                files.append({'url': href, 'month': month, 'year': year, 'ext': ext})

            print(f"[BOI] {len(files)} Monthly Portfolio Excel files in target years.")
            return files

        except Exception as e:
            print(f"[!] BOI extraction error: {e}")
            self.page.screenshot(path="boi_error.png")
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 2 — Download each file directly via requests (no browser needed)
    # ──────────────────────────────────────────────────────────────────────────
    def download_selected_files(self, files, amc_slug):
        """
        Downloads each file with requests.get().

        Storage structure:
            storage/bank_of_india_mutual_fund/{year}/
                bank_of_india_mutual_fund_{Month}_{Year}.{ext}
        """
        base_storage = os.path.join("storage", amc_slug)
        downloaded = 0
        skipped    = 0

        session = requests.Session()
        session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Referer": "https://www.boimf.in/",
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
                resp = session.get(url, timeout=30)
                resp.raise_for_status()
                with open(save_path, 'wb') as f:
                    f.write(resp.content)
                print(f"  ✓ Saved → {filename}")
                downloaded += 1
                time.sleep(0.3)
            except Exception as e:
                print(f"  [!] Failed {month} {year}: {e}")
                continue

        print(f"[BOI] Done — {downloaded} new files saved, {skipped} skipped.")
