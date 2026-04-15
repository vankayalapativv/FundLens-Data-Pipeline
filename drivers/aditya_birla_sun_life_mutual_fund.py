import os
import time
import zipfile
from core.base_driver import BaseAMCDriver

BASE_URL   = "https://mutualfund.adityabirlacapital.com"
TARGET_YEARS = [str(y) for y in range(2018, 2027)]
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]

class SiteDriver(BaseAMCDriver):

    # ------------------------------------------------------------------
    # PHASE 1 — Scan the page and collect file metadata
    # ------------------------------------------------------------------
    def get_files(self):
        print("[Aditya Birla] Starting scan...")

        try:
            # Wait for any loading spinner to disappear
            spinner = self.page.locator(".firstAccLoading")
            if spinner.count() > 0:
                print("[Aditya Birla] Waiting for spinner to clear...")
                spinner.wait_for(state="hidden", timeout=60000)

            # Monthly Portfolio accordion is already open by default.
            # Just wait for the list items to be present in the DOM.
            print("[Aditya Birla] Waiting for portfolio list to load...")
            self.page.wait_for_selector("li input[type='checkbox']", timeout=60000)
            print("[Aditya Birla] ✓ List ready.")

            # Pull every <li> entry: checkbox id, label text, and zip href
            extracted = self.page.evaluate("""
                () => {
                    const results = [];
                    document.querySelectorAll('li').forEach(li => {
                        const checkbox = li.querySelector('input[type="checkbox"]');
                        const span     = li.querySelector('.afTab span');
                        const link     = li.querySelector('a.afDowloadCss');
                        if (!checkbox || !span || !link) return;
                        results.push({
                            checkboxId: checkbox.id,
                            text:       span.innerText.trim(),
                            href:       link.getAttribute('href')
                        });
                    });
                    return results;
                }
            """)

            print(f"[Aditya Birla] Found {len(extracted)} total entries in list.")

            # Keep only entries whose label text contains a target year
            valid_files = []
            for item in extracted:
                text        = item.get("text", "")
                href        = item.get("href", "")
                checkbox_id = item.get("checkboxId", "")

                if not href or not checkbox_id:
                    continue

                year = next((yr for yr in TARGET_YEARS if yr in text), None)
                if not year:
                    continue

                month = next((m for m in MONTHS if m.lower() in text.lower()), "Unknown")

                valid_files.append({
                    "checkbox_id": checkbox_id,
                    "year":        year,
                    "month":       month,
                    "href":        href,   # kept for skip-check & fallback reference
                })

            print(f"[Aditya Birla] {len(valid_files)} entries matched target years (2018–2026).")
            return valid_files

        except Exception as e:
            print(f"[!] Aditya Birla scan error: {e}")
            self.page.screenshot(path="aditya_birla_error.png")
            return []

    # ------------------------------------------------------------------
    # PHASE 2 — Click each checkbox → click file button → download → unzip
    # ------------------------------------------------------------------
    def download_selected_files(self, file_data_list, amc_slug):
        base_storage_path = os.path.join("storage", amc_slug)

        for i, file_data in enumerate(file_data_list):
            checkbox_id = file_data["checkbox_id"]
            year        = file_data["year"]
            month       = file_data["month"]

            year_folder = os.path.join(base_storage_path, year)
            os.makedirs(year_folder, exist_ok=True)

            # Skip if the final file is already on disk
            if self._already_downloaded(year_folder, amc_slug, month, year):
                print(f"  [skip] {month} {year} already exists.")
                continue

            print(f"\n  [{i + 1}/{len(file_data_list)}] {month} {year}  (#{checkbox_id})")

            try:
                # ── Step 1: Scroll to the row and click its label ──────────────
                # We click the <label> (not the raw <input>) because the site's
                # JavaScript is bound to the label's click event.
                label = self.page.locator(f"label[for='{checkbox_id}']")
                label.scroll_into_view_if_needed()
                label.click()
                print(f"    ✓ Checkbox clicked")

                # ── Step 2: Wait for the file button to become visible ─────────
                # Clicking the label removes the AFHide class from the sibling
                # .afOptions div, revealing the <a class="afDowloadCss"> button.
                li           = self.page.locator(f"#{checkbox_id}").locator("xpath=ancestor::li[1]")
                file_button  = li.locator("a.afDowloadCss")
                file_button.wait_for(state="visible", timeout=8000)
                print(f"    ✓ File button is now visible")

                # ── Step 3: Click the file button — Playwright captures download ─
                zip_path = os.path.join(year_folder, f"{amc_slug}_{month}_{year}.zip")
                with self.page.expect_download(timeout=60000) as dl_info:
                    file_button.click()
                download = dl_info.value
                download.save_as(zip_path)
                print(f"    ✓ ZIP saved  →  {os.path.basename(zip_path)}")

                # ── Step 4: Extract the Excel file and rename it ───────────────
                self._extract_and_rename(zip_path, year_folder, amc_slug, month, year)

                # ── Step 5: Uncheck the checkbox to reset the row ─────────────
                label.click()
                time.sleep(0.3)

            except Exception as e:
                print(f"    [!] Failed for {month} {year}: {e}")

    # ------------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------------
    def _already_downloaded(self, folder, amc_slug, month, year):
        return any(
            os.path.exists(os.path.join(folder, f"{amc_slug}_{month}_{year}{ext}"))
            for ext in (".xlsx", ".xls", ".xlsb")
        )

    def _extract_and_rename(self, zip_path, dest_folder, amc_slug, month, year):
        """Open the ZIP, pull out the first Excel file, rename it cleanly."""
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                # Filter out macOS junk (__MACOSX/, dot-files) and keep only Excel
                excel_members = [
                    m for m in zf.namelist()
                    if m.lower().endswith((".xls", ".xlsx", ".xlsb"))
                    and "__MACOSX" not in m
                    and not os.path.basename(m).startswith(".")
                ]

                if not excel_members:
                    print("    [!] No Excel file found inside ZIP.")
                    return

                member     = excel_members[0]
                ext        = os.path.splitext(member)[1].lower()
                final_name = f"{amc_slug}_{month}_{year}{ext}"
                final_path = os.path.join(dest_folder, final_name)

                raw_path = zf.extract(member, dest_folder)

                if os.path.exists(final_path):
                    os.remove(final_path)
                os.rename(raw_path, final_path)
                print(f"    ✓ Extracted  →  {final_name}")

        except zipfile.BadZipFile:
            print("    [!] Downloaded file is not a valid ZIP.")
        finally:
            if os.path.exists(zip_path):
                os.remove(zip_path)
