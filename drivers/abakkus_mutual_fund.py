import os
import re
import requests
from urllib.parse import urljoin
from core.base_driver import BaseAMCDriver

BASE_URL     = "https://www.abakkusmf.com"
TARGET_YEARS = [str(y) for y in range(2018, 2027)]
MONTHS       = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}


class SiteDriver(BaseAMCDriver):

    # ------------------------------------------------------------------
    # PHASE 1 — Dismiss modal, then scrape all download links
    # ------------------------------------------------------------------
    def get_files(self):
        print("[Abakkus] Starting extraction...")

        try:
            # 1. Dismiss the declaration modal that appears on page load
            print("[Abakkus] Waiting for declaration modal...")
            dismiss_btn = self.page.locator("button.blue-button")
            dismiss_btn.wait_for(state="visible", timeout=10000)
            dismiss_btn.click()
            print("[Abakkus] ✓ Modal dismissed.")

            # Wait for the modal to fully disappear
            self.page.wait_for_selector("#onload", state="hidden", timeout=8000)

            # 2. Wait for the download links to be present on the main page
            print("[Abakkus] Waiting for download links...")
            self.page.wait_for_selector("a.download-dotted-button", timeout=10000)
            print("[Abakkus] ✓ Page ready.")

            # 3. Extract all date + href pairs via JS — scoped to the
            #    "Monthly Portfolio Disclosure" tab pane only (#v-pills-tabContent0)
            print("[Abakkus] Scraping entries from Monthly Portfolio Disclosure section...")
            extracted = self.page.evaluate("""
                () => {
                    const results = [];
                    // Scope to the Monthly Portfolio Disclosure tab pane
                    const section = document.querySelector('#v-pills-tabContent0');
                    if (!section) return results;
                    section.querySelectorAll('.about-text').forEach(div => {
                        const dateEl = div.querySelector('h6');
                        const link   = div.querySelector('a.download-dotted-button');
                        if (!dateEl || !link) return;
                        // Skip non-Excel files (e.g. PDFs)
                        const href = link.getAttribute('href') || '';
                        if (!href.match(/\.(xls|xlsx|xlsb)$/i)) return;
                        results.push({
                            dateText: dateEl.innerText.trim(),
                            href:     href
                        });
                    });
                    return results;
                }
            """)

            print(f"[Abakkus] Found {len(extracted)} total entries.")

            # 4. Filter to target years, extract month/year from date text
            valid_files = []
            for item in extracted:
                date_text = item.get("dateText", "")
                href = item.get("href", "")

                if not href:
                    continue

                # Extract 4-digit calendar year from the date label
                # e.g. "December 31, 2025" → "2025"
                year_match = re.search(r'\b(20\d{2})\b', date_text)
                if not year_match:
                    continue
                year = year_match.group(1)
                if year not in TARGET_YEARS:
                    continue

                # Extract month name
                month = next(
                    (m for m in MONTHS if m.lower() in date_text.lower()),
                    "Unknown"
                )

                ext = os.path.splitext(href)[1].lower() or ".xlsx"
                full_url = urljoin(BASE_URL, href)

                valid_files.append({
                    "url":   full_url,
                    "year":  year,
                    "month": month,
                    "ext":   ext,
                })

            print(f"[Abakkus] {len(valid_files)} files matched target years (2018–2026).")
            return valid_files

        except Exception as e:
            print(f"[!] Abakkus extraction error: {e}")
            self.page.screenshot(path="abakkus_error.png")
            return []

    # ------------------------------------------------------------------
    # PHASE 2 — Download each file and save by year
    # ------------------------------------------------------------------
    def download_selected_files(self, file_data_list, amc_slug):
        base_storage_path = os.path.join("storage", amc_slug)

        for i, file_data in enumerate(file_data_list):
            url   = file_data["url"]
            year  = file_data["year"]
            month = file_data["month"]
            ext   = file_data["ext"]

            year_folder = os.path.join(base_storage_path, year)
            os.makedirs(year_folder, exist_ok=True)

            filename  = f"{amc_slug}_{month}_{year}{ext}"
            save_path = os.path.join(year_folder, filename)

            if os.path.exists(save_path):
                print(f"  [skip] {month} {year} already exists.")
                continue

            print(f"[{i + 1}/{len(file_data_list)}] Downloading {month} {year}...")

            try:
                r = requests.get(url, headers=HEADERS, stream=True, timeout=30)
                if r.status_code == 200:
                    with open(save_path, "wb") as f:
                        f.write(r.content)
                    print(f"✓ Saved → {filename}")
                else:
                    print(f"[!] HTTP {r.status_code} for {url}")
            except Exception as e:
                print(f"[!] Error for {month} {year}: {e}")
