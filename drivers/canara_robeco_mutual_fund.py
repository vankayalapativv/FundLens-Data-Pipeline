import os
import re
import time
import requests
from core.base_driver import BaseAMCDriver
from utils.string_helpers import slugify

TARGET_YEARS = [str(y) for y in range(2018, 2027)]

# Base URL for direct pagination navigation
BASE_URL = (
    "https://www.canararobeco.com/documents/statutory-disclosures/"
    "scheme-dashboard/scheme-monthly-portfolio/"
)

MONTH_NUM_TO_NAME = {
    "01": "January",  "02": "February", "03": "March",
    "04": "April",    "05": "May",       "06": "June",
    "07": "July",     "08": "August",    "09": "September",
    "10": "October",  "11": "November",  "12": "December",
}

# ── Consolidated monthly portfolio titles (2018 – Aug 2021) ──────────────────
# During this period Canara Robeco published ONE file covering all equity funds.
CONSOLIDATED_PATTERNS = [
    "monthly portfolio all equity",
    "crmf monthly portfolio",
    "isin report",
    "all equity scheme",
]

# ── Substrings (lowercase) that INCLUDE a fund as actively managed equity ───
EQUITY_INCLUDE = [
    "flexi cap",
    "small cap",
    "value fund",
    "large & mid cap",
    "mid cap",
    "large cap",
    "infrastructure",
    "banking and financial services",
    "manufacturing fund",
    "consumer trends",
]

# ── Substrings (lowercase) that EXCLUDE a fund (debt / passive / other) ────
EQUITY_EXCLUDE = [
    "multi cap",
    "liquid fund",
    "overnight fund",
    "ultra short term",
    "short term fund",
    "short duration",
    "medium duration",
    "long duration",
    "gilt fund",
    "corporate bond",
    "dynamic bond",
    "conservative hybrid",
    "balanced advantage",
    "arbitrage",
    "equity savings",
    "index fund",
    "nifty",
    "sensex",
    "etf",
    "credit risk",
    "banking psu",
    "banking & psu",
    "interval fund",
    "fixed maturity",
    "debt",
    "income fund",
    "elss",
    "equity hybrid",
    "aggressive hybrid",
    "equity tax saver",
]


def _is_consolidated(title: str) -> bool:
    """Return True if the title matches the pre-Aug-2021 consolidated portfolio file."""
    t = title.lower()
    return any(pat in t for pat in CONSOLIDATED_PATTERNS)


def _is_active_equity(title: str) -> bool:
    """Return True if the link title represents an actively managed equity fund."""
    t = title.lower()
    if any(exc in t for exc in EQUITY_EXCLUDE):
        return False
    return any(inc in t for inc in EQUITY_INCLUDE)


def _parse_fund_name(title: str):
    """
    Robustly extract the fund name from titles that follow several formats:

        'LC – Canara Robeco Blue Chip Equity Fund – Mar 2022'
        'MD- Canara Robeco Mid Cap Fund – Dec 2022'    ← no space before hyphen
        'CF – Canara Robeco Consumer Trends Fund -Feb 2023'  ← date uses '-' not '–'
        'MD- Canara Robeco Mid Cap Fund -May 2023'     ← both problems at once
        'IN – Canara Robeco Infrastructure – March-2026'

    Strategy (strip from both ends):
        1. Strip leading code prefix  e.g. "LC – "  "MD- "  "CF – "
        2. Strip trailing date suffix e.g. "– Mar 2022"  "-Feb 2023"  "– July-2025"

    Returns None if 'canara robeco' is not present in the result.
    """
    t = title.strip()

    # Step 1 — remove leading code: 1–4 letters then optional spaces + any dash variant
    #   matches "LC – "  "MD- "  "IN – "  "CF – "  etc.
    t = re.sub(r'^[A-Za-z]{1,4}\s*[-–—]+\s*', '', t).strip()

    # Step 2 — remove trailing date: optional dash + month word + separator + 2–4 digit year
    #   handles: "– Mar 2022"  "-Feb 2023"  "– July-2025"  "– March-2026"  "– Mar 23"
    t = re.sub(r'\s*[-–—]?\s*[A-Za-z]+[\s-]\d{2,4}$', '', t).strip()

    if not t or 'canara robeco' not in t.lower():
        return None
    return t


def _scrape_links(page) -> list:
    """Return all {href, title} dicts from the results panel on the current page."""
    return page.evaluate("""
        () => Array.from(
            document.querySelectorAll(
                '.form-container-right-card-pdf .pdf-item a.pdf-title'
            )
        ).map(a => ({
            href:  a.getAttribute('href') || '',
            title: (a.getAttribute('aria-label') || a.innerText).trim()
        }))
    """)


def _has_next_page(page) -> bool:
    """Return True if a '.custom-pagination a.next' link exists on the page."""
    return page.evaluate("""
        () => !!document.querySelector('.custom-pagination a.next')
    """)


def _has_results(page) -> bool:
    """Return True if at least one .pdf-item exists in the results panel."""
    return page.evaluate("""
        () => document.querySelectorAll(
            '.form-container-right-card-pdf .pdf-item'
        ).length > 0
    """)


class SiteDriver(BaseAMCDriver):

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 1 — Navigate every Year × Month × Page directly via URL
    # ──────────────────────────────────────────────────────────────────────────
    def get_files(self):
        """
        Iterates every combination of year, month, and pagination page by
        constructing the URL directly:

            {BASE_URL}?filteryear={year}&filtermonth={month}&pagination={page}

        This avoids dropdown-state issues and reliably covers ALL pages because
        the pagination HTML is:

            <div class="custom-pagination">
              <a class="active" href="...?pagination=1">1</a>
              <a class=""       href="...?pagination=2">2</a>
              <a class="next"   href="...?pagination=2">›</a>
            </div>

        We keep navigating to page+1 while '.custom-pagination a.next' exists.

        Returns list of dicts:
            {url, fund_name, fund_slug, month, year, ext, consolidated}
        """
        print("[Canara] Starting extraction...")
        files = []
        seen  = set()

        for year in TARGET_YEARS:
            print(f"[Canara] Processing year {year}...")

            for month_num in [f"{m:02d}" for m in range(1, 13)]:
                month_name  = MONTH_NUM_TO_NAME[month_num]
                page_num    = 1
                pages_done  = 0
                found_month = 0

                while True:
                    nav_url = (
                        f"{BASE_URL}"
                        f"?filteryear={year}&filtermonth={month_num}"
                        f"&pagination={page_num}"
                    )

                    try:
                        self.page.goto(nav_url, timeout=30000)
                        self.page.wait_for_load_state("networkidle", timeout=20000)
                    except Exception as e:
                        print(f"  [!] Navigation error {month_name} {year} "
                              f"p{page_num}: {e}")
                        break

                    # No results for this month/year → move on
                    if not _has_results(self.page):
                        break

                    pages_done += 1
                    links = _scrape_links(self.page)

                    for link in links:
                        href  = link['href'].strip()
                        title = link['title']

                        # Excel only
                        href_clean = href.split('?')[0].lower()
                        if not (href_clean.endswith('.xlsx') or
                                href_clean.endswith('.xls') or
                                href_clean.endswith('.xlsb')):
                            continue

                        # ── Determine file type ───────────────────────────────
                        if _is_consolidated(title):
                            is_consolidated = True
                            fund_name = "All Equity Schemes"
                            fund_slug = "all_equity_schemes"
                        elif _is_active_equity(title):
                            is_consolidated = False
                            fund_name = _parse_fund_name(title)
                            if not fund_name:
                                print(f"  [skip] Unrecognised title: '{title}'")
                                continue
                            fund_slug = slugify(fund_name)
                        else:
                            continue

                        # Deduplicate by URL
                        if href in seen:
                            continue
                        seen.add(href)

                        ext_m = re.search(r'\.(xls[xb]?)$',
                                          href.split('?')[0], re.IGNORECASE)
                        ext = ext_m.group(1).lower() if ext_m else 'xlsx'

                        files.append({
                            'url':          href,
                            'fund_name':    fund_name,
                            'fund_slug':    fund_slug,
                            'month':        month_name,
                            'year':         year,
                            'ext':          ext,
                            'consolidated': is_consolidated,
                        })
                        found_month += 1

                    # ── Advance to next pagination page if available ──────────
                    if _has_next_page(self.page):
                        page_num += 1
                    else:
                        break  # Last page for this month/year

                if found_month:
                    print(f"  {month_name} {year}: {found_month} file(s) "
                          f"across {pages_done} page(s).")

        consolidated_count = sum(1 for f in files if f['consolidated'])
        per_fund_count     = sum(1 for f in files if not f['consolidated'])
        print(f"[Canara] {len(files)} total files "
              f"({consolidated_count} consolidated, {per_fund_count} per-fund).")
        return files

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 2 — Download via requests (no browser needed)
    # ──────────────────────────────────────────────────────────────────────────
    def download_selected_files(self, files, amc_slug):
        """
        Storage structure:

          Consolidated (2018–Aug 2021):
            storage/canara_robeco_mutual_fund/{year}/
                canara_robeco_mutual_fund_{Month}_{Year}.{ext}

          Per-fund (post Aug 2021):
            storage/canara_robeco_mutual_fund/{fund_slug}/{year}/
                canara_robeco_mutual_fund_{fund_slug}_{Month}_{Year}.{ext}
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
            "Referer": "https://www.canararobeco.com/",
        })

        for file in files:
            url          = file['url']
            fund_name    = file['fund_name']
            fund_slug    = file['fund_slug']
            month        = file['month']
            year         = file['year']
            ext          = file['ext']
            consolidated = file['consolidated']

            if consolidated:
                year_folder = os.path.join(base_storage, year)
                filename    = f"{amc_slug}_{month}_{year}.{ext}"
            else:
                year_folder = os.path.join(base_storage, fund_slug, year)
                filename    = f"{amc_slug}_{fund_slug}_{month}_{year}.{ext}"

            os.makedirs(year_folder, exist_ok=True)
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

        print(f"[Canara] Done — {downloaded} new files saved, {skipped} skipped.")
