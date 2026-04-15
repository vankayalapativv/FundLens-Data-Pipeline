import os
from core.downloader import download_file

class BaseAMCDriver:
    def __init__(self, page):
        self.page = page

    def get_files(self):
        # Default fallback: look for simple links
        return self.page.query_selector_all("a[href$='.xlsx']")

    def download_selected_files(self, file_handles, amc_slug):
        base_storage_path = os.path.join("storage", amc_slug)
        os.makedirs(base_storage_path, exist_ok=True)

        for i, handle in enumerate(file_handles):
            try:
                href = handle.get_attribute("href")
                if not href:
                    continue
                filename = href.split("/")[-1] or f"file_{i}.xlsx"
                save_path = os.path.join(base_storage_path, filename)
                if os.path.exists(save_path):
                    continue
                print(f"[{i+1}/{len(file_handles)}] Downloading: {filename}")
                download_file(href, save_path)
            except Exception as e:
                print(f"[!] Download error: {e}")
