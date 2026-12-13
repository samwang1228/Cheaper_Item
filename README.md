**English** | [繁體中文](./README.zh-TW.md)

# Cheaper Item — Cross-Platform Price Comparison Searcher

A locally hosted cross-platform product price comparison tool built with FastAPI. Enter a keyword to query major Taiwanese e-commerce platforms concurrently and list matching items **starting from the cheapest price**.

![Cheaper Item Demo](./img/image.png)

## Supported Platforms
- **Google Shopping (Cross-Platform Aggregator: momo, Shopee, Books.com.tw, Rakuten, Coupang, etc.)**: Queries Taiwan Google Shopping via free SerpApi / Serper.dev APIs, with on-click direct merchant link resolution and a 30-minute local cache to save quota.
- **PChome 24h**: Fetches live results from PChome's public search API (no API key required, unlimited queries).
- **Yahoo Shopping Center (Taiwan)**: Parses structured product data from search result pages (no API key required, unlimited queries).
- **momo Direct / Shopee Direct**: Disabled by default due to official WAF and login restrictions; when enabled and blocked, gracefully degrades with a one-click direct search link to the original site.

## Features
- Concurrent multi-platform search sorted by total price or **auto-calculated unit price** (e.g., parses `(24入/箱)(環保無標籤版)x2箱` → 48 bottles → `NT$ 16.2 / bottle`).
- Built-in **strict relevance filter** (enabled by default, toggleable to relaxed mode) to filter out unrelated low-priced items.
- **Min / Max price** filtering (pushed down to platform search parameters to skip cheap accessories).
- **Exclude keywords** filter (e.g., `保護套 殼 貼` to filter out cases/accessories).
- List / Grid view toggle, recent search history, and `/` keyboard shortcut to focus the search bar.

## Search Relevance & Precision

To prevent e-commerce search engines from returning low-priced fuzzy matches when sorted by price ascending (for example, searching `泰山純水600ml` and getting NT\$5 wet wipes that only match `純水`), this project uses a two-stage strategy implemented in `app/relevance.py`:

1. **Fetch by Relevance First, Sort by Price Locally**
   - Platforms are queried using their relevance sort order first (PChome fetches pages 1–2 concurrently for up to 40 items; Yahoo fetches up to 40 relevance-sorted items) so irrelevant cheap items do not crowd page 1.
   - After local relevance filtering, URL deduplication, and price/keyword filtering, the remaining items are sorted by price ascending (or descending).

2. **Automatic CJK & Spec Tokenization**
   - Applies NFKC full-width-to-half-width normalization and lowercasing, then splits contiguous CJK runs from ASCII/alphanumeric specs (e.g., `泰山純水600ml` → CJK `泰山純水` + spec `600ml`).
   - **Numeric & unit specs** (e.g., `600ml`, `500g`, `128gb`): allows optional whitespace (`600 ml`) and enforces numeric boundaries (prevents `2` from matching `2000` or `24入`).
   - **CJK keywords**: ignores whitespace and common punctuation inside titles (e.g., `TAISUN 泰山 純水600ml` matches `泰山純水`), and checks full character coverage plus bigram overlap for longer CJK strings.

3. **Two Matching Modes**
   - **Strict mode (`strict=true`, default)**: Requires every ASCII/spec token and CJK chunk to match for high precision.
   - **Relaxed mode (`strict=false`)**: Keeps items with an average token match score of at least 60%; if strict mode finds 0 items, the UI offers a one-click button to re-search in relaxed mode.

## Prerequisites: Free API Accounts (for momo / Shopee via Google Shopping)

> **Note**: To enable **Google Shopping (momo, Shopee, Books.com.tw, Rakuten, Coupang, etc.)**, you need to register a free account (no credit card required) on at least one of the following services:
>
> 1. **SerpApi** (Recommended — **100 free queries/month**, resets monthly, supports resolving real direct merchant product URLs): https://serpapi.com
> 2. **Serper.dev** (Backup — **2,500 free queries** upon sign-up): https://serper.dev
>
> **Smart Fallback & Quota-Saving Design**:
> - When both keys are configured, the app **prioritizes SerpApi** (more reliable Taiwan results + lazy on-click direct product URL resolution via `/api/go/{token_id}`) and **automatically falls back to Serper.dev** if SerpApi fails or runs out of quota.
> - You can override the preferred provider by setting `GOOGLE_SHOPPING_PROVIDER=serper` in `.env`.
> - **30-minute local cache**: adjusting price bounds, exclude keywords, or sort order for the same keyword within 30 minutes hits the cache and spends **0 extra API credits**. Clicking the same Google Shopping product twice also hits the resolved-URL cache (`0` extra credits).
> - Without API keys, **PChome 24h** and **Yahoo Shopping Center** still work completely free with no limits.

### Configure `.env`

```bash
# Copy the template to create .env (.env is gitignored and will not be committed)
cp .env.example .env
```

Open `.env` and paste your API key(s):

```env
SERPAPI_API_KEY=your_serpapi_api_key
SERPER_API_KEY=your_serper_api_key
```

## Quick Start

```bash
# 1. Activate the virtual environment
source .venv/bin/activate

# 2. Start the local server
uvicorn app.main:app --reload --port 8000
```

Then open your browser at: http://127.0.0.1:8000

## Project Structure

```text
cheaper_item/
├── .env.example               # API key environment variable template
├── README.md                  # English documentation (default)
├── README.zh-TW.md            # Traditional Chinese documentation
├── app/
│   ├── main.py                # FastAPI entry point, routes, and /api/go redirector
│   ├── models.py              # Pydantic data models
│   ├── relevance.py           # CJK/spec tokenization and strict/relaxed relevance filter
│   ├── unit_price.py          # Automatic pack-size parsing and per-unit price calculator
│   └── scrapers/
│       ├── __init__.py        # Concurrent multi-platform search orchestrator
│       ├── base.py            # Base scraper interface
│       ├── google_shopping.py # Dual-provider Google Shopping scraper (SerpApi / Serper.dev) + cache
│       ├── pchome.py          # PChome 24h scraper
│       ├── yahoo.py           # Yahoo Shopping Center scraper
│       ├── momo.py            # momo Shopping direct scraper
│       └── shopee.py          # Shopee Taiwan direct scraper
├── img/
│   └── image.png              # Web UI demo screenshot
├── issue/
│   ├── open_issue.md          # Open issues tracker
│   └── close_issue.md         # Resolved issues tracker
├── static/
│   ├── index.html             # Web UI layout
│   ├── styles.css             # Stylesheet
│   └── app.js                 # Frontend interactive logic
├── LICENSE                    # MIT License
└── requirements.txt
```

## License & Disclaimer

This project is licensed under the [MIT License](./LICENSE) — Copyright (c) 2026 Sam Wang ([@samwang1228](https://github.com/samwang1228)).

> **Disclaimer**: This tool is intended for personal price-comparison and educational use only. Actual product availability, pricing, and shipping terms are subject to the respective e-commerce platforms. Please respect the Terms of Service of all third-party platforms and APIs.
