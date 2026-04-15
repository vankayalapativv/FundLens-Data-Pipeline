import os
import re
import time
from core.base_driver import BaseAMCDriver
from utils.string_helpers import slugify

TARGET_YEARS = [str(y) for y in range(2018, 2027)]

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]

# ─── Actively managed EQUITY funds only ───────────────────────────────────────
# Excluded from this list:
#   • Index funds  (anything with "Index Fund", "Nifty", "BSE" in name)
#   • ETFs         (anything ending in "ETF")
#   • Debt funds   (Gilt, Duration, Liquid, Money Market, Credit Risk, etc.)
#   • Hybrid funds (Conservative Hybrid, Aggressive Hybrid, Balanced Advantage, etc.)
#   • FOFs         (Gold ETF FOF, Silver ETF FOF, Multi-Asset Passive FOF, etc.)
#   • Fixed Term / Fixed Maturity Plans
#   • Arbitrage / Equity Savings
# ──────────────────────────────────────────────────────────────────────────────
ACTIVE_EQUITY_FUNDS = [
    "Bandhan Healthcare Fund",
    "Bandhan Small Cap Fund",
    "Bandhan Midcap Fund",
    "Bandhan Large Cap Fund",
    "Bandhan Large and Mid Cap Fund",
    "Bandhan Flexi Cap Fund",
    "Bandhan Focused Fund",
    "Bandhan Value Fund",
    "Bandhan Infrastructure Fund",
    "Bandhan Innovation Fund",
    "Bandhan Business Cycle Fund",
    "Bandhan Financial Services Fund",
    "Bandhan Multi Cap Fund",
    "Bandhan Transportation And Logistics Fund",
]


class SiteDriver(BaseAMCDriver):

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 1 — Dismiss overlay, wait for page, return fund list
    # ──────────────────────────────────────────────────────────────────────────
    def get_files(self):
        """
        Waits for the page's React content to fully render, dismisses the
        CleverTap push-notification overlay (if present), then returns the
        list of actively managed equity fund names to be processed.
        """
        print("[Bandhan] Starting setup...")
        try:
            # Step 1: Wait for the network to go idle — this ensures the SPA
            # has finished all its initial API/data fetches and rendered content.
            print("[Bandhan] Waiting for page to fully render (networkidle)...")
            self.page.wait_for_load_state("networkidle", timeout=60000)
            print(f"[Bandhan] Current URL after load: {self.page.url}")
            print(f"[Bandhan] Page title: {self.page.title()}")

            # Step 2: Dismiss CleverTap push notification overlay if it appears
            try:
                cancel_btn = self.page.locator("#wzrk-cancel")
                cancel_btn.wait_for(state="visible", timeout=8000)
                cancel_btn.click()
                print("[Bandhan] ✓ Push notification dismissed.")
                time.sleep(0.8)
                # After dismissal, wait for the network to settle again
                self.page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass  # Dialog didn't appear — that's fine

            # Step 3: Confirm there is actual content on the page
            body_text = self.page.evaluate("() => document.body.innerText.slice(0, 300)")
            print(f"[Bandhan] Body preview: {body_text!r}")

            print(f"[Bandhan] ✓ Ready — will process {len(ACTIVE_EQUITY_FUNDS)} active equity funds.")
            return ACTIVE_EQUITY_FUNDS

        except Exception as e:
            print(f"[!] Bandhan setup error: {e}")
            self.page.screenshot(path="bandhan_error.png")
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # PHASE 2 — Per-fund: select → read entries → download
    # ──────────────────────────────────────────────────────────────────────────
    def download_selected_files(self, fund_names, amc_slug):
        """
        For every active equity fund:
          1. Click the readonly 'All Funds' input to open the dropdown.
          2. Wait for <li> items to appear, then click the exact fund name.
          3. For each file entry in TARGET_YEARS, trigger a browser download
             via page.expect_download() and save it.

        Storage structure:
            storage/bandhan_mutual_fund/{fund_slug}/{year}/
                bandhan_mutual_fund_{fund_slug}_{Month}_{Year}.xlsx
        """
        TARGET_URL   = "https://bandhanmutual.com/downloads/other-disclosures"
        base_storage = os.path.join("storage", amc_slug)

        for fund_name in fund_names:
            fund_slug = slugify(fund_name)
            print(f"\n[Bandhan] ── Processing: {fund_name}")

            try:
                # ── Guard: navigate back if redirected away ────────────
                if TARGET_URL not in self.page.url:
                    print(f"  [!] Off-page ({self.page.url}) — navigating back...")
                    self.page.goto(TARGET_URL, wait_until="networkidle", timeout=30000)
                    try:
                        btn = self.page.locator("#wzrk-cancel")
                        btn.wait_for(state="visible", timeout=6000)
                        btn.click()
                        time.sleep(0.8)
                    except Exception:
                        pass
                    time.sleep(1)

                # ── Step 1: Click the readonly input to open the dropdown ──
                dropdown = self.page.locator("input[readonly]").last
                dropdown.scroll_into_view_if_needed()
                dropdown.click()
                time.sleep(0.8)

                # ── Step 2: Wait for fund <li> items to appear ────────
                try:
                    self.page.wait_for_selector("ul li", timeout=6000)
                except Exception:
                    print(f"  [!] Dropdown list did not open — skipping '{fund_name}'.")
                    continue

                # ── Step 3: Click the exact fund name in the list ─────
                clicked = self.page.evaluate("""
                    (fundName) => {
                        for (const li of document.querySelectorAll('ul li')) {
                            if (li.closest('header, nav')) continue;
                            if (li.innerText.trim() === fundName) {
                                li.scrollIntoView({ block: 'nearest' });
                                li.click();
                                return true;
                            }
                        }
                        return false;
                    }
                """, fund_name)

                if not clicked:
                    print(f"  [!] '{fund_name}' not found in dropdown — skipping.")
                    continue

                print(f"  ✓ Fund selected.")
                time.sleep(1.5)  # let the file list render

                # ── Step 4: Wait for file entries ─────────────────────
                # HTML: div.flex.flex-col.gap-6 > div.cursor-pointer (each row)
                try:
                    self.page.wait_for_selector(
                        "div.flex.flex-col.gap-6 > div.cursor-pointer",
                        timeout=10000
                    )
                except Exception:
                    print(f"  [!] No file entries appeared for '{fund_name}' — skipping.")
                    continue

                file_divs = self.page.locator(
                    "div.flex.flex-col.gap-6 > div.cursor-pointer"
                )
                total = file_divs.count()
                print(f"  Found {total} file entries.")

                # ── Step 5: Download each entry in TARGET_YEARS ───────
                downloaded = 0
                for idx in range(total):
                    try:
                        div   = file_divs.nth(idx)
                        label = div.locator("p").first.inner_text().strip()

                        # e.g. "Bandhan Healthcare Fund 31 March 2026"
                        year_match = re.search(r'\b(20\d{2})\b', label)
                        if not year_match:
                            continue
                        year = year_match.group(1)
                        if year not in TARGET_YEARS:
                            continue

                        month = next(
                            (m for m in MONTHS if m.lower() in label.lower()), None
                        )
                        if not month:
                            print(f"  [!] Could not parse month from: '{label}'")
                            continue

                        year_folder = os.path.join(base_storage, fund_slug, year)
                        os.makedirs(year_folder, exist_ok=True)

                        filename  = f"{amc_slug}_{fund_slug}_{month}_{year}.xlsx"
                        save_path = os.path.join(year_folder, filename)

                        if os.path.exists(save_path):
                            print(f"  [skip] {month} {year} already exists.")
                            continue

                        print(f"  Downloading {month} {year} ...")
                        div.scroll_into_view_if_needed()

                        with self.page.expect_download(timeout=30000) as dl_info:
                            div.click()

                        dl_info.value.save_as(save_path)
                        print(f"  ✓ Saved → {filename}")
                        downloaded += 1
                        time.sleep(0.4)

                    except Exception as e:
                        print(f"  [!] Error on entry [{idx}]: {e}")
                        continue

                print(f"  ── {fund_name}: {downloaded} new files saved.")

            except Exception as e:
                print(f"  [!] Error processing '{fund_name}': {e}")
                self.page.screenshot(path=f"bandhan_{fund_slug}_error.png")
                continue
