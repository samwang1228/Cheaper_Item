"""Scraper registry and concurrent multi-platform search orchestrator."""

import asyncio
import time
import httpx

from app.models import PlatformStatus, ProductItem
from app.scrapers.base import BaseScraper, PlatformBlockedError
from app.scrapers.google_shopping import GoogleShoppingScraper
from app.scrapers.momo import MomoScraper
from app.scrapers.pchome import PChomeScraper
from app.scrapers.shopee import ShopeeScraper
from app.scrapers.yahoo import YahooScraper

SCRAPERS: dict[str, BaseScraper] = {
    "google_shopping": GoogleShoppingScraper(),
    "pchome": PChomeScraper(),
    "yahoo": YahooScraper(),
    "momo": MomoScraper(),
    "shopee": ShopeeScraper(),
}


async def _run_one(
    scraper: BaseScraper,
    client: httpx.AsyncClient,
    query: str,
    limit: int,
    min_price: int | None = None,
    max_price: int | None = None,
) -> tuple[list[ProductItem], PlatformStatus]:
    """Execute a single platform scraper and capture timing and error status.

    Args:
        scraper: Platform scraper instance to run.
        client: Shared async HTTP client.
        query: Search keyword.
        limit: Maximum number of items to fetch.
        min_price: Optional minimum price bound in TWD.
        max_price: Optional maximum price bound in TWD.

    Returns:
        A tuple of ``(items, platform_status)``.
    """
    start = time.perf_counter()
    search_url = scraper.build_search_url(query)
    try:
        items = await scraper.search(
            client, query, limit=limit, min_price=min_price, max_price=max_price
        )
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        note = scraper.get_note(query) if hasattr(scraper, "get_note") else None
        return items, PlatformStatus(
            platform_id=scraper.platform_id,
            platform_name=scraper.platform_name,
            ok=True,
            count=len(items),
            elapsed_ms=elapsed_ms,
            search_url=search_url,
            message=note if items else "此平台無相符商品",
        )
    except PlatformBlockedError as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return [], PlatformStatus(
            platform_id=scraper.platform_id,
            platform_name=scraper.platform_name,
            ok=False,
            count=0,
            elapsed_ms=elapsed_ms,
            search_url=search_url,
            message=str(exc),
        )
    except httpx.TimeoutException:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return [], PlatformStatus(
            platform_id=scraper.platform_id,
            platform_name=scraper.platform_name,
            ok=False,
            count=0,
            elapsed_ms=elapsed_ms,
            search_url=search_url,
            message="連線逾時，請稍後重試或直接前往原站",
        )
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return [], PlatformStatus(
            platform_id=scraper.platform_id,
            platform_name=scraper.platform_name,
            ok=False,
            count=0,
            elapsed_ms=elapsed_ms,
            search_url=search_url,
            message=f"抓取失敗：{type(exc).__name__}",
        )


async def search_all_platforms(
    query: str,
    platform_ids: list[str] | None = None,
    limit_per_platform: int = 20,
    min_price: int | None = None,
    max_price: int | None = None,
) -> tuple[list[ProductItem], list[PlatformStatus]]:
    """Query selected platforms concurrently and aggregate products and statuses.

    Args:
        query: Search keyword.
        platform_ids: Optional list of platform IDs to include; defaults to all registered.
        limit_per_platform: Maximum number of items to fetch per platform.
        min_price: Optional minimum price bound in TWD.
        max_price: Optional maximum price bound in TWD.

    Returns:
        A tuple of ``(all_items, platform_statuses)``.
    """
    selected_ids = platform_ids or list(SCRAPERS.keys())
    selected_scrapers = [SCRAPERS[pid] for pid in selected_ids if pid in SCRAPERS]

    async with httpx.AsyncClient(timeout=12.0) as client:
        results = await asyncio.gather(
            *[
                _run_one(s, client, query, limit_per_platform, min_price, max_price)
                for s in selected_scrapers
            ]
        )

    all_items: list[ProductItem] = []
    statuses: list[PlatformStatus] = []
    for items, status in results:
        all_items.extend(items)
        statuses.append(status)

    return all_items, statuses
