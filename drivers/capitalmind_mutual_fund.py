import os
import re
import time
import requests
from core.base_driver import BaseAMCDriver
from utils.string_helpers import slugify

TARGET_YEARS = [str(y) for y in range(2018, 2027)]

BASE_URL = "https://capitalmindmf.com"

# ── Month name → canonical form ───────────────────────────────────────────────
MONTH_MAP = {
    "january": "January", "february": "February", "march": "March",
    "april": "April", "may": "May", "june": "June",
    "july": "July", "august": "August", "september": "September",
    "october": "October", "november": "November", "december": "December",
    "jan": "January", "feb": "February", "mar": "March",
    "apr": "April", "jun": "June", "jul": "July",
    "aug": "August", "sep": "September", "sept": "September",
    "oct": "October", "nov": "November", "dec": "December",
}

# ── Fund names (lowercase) that are NOT actively managed equity ───────────────
EQUITY_EXCLUDE = [
    "liquid", "overnight", "ultra short", "short term", "short duration",
    "medium duration", "long duration", "gilt", "corporate bond",
    "dynamic bond", "conservative hybrid", "balanced advantage",
    "arbitrage", "equity savings", "index", "nifty", "sensex", "etf",
    "credit risk", "debt", "income", "fixed maturity", "interval",
    "money market", "banking psu", "banking & psu", "multi asset",
]


def _is_equity_fund(fund_name: str) -> bool:
    """Return False if the fund name contains any debt/passive keyword."""
    t = fund_name.lower()
    return not any(exc in t for exc in EQUITY_EXCLUDE)


def _parse_label(label: str):
    """
    Parse a label like 'August 2025' or 'Aug 2025' or 'August-2025'
    into (month_canonical, year_str) or (None, None).
    Rejects section-header labels like 'FY 2025 - 2026'.
    """
    label = label.replace('-', ' ').strip()
    m = re.match(r'^([A-Za-z]+)\s+(\d{4})$', label)
    if not m:
        return None, None
    month_raw = m.group(1).lower()
    year      = m.group(2)
    month     = MONTH_MAP.get(month_raw)
    return month, year


class SiteDriver(BaseAMCDriver):

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 1 — Dismiss modal → click Monthly Portfolio tab → scrape DOM
    # ──────────────────────────────────────────────────────────────────────────
    def get_files(self):
        """
        Page structure (confirmed from HTML):
          • Modal   : #onload  →  button.blue-button  ("I AM NOT A US PERSON…")
          • Tab nav : #v-pills-home-tab5               ("Monthly Portfolio")
          • Content : #v-pills-tabContent5
              └─ .accordion-item  ×N
                   ├─ .accordion-header button   → fund name
                   └─ .about-text.mt-4           → one entry per month
                        ├─ h6                    → "August 2025"
                        └─ a.download-dotted-button → href

        Section-header rows (.about-text.mb-3) have h6 but NO download link
        — they are skipped automatically.

        Returns list of dicts:
            {url, fund_name, fund_slug, month, year, ext}
        """
        print("[Capitalmind] Starting extraction...")
        files = []
        seen  = set()

        try:
            # ── Wait for page load (site never reaches networkidle) ──────────
            self.page.wait_for_load_state("load", timeout=30000)
            time.sleep(3)
            print("[Capitalmind] ✓ Page loaded.")

            # ── Step 1: Dismiss declaration modal ────────────────────────────
            # Button HTML: <button class="btn blue-button …">I AM NOT A US PERSON…</button>
            try:
                self.page.wait_for_selector("#onload", timeout=8000)
                self.page.evaluate("""
                    () => {
                        const btn = document.querySelector('#onload button.blue-button');
                        if (btn) btn.click();
                    }
                """)
                print("[Capitalmind] ✓ Declaration modal dismissed.")
                time.sleep(1)
            except Exception:
                print("[Capitalmind] Modal not found or already closed.")

            # ── Step 2: Click 'Monthly Portfolio' tab (#v-pills-home-tab5) ───
            self.page.wait_for_selector("#v-pills-home-tab5", timeout=10000)
            self.page.evaluate(
                "document.querySelector('#v-pills-home-tab5').click()"
            )
            print("[Capitalmind] ✓ Monthly Portfolio tab clicked.")
            time.sleep(2)

            # ── Step 3: Scrape #v-pills-tabContent5 ─────────────────────────
            # All accordion body content is in the DOM even when collapsed,
            # so we can scrape without expanding each item.
            self.page.wait_for_selector("#v-pills-tabContent5", timeout=10000)

            raw = self.page.evaluate("""
                () => {
                    const results = [];
                    const pane = document.querySelector('#v-pills-tabContent5');
                    if (!pane) return results;

                    const items = pane.querySelectorAll('.accordion-item');
                    items.forEach(item => {
                        // Fund name from the accordion header button
                        const btn = item.querySelector(
                            '.accordion-header button'
                        );
                        const fundName = btn ? btn.innerText.trim() : '';
                        if (!fundName) return;

                        // Each .about-text.mt-4 block = one month/file entry.
                        // (.about-text.mb-3 blocks are section headers with no link.)
                        const blocks = item.querySelectorAll('.about-text.mt-4');
                        blocks.forEach(block => {
                            const h6 = block.querySelector('h6');
                            const label = h6 ? h6.innerText.trim() : '';

                            // The download link has class 'download-dotted-button'
                            const a = block.querySelector(
                                'a.download-dotted-button[href]'
                            );
                            if (!a) return;

                            const href = a.getAttribute('href') || '';
                            if (!href || href === '#' ||
                                href === 'null' || href.includes('null')) return;

                            results.push({ fundName, label, href });
                        });
                    });
                    return results;
                }
            """)

            print(f"[Capitalmind] Found {len(raw)} raw entries in DOM.")

            for entry in raw:
                fund_name = entry['fundName'].strip()
                label     = entry['label'].strip()
                href      = entry['href'].strip()

                if not fund_name or not label or not href:
                    continue

                # Resolve relative URLs
                if href.startswith('/'):
                    href = BASE_URL + href

                # Excel only
                href_clean = href.split('?')[0].lower()
                if not (href_clean.endswith('.xlsx') or
                        href_clean.endswith('.xls') or
                        href_clean.endswith('.xlsb')):
                    continue

                # Skip non-equity funds
                if not _is_equity_fund(fund_name):
                    print(f"  [skip non-equity] {fund_name}")
                    continue

                # Parse month / year — rejects "FY 2025 - 2026" style labels
                month, year = _parse_label(label)
                if not month or not year:
                    continue   # silently skip section headers & unrecognised labels

                # Year filter
                if year not in TARGET_YEARS:
                    continue

                # Deduplicate by URL
                if href in seen:
                    continue
                seen.add(href)

                ext_m = re.search(r'\.(xls[xb]?)$', href.split('?')[0],
                                  re.IGNORECASE)
                ext   = ext_m.group(1).lower() if ext_m else 'xlsx'

                files.append({
                    'url':       href,
                    'fund_name': fund_name,
                    'fund_slug': slugify(fund_name),
                    'month':     month,
                    'year':      year,
                    'ext':       ext,
                })

            # Summary
            from collections import Counter
            for name, n in sorted(Counter(f['fund_name'] for f in files).items()):
                print(f"  {name}: {n} file(s)")
            print(f"[Capitalmind] {len(files)} equity files in target years.")
            return files

        except Exception as e:
            print(f"[!] Capitalmind extraction error: {e}")
            self.page.screenshot(path="capitalmind_error.png")
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 2 — Download via requests
    # ──────────────────────────────────────────────────────────────────────────
    def download_selected_files(self, files, amc_slug):
        """
        Storage structure:
            storage/capitalmind_mutual_fund/{fund_slug}/{year}/
                capitalmind_mutual_fund_{fund_slug}_{Month}_{Year}.{ext}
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
            "Referer": "https://capitalmindmf.com/",
        })

        for file in files:
            url       = file['url']
            fund_name = file['fund_name']
            fund_slug = file['fund_slug']
            month     = file['month']
            year      = file['year']
            ext       = file['ext']

            year_folder = os.path.join(base_storage, fund_slug, year)
            os.makedirs(year_folder, exist_ok=True)

            filename  = f"{amc_slug}_{fund_slug}_{month}_{year}.{ext}"
            save_path = os.path.join(year_folder, filename)

            if os.path.exists(save_path):
                print(f"  [skip] {fund_name} {month} {year} already exists.")
                skipped += 1
                continue

            try:
                print(f"  Downloading {fund_name} | {month} {year} ...")
                resp = session.get(url, timeout=30)
                resp.raise_for_status()
                with open(save_path, 'wb') as f:
                    f.write(resp.content)
                print(f"  ✓ Saved → {filename}")
                downloaded += 1
                time.sleep(0.3)
            except Exception as e:
                print(f"  [!] Failed {fund_name} {month} {year}: {e}")
                continue

        print(f"[Capitalmind] Done — {downloaded} new files saved, "
              f"{skipped} skipped.")
