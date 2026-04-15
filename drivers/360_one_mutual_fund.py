import os
import urllib.parse
import re
from urllib.parse import urljoin
from core.base_driver import BaseAMCDriver

class SiteDriver(BaseAMCDriver):
    def get_files(self):
        print("[360 ONE] Extracting iframe source...")
        base_url = "https://archive.iiflmf.com"
        
        try:
            self.page.wait_for_selector("iframe", timeout=15000)
            iframe_src = self.page.get_attribute("iframe", "src")
            if iframe_src:
                self.page.goto(iframe_src, wait_until="domcontentloaded")
                self.page.wait_for_selector("#collapse0", timeout=10000)
        except Exception as e:
            print(f"[360 ONE] Navigation issue: {e}")
            return []

        print("[360 ONE] Mapping files exactly to their Year and Month...")
        
        # We update the JS to also extract the 'innerText' of the link, which holds the Month.
        extracted_data = self.page.evaluate("""
            () => {
                const results = [];
                const panelBody = document.querySelector('#collapse0 .panel-body');
                if (!panelBody) return results;
                
                let currentYear = "";
                for (const child of panelBody.children) {
                    if (child.tagName === 'H4') {
                        currentYear = child.innerText.trim();
                    } else if (child.tagName === 'UL' && currentYear) {
                        const links = child.querySelectorAll('a');
                        links.forEach(a => {
                            results.push({
                                href: a.getAttribute('href'),
                                year: currentYear,
                                month: a.innerText.trim() // Grabbing the visible month text!
                            });
                        });
                    }
                }
                return results;
            }
        """)

        valid_files = []
        target_years = [str(y) for y in range(2018, 2027)]

        for item in extracted_data:
            href = item.get('href') or ""
            year = item.get('year') or ""
            raw_month = item.get('month') or "Unknown"
            
            href_lower = href.lower()
            
            # Clean the month text (removes any stray characters or image alt text)
            month = "".join([c for c in raw_month if c.isalpha()]).capitalize()
            if not month: month = "Unknown"

            # Check 1: Is it an Excel file?
            is_excel = any(ext in href_lower for ext in [".xls", ".xlsx"])
            if not is_excel:
                continue
                
            # Check 2: Does the H4 header match our target years (2018-2026)?
            if year in target_years:
                full_url = urljoin(base_url, href)
                valid_files.append({
                    "url": full_url,
                    "year": year,
                    "month": month
                })

        print(f"[360 ONE] Filtered down to {len(valid_files)} historical Excel files.")
        return valid_files

    def download_selected_files(self, file_data_list, amc_slug):
        import requests
        base_storage_path = os.path.join("storage", amc_slug)

        for i, file_data in enumerate(file_data_list):
            try:
                url = file_data["url"]
                year = file_data["year"]
                month = file_data["month"]
                
                # 1. Ensure Year Folder exists
                year_folder_path = os.path.join(base_storage_path, year)
                os.makedirs(year_folder_path, exist_ok=True)

                # 2. Grab original extension (.xls or .xlsx)
                ext = ".xlsx" if url.lower().endswith(".xlsx") else ".xls"

                # 3. Create perfectly structured filename
                # Result: 360_one_mutual_fund_February_2026.xlsx
                clean_filename = f"{amc_slug}_{month}_{year}{ext}"
                
                save_path = os.path.join(year_folder_path, clean_filename)

                # Skip if already downloaded
                if os.path.exists(save_path):
                    continue

                print(f"[{i+1}/{len(file_data_list)}] Downloading to {year}/ : {clean_filename}")
                
                r = requests.get(url, stream=True, timeout=30)
                if r.status_code == 200:
                    with open(save_path, 'wb') as f:
                        f.write(r.content)
                else:
                    print(f"[!] Failed (HTTP {r.status_code})")
                    
            except Exception as e:
                print(f"[!] Download Error: {e}")