# FundLens Data Pipeline — Progress Documentation

> **Last Updated:** April 16, 2026 (DSP added)  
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

- Reads a list of 49 Indian AMC (Asset Management Company) websites from an Excel registry (`amc_links_registry.xlsx`)
- Opens each website in a real Chromium browser (via Playwright) to handle JavaScript-heavy pages
- Navigates to the "Monthly Portfolio Disclosure" section on each site
- Downloads the Excel files (`.xls`, `.xlsx`, `.xlsb`) for the years **2018 to 2026**
- Saves them in a clean, organised folder structure:
  ```
  storage/{amc_slug}/{year}/{amc_slug}_{Month}_{Year}.xlsx
  ```
  For per-fund AMCs (Bandhan, Canara Robeco, Capitalmind):
  ```
  storage/{amc_slug}/{fund_slug}/{year}/{amc_slug}_{fund_slug}_{Month}_{Year}.xlsx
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
├── DRIVER_LOG.md                  # Per-driver development log
├── PROGRESS.md                    # This file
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
│   ├── 360_one_mutual_fund.py                # ✅ Fully implemented
│   ├── abakkus_mutual_fund.py                # ✅ Fully implemented
│   ├── aditya_birla_sun_life_mutual_fund.py  # ✅ Fully implemented
│   ├── bajaj_finserv_mutual_fund.py          # ✅ Fully implemented
│   ├── bandhan_mutual_fund.py                # ✅ Fully implemented
│   ├── bank_of_india_mutual_fund.py          # ✅ Fully implemented
│   ├── canara_robeco_mutual_fund.py          # ✅ Fully implemented
│   ├── capitalmind_mutual_fund.py            # ✅ Fully implemented
│   └── ... (41 stub drivers)
│
└── storage/                       # Downloaded files land here (auto-created)
    ├── 360_one_mutual_fund/
    │   └── 2024/
    │       └── 360_one_mutual_fund_February_2024.xlsx
    ├── aditya_birla_sun_life_mutual_fund/
    │   └── 2018/
    │       └── aditya_birla_sun_life_mutual_fund_March_2018.xlsb
    ├── canara_robeco_mutual_fund/
    │   ├── 2019/                                   ← consolidated pre-Aug 2021
    │   │   └── canara_robeco_mutual_fund_March_2019.xlsx
    │   └── canara_robeco_flexi_cap_fund/            ← per-fund post-Aug 2021
    │       └── 2023/
    │           └── canara_robeco_mutual_fund_canara_robeco_flexi_cap_fund_March_2023.xlsx
    └── capitalmind_mutual_fund/
        └── capitalmind_flexi_cap_fund/
            └── 2024/
                └── capitalmind_mutual_fund_capitalmind_flexi_cap_fund_March_2024.xlsx
```

**Completed drivers:** 9 / 49  
**Stub drivers remaining:** 40 / 49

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
"Capitalmind Mutual Fund"           → "capitalmind_mutual_fund"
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
5. For each AMC row in the registry:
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
slug = slugify(amc_name)                           # e.g. "canara_robeco_mutual_fund"
module = importlib.import_module(f"drivers.{slug}") # loads drivers/canara_robeco_mutual_fund.py
driver = module.SiteDriver(page)                    # every driver class is named SiteDriver
```

If no custom driver file exists (or it throws an import error), the pipeline falls back to `BaseAMCDriver` automatically.

### Slice Control in `main.py`

```python
for index, row in df.iloc[10:11].iterrows():  # adjust slice to target specific AMC rows
```

During development, adjust the `iloc` slice to target individual AMC rows for testing.  
To run all AMCs in one pass, change to `df.iterrows()`.

---

## 6. Drivers — What's Been Built

### ✅ `drivers/360_one_mutual_fund.py`

**Website:** https://archive.iiflmf.com  
**Technique:** iframe navigation + DOM scraping via `page.evaluate()`  
**Download method:** `requests.get()` direct download

**How it works:**
1. Wait for an `<iframe>` to load on the 360 ONE page
2. Extract the iframe's `src` URL and navigate directly to it
3. Wait for `#collapse0` (the accordion panel) to appear
4. Run JavaScript to walk the panel DOM:
   - `<h4>` tags = year headings
   - `<ul>` → `<a>` tags = monthly download links
5. Filter: keep only `.xls`/`.xlsx` links for years 2018–2026
6. Download each file: `360_one_mutual_fund_{Month}_{Year}.xlsx`

---

### ✅ `drivers/aditya_birla_sun_life_mutual_fund.py`

**Website:** https://mutualfund.adityabirlacapital.com  
**Technique:** Checkbox interaction → Playwright `expect_download()` → ZIP extraction  
**Download method:** Browser-triggered download (signed URL, no static href)

**How it works:**

**Phase 1 — `get_files()` (scan):**
1. Wait for loading spinner (`.firstAccLoading`) to disappear (up to 60 s)
2. Wait for checkbox `<input>` elements to appear
3. Run JS to extract from every `<li>`: `checkbox.id`, `span.innerText` (month+year), `a.afDowloadCss href`
4. Filter: keep only entries for years 2018–2026
5. Return list of `{checkbox_id, year, month, href}` dicts

**Phase 2 — `download_selected_files()` (download):**
1. Click `label[for='{checkbox_id}']` (must click label — JS is bound there, not the input)
2. Wait for `a.afDowloadCss` to become visible (AFHide removed by label click)
3. Use `page.expect_download()` to capture the browser-triggered ZIP download
4. Call `_extract_and_rename()`: unzip → find `.xls`/`.xlsx`/`.xlsb` → rename → delete ZIP
5. Click label again to uncheck and reset the row

---

### ✅ `drivers/abakkus_mutual_fund.py`

**Website:** https://www.abakkusmf.com  
**Technique:** Bootstrap modal dismissal + scoped DOM scraping  
**Download method:** `requests.get()` direct download

**How it works:**
1. Click `button.blue-button` inside the "I Agree" modal, wait for overlay to disappear
2. Run JS **scoped to `#v-pills-tabContent0`** (Monthly Portfolio Disclosure tab only) to extract `h6` date labels + `a.download-dotted-button` hrefs
3. Filter out non-Excel files in-JS; filter by year 2018–2026 in Python
4. Download: `abakkus_mutual_fund_{Month}_{Year}.{ext}`

---

### ✅ `drivers/bajaj_finserv_mutual_fund.py`

**Website:** Bajaj Finserv AMC site  
**Technique:** Dropdown interface — iterates Financial Year tabs  
**Download method:** `requests.get()` direct download

**How it works:**
1. Iterates through dropdown Financial Year options
2. For each FY tab, collects all monthly portfolio links
3. Parses month and year from link text/filename
4. Filters: equity funds only, years 2018–2026
5. Download: `bajaj_finserv_mutual_fund_{Month}_{Year}.{ext}`

---

### ✅ `drivers/bandhan_mutual_fund.py`

**Website:** Bandhan Mutual Fund SPA (React)  
**Technique:** Dismiss CleverTap overlay → click readonly dropdown → `page.expect_download()` per entry  
**Download method:** Browser-triggered download

**How it works:**
1. Dismiss push-notification overlay (`#wzrk-cancel` button)
2. Click `input[readonly]` to open fund dropdown
3. For each fund, select from dropdown, then iterate months
4. Use `page.expect_download()` context manager to capture each file

**Known issue:** "Bandhan Large and Mid Cap Fund" not found in dropdown — site name likely differs.

---

### ✅ `drivers/bank_of_india_mutual_fund.py`

**Website:** https://www.boimf.in  
**Technique:** jQuery datepicker (readonly inputs) set via JS → Search button → scrape all DOM rows  
**Download method:** `requests.get()` direct download

**How it works:**
1. `wait_for_load_state("load")` + `time.sleep(3)` (BOI has persistent background requests that prevent `networkidle`)
2. Click `a[href="#t2"]` to activate the Monthly Portfolio tab
3. Set date range `01/01/2018 → today` via JS (bypass readonly, dispatch `change` events)
4. Click `#SearchNoCategory` — wait for `tbody#Documents tr` to appear
5. Pull all `<a>` tags from DOM (hidden paginated rows are all present in DOM)
6. Filter: `MONTHLY-PORTFOLIO` in text, Excel extension, year in target range
7. Strip query string before extension check (URLs end with `?sfvrsn=...`)
8. Download: `bank_of_india_mutual_fund_{Month}_{Year}.{ext}`

---

### ✅ `drivers/canara_robeco_mutual_fund.py`

**Website:** https://www.canararobeco.com/documents/statutory-disclosures/scheme-dashboard/scheme-monthly-portfolio/  
**Technique:** Direct URL pagination (`?filteryear=&filtermonth=&pagination=N`) — no dropdown interaction  
**Download method:** `requests.get()` direct download

**How it works:**

**Phase 1 — `get_files()` (scan):**
1. Constructs URL directly for every combination of `year × month × page`
2. Navigates to each URL; checks for results with `_has_results()`
3. Advances pages while `_has_next_page()` detects `.custom-pagination a.next`
4. For each link, classifies as:
   - **Consolidated** (pre-Aug 2021): matches patterns like `"crmf monthly portfolio"`, `"all equity scheme"` — one file covers all equity funds
   - **Per-fund** (post-Aug 2021): matches active equity fund names via `EQUITY_INCLUDE` list
5. `_parse_fund_name()` strips leading code prefix (`LC –`, `MD-`, `CF –`) and trailing date suffix (`– Mar 2022`, `-Feb 2023`) using regex

**Phase 2 — `download_selected_files()` (download):**

Dual-mode storage:
- **Consolidated:** `canara_robeco_mutual_fund/{year}/canara_robeco_mutual_fund_{Month}_{Year}.{ext}`
- **Per-fund:** `canara_robeco_mutual_fund/{fund_slug}/{year}/canara_robeco_mutual_fund_{fund_slug}_{Month}_{Year}.{ext}`

**Active equity funds covered:** Flexi Cap, Small Cap, Value Fund, Large & Mid Cap, Mid Cap, Large Cap, Infrastructure, Banking and Financial Services, Manufacturing Fund, Consumer Trends

---

### ✅ `drivers/capitalmind_mutual_fund.py`

**Website:** https://capitalmindmf.com/statutory-disclosures.html  
**Technique:** Dismiss "NOT A US PERSON" modal → click Monthly Portfolio tab → scrape Bootstrap accordion  
**Download method:** `requests.get()` direct download

**How it works:**

**Phase 1 — `get_files()` (scan):**
1. `wait_for_load_state("load")` + `time.sleep(3)` (site never reaches `networkidle`)
2. Dismiss modal: `document.querySelector('#onload button.blue-button').click()`
3. Click Monthly Portfolio tab: `document.querySelector('#v-pills-home-tab5').click()`
   - Note: `tab5` = Monthly Portfolio; `tab4` = Fortnightly Portfolio (common confusion)
4. Scrape `#v-pills-tabContent5` accordion:
   - Fund name from `.accordion-header button`
   - File blocks from `.about-text.mt-4` only (`.mb-3` = section headers with no link — skipped automatically)
   - Month/year from `h6` inside each block
   - Download link from `a.download-dotted-button[href]`
5. Equity filter — only **Capitalmind Flexi Cap Fund** passes (Liquid, Multi Asset, Arbitrage excluded)
6. `_parse_label()` rejects section headers like `"FY 2025 - 2026"`

**Phase 2 — `download_selected_files()` (download):**
- Storage: `capitalmind_mutual_fund/{fund_slug}/{year}/capitalmind_mutual_fund_{fund_slug}_{Month}_{Year}.{ext}`

---

### ✅ `drivers/dsp_mutual_fund.py`

**Website:** https://www.dspim.com (Mandatory Disclosures → Portfolio Disclosures page)  
**Technique:** Scrape static `.faux-row.w-row` links from Webflow-rendered page; download ZIP + extract equity Excel  
**Download method:** `requests.get()` → ZIP download → `zipfile` extraction

**How it works:**

**Phase 1 — `get_files()` (scan):**
1. `wait_for_load_state("networkidle")` + `time.sleep(2)` for Webflow JS render
2. JS scrape: `document.querySelectorAll('.faux-row.w-row')` → find `<a href="...zip">` in each row
3. Parse month + year from link text (handles full names: `"March 31, 2026"` and abbreviations: `"Jan 31, 2019"`, `"Apr 30"`)
4. Skip entries containing `(temp)` — these are placeholder rows pointing to wrong ZIPs
5. Filter to **January 2022 – present** (`TARGET_YEARS = 2022–2026`)
6. Deduplicate by URL (the page has one duplicate December 2020 entry)

**Phase 2 — `download_selected_files()` (download):**
1. Download each ZIP with `requests.Session()`
2. Call `_extract_equity()`:
   - **Pass 1:** find Excel member where basename contains `"equity"` (case-insensitive)
   - **Pass 2 fallback:** find any Excel member whose basename does NOT contain `"debt"`
   - Logs ZIP contents if neither pass finds a match
3. Rename extracted file to `dsp_mutual_fund_{Month}_{Year}.{ext}`
4. Always delete the ZIP in a `finally` block (even on extraction failure)

**Storage:**
```
storage/dsp_mutual_fund/{year}/
    dsp_mutual_fund_{Month}_{Year}.xlsx
```

**Target range:** January 2022 → present (not 2018 — earlier ZIPs are available on the site but out of scope per project spec)

---

### 🔲 All Other Drivers (40 stubs)

All remaining AMC drivers are **stub files** — they contain a valid `SiteDriver` class that inherits from `BaseAMCDriver` but have no custom logic yet.

```python
# Example stub
from core.base_driver import BaseAMCDriver

class SiteDriver(BaseAMCDriver):
    pass  # Falls back to BaseAMCDriver's generic logic
```

**Remaining stubs:**
```
angel_one_mutual_fund.py         axis_mutual_fund.py
baroda_bnp_paribas_mutual_fund.py  choice_mutual_fund.py
edelweiss_mutual_fund.py
franklin_templeton_mutual_fund.py  groww_mutual_fund.py
hdfc_mutual_fund.py              helios_mutual_fund.py
hsbc_mutual_fund.py              icici_prudential_mutual_fund.py
invesco_mutual_fund.py           iti_mutual_fund.py
jio_blackrock_mutual_fund.py     jm_financial_mutual_fund.py
kotak_mahindra_mutual_fund.py    lic_mutual_fund.py
mahindra_manulife_mutual_fund.py   mirae_asset_mutual_fund.py
motilal_oswal_mutual_fund.py     navi_mutual_fund.py
nippon_india_mutual_fund.py      nj_mutual_fund.py
old_bridge_mutual_fund.py        pgim_india_mutual_fund.py
ppfas_mutual_fund.py             quant_mutual_fund.py
quantum_mutual_fund.py           samco_mutual_fund.py
sbi_mutual_fund.py               shriram_mutual_fund.py
sundaram_mutual_fund.py          tata_mutual_fund.py
taurus_mutual_fund.py            the_wealth_company_mutual_fund.py
trust_mutual_fund.py             unifi_mutual_fund.py
union_mutual_fund.py             uti_mutual_fund.py
whiteoak_capital_mutual_fund.py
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
**Cause:** The code was calling `self.page.click(f"#{checkbox_id}")` — clicking the raw `<input>` element. The site's JS event listener is bound to the `<label>`, not the `<input>`.  
**Fix:** Changed to `self.page.locator(f"label[for='{checkbox_id}']").click()`.

---

### Bug 5 — Aditya Birla: "No Excel file found inside ZIP" (2018 files)
**Cause:** ZIP files for 2018 contained `.xlsb` (Excel Binary Workbook) files. The extraction code only checked for `.xls` and `.xlsx`.  
**Fix:** Added `.xlsb` to accepted extensions in `_extract_and_rename()` and `_already_downloaded()`.

---

### Bug 6 — Aditya Birla: spinner timeout (15 seconds too short)
**Cause:** Slow page load caused the spinner check to time out before it disappeared.  
**Fix:** Increased spinner wait timeout from `15000` → `60000` ms.

---

### Bug 7 — Abakkus: `net::ERR_TIMED_OUT` on page load
**Cause:** The Abakkus website is slow to load. Default `page.goto()` timeout was insufficient.  
**Fix:** Increased `page.goto(..., timeout=120000)` in `main.py` from 60 s to 120 s.

---

### Bug 8 — Abakkus: 171 files found instead of ~10–20
**Cause:** `document.querySelectorAll('.about-text')` selected all `.about-text` divs across every tab section (Annual Reports, Half-Yearly, etc.).  
**Fix:** Scoped JS query to `#v-pills-tabContent0` (Monthly Portfolio tab pane) and added in-JS extension filter.

---

### Bug 9 — Canara Robeco: Mid Cap Fund being skipped (`_parse_fund_name` returning None)
**Cause:** Titles like `'MD- Canara Robeco Mid Cap Fund – Dec 2022'` use no space before the hyphen (`MD-`). The old split-on-`–` approach produced `['MD- Canara Robeco Mid Cap Fund', 'Dec 2022']`, then picked `parts[1]` = `"Dec 2022"` as the fund name → no "canara robeco" → `None` → skipped.  
**Fix:** Replaced split approach with strip-from-both-ends regex:
```python
# Step 1: strip leading code prefix (handles "LC – ", "MD- ", "CF – ", "IN – ")
t = re.sub(r'^[A-Za-z]{1,4}\s*[-–—]+\s*', '', t).strip()
# Step 2: strip trailing date suffix (handles "– Mar 2022", "-Feb 2023", "– July-2025")
t = re.sub(r'\s*[-–—]?\s*[A-Za-z]+[\s-]\d{2,4}$', '', t).strip()
```

---

### Bug 10 — Canara Robeco: only scraping page 1 of pagination
**Cause:** The driver was not advancing through pagination pages. Each month can have 2–5 pages of results.  
**Fix:** Rewrote `get_files()` to construct URLs directly with `?filteryear=&filtermonth=&pagination=N`, incrementing `page_num` while `_has_next_page()` detects `.custom-pagination a.next`.

---

### Bug 11 — Capitalmind: `Timeout 30000ms exceeded` waiting for `networkidle`
**Cause:** The Capitalmind site has persistent background requests that prevent `networkidle` from ever firing.  
**Fix:** Switched to `wait_for_load_state("load", timeout=30000)` + `time.sleep(3)`.

---

### Bug 12 — Capitalmind: wrong tab clicked (Fortnightly instead of Monthly Portfolio)
**Cause:** Initial implementation used `#v-pills-home-tab4` which is the **Fortnightly Portfolio** tab. The **Monthly Portfolio** tab is `#v-pills-home-tab5`.  
**Fix:** Corrected selector to `#v-pills-home-tab5` and content pane to `#v-pills-tabContent5`.

---

### Bug 13 — Capitalmind: download links not found
**Cause:** The scraper was looking for generic `a[href]` tags, but the actual download links have class `download-dotted-button`. Also, `.about-text.mb-3` blocks are section headers with no download link and were causing noise.  
**Fix:** Changed link selector to `a.download-dotted-button[href]` and scoped file-entry blocks to `.about-text.mt-4` only.

---

## 8. File Naming & Storage Convention

All downloaded files follow this structure:

```
storage/
└── {amc_slug}/
    └── {year}/
        └── {amc_slug}_{Month}_{Year}.{ext}
```

For per-fund AMCs (Bandhan, Canara Robeco post-Aug 2021, Capitalmind):
```
storage/
└── {amc_slug}/
    └── {fund_slug}/
        └── {year}/
            └── {amc_slug}_{fund_slug}_{Month}_{Year}.{ext}
```

Canara Robeco (dual-mode — consolidated pre-Aug 2021, per-fund after):
```
storage/canara_robeco_mutual_fund/
    ├── 2019/                           ← flat (consolidated all-equity file)
    │   └── canara_robeco_mutual_fund_March_2019.xlsx
    └── canara_robeco_mid_cap_fund/     ← per-fund (post Aug 2021)
        └── 2022/
            └── canara_robeco_mutual_fund_canara_robeco_mid_cap_fund_December_2022.xlsx
```

**Rules:**
- `amc_slug` = `slugify(amc_name)` → lowercase, underscores
- `fund_slug` = `slugify(fund_name)` → same convention applied to fund name
- `Month` = full English month name, title-case (`January`, `February`, …)
- `Year` = 4-digit calendar year (`2024`)
- `ext` = original file extension preserved (`.xls`, `.xlsx`, or `.xlsb`)
- Files are **skipped** (not re-downloaded) if they already exist → safe to re-run

---

## 9. Current Status & Pending Work

### ✅ Completed

| Item | Status |
|------|--------|
| Project structure & folder layout | ✅ Done |
| `requirements.txt` | ✅ Done |
| `setup.sh` (manual environment script) | ✅ Done |
| `.claude/launch.json` (dev run config) | ✅ Done |
| `main.py` orchestrator | ✅ Done |
| `utils/string_helpers.py` (slugify) | ✅ Done |
| `core/downloader.py` | ✅ Done |
| `core/base_driver.py` | ✅ Done |
| All 49 driver stub files created | ✅ Done |
| All stub class names unified to `SiteDriver` | ✅ Done |
| **360 ONE Mutual Fund** driver | ✅ Implemented & tested |
| **Aditya Birla Sun Life** driver | ✅ Implemented & tested |
| **Abakkus Mutual Fund** driver | ✅ Implemented & tested |
| **Bajaj Finserv Mutual Fund** driver | ✅ Implemented & tested |
| **Bandhan Mutual Fund** driver | ✅ Implemented & tested |
| **Bank of India Mutual Fund** driver | ✅ Implemented & tested |
| **Canara Robeco Mutual Fund** driver | ✅ Implemented & tested (dual-mode + full pagination) |
| **Capitalmind Mutual Fund** driver | ✅ Implemented & tested |
| **DSP Mutual Fund** driver | ✅ Implemented & tested |

### 🔲 Pending

| Item | Priority |
|------|----------|
| Implement remaining 41 AMC drivers | High |
| Fix Bandhan "Large and Mid Cap Fund" name mismatch | Medium |
| Investigate ABSL July 2025 ZIP (no Excel found inside) | Medium |
| Remove `df.iloc[...]` slice once all drivers are stable | Medium |
| Add a CSV/log file to track download status per AMC | Low |
| Add retry logic for failed downloads | Low |

---

## 10. Key Design Decisions

### Why Playwright instead of just `requests`?

Most AMC websites render their portfolio disclosure lists using JavaScript (React/Angular/jQuery). A plain HTTP request with `requests` would get the raw HTML before JS runs — the download links simply wouldn't be there. Playwright drives a real Chromium browser, so all JS runs and the full DOM is available.

### Why `requests.get()` for actual file downloads?

Once we have the direct file URL, there's no need to keep the browser involved. `requests.get()` is faster, simpler, and doesn't risk the browser navigation state being disrupted. The browser is only used to *find* the URLs; `requests` downloads them.

### Why `page.expect_download()` for Aditya Birla specifically?

The Aditya Birla website does **not** expose a static file URL. When you click the file button, the server generates a short-lived signed URL and triggers a browser download event. The only way to capture this is with Playwright's `expect_download()` context manager, which intercepts the browser's native download event.

### Why direct URL construction for Canara Robeco pagination?

Canara Robeco's pagination is implemented as real full-URL `href` links (`?filteryear=&filtermonth=&pagination=N`). Rather than clicking "Next" buttons (which is fragile — button state can be stale after navigation), we construct every page URL directly and navigate to it. This is deterministic and never misses a page.

### Why `load` + `time.sleep()` instead of `networkidle` for some sites?

BOI and Capitalmind have persistent background XHR/WebSocket connections that keep the network permanently "busy". Playwright's `networkidle` waits for 500 ms of no network activity — it never fires on these sites. Switching to `wait_for_load_state("load")` (fires once the HTML and critical resources are parsed) plus a short `time.sleep()` is a reliable workaround.

### Why all drivers are named `SiteDriver`?

Using a fixed class name (`SiteDriver`) means `main.py` can load any driver with a single generic line:
```python
module.SiteDriver(page)
```
No need to know the class name in advance. This keeps the orchestrator completely decoupled from individual driver implementations.

### Why `slugify()` was moved to `utils/string_helpers.py`?

Originally `slugify()` was defined inside `main.py`. Since both `main.py` and individual drivers need to produce consistent slugs, moving it to a shared utility module prevents duplication and ensures the slug logic is always identical everywhere.
