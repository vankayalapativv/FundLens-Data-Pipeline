# FundLens Data Pipeline — Progress Documentation

> **Last Updated:** April 21, 2026  
> **Project Goal:** Automate scraping of Monthly Portfolio Disclosure Excel files from Indian Mutual Fund (AMC) websites using Python + Playwright.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Folder & File Structure](#2-folder--file-structure)
3. [Environment Setup](#3-environment-setup)
4. [Core Architecture](#4-core-architecture)
5. [How the Pipeline Works (Step-by-Step)](#5-how-the-pipeline-works-step-by-step)
6. [Drivers — What's Been Built](#6-drivers--whats-been-built)
7. [Parser Layer — What's Been Built](#7-parser-layer--whats-been-built)
8. [Bugs Found & Fixed](#8-bugs-found--fixed)
9. [File Naming & Storage Convention](#9-file-naming--storage-convention)
10. [Current Status & Pending Work](#10-current-status--pending-work)
11. [Key Design Decisions](#11-key-design-decisions)

---

## 1. Project Overview

**FundLens-Data-Pipeline** is a two-phase Python automation tool:

**Phase 1 — Scrape & Download** (`main.py`)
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

**Phase 2 — Parse & Extract** (`parsers/ingest.py`)
- Reads each downloaded Excel from `storage/`
- Extracts only **equity holdings** (two-layer filter: fund name + "Equity & Equity related" section)
- Writes per-AMC CSV files to `parsed_output/{amc_slug}.csv`
- Combines all into `parsed_output/all_amc_combined.csv`
- Columns: `amc, fund_name, month, year, instrument_name, isin, industry, quantity, market_value_lacs, pct_to_nav`
- **Current output:** 536,086 equity holdings across 11 AMCs, years 2018–2026

---

## 2. Folder & File Structure

```
FundLens-Data-Pipeline/
│
├── main.py                        # Phase 1 orchestrator — reads registry, runs each driver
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
│   ├── dsp_mutual_fund.py                    # ✅ Fully implemented
│   ├── edelweiss_mutual_fund.py              # ✅ Fully implemented
│   ├── franklin_templeton_mutual_fund.py     # ✅ Fully implemented
│   ├── groww_mutual_fund.py                  # ✅ Fully implemented
│   ├── iti_mutual_fund.py                    # ✅ Fully implemented
│   └── ... (36 stub drivers)
│
├── parsers/                       # Phase 2: parse downloaded Excel → CSV
│   ├── __init__.py
│   ├── base_parser.py             # Shared utilities: load_sheets, find_header_row, extract_equity_holdings
│   ├── ingest.py                  # CLI orchestrator: runs all parsers, writes parsed_output/
│   └── amc/
│       ├── __init__.py
│       ├── 360_one_mutual_fund.py
│       ├── abakkus_mutual_fund.py
│       ├── aditya_birla_sun_life_mutual_fund.py
│       ├── bajaj_finserv_mutual_fund.py
│       ├── bandhan_mutual_fund.py
│       ├── bank_of_india_mutual_fund.py
│       ├── baroda_bnp_paribas_mutual_fund.py
│       ├── canara_robeco_mutual_fund.py
│       ├── capitalmind_mutual_fund.py
│       ├── dsp_mutual_fund.py
│       ├── edelweiss_mutual_fund.py
│       ├── franklin_templeton_mutual_fund.py
│       ├── groww_mutual_fund.py
│       └── iti_mutual_fund.py
│
├── parsed_output/                 # CSV output from parsers (auto-created)
│   ├── {amc_slug}.csv             # Per-AMC CSV
│   └── all_amc_combined.csv       # All AMCs combined (80 MB, 536,086 rows)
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

**Completed drivers:** 13 / 49  
**Stub drivers remaining:** 36 / 49

---

## 3. Environment Setup

### Dependencies (`requirements.txt`)

```
pandas
openpyxl
playwright
requests
xlrd
pyxlsb
```

| Package | Why it's needed |
|---|---|
| `pandas` | Read the `amc_links_registry.xlsx` AMC list |
| `openpyxl` | Read `.xlsx` files (both pandas engine and direct in parser) |
| `playwright` | Headless/headed Chromium browser automation |
| `requests` | Direct HTTP file downloads (faster than using the browser) |
| `xlrd` | Read legacy `.xls` (BIFF8) files in the parser layer |
| `pyxlsb` | Read `.xlsb` (binary Excel) files — used by ABSL 2018–2021 |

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

### ✅ `drivers/edelweiss_mutual_fund.py`

**Website:** https://www.edelweissmf.com  
**Technique:** Angular SPA with `mat-select` year dropdown → CDK overlay scraping  
**Download method:** `requests.get()` direct download (URLs have spaces → percent-encoded)

**How it works:**
1. Click "Portfolio of scheme(s)" left tab → "Monthly Portfolio and Risk-o-Meter" inner tab
2. Open `mat-select[placeholder="Select Year"]` to read available years from CDK overlay `mat-option` list
3. For each target year: select year option, scrape `#content_1 ul.innerDownloadTabs li a[href]` + `p.tabFontCss` text for month
4. URLs contain spaces → `.replace(' ', '%20')` before `requests.get()`
5. Storage: `edelweiss_mutual_fund/{year}/edelweiss_mutual_fund_{Month}_{Year}.xlsx`
6. Index sheet (72 sheets): fund-code → fund-name mapping; falls back to title row `"PORTFOLIO STATEMENT OF {FUND NAME} AS ON {DATE}"`

---

### ✅ `drivers/franklin_templeton_mutual_fund.py`

**Website:** https://www.franklintempletonindia.com/reports  
**Technique:** Angular SPA; sidebar nav click → scrape `#report-tabs` table  
**Download method:** `requests.get()` direct download

**How it works:**
1. `wait_for_load_state("load")` + `time.sleep(5)` (Angular keeps network busy)
2. Wait for `#scroll-bar-report` to appear — confirms the reports sub-page has rendered
3. Click `#v-pills-tab button.nav-link` with text "Monthly Portfolio Disclosure"
4. Wait for `#report-tabs a[href]` to appear (content is NOT in a `.tab-pane` — it lives in a flat `#report-tabs` div rendered by `<ft-document-panel>`)
5. Scrape all `<a href>` from `#report-tabs`; 330 raw anchors (each row has 2: text + icon — only text links carry parseable dates)
6. hrefs are relative without a leading slash: `download/en-in/monthly-portfolio-dsclr/{uuid}/{file}.xlsx` → prepend `https://www.franklintempletonindia.com/`
7. Percent-encode spaces — many 2018–2020 filenames contain literal spaces (e.g. `ISIN as on 31 Oct 2018-xxx.xlsx`)
8. Parse month + year from link text (first `20xx` year + first month name found); icon-only links (empty text) are silently skipped
9. Deduplicate by `(month, year)` — site has duplicate entries for Jan 2018, Dec 2019, Feb 2014 etc.
10. **Result:** 99 files, January 2018 – March 2026, `.xlsx` + some `.xls` (2019–2020)

---

### ✅ `drivers/groww_mutual_fund.py`

**Website:** https://growwmf.in/statutory-disclosure/portfolio  
**Technique:** React SPA; FY dropdown iteration → file card scraping per FY  
**Download method:** `requests.get()` direct download

**How it works:**
1. `wait_for_load_state("load")` + `time.sleep(4)` (React SPA — `networkidle` never fires)
2. Wait for `.dropdown__trigger` to appear, then click it to open the FY dropdown
3. Read all `.se55DropdownPara` option texts; normalise spacing with `re.sub(r'\s+', '', raw)` — options have inconsistent spacing (e.g. `"2024- 2025"` → `"2024-2025"`)
4. Press `Escape` to close the dropdown without selecting anything
5. For each FY whose calendar years overlap `TARGET_YEARS`:
   - Open dropdown, JS-click the matching option by normalised text
   - `time.sleep(2)` for React re-render with new file grid
   - Scrape all `a.fileCard_anchorLink__qyGkD[href]` cards; extract `.fileCard_name__Nl621` text
6. **Filter:** keep only cards where `name.strip().lower().startswith("monthly portfolio")` — rejects all fortnightly variants (`"Fortnightly"`, `"Fotnightly"`, `"Forthnightly"`) without needing to enumerate each typo
7. Parse month + year from filename label (e.g. `"Monthly Portfolio- Sep 30, 2025.xls"`, `"Monthly Portfolio - Mar 31, 2026.xlsx"`)
8. Deduplicate by `(month, year)` — prevents cross-FY duplicates for January/April entries
9. **Result:** 36 Monthly Portfolio files, **March 2023 – March 2026** (Groww MF launched 2023; no earlier data exists)

**Storage:**
```
storage/groww_mutual_fund/{year}/
    groww_mutual_fund_{Month}_{Year}.{ext}
```

---

### ✅ `drivers/iti_mutual_fund.py`

**Website:** https://itimf.com  
**Technique:** Angular SPA; three accordion panels pre-expanded; browser-triggered download  
**Download method:** `page.expect_download()` (Angular click handler, no static URL)

**How it works:**
1. `wait_for_load_state("load")` + `time.sleep(4)` (Angular SPA — `networkidle` never fires)
2. Wait for `.expansion-panel-data` panels to appear
3. Find the Monthly panel by matching `.question-section a` text == `"monthly"` — safely excludes "Half yearly" and "Fortnightly" panels
4. The Year and Month `mat-select` dropdowns both default to "All" — all ~84 rows are pre-rendered in the DOM immediately; **no dropdown interaction needed**
5. Scrape all `.file-list-section` rows from the Monthly panel's `.answer-section`; extract label text from `.file-list-section--name`
6. Parse month + year with regex — handles inconsistent dash spacing: `"Monthly Portfolio - March 2026"`, `"Monthly Portfolio -December 2024"`, `"Monthly Portfolio-August 2024"`, abbreviated months (`"Feb"`, `"Apr"`)
7. Record `row_index` (DOM position) for each entry so Phase 2 can re-locate the exact download link without re-parsing
8. For each file: scroll `a.file-download-link` into view, wrap click in `page.expect_download(timeout=60000)`, save via `download.save_as()`; extension taken from `download.suggested_filename`
9. **Result:** ~84 files, **April 2019 – March 2026**

**Storage:**
```
storage/iti_mutual_fund/{year}/
    iti_mutual_fund_{Month}_{Year}.{ext}
```

---

### 🔲 All Other Drivers (36 stubs)

All remaining AMC drivers are **stub files** — they contain a valid `SiteDriver` class that inherits from `BaseAMCDriver` but have no custom logic yet.

```python
# Example stub
from core.base_driver import BaseAMCDriver

class SiteDriver(BaseAMCDriver):
    pass  # Falls back to BaseAMCDriver's generic logic
```

**Remaining stubs (36):**
```
angel_one_mutual_fund.py           axis_mutual_fund.py
baroda_bnp_paribas_mutual_fund.py  choice_mutual_fund.py
hdfc_mutual_fund.py                helios_mutual_fund.py
hsbc_mutual_fund.py                icici_prudential_mutual_fund.py
invesco_mutual_fund.py             jio_blackrock_mutual_fund.py
jm_financial_mutual_fund.py        kotak_mahindra_mutual_fund.py
lic_mutual_fund.py                 mahindra_manulife_mutual_fund.py
mirae_asset_mutual_fund.py         motilal_oswal_mutual_fund.py
navi_mutual_fund.py                nippon_india_mutual_fund.py
nj_mutual_fund.py                  old_bridge_mutual_fund.py
pgim_india_mutual_fund.py          ppfas_mutual_fund.py
quant_mutual_fund.py               quantum_mutual_fund.py
samco_mutual_fund.py               sbi_mutual_fund.py
shriram_mutual_fund.py             sundaram_mutual_fund.py
tata_mutual_fund.py                taurus_mutual_fund.py
the_wealth_company_mutual_fund.py  trust_mutual_fund.py
unifi_mutual_fund.py               union_mutual_fund.py
uti_mutual_fund.py                 whiteoak_capital_mutual_fund.py
```

---

## 7. Parser Layer — What's Been Built

The parser layer (`parsers/`) is **Phase 2** of the pipeline. It reads the downloaded Excel files from `storage/` and extracts structured equity holdings into CSV.

### Architecture

```
parsers/ingest.py          ← CLI orchestrator
parsers/base_parser.py     ← all shared logic
parsers/amc/{slug}.py      ← AMC-specific thin wrappers (or custom parsers)
```

Run with:
```bash
python parsers/ingest.py                           # parse all AMCs
python parsers/ingest.py --amc bank_of_india_mutual_fund   # single AMC
python parsers/ingest.py --storage /path --output /path    # custom paths
```

### `parsers/base_parser.py` — Shared Utilities

| Function | Purpose |
|---|---|
| `load_sheets(path)` | Universal loader: dispatches to openpyxl / xlrd / pyxlsb based on extension; includes xlrd→BytesIO→openpyxl fallback for mislabelled `.xls` files that are actually OOXML |
| `build_index_map(sheets)` | Reads "Index" sheet (if present) to build fund-code → fund-name mapping |
| `is_equity_fund(fund_name)` | Layer-1 filter: keyword include/exclude lists to reject pure debt, liquid, gold, bond funds |
| `find_header_row(rows)` | Scans for column headers matching regex patterns for Name, ISIN, Industry, Quantity, Market Value, % NAV |
| `extract_equity_holdings(rows, col_map, header_idx)` | Layer-2 filter: collects only rows inside the "Equity & Equity related" section; stops at section-end keywords (Debt, TREPS, Repo, Cash, Total…); normalises pct_to_nav (fraction→percent if \|pct\| < 1) |
| `parse_storage_filename(fname)` | Extracts `(month, year)` from `{slug}_{Month}_{Year}.ext` filenames |
| `parse_flat_amc(slug, label)` | Generic walker for `storage/{slug}/{year}/` flat layout |
| `parse_per_fund_amc(slug, label)` | Generic walker for `storage/{slug}/{fund_slug}/{year}/` per-fund layout |

### Excel Format Handling

| Format | Library | Notes |
|---|---|---|
| `.xlsx` | openpyxl | Standard modern format |
| `.xls` (true BIFF8) | xlrd | Legacy Excel 97–2003 |
| `.xls` (mislabelled OOXML) | xlrd → BytesIO → openpyxl | Magic bytes `PK\x03\x04`; xlrd rejects, openpyxl reads via BytesIO |
| `.xlsb` | pyxlsb | Binary workbook — used by ABSL 2018–2021 |

### Parser Files

| File | Type | Notes |
|---|---|---|
| `parsers/amc/360_one_mutual_fund.py` | Thin wrapper | Calls `parse_flat_amc` |
| `parsers/amc/abakkus_mutual_fund.py` | Thin wrapper | Calls `parse_flat_amc` |
| `parsers/amc/aditya_birla_sun_life_mutual_fund.py` | Thin wrapper | Calls `parse_flat_amc` |
| `parsers/amc/bajaj_finserv_mutual_fund.py` | Thin wrapper | Calls `parse_flat_amc` |
| `parsers/amc/bandhan_mutual_fund.py` | Custom | Per-fund structure; extracts fund name from row 1 col 1 |
| `parsers/amc/bank_of_india_mutual_fund.py` | Custom | Index sheet (2022+) + no-Index fallback (2018–2021) |
| `parsers/amc/baroda_bnp_paribas_mutual_fund.py` | Custom | Non-standard filenames; date extracted from cell content |
| `parsers/amc/canara_robeco_mutual_fund.py` | Custom | Dual-mode: year folders (pre-2021) + fund-slug folders (post-2021) |
| `parsers/amc/capitalmind_mutual_fund.py` | Thin wrapper | Calls `parse_per_fund_amc` |
| `parsers/amc/dsp_mutual_fund.py` | Thin wrapper | Calls `parse_flat_amc` |
| `parsers/amc/edelweiss_mutual_fund.py` | Custom | 72-sheet workbook; Index sheet mapping; title-row fallback |

### Output — Current Results

```
parsed_output/360_one_mutual_fund.csv               →   10,539 rows
parsed_output/abakkus_mutual_fund.csv               →      184 rows
parsed_output/aditya_birla_sun_life_mutual_fund.csv → 209,310 rows
parsed_output/bajaj_finserv_mutual_fund.csv         →   13,797 rows
parsed_output/bandhan_mutual_fund.csv               →   18,709 rows
parsed_output/bank_of_india_mutual_fund.csv         →   53,231 rows
parsed_output/baroda_bnp_paribas_mutual_fund.csv    →      157 rows
parsed_output/canara_robeco_mutual_fund.csv         →   31,921 rows
parsed_output/capitalmind_mutual_fund.csv           →      324 rows
parsed_output/dsp_mutual_fund.csv                   →   74,481 rows
parsed_output/edelweiss_mutual_fund.csv             → 123,433 rows
─────────────────────────────────────────────────────────────────────
parsed_output/all_amc_combined.csv                  → 536,086 rows  (80 MB)
```

---

## 8. Bugs Found & Fixed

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

## 9. File Naming & Storage Convention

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

## 10. Current Status & Pending Work

### ✅ Completed

| Item | Status |
|------|--------|
| Project structure & folder layout | ✅ Done |
| `requirements.txt` (incl. xlrd, pyxlsb) | ✅ Done |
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
| **Edelweiss Mutual Fund** driver | ✅ Implemented & tested |
| **Franklin Templeton Mutual Fund** driver | ✅ Implemented & tested (99 files, 2018–2026) |
| **Groww Mutual Fund** driver | ✅ Implemented & tested (36 files, Mar 2023–Mar 2026) |
| **ITI Mutual Fund** driver | ✅ Implemented & tested (~84 files, Apr 2019–Mar 2026) |
| **Parser layer** (`parsers/`) — all 11 AMCs | ✅ Implemented & tested |
| **Parser stubs** for FT, Groww, ITI | ✅ Created (`parsers/amc/`) |
| **536,086 equity holdings** extracted to CSV | ✅ Done |

### 🔲 Pending

| Item | Priority |
|------|----------|
| Implement remaining 36 AMC scraper drivers | High |
| Add parsers for new drivers as they are completed | High |
| Fix Bandhan "Large and Mid Cap Fund" name mismatch | Medium |
| Investigate ABSL July 2025 ZIP (no Excel found inside) | Medium |
| Remove `df.iloc[...]` slice once all drivers are stable | Medium |
| Add a CSV/log file to track download status per AMC | Low |
| Add retry logic for failed downloads | Low |

---

## 11. Key Design Decisions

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

### Why two equity filter layers in the parser?

A single keyword filter on the fund name isn't enough — many funds have "hybrid" or "balanced" in their name and still contain an equity section. Conversely, some pure-equity fund names don't contain obvious keywords. The two-layer approach handles both cases:
1. **Layer 1 (fund-level):** `is_equity_fund()` filters out obvious non-equity funds by name keywords (liquid, gilt, bond, gold ETF, etc.). This avoids loading sheets that will never produce equity rows.
2. **Layer 2 (row-level):** `extract_equity_holdings()` only collects rows from inside the "Equity & Equity related" section header, stopping at any debt/cash/total section header. This is the reliable ground-truth filter — it works even for hybrid funds that hold both equity and debt.

### Why use BytesIO for mislabelled `.xls` files?

Some AMCs (Abakkus, others) produce `.xls` files that are actually OOXML XML (xlsx format) — the magic bytes are `PK\x03\x04`. xlrd detects this and raises `XLRDError: Excel xlsx file; not supported`. Simply passing the path to openpyxl would fail because openpyxl checks the file extension. Reading the raw bytes into `io.BytesIO` bypasses the extension check and lets openpyxl parse the content correctly.

### Why `parse_flat_amc()` and `parse_per_fund_amc()` in base_parser?

Rather than writing identical boilerplate walk-and-parse loops in every thin-wrapper parser, two generic walkers in `base_parser` cover the two storage layouts. 37 of the 49 AMCs will likely be flat-layout → thin wrapper calling `parse_flat_amc`. Only AMCs with per-fund storage (Bandhan, Capitalmind, Canara Robeco post-2021) need custom code.
