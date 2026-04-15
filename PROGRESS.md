# FundLens Data Pipeline — Progress Documentation

> **Last Updated:** April 14, 2026  
> **Project Goal:** Automate scraping of Monthly Portfolio Disclosure Excel files from Indian Mutual Fund (AMC) websites using Python + Playwright.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Folder & File Structure](#2-folder--file-structure)
3. [Environment Setup](#3-environment-setup)
4. [Core Architecture](#4-core-architecture)
5. [How the Pipeline Works (Step-by-Step)](#5-how-the-pipeline-works-step-by-step)
6. [Drivers — What's Been Built](#6-drivers--whats-been-built)
7. [Bugs Found & Fixed](#7-bugs-found--fixed)
8. [File Naming & Storage Convention](#8-file-naming--storage-convention)
9. [Current Status & Pending Work](#9-current-status--pending-work)
10. [Key Design Decisions](#10-key-design-decisions)

---

## 1. Project Overview

**FundLens-Data-Pipeline** is a Python-based automation tool that:

- Reads a list of ~50 Indian AMC (Asset Management Company) websites from an Excel registry (`amc_links_registry.xlsx`)
- Opens each website in a real Chromium browser (via Playwright) to handle JavaScript-heavy pages
- Navigates to the "Monthly Portfolio Disclosure" section on each site
- Downloads the Excel files (`.xls`, `.xlsx`, `.xlsb`) for the years **2018 to 2026**
- Saves them in a clean, organised folder structure:
  ```
  storage/{amc_slug}/{year}/{amc_slug}_{Month}_{Year}.xlsx
  ```

---

## 2. Folder & File Structure

```
FundLens-Data-Pipeline/
│
├── main.py                        # Pipeline entry point / orchestrator
├── amc_links_registry.xlsx        # Source of truth: AMC names + URLs
├── requirements.txt               # Python dependencies
├── setup.sh                       # Manual environment setup script
│
├── core/
│   ├── base_driver.py             # Fallback generic driver (all AMCs inherit from this)
│   └── downloader.py              # Utility: download a file via requests.get()
│
├── utils/
│   └── string_helpers.py          # slugify() helper function
│
├── drivers/                       # One Python file per AMC
│   ├── __init__.py
│   ├── 360_one_mutual_fund.py     ✅ Fully implemented
│   ├── aditya_birla_sun_life_mutual_fund.py  ✅ Fully implemented
│   ├── abakkus_mutual_fund.py     ✅ Fully implemented
│   ├── hdfc_mutual_fund.py        🔲 Stub (needs implementation)
│   ├── sbi_mutual_fund.py         🔲 Stub (needs implementation)
│   └── ... (47 more stubs)
│
└── storage/                       # Downloaded files land here (auto-created)
    ├── 360_one_mutual_fund/
    │   ├── 2024/
    │   │   └── 360_one_mutual_fund_February_2024.xlsx
    │   └── ...
    ├── aditya_birla_sun_life_mutual_fund/
    │   ├── 2018/
    │   │   └── aditya_birla_sun_life_mutual_fund_March_2018.xlsb
    │   └── ...
    └── abakkus_mutual_fund/
        └── ...
```

**Total drivers:** 50 (3 fully implemented, 47 stubs awaiting implementation)

---

## 3. Environment Setup

### Dependencies (`requirements.txt`)

```
pandas
openpyxl
playwright
requests
```

| Package | Why it's needed |
|---|---|
| `pandas` | Read the `amc_links_registry.xlsx` AMC list |
| `openpyxl` | Backend engine pandas uses to read `.xlsx` files |
| `playwright` | Headless/headed Chromium browser automation |
| `requests` | Direct HTTP file downloads (faster than using the browser) |

### Setup Script (`setup.sh`)

A one-shot manual script that builds a clean environment from scratch every time:

```bash
#!/bin/bash
set -e

rm -rf .venv
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q
playwright install chromium

echo "Environment ready. Activate with: source .venv/bin/activate"
```

**How to use:**
```bash
chmod +x setup.sh
./setup.sh
source .venv/bin/activate
python3 main.py
```

---

## 4. Core Architecture

### `utils/string_helpers.py` — `slugify()`

Converts an AMC display name into a safe, consistent file/folder/module name:

```
"Aditya Birla Sun Life Mutual Fund" → "aditya_birla_sun_life_mutual_fund"
"360 ONE Mutual Fund"               → "360_one_mutual_fund"
```

Rules:
- Lowercase everything
- Strip leading/trailing whitespace
- Remove all characters that aren't `a-z`, `0-9`, spaces, or hyphens
- Replace all runs of spaces/hyphens with a single underscore

### `core/downloader.py` — `download_file()`

A reusable utility that downloads any file via `requests.get()`:

```python
download_file(url, save_path, headers=None)
```

- Streams the response to avoid loading large files into memory at once
- Uses a desktop User-Agent header to avoid bot-blocking
- Returns `True` on success, `False` on HTTP error or exception
- Auto-creates the destination folder if it doesn't exist

### `core/base_driver.py` — `BaseAMCDriver`

The fallback driver used when no custom driver file exists for an AMC. Provides:

- `get_files()` — scans the page for any `<a href="*.xlsx">` links (simple pages only)
- `download_selected_files(file_handles, amc_slug)` — downloads each file to `storage/{amc_slug}/`

Every custom driver in `drivers/` inherits from this class and overrides both methods.

---

## 5. How the Pipeline Works (Step-by-Step)

### Entry Point: `main.py`

```
1. Read amc_links_registry.xlsx
2. Strip column header whitespace (df.columns.str.strip())
3. Create storage/ folder
4. Launch Playwright → Chromium browser (headed, 1920×1080)
5. For each AMC (currently head(5) for testing):
   a. Print header banner
   b. Open new browser page/tab
   c. Navigate to AMC URL  (timeout: 120 seconds)
   d. Load the correct SiteDriver via importlib
   e. Call driver.get_files()    → returns list of file metadata dicts
   f. Call driver.download_selected_files()  → saves files to disk
   g. Close the browser tab
6. Close the browser
```

### Dynamic Driver Loading

```python
slug = slugify(amc_name)                           # e.g. "aditya_birla_sun_life_mutual_fund"
module = importlib.import_module(f"drivers.{slug}") # loads drivers/aditya_birla_sun_life_mutual_fund.py
driver = module.SiteDriver(page)                    # every driver class is named SiteDriver
```

If no custom driver file exists (or it throws an import error), the pipeline falls back to `BaseAMCDriver` automatically.

### Testing Mode

```python
for index, row in df.head(5).iterrows():  # TODO: remove head(5) to process all AMCs
```

During development, only the first 5 AMCs from the registry are processed per run.  
To run all AMCs, change `df.head(5)` → `df.iterrows()`.

---

## 6. Drivers — What's Been Built

### ✅ `drivers/360_one_mutual_fund.py`

**Website:** https://archive.iiflmf.com  
**Technique:** iframe navigation + DOM scraping via `page.evaluate()`  
**Method:** `requests.get()` direct download  

**How it works:**
1. Wait for an `<iframe>` to load on the 360 ONE page
2. Extract the iframe's `src` URL and navigate directly to it
3. Wait for `#collapse0` (the accordion panel) to appear
4. Run JavaScript to walk the panel DOM:
   - `<h4>` tags = year headings
   - `<ul>` → `<a>` tags = monthly download links
5. Filter: keep only `.xls`/`.xlsx` links for years 2018–2026
6. Download each file and save as `360_one_mutual_fund_{Month}_{Year}.xlsx`

---

### ✅ `drivers/aditya_birla_sun_life_mutual_fund.py`

**Website:** https://mutualfund.adityabirlacapital.com  
**Technique:** Checkbox interaction → Playwright `expect_download()` → ZIP extraction  
**Method:** Browser-triggered download (the site generates a signed URL dynamically)

**How it works:**

**Phase 1 — `get_files()` (scan):**
1. Wait for the loading spinner (`.firstAccLoading`) to disappear (up to 60 seconds)
2. Wait for checkbox `<input>` elements to appear in the DOM (up to 60 seconds)
3. Note: The "Monthly Portfolio" accordion is **already open by default** — no accordion click needed
4. Run JavaScript to extract from every `<li>` entry:
   - `checkbox.id` → used to find and click the label
   - `span.innerText` → contains "Month Year" (e.g. "March 2024")
   - `a.afDowloadCss href` → the ZIP download URL
5. Filter: keep only entries where the text contains a year in 2018–2026
6. Return a list of `{checkbox_id, year, month, href}` dicts

**Phase 2 — `download_selected_files()` (download):**
1. For each entry, scroll to its row
2. Click `label[for='{checkbox_id}']` — **must click the label, not the input** (site JS is bound to the label's click event)
3. Wait for `a.afDowloadCss` to become visible (the AFHide CSS class is removed by the label click)
4. Use `page.expect_download()` context manager to capture the browser-triggered download
5. Save the downloaded `.zip` file to `storage/{slug}/{year}/`
6. Call `_extract_and_rename()` to unzip the Excel file and rename it cleanly
7. Click the label again to uncheck the checkbox (reset the row state)

**Key helper — `_extract_and_rename()`:**
- Opens the ZIP using Python's `zipfile` module
- Filters out `__MACOSX/` metadata entries and hidden dot-files
- Accepts `.xls`, `.xlsx`, and `.xlsb` (important: pre-2019 files are `.xlsb` format)
- Renames the extracted file to `{slug}_{Month}_{Year}.{ext}`
- Always deletes the `.zip` file after extraction

**Key helper — `_already_downloaded()`:**
- Checks if any variant (`.xlsx`, `.xls`, `.xlsb`) of the file already exists on disk
- Skips download if found → safe to re-run without re-downloading

---

### ✅ `drivers/abakkus_mutual_fund.py`

**Website:** https://www.abakkusmf.com  
**Technique:** Bootstrap modal dismissal + scoped DOM scraping + `requests.get()` download  
**Method:** `requests.get()` direct download

**How it works:**

**Phase 1 — `get_files()` (scan):**
1. Wait for `button.blue-button` (the "I Agree" modal button) to appear and click it
2. Wait for `#onload` (the modal overlay) to fully disappear
3. Wait for `a.download-dotted-button` links to be present on the main page
4. Run JavaScript **scoped to `#v-pills-tabContent0`** (the Monthly Portfolio Disclosure tab pane only):
   - For each `.about-text` div in that section:
     - Extract `h6.innerText` → date label (e.g. "December 31, 2025")
     - Extract `a.download-dotted-button href` → file URL
   - **Filter out non-Excel files** (PDFs, etc.) inside the JS using a regex: `\.(xls|xlsx|xlsb)$`
5. Back in Python, filter by year (2018–2026) and extract month from the date text
6. Return a list of `{url, year, month, ext}` dicts

> **Why scope to `#v-pills-tabContent0`?**  
> The page has multiple tab sections (Annual Report, Half-Yearly, etc.), each containing `.about-text` divs with `.download-dotted-button` links. Without scoping, the JS was returning **171 entries** from every section, including PDFs, annual reports, and duplicate month entries.  
> Scoping to `#v-pills-tabContent0` (the active Monthly Portfolio Disclosure tab) reduces this to only the correct ~10–20 Excel files.

**Phase 2 — `download_selected_files()` (download):**
1. Build the year-based folder path
2. Build the target filename: `abakkus_mutual_fund_{Month}_{Year}.{ext}`
3. Skip if already exists on disk
4. Download with `requests.get()` using a browser-like User-Agent header
5. Save to `storage/abakkus_mutual_fund/{year}/{filename}`

---

### 🔲 All Other Drivers (47 stubs)

All remaining AMC drivers are **stub files** — they contain a valid `SiteDriver` class that inherits from `BaseAMCDriver` but have no custom logic yet.

```python
# Example stub
from core.base_driver import BaseAMCDriver

class SiteDriver(BaseAMCDriver):
    pass  # Falls back to BaseAMCDriver's generic logic
```

**All stub driver files:**
```
angel_one_mutual_fund.py         axis_mutual_fund.py
bajaj_finserv_mutual_fund.py     bandhan_mutual_fund.py
bank_of_india_mutual_fund.py     baroda_bnp_paribas_mutual_fund.py
canara_robeco_mutual_fund.py     capitalmind_mutual_fund.py
choice_mutual_fund.py            dsp_mutual_fund.py
edelweiss_mutual_fund.py         franklin_templeton_mutual_fund.py
groww_mutual_fund.py             hdfc_mutual_fund.py
helios_mutual_fund.py            hsbc_mutual_fund.py
icici_prudential_mutual_fund.py  invesco_mutual_fund.py
iti_mutual_fund.py               jio_blackrock_mutual_fund.py
jm_financial_mutual_fund.py      kotak_mahindra_mutual_fund.py
lic_mutual_fund.py               mahindra_manulife_mutual_fund.py
mirae_asset_mutual_fund.py       motilal_oswal_mutual_fund.py
navi_mutual_fund.py              nippon_india_mutual_fund.py
nj_mutual_fund.py                old_bridge_mutual_fund.py
pgim_india_mutual_fund.py        ppfas_mutual_fund.py
quant_mutual_fund.py             quantum_mutual_fund.py
samco_mutual_fund.py             sbi_mutual_fund.py
shriram_mutual_fund.py           sundaram_mutual_fund.py
tata_mutual_fund.py              taurus_mutual_fund.py
the_wealth_company_mutual_fund.py  trust_mutual_fund.py
unifi_mutual_fund.py             union_mutual_fund.py
uti_mutual_fund.py               whiteoak_capital_mutual_fund.py
```

---

## 7. Bugs Found & Fixed

### Bug 1 — `No module named 'requests'`
**Cause:** `requests` was not in `requirements.txt`.  
**Fix:** Added `requests` to `requirements.txt`.

---

### Bug 2 — Wrong class names in all stub drivers
**Cause:** All 47 stub drivers were generated with class names like `HDFCMutualFundDriver`, `SBIMutualFundDriver`, etc. The dynamic loader in `main.py` expects **every** driver class to be named `SiteDriver`.  
**Fix:** Used `sed` to rename all driver classes to `SiteDriver` in bulk.

---

### Bug 3 — `row['URL ']` KeyError (trailing whitespace in column name)
**Cause:** The Excel registry had a column named `"URL "` (with a trailing space). The code was using `row['URL']`.  
**Fix:** Added `df.columns = df.columns.str.strip()` after `pd.read_excel()` to strip all column name whitespace.

---

### Bug 4 — Aditya Birla: files not downloading at all
**Cause:** The code was calling `self.page.click(f"#{checkbox_id}")` — clicking the raw `<input>` element directly. The site's JavaScript event listener is bound to the `<label>`, not the `<input>`, so clicking the input had no visible effect.  
**Fix:** Changed to `self.page.locator(f"label[for='{checkbox_id}']").click()` — clicking the label triggers the JS handler which removes the `AFHide` class and reveals the download button.

---

### Bug 5 — Aditya Birla: "No Excel file found inside ZIP" (2018 files)
**Cause:** ZIP files for year 2018 contained `.xlsb` (Excel Binary Workbook) files, not `.xls` or `.xlsx`. The extraction code only checked for `.xls` and `.xlsx`.  
**Fix:** Added `.xlsb` to the list of accepted extensions in `_extract_and_rename()`:
```python
if m.lower().endswith((".xls", ".xlsx", ".xlsb"))
```
The `_already_downloaded()` helper was also updated to check for `.xlsb`.

---

### Bug 6 — Aditya Birla: spinner timeout (15 seconds too short)
**Cause:** On slower connections or cold loads, the page spinner takes longer than 15 seconds to disappear.  
**Fix:** Increased spinner wait timeout from `15000` → `60000` ms.

---

### Bug 7 — Abakkus: `net::ERR_TIMED_OUT` on page load
**Cause:** The Abakkus website is slow to load. The default `page.goto()` timeout of `60000` ms was not enough.  
**Fix:** Increased `page.goto(..., timeout=120000)` in `main.py` from 60 s to **120 seconds**.

---

### Bug 8 — Abakkus: 171 files found instead of ~10–20
**Cause:** The JavaScript in `get_files()` used `document.querySelectorAll('.about-text')` which selected **all** `.about-text` divs across the **entire page** — including every tab section (Annual Reports, Half-Yearly, etc.). This resulted in:
- 171 total entries (instead of ~10–20)
- `Unknown` month for entries whose date format didn't match
- Duplicate month files with different extensions
- PDF files being returned alongside Excel files

**Fix (two-part):**
1. Scoped the JS query to `#v-pills-tabContent0` (the Monthly Portfolio Disclosure tab pane):
   ```javascript
   const section = document.querySelector('#v-pills-tabContent0');
   section.querySelectorAll('.about-text').forEach(div => { ... });
   ```
2. Added an in-JS filter to reject non-Excel files before returning:
   ```javascript
   if (!href.match(/\.(xls|xlsx|xlsb)$/i)) return;
   ```

---

## 8. File Naming & Storage Convention

All downloaded files follow this structure:

```
storage/
└── {amc_slug}/
    └── {year}/
        └── {amc_slug}_{Month}_{Year}.{ext}
```

**Examples:**
```
storage/aditya_birla_sun_life_mutual_fund/2024/aditya_birla_sun_life_mutual_fund_March_2024.xlsx
storage/aditya_birla_sun_life_mutual_fund/2018/aditya_birla_sun_life_mutual_fund_April_2018.xlsb
storage/360_one_mutual_fund/2023/360_one_mutual_fund_November_2023.xls
storage/abakkus_mutual_fund/2025/abakkus_mutual_fund_December_2025.xlsx
```

**Rules:**
- `amc_slug` = `slugify(amc_name)` → lowercase, underscores
- `Month` = full English month name, title-case (e.g. `January`, `February`)
- `Year` = 4-digit calendar year (e.g. `2024`)
- `ext` = original file extension preserved (`.xls`, `.xlsx`, or `.xlsb`)
- Files are **skipped** (not re-downloaded) if they already exist at the destination path

---

## 9. Current Status & Pending Work

### ✅ Completed

| Item | Status |
|------|--------|
| Project structure & folder layout | ✅ Done |
| `requirements.txt` | ✅ Done |
| `setup.sh` (manual environment script) | ✅ Done |
| `main.py` orchestrator | ✅ Done |
| `utils/string_helpers.py` (slugify) | ✅ Done |
| `core/downloader.py` | ✅ Done |
| `core/base_driver.py` | ✅ Done |
| All 50 driver stub files created | ✅ Done |
| All stub class names unified to `SiteDriver` | ✅ Done |
| **360 ONE Mutual Fund** driver | ✅ Implemented & tested |
| **Aditya Birla Sun Life** driver | ✅ Implemented & tested (confirmed working in full run) |
| **Abakkus Mutual Fund** driver | ✅ Implemented (modal fix + scope fix applied) |

### 🔲 Pending

| Item | Priority |
|------|----------|
| Implement remaining 47 AMC drivers | High |
| Remove `df.head(5)` limit once all drivers are stable | Medium |
| Add a CSV/log file to track download status per AMC | Low |
| Add retry logic for failed downloads | Low |
| Add progress summary at end of each run | Low |

---

## 10. Key Design Decisions

### Why Playwright instead of just `requests`?

Most AMC websites render their portfolio disclosure lists using JavaScript (React/Angular/jQuery). A plain HTTP request with `requests` would get the raw HTML before JS runs — the download links simply wouldn't be there. Playwright drives a real Chromium browser, so all JS runs and the full DOM is available.

### Why `requests.get()` for actual file downloads?

Once we have the direct file URL, there's no need to keep the browser involved. `requests.get()` is faster, simpler, and doesn't risk the browser navigation state being disrupted. The browser is only used to *find* the URLs; `requests` downloads them.

### Why `page.expect_download()` for Aditya Birla specifically?

The Aditya Birla website does **not** expose a static file URL. When you click the file button, the server generates a short-lived signed URL and triggers a browser download event. The only way to capture this is with Playwright's `expect_download()` context manager, which intercepts the browser's native download event.

### Why all drivers are named `SiteDriver`?

Using a fixed class name (`SiteDriver`) means `main.py` can load any driver with a single generic line:
```python
module.SiteDriver(page)
```
No need to know the class name in advance. This keeps the orchestrator completely decoupled from individual driver implementations.

### Why `slugify()` was moved to `utils/string_helpers.py`?

Originally `slugify()` was defined inside `main.py`. Since both `main.py` and individual drivers need to produce consistent slugs, moving it to a shared utility module prevents duplication and ensures the slug logic is always identical everywhere.
