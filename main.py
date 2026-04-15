import os
import pandas as pd
import importlib
from playwright.sync_api import sync_playwright
from utils.string_helpers import slugify

REGISTRY_FILE = "amc_links_registry.xlsx"
STORAGE_DIR = "storage"

def get_driver_instance(amc_name, page):
    slug = slugify(amc_name)
    try:
        # Looks for the file inside the drivers/ folder
        module = importlib.import_module(f"drivers.{slug}")
        # EVERY driver class will now just be named 'SiteDriver'
        return module.SiteDriver(page)
    except Exception as e:
        print(f"[Info] Using generic driver (Custom driver not found/Error: {e})")
        from core.base_driver import BaseAMCDriver
        return BaseAMCDriver(page)

def run_pipeline():
    if not os.path.exists(REGISTRY_FILE):
        print(f"Error: {REGISTRY_FILE} not found!")
        return

    df = pd.read_excel(REGISTRY_FILE)
    df.columns = df.columns.str.strip()
    os.makedirs(STORAGE_DIR, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(viewport={'width': 1920, 'height': 1080})

        for index, row in df.head(10).iterrows():  # TODO: remove head(5) to process all AMCs
            amc_name = row['AMCs']
            url = row['URL']
            amc_slug = slugify(amc_name)
            
            if pd.isna(url): continue

            print(f"\n{'='*50}\n>>> Processing AMC [{index+1}/{len(df)}]: {amc_name}\n{'='*50}")
            page = context.new_page()
            
            try:
                print(f"[Orchestrator] Navigating to primary URL...")
                page.goto(url, wait_until="domcontentloaded", timeout=120000)
                
                # Load the specific SiteDriver
                driver = get_driver_instance(amc_name, page)
                
                # Get the URLs
                file_urls = driver.get_files()
                
                if not file_urls:
                    print("[!] No files found to download.")
                    continue
                
                # Download them
                if hasattr(driver, 'download_selected_files'):
                    driver.download_selected_files(file_urls, amc_slug)
                else:
                    print("[!] Please add the download method to the driver.")

            except Exception as e:
                print(f"[!] Pipeline Error: {e}")
            finally:
                page.close()
                
        browser.close()

if __name__ == "__main__":
    run_pipeline()