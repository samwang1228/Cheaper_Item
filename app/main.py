"""FastAPI application entry point for the Cheaper Item price comparison tool."""

from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.models import PlatformStatus, ProductItem, SearchResponse
from app.relevance import filter_by_relevance
from app.scrapers import SCRAPERS, search_all_platforms
from app.scrapers.google_shopping import GoogleShoppingScraper
from app.unit_price import enrich_unit_prices

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

load_dotenv(BASE_DIR / ".env")

app = FastAPI(title="Cheaper Item - 跨平台比價搜尋器")


def _deduplicate_items(items: list[ProductItem]) -> list[ProductItem]:
    """Remove duplicate products, preferring direct scrapers over Google Shopping.

    Direct platform items are deduplicated by URL. Google Shopping items that share
    a fallback merchant search URL are deduplicated by ``(source_name, title, price)``
    so distinct offers from the same store are preserved.

    Args:
        items: Raw list of matched product items across platforms.

    Returns:
        A deduplicated list of ProductItem instances.
    """
    prioritized = sorted(items, key=lambda x: 1 if x.platform_id == "google_shopping" else 0)
    deduped: list[ProductItem] = []
    seen_urls: set[str] = set()
    seen_google_keys: set[tuple[str | None, str, int]] = set()

    for item in prioritized:
        if item.platform_id == "google_shopping":
            gkey = (item.source_name, item.title, item.price)
            if item.url in seen_urls or gkey in seen_google_keys:
                continue
            seen_google_keys.add(gkey)
            deduped.append(item)
        else:
            if item.url in seen_urls:
                continue
            seen_urls.add(item.url)
            deduped.append(item)
    return deduped


def _apply_filters(
    items: list[ProductItem],
    min_price: Optional[int],
    max_price: Optional[int],
    exclude: Optional[str],
) -> list[ProductItem]:
    """Filter products by price bounds and excluded keywords.

    Args:
        items: Candidate product items.
        min_price: Optional inclusive minimum price in TWD.
        max_price: Optional inclusive maximum price in TWD.
        exclude: Optional comma- or space-separated keywords to exclude from titles.

    Returns:
        Filtered list of ProductItem instances.
    """
    if min_price is not None:
        items = [it for it in items if it.price >= min_price]
    if max_price is not None:
        items = [it for it in items if it.price <= max_price]

    if exclude:
        raw_terms = exclude.replace("，", ",").replace(" ", ",").split(",")
        exclude_terms = [t.strip().lower() for t in raw_terms if t.strip()]
        if exclude_terms:
            items = [
                it
                for it in items
                if not any(term in it.title.lower() for term in exclude_terms)
            ]
    return items


def _sync_platform_counts(
    statuses: list[PlatformStatus], items: list[ProductItem], strict: bool
) -> None:
    """Update each platform's reported item count after post-fetch filtering.

    Args:
        statuses: Platform status objects mutated in place.
        items: Final filtered product items.
        strict: Whether strict relevance matching was enabled.
    """
    matched_counts: dict[str, int] = {}
    for item in items:
        matched_counts[item.platform_id] = matched_counts.get(item.platform_id, 0) + 1

    for status in statuses:
        if status.ok:
            status.count = matched_counts.get(status.platform_id, 0)
            if status.count == 0 and not status.message:
                status.message = "此平台無精準符合商品" if strict else "此平台無相符商品"


@app.get("/api/platforms")
async def list_platforms() -> list[dict[str, str]]:
    """Return metadata for all registered e-commerce scrapers.

    Returns:
        A list of dicts containing ``platform_id`` and ``platform_name``.
    """
    return [
        {"platform_id": s.platform_id, "platform_name": s.platform_name}
        for s in SCRAPERS.values()
    ]


@app.get("/api/search", response_model=SearchResponse)
async def search_products(
    q: str = Query(..., min_length=1, description="搜尋關鍵字"),
    platforms: Optional[str] = Query(
        None, description="以逗號分隔的平台 ID，如 google_shopping,pchome,yahoo"
    ),
    min_price: Optional[int] = Query(None, ge=0, description="最低價格過濾"),
    max_price: Optional[int] = Query(None, ge=0, description="最高價格過濾"),
    exclude: Optional[str] = Query(
        None, description="排除關鍵字，以逗號或空白分隔（例如：保護套 殼 貼）"
    ),
    strict: bool = Query(True, description="是否啟用精準關鍵字比對（過濾不相關商品）"),
    sort: Literal["price_asc", "price_desc", "unit_price_asc"] = Query(
        "price_asc", description="排序方式"
    ),
    limit: int = Query(40, ge=5, le=60, description="每個平台最多抓取筆數"),
) -> SearchResponse:
    """Search selected platforms concurrently, filter results, and sort by price.

    Args:
        q: User search keyword.
        platforms: Optional comma-separated platform IDs to query.
        min_price: Optional minimum price filter in TWD.
        max_price: Optional maximum price filter in TWD.
        exclude: Optional keywords to exclude from product titles.
        strict: If True, enforce strict relevance matching against query tokens.
        sort: Sort order (``price_asc``, ``price_desc``, or ``unit_price_asc``).
        limit: Maximum items to fetch per platform.

    Returns:
        Aggregated SearchResponse containing sorted items and per-platform statuses.
    """
    query_str = q.strip()
    platform_list = (
        [p.strip().lower() for p in platforms.split(",") if p.strip()]
        if platforms
        else None
    )

    items, statuses = await search_all_platforms(
        query=query_str,
        platform_ids=platform_list,
        limit_per_platform=limit,
        min_price=min_price,
        max_price=max_price,
    )

    items = filter_by_relevance(items, query_str, strict=strict)
    items = _deduplicate_items(items)
    items = _apply_filters(items, min_price=min_price, max_price=max_price, exclude=exclude)
    items = enrich_unit_prices(items)
    _sync_platform_counts(statuses, items, strict=strict)

    if sort == "unit_price_asc":
        items.sort(
            key=lambda x: (
                0 if x.unit_price is not None else 1,
                x.unit_price if x.unit_price is not None else float(x.price),
                x.price,
            )
        )
    else:
        items.sort(key=lambda x: x.price, reverse=(sort == "price_desc"))

    prices = [it.price for it in items]
    return SearchResponse(
        query=query_str,
        total=len(items),
        min_price=min(prices) if prices else None,
        max_price=max(prices) if prices else None,
        items=items,
        platforms=statuses,
    )


@app.get("/api/go/{token_id}")
async def redirect_google_product(token_id: str) -> RedirectResponse:
    """Resolve a Google Shopping product token on click and redirect to the merchant page.

    Args:
        token_id: Short token identifier generated by GoogleShoppingScraper.

    Returns:
        HTTP 302 RedirectResponse pointing to the real merchant product URL.

    Raises:
        HTTPException: 404 if the token is unknown or expired (e.g., after server restart).
    """
    scraper = SCRAPERS.get("google_shopping")
    if not isinstance(scraper, GoogleShoppingScraper):
        raise HTTPException(status_code=404, detail="Google Shopping scraper not available")

    target_url = await scraper.resolve_direct_url(token_id)
    if not target_url:
        raise HTTPException(
            status_code=404, detail="商品連結已過期（伺服器可能已重啟），請重新搜尋一次"
        )
    return RedirectResponse(url=target_url, status_code=302)


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index() -> FileResponse:
    """Serve the local web UI entry page.

    Returns:
        FileResponse pointing to ``static/index.html``.
    """
    return FileResponse(STATIC_DIR / "index.html")
