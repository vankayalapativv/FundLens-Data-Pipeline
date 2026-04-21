# FundLens Driver Development Log

Tracks when each AMC driver was built/debugged and its current status.

---

## Completed Drivers

| # | AMC Name | Driver File | Date Completed | Key Notes |
|---|----------|-------------|----------------|-----------|
| 1 | 360 ONE Mutual Fund | `360_one_mutual_fund.py` | 2026-04-14 | Extracts via iframe; maps files to Year + Month |
| 2 | Abakkus Mutual Fund | `abakkus_mutual_fund.py` | 2026-04-14 | Dismisses declaration modal; scrapes Monthly Portfolio Disclosure section |
| 3 | Aditya Birla Sun Life Mutual Fund | `aditya_birla_sun_life_mutual_fund.py` | 2026-04-14 | Waits for spinner to clear; checkbox-based download; downloads ZIP then extracts Excel |
| 4 | Bajaj Finserv Mutual Fund | `bajaj_finserv_mutual_fund.py` | 2026-04-14 | Dropdown interface; iterates Financial Year tabs to collect all months |
| 5 | Bandhan Mutual Fund | `bandhan_mutual_fund.py` | 2026-04-14 | SPA (React); dismisses CleverTap push-notification overlay (`#wzrk-cancel`); clicks `input[readonly]` to open fund dropdown; uses `page.expect_download()` per entry |
| 6 | Bank of India Mutual Fund | `bank_of_india_mutual_fund.py` | 2026-04-15 | jQuery datepicker (readonly inputs); sets date range 01/01/2018 → today via JS; clicks Search button; downloads via `requests.Session()` (query-string stripped before extension check) |
| 7 | Canara Robeco Mutual Fund | `canara_robeco_mutual_fund.py` | 2026-04-16 | Direct URL navigation `?filteryear=&filtermonth=&pagination=`; dual-mode: 2018–Aug 2021 consolidated file saved flat under `{year}/`; post-Aug 2021 per-fund files under `{fund_slug}/{year}/`; strip-based fund name parser handles inconsistent title formats (MD- prefix, -Feb date suffix); `a.next` pagination detection |
| 8 | Capitalmind Mutual Fund | `capitalmind_mutual_fund.py` | 2026-04-16 | Dismisses "NOT A US PERSON" declaration modal (`#onload button.blue-button`); clicks `#v-pills-home-tab5` (Monthly Portfolio tab — tab5, NOT tab4 which is Fortnightly); scrapes accordion items in `#v-pills-tabContent5` — fund name from `.accordion-header button`, month/year from `.about-text.mt-4 h6`, href from `a.download-dotted-button`; equity-only filter (only Flexi Cap passes — Liquid, Multi Asset, Arbitrage excluded); `load` + `time.sleep(3)` instead of `networkidle` (site never reaches idle); downloads via `requests.Session()` |
| 9 | DSP Mutual Fund | `dsp_mutual_fund.py` | 2026-04-16 | Scrapes `.faux-row.w-row a[href$='.zip']` links from static Webflow page; parses month+year from link text (handles full + abbreviated month names); skips `(temp)` placeholder entries; downloads ZIP via `requests.Session()`; extracts equity Excel (Pass 1: filename contains 'equity'; Pass 2: excludes 'debt'); deletes ZIP after extraction; target range Jan 2022 – present; storage flat `{year}/dsp_mutual_fund_{Month}_{Year}.{ext}`; `load` + `time.sleep(4)` (networkidle never fires) |
| 10 | Edelweiss Mutual Fund | `edelweiss_mutual_fund.py` | 2026-04-16 | Angular SPA with Angular Material `mat-select` year dropdown; click "Portfolio of scheme(s)" left tab → "Monthly Portfolio and Risk-o-Meter" inner tab; open `mat-select[placeholder="Select Year"]` to read available years from CDK overlay `mat-option`; iterate years, select each, scrape `#content_1 ul.innerDownloadTabs li a[href]` + `p.tabFontCss` text; URLs contain spaces → percent-encode with `.replace(' ', '%20')` before `requests.get()`; direct `.xlsx` download (no ZIP); storage flat `{year}/edelweiss_mutual_fund_{Month}_{Year}.xlsx` |
| 11 | Franklin Templeton Mutual Fund | `franklin_templeton_mutual_fund.py` | 2026-04-21 | Angular SPA at `/reports`; wait for `#scroll-bar-report` to confirm sub-page rendered; click `#v-pills-tab button.nav-link` with text "Monthly Portfolio Disclosure"; wait for `#report-tabs a[href]` (NOT `.tab-pane.active` — content is NOT in a Bootstrap tab-pane); scrape all `<a href>` from `#report-tabs`; hrefs are relative without leading slash (`download/en-in/...`) → prepend `BASE_URL/`; percent-encode spaces (many old filenames have literal spaces); parse month+year from link text (first year + first month found); deduplicate by (month, year) key — site has duplicate rows for Jan 2018, Dec 2019, Feb 2014 etc.; 99 files 2018–2026; direct `.xlsx`/`.xls` download via `requests.Session()` |
| 12 | Groww Mutual Fund | `groww_mutual_fund.py` | 2026-04-21 | React SPA; `load` + `time.sleep(4)` (networkidle never fires); wait for `.dropdown__trigger`; open dropdown once to read all FY option texts (`2026-2027`, `2025-2026`, etc.); normalise spacing with `re.sub(r'\s+','',raw)` (options have inconsistent spaces like `"2024- 2025"`); for each in-scope FY: open dropdown → JS-click matching `.se55DropdownPara` by normalised text → `time.sleep(2)` for React re-render → scrape `a.fileCard_anchorLink__qyGkD` cards; filter: keep only filenames starting with `"monthly portfolio"` (reject all fortnightly variants: "Fortnightly", "Fotnightly", "Forthnightly"); deduplicate by (month, year); **36 files, March 2023 – March 2026** (Groww MF launched 2023; no earlier data exists) |
| 13 | ITI Mutual Fund | `iti_mutual_fund.py` | 2026-04-21 | Angular SPA; page has three accordion panels (Half yearly / Monthly / Fortnightly) all pre-expanded; Year+Month dropdowns both default to "All" so all ~84 rows are in DOM immediately — no dropdown interaction needed; identify Monthly panel by matching `.question-section a` text == `"monthly"`; scrape `.file-list-section` rows → parse month+year from `.file-list-section--name` (handles inconsistent dash spacing: `"- March"`, `"-December"`, `"-August"`); store `row_index` for each entry; download via `page.expect_download()` + `link.click()` per row; extension from `download.suggested_filename`; **~84 files, April 2019 – March 2026** |

---

## Pending Drivers (Stub Only)

| # | AMC Name | Driver File | Status |
|---|----------|-------------|--------|
| 14 | Angel One Mutual Fund | `angel_one_mutual_fund.py` | Stub |
| 15 | Axis Mutual Fund | `axis_mutual_fund.py` | Stub |
| 16 | Baroda BNP Paribas Mutual Fund | `baroda_bnp_paribas_mutual_fund.py` | Stub |
| 17 | Choice Mutual Fund | `choice_mutual_fund.py` | Stub |
| 18 | HDFC Mutual Fund | `hdfc_mutual_fund.py` | Stub |
| 19 | Helios Mutual Fund | `helios_mutual_fund.py` | Stub |
| 20 | HSBC Mutual Fund | `hsbc_mutual_fund.py` | Stub |
| 21 | ICICI Prudential Mutual Fund | `icici_prudential_mutual_fund.py` | Stub |
| 22 | Invesco Mutual Fund | `invesco_mutual_fund.py` | Stub |
| 23 | Jio BlackRock Mutual Fund | `jio_blackrock_mutual_fund.py` | Stub |
| 24 | JM Financial Mutual Fund | `jm_financial_mutual_fund.py` | Stub |
| 25 | Kotak Mahindra Mutual Fund | `kotak_mahindra_mutual_fund.py` | Stub |
| 26 | LIC Mutual Fund | `lic_mutual_fund.py` | Stub |
| 27 | Mahindra Manulife Mutual Fund | `mahindra_manulife_mutual_fund.py` | Stub |
| 28 | Mirae Asset Mutual Fund | `mirae_asset_mutual_fund.py` | Stub |
| 29 | Motilal Oswal Mutual Fund | `motilal_oswal_mutual_fund.py` | Stub |
| 30 | Navi Mutual Fund | `navi_mutual_fund.py` | Stub |
| 31 | Nippon India Mutual Fund | `nippon_india_mutual_fund.py` | Stub |
| 32 | NJ Mutual Fund | `nj_mutual_fund.py` | Stub |
| 33 | Old Bridge Mutual Fund | `old_bridge_mutual_fund.py` | Stub |
| 34 | PGIM India Mutual Fund | `pgim_india_mutual_fund.py` | Stub |
| 35 | PPFAS Mutual Fund | `ppfas_mutual_fund.py` | Stub |
| 36 | Quant Mutual Fund | `quant_mutual_fund.py` | Stub |
| 37 | Quantum Mutual Fund | `quantum_mutual_fund.py` | Stub |
| 38 | SAMCO Mutual Fund | `samco_mutual_fund.py` | Stub |
| 39 | SBI Mutual Fund | `sbi_mutual_fund.py` | Stub |
| 40 | Shriram Mutual Fund | `shriram_mutual_fund.py` | Stub |
| 41 | Sundaram Mutual Fund | `sundaram_mutual_fund.py` | Stub |
| 42 | Tata Mutual Fund | `tata_mutual_fund.py` | Stub |
| 43 | Taurus Mutual Fund | `taurus_mutual_fund.py` | Stub |
| 44 | The Wealth Company Mutual Fund | `the_wealth_company_mutual_fund.py` | Stub |
| 45 | Trust Mutual Fund | `trust_mutual_fund.py` | Stub |
| 46 | Unifi Mutual Fund | `unifi_mutual_fund.py` | Stub |
| 47 | Union Mutual Fund | `union_mutual_fund.py` | Stub |
| 48 | UTI Mutual Fund | `uti_mutual_fund.py` | Stub |
| 49 | WhiteOak Capital Mutual Fund | `whiteoak_capital_mutual_fund.py` | Stub |

---

## Known Issues / Follow-ups

| AMC | Issue | Status |
|-----|-------|--------|
| Bandhan Mutual Fund | "Bandhan Large and Mid Cap Fund" not found in dropdown — name on site likely differs | Open |
| Aditya Birla Sun Life | July 2025 ZIP downloaded but no Excel found inside | Open |

---

## Progress Summary

- **Completed:** 13 / 49 drivers (26%)
- **Pending:** 36 / 49 drivers (74%)
- **Parser layer:** 11 / 49 AMCs parsed → 536,086 equity holdings
- **Last updated:** 2026-04-21
