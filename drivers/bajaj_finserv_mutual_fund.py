import os
import time
import requests
import re
import urllib.parse
from urllib.parse import urljoin
from core.base_driver import BaseAMCDriver

class SiteDriver(BaseAMCDriver):
    def get_files(self):
        print("[Bajaj] Detected Dropdown Interface. Starting interactive extraction...")
        base_url = "https://www.bajajamc.com"
        valid_files = []
        
        try:
            # 1. Give the page time to load initial scripts
            self.page.wait_for_load_state("domcontentloaded")
            time.sleep(3)
            
            # 2. Target the specific 'Monthly Portfolio' section
            monthly_section = self.page.locator(".bd-accordion").filter(has_text="Monthly Portfolio").first
            monthly_section.scroll_into_view_if_needed()
            
            # Check if it needs to be opened
            if "open" not in monthly_section.get_attribute("class"):
                print("[Bajaj] Opening Monthly Portfolio accordion...")
                monthly_section.locator(".bd-accordion-header").click()
                time.sleep(1)

            # 3. Target the dropdowns
            year_dropdown = monthly_section.locator("select.bd-filter-year")
            month_dropdown = monthly_section.locator("select.bd-filter-month")
            
            year_options_raw = year_dropdown.locator("option").all_inner_texts()
            years = [y.strip() for y in year_options_raw if y.strip() and "Select" not in y]
            
            print(f"[Bajaj] Found {len(years)} Financial Years available.")

            # 4. Iterate through every Year and every Month
            for year in years:
                print(f"[Bajaj] Scanning Year: {year}")
                year_dropdown.select_option(label=year)
                time.sleep(2) # Give the month dropdown time to populate for this specific year
                
                month_options_raw = month_dropdown.locator("option").all_inner_texts()
                months = [m.strip() for m in month_options_raw if m.strip() and "Select" not in m]
                
                for month in months:
                    # STALE DOM FIX: Clear the download box so we don't read old data
                    self.page.evaluate('const c = document.querySelector(".bd-downloads-container"); if(c) c.innerHTML = "";')

                    # Select the month to trigger the API
                    month_dropdown.select_option(label=month)
                    
                    # WAIT FOR NEW DATA: Wait up to 5 seconds for a new download link to appear
                    try:
                        monthly_section.locator(".bd-downloads-container a.bd-download-btn").wait_for(state="visible", timeout=5000)
                    except:
                        # If it times out, the API returned no file for this month. Move to next!
                        continue

                    # If we get here, fresh data successfully loaded!
                    download_btn = monthly_section.locator(".bd-downloads-container a.bd-download-btn").first
                    title_span = monthly_section.locator(".bd-downloads-container .bd-download-title").first
                    
                    href = download_btn.get_attribute("href")
                    title_text = title_span.inner_text() if title_span.count() > 0 else ""
                    
                    if not href: continue

                    # Extract actual calendar year from text (e.g., "31 Dec 2023")
                    actual_year = year[:4]
                    match = re.search(r'\b(20[1-2][0-9])\b', title_text)
                    if match:
                        actual_year = match.group(1)

                    clean_name = "".join([c for c in title_text if c.isalnum() or c in (' ', '-', '_')]).strip().replace(" ", "_")
                    full_url = urljoin(base_url, href)
                    
                    # Deduplicate check
                    if not any(f['url'] == full_url for f in valid_files):
                        valid_files.append({
                            "url": full_url,
                            "year": actual_year,
                            "month": month,
                            "clean_name": clean_name
                        })
                        print(f"-> Found fresh data: {month} {actual_year}")

            print(f"    [Bajaj] Finished interacting. Filtered down to {len(valid_files)} historical files.")
            return valid_files

        except Exception as e:
            print(f"[!] Bajaj Logic Error: {e}")
            self.page.screenshot(path="bajaj_error.png")
            return []

    def download_selected_files(self, file_data_list, amc_slug):
        """Standard requests downloader structured by Year"""
        base_storage_path = os.path.join("storage", amc_slug)
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

        for i, file_data in enumerate(file_data_list):
            try:
                url = file_data["url"]
                year = file_data["year"]
                month = file_data["month"]
                
                year_folder_path = os.path.join(base_storage_path, year)
                os.makedirs(year_folder_path, exist_ok=True)

                ext = ".xlsx" if url.lower().endswith(".xlsx") else ".xls"
                
                final_filename = f"{amc_slug}_{month}_{year}{ext}"
                save_path = os.path.join(year_folder_path, final_filename)

                if os.path.exists(save_path):
                    continue

                print(f"[{i+1}/{len(file_data_list)}] Downloading to {year}/ : {final_filename}")
                
                r = requests.get(url, headers=headers, stream=True, timeout=30)
                if r.status_code == 200:
                    with open(save_path, 'wb') as f:
                        f.write(r.content)
                else:
                    print(f"[!] Failed (HTTP {r.status_code})")
                    
            except Exception as e:
                print(f"[!] Download Error: {e}")