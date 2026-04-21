# FundLens Data Pipeline

A Python-based automated data pipeline that scrapes and downloads **Monthly Portfolio Disclosure** Excel files from 49 Indian Mutual Fund AMC (Asset Management Company) websites, covering the period **January 2018 – present**.

---

## Overview

SEBI mandates that every AMC publish a monthly portfolio disclosure. Each AMC hosts these files differently — some on static pages, some behind React SPAs, some requiring form submissions with date ranges. This pipeline handles all of them through a driver-per-AMC architecture.

```
amc_links_registry.xlsx   ← registry of all 49 AMC names + URLs
        │
        ▼
   main.py (orchestrator)          ← Phase 1: Download
        │
        ├── loads SiteDriver from drivers/{amc_slug}.py
        ├── driver.get_files()          → returns list of file URLs / metadata
        └── driver.download_selected_files()  → saves files to storage/

        │
        ▼
   parsers/ingest.py (orchestrator) ← Phase 2: Parse
        │
        ├── loads parser from parsers/amc/{amc_slug}.py
        ├── parser.parse()             → reads Excel, extracts equity holdings
        └── saves to parsed_output/{amc_slug}.csv
```

Downloaded files are organised as:
```
storage/
└── {amc_slug}/
    └── {year}/
        └── {amc_slug}_{Month}_{Year}.{ext}
```

Parsed output (CSV) is organised as:
```
parsed_output/
├── {amc_slug}.csv            ← per-AMC CSV
└── all_amc_combined.csv      ← all AMCs combined
```

CSV columns: `amc, fund_name, month, year, instrument_name, isin, industry, quantity, market_value_lacs, pct_to_nav`

---

## Project Structure

```
FundLens-Data-Pipeline/
├── main.py                        # Orchestrator — reads registry, runs each driver
├── amc_links_registry.xlsx        # Registry: AMC name + URL for all 49 AMCs
├── requirements.txt               # Python dependencies
├── setup.sh                       # Creates a clean .venv and installs everything
├── DRIVER_LOG.md                  # Development log — when each driver was built
│
├── core/
│   ├── base_driver.py             # BaseAMCDriver — fallback for simple sites
│   └── downloader.py              # Shared HTTP download helper
│
├── drivers/
│   ├── 360_one_mutual_fund.py                # ✅ Complete
│   ├── abakkus_mutual_fund.py                # ✅ Complete
│   ├── aditya_birla_sun_life_mutual_fund.py  # ✅ Complete
│   ├── bajaj_finserv_mutual_fund.py          # ✅ Complete
│   ├── bandhan_mutual_fund.py                # ✅ Complete
│   ├── bank_of_india_mutual_fund.py          # ✅ Complete
│   ├── canara_robeco_mutual_fund.py          # ✅ Complete
│   ├── capitalmind_mutual_fund.py            # ✅ Complete
│   ├── dsp_mutual_fund.py                    # ✅ Complete
│   ├── edelweiss_mutual_fund.py              # ✅ Complete
│   ├── franklin_templeton_mutual_fund.py     # ✅ Complete
│   ├── groww_mutual_fund.py                  # ✅ Complete
│   ├── iti_mutual_fund.py                    # ✅ Complete
│   └── ... (36 stub drivers)
│
├── utils/
│   └── string_helpers.py          # slugify() helper
│
└── storage/                       # Downloaded files (git-ignored)
    └── {amc_slug}/{year}/...
```

---

## Setup

### Prerequisites
- Python 3.11+
- Git

### Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/vankayalapativv/FundLens-Data-Pipeline.git
cd FundLens-Data-Pipeline

# 2. Create a clean virtual environment and install all dependencies
bash setup.sh

# 3. Activate the environment
source .venv/bin/activate

# 4. Run the pipeline
python main.py
```

`setup.sh` does the following automatically:
1. Deletes any existing `.venv`
2. Creates a fresh virtual environment
3. Installs all packages from `requirements.txt`
4. Installs the Chromium browser for Playwright

### Dependencies

| Package | Purpose |
|---------|---------|
| `playwright` | Browser automation (handles SPAs, React apps, JS-rendered pages) |
| `pandas` | Reads the AMC registry Excel file |
| `openpyxl` | pandas engine for `.xlsx` files |
| `requests` | Direct HTTP file downloads (used by some drivers) |

---

## How It Works

### Orchestrator (`main.py`)

1. Reads `amc_links_registry.xlsx` — contains every AMC name and its portfolio disclosure URL
2. For each AMC, dynamically imports `drivers/{amc_slug}.py`
3. Calls `driver.get_files()` to discover all downloadable files
4. Calls `driver.download_selected_files()` to save them locally
5. Falls back to `BaseAMCDriver` if no custom driver exists yet

### Driver Architecture

Each driver lives in `drivers/` and contains a `SiteDriver` class that extends `BaseAMCDriver`. Every driver implements two methods:

```python
class SiteDriver(BaseAMCDriver):

    def get_files(self):
        # Scrapes the AMC site and returns a list of file metadata dicts:
        # [{'url': '...', 'month': 'March', 'year': '2026', 'ext': 'xlsx'}, ...]
        ...

    def download_selected_files(self, files, amc_slug):
        # Downloads each file into storage/{amc_slug}/{year}/
        ...
```

### Target Years

All drivers filter for files from **2018 to 2026** (configurable via `TARGET_YEARS` at the top of each driver).

### Storage Naming Convention

```
storage/
└── bank_of_india_mutual_fund/
    ├── 2018/
    │   ├── bank_of_india_mutual_fund_January_2018.xls
    │   └── bank_of_india_mutual_fund_February_2018.xls
    └── 2026/
        └── bank_of_india_mutual_fund_March_2026.xlsx
```

For fund-level AMCs (e.g. Bandhan), an extra level is added:
```
storage/bandhan_mutual_fund/bandhan_small_cap_fund/2026/...
```

---

## Driver Status

| # | AMC | Driver | Status |
|---|-----|--------|--------|
| 1 | 360 ONE Mutual Fund | `360_one_mutual_fund.py` | ✅ Complete |
| 2 | Abakkus Mutual Fund | `abakkus_mutual_fund.py` | ✅ Complete |
| 3 | Aditya Birla Sun Life Mutual Fund | `aditya_birla_sun_life_mutual_fund.py` | ✅ Complete |
| 4 | Angel One Mutual Fund | `angel_one_mutual_fund.py` | 🔧 Stub |
| 5 | Axis Mutual Fund | `axis_mutual_fund.py` | 🔧 Stub |
| 6 | Bajaj Finserv Mutual Fund | `bajaj_finserv_mutual_fund.py` | ✅ Complete |
| 7 | Bandhan Mutual Fund | `bandhan_mutual_fund.py` | ✅ Complete |
| 8 | Bank of India Mutual Fund | `bank_of_india_mutual_fund.py` | ✅ Complete |
| 9 | Baroda BNP Paribas Mutual Fund | `baroda_bnp_paribas_mutual_fund.py` | 🔧 Stub |
| 10 | Canara Robeco Mutual Fund | `canara_robeco_mutual_fund.py` | ✅ Complete |
| 11 | Capitalmind Mutual Fund | `capitalmind_mutual_fund.py` | ✅ Complete |
| 12 | Choice Mutual Fund | `choice_mutual_fund.py` | 🔧 Stub |
| 13 | DSP Mutual Fund | `dsp_mutual_fund.py` | ✅ Complete |
| 14 | Edelweiss Mutual Fund | `edelweiss_mutual_fund.py` | ✅ Complete |
| 15 | Franklin Templeton Mutual Fund | `franklin_templeton_mutual_fund.py` | ✅ Complete |
| 16 | Groww Mutual Fund | `groww_mutual_fund.py` | ✅ Complete |
| 17 | HDFC Mutual Fund | `hdfc_mutual_fund.py` | 🔧 Stub |
| 18 | Helios Mutual Fund | `helios_mutual_fund.py` | 🔧 Stub |
| 19 | HSBC Mutual Fund | `hsbc_mutual_fund.py` | 🔧 Stub |
| 20 | ICICI Prudential Mutual Fund | `icici_prudential_mutual_fund.py` | 🔧 Stub |
| 21 | Invesco Mutual Fund | `invesco_mutual_fund.py` | 🔧 Stub |
| 22 | ITI Mutual Fund | `iti_mutual_fund.py` | ✅ Complete |
| 23 | Jio BlackRock Mutual Fund | `jio_blackrock_mutual_fund.py` | 🔧 Stub |
| 24 | JM Financial Mutual Fund | `jm_financial_mutual_fund.py` | 🔧 Stub |
| 25 | Kotak Mahindra Mutual Fund | `kotak_mahindra_mutual_fund.py` | 🔧 Stub |
| 26 | LIC Mutual Fund | `lic_mutual_fund.py` | 🔧 Stub |
| 27 | Mahindra Manulife Mutual Fund | `mahindra_manulife_mutual_fund.py` | 🔧 Stub |
| 28 | Mirae Asset Mutual Fund | `mirae_asset_mutual_fund.py` | 🔧 Stub |
| 29 | Motilal Oswal Mutual Fund | `motilal_oswal_mutual_fund.py` | 🔧 Stub |
| 30 | Navi Mutual Fund | `navi_mutual_fund.py` | 🔧 Stub |
| 31 | Nippon India Mutual Fund | `nippon_india_mutual_fund.py` | 🔧 Stub |
| 32 | NJ Mutual Fund | `nj_mutual_fund.py` | 🔧 Stub |
| 33 | Old Bridge Mutual Fund | `old_bridge_mutual_fund.py` | 🔧 Stub |
| 34 | PGIM India Mutual Fund | `pgim_india_mutual_fund.py` | 🔧 Stub |
| 35 | PPFAS Mutual Fund | `ppfas_mutual_fund.py` | 🔧 Stub |
| 36 | Quant Mutual Fund | `quant_mutual_fund.py` | 🔧 Stub |
| 37 | Quantum Mutual Fund | `quantum_mutual_fund.py` | 🔧 Stub |
| 38 | SAMCO Mutual Fund | `samco_mutual_fund.py` | 🔧 Stub |
| 39 | SBI Mutual Fund | `sbi_mutual_fund.py` | 🔧 Stub |
| 40 | Shriram Mutual Fund | `shriram_mutual_fund.py` | 🔧 Stub |
| 41 | Sundaram Mutual Fund | `sundaram_mutual_fund.py` | 🔧 Stub |
| 42 | Tata Mutual Fund | `tata_mutual_fund.py` | 🔧 Stub |
| 43 | Taurus Mutual Fund | `taurus_mutual_fund.py` | 🔧 Stub |
| 44 | The Wealth Company Mutual Fund | `the_wealth_company_mutual_fund.py` | 🔧 Stub |
| 45 | Trust Mutual Fund | `trust_mutual_fund.py` | 🔧 Stub |
| 46 | Unifi Mutual Fund | `unifi_mutual_fund.py` | 🔧 Stub |
| 47 | Union Mutual Fund | `union_mutual_fund.py` | 🔧 Stub |
| 48 | UTI Mutual Fund | `uti_mutual_fund.py` | 🔧 Stub |
| 49 | WhiteOak Capital Mutual Fund | `whiteoak_capital_mutual_fund.py` | 🔧 Stub |

**Progress: 13 / 49 complete (26%)**

---

## Writing a New Driver

To implement a stub driver, create `drivers/{amc_slug}.py` with:

```python
import os
import time
from core.base_driver import BaseAMCDriver

TARGET_YEARS = [str(y) for y in range(2018, 2027)]

class SiteDriver(BaseAMCDriver):

    def get_files(self):
        """
        Navigate/scrape the AMC page and return a list of dicts:
        [{'url': str, 'month': str, 'year': str, 'ext': str}, ...]
        """
        self.page.wait_for_load_state("networkidle", timeout=30000)
        # ... your scraping logic here
        return files

    def download_selected_files(self, files, amc_slug):
        """
        Download each file to storage/{amc_slug}/{year}/{filename}.
        Skip files that already exist (idempotent).
        """
        base_storage = os.path.join("storage", amc_slug)
        for file in files:
            year_folder = os.path.join(base_storage, file['year'])
            os.makedirs(year_folder, exist_ok=True)
            filename  = f"{amc_slug}_{file['month']}_{file['year']}.{file['ext']}"
            save_path = os.path.join(year_folder, filename)
            if os.path.exists(save_path):
                continue
            # ... download logic
```

Common patterns used across drivers:

| Site Type | Approach |
|-----------|----------|
| Static HTML / direct links | `requests.get(url)` after scraping `<a href>` tags |
| React / Next.js SPA | `wait_for_load_state("networkidle")` then DOM scrape |
| jQuery datepicker form | Set dates via JS, click Search, then scrape results |
| Browser-triggered download | `page.expect_download()` context manager |
| ZIP containing Excel | Download ZIP, extract with `zipfile`, keep `.xlsx` |

---

## Known Issues

| AMC | Issue |
|-----|-------|
| Bandhan Mutual Fund | "Bandhan Large and Mid Cap Fund" not found in dropdown — name on site may differ |
| Aditya Birla Sun Life | July 2025 ZIP downloads successfully but contains no Excel file |

---

## Development Log

See [`DRIVER_LOG.md`](./DRIVER_LOG.md) for a full table of when each driver was built and the key technical challenges solved.

---

## Notes

- The `storage/` directory is **git-ignored** — downloaded files live only on your machine and are re-generated by running the pipeline
- The browser runs in **headed mode** (`headless=False`) so you can watch it work and debug issues visually
- The `df.head(10)` limit in `main.py` is temporary — remove it once all drivers are stable to process all 49 AMCs in one run
