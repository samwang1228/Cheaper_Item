"""Shopee Taiwan direct scraper with graceful handling for login/anti-bot walls."""

from urllib.parse import quote
import httpx

from app.models import ProductItem
from app.scrapers.base import BaseScraper, DEFAULT_HEADERS, PlatformBlockedError


class ShopeeScraper(BaseScraper):
    """Direct scraper for Shopee Taiwan search API."""

    platform_id = "shopee"
    platform_name = "蝦皮購物"

    def build_search_url(self, query: str) -> str:
        """Build a Shopee Taiwan price-ascending web search URL.

        Args:
            query: User search keyword.

        Returns:
            Direct Shopee Taiwan search URL.
        """
        return f"https://shopee.tw/search?keyword={quote(query)}&order=asc&sortBy=price"

    async def search(
        self,
        client: httpx.AsyncClient,
        query: str,
        limit: int = 20,
        min_price: int | None = None,
        max_price: int | None = None,
    ) -> list[ProductItem]:
        """Query Shopee's v4 search endpoint and normalize returned listings.

        Args:
            client: Shared async HTTP client.
            query: User search keyword.
            limit: Maximum number of items to return.
            min_price: Optional minimum price bound in TWD.
            max_price: Optional maximum price bound in TWD.

        Returns:
            List of normalized ProductItem instances.

        Raises:
            PlatformBlockedError: If Shopee rejects the request due to login or anti-bot checks.
        """
        params: dict[str, object] = {
            "by": "relevancy",
            "keyword": query,
            "limit": limit,
            "newest": 0,
            "order": "desc",
            "page_type": "search",
            "scenario": "PAGE_GLOBAL_SEARCH",
            "version": 2,
        }
        if min_price is not None:
            params["price_min"] = min_price
        if max_price is not None:
            params["price_max"] = max_price

        resp = await client.get(
            "https://shopee.tw/api/v4/search/search_items",
            params=params,
            headers={
                **DEFAULT_HEADERS,
                "Referer": self.build_search_url(query),
                "X-Requested-With": "XMLHttpRequest",
            },
        )
        if resp.status_code == 403:
            raise PlatformBlockedError(
                "蝦皮購物需要登入驗證或受反爬蟲限制，可點擊右側連結直接前往蝦皮查看"
            )
        resp.raise_for_status()
        data = resp.json()
        if data.get("error"):
            raise PlatformBlockedError(
                "蝦皮購物回傳驗證限制，可點擊右側連結直接前往蝦皮查看"
            )

        raw_items = data.get("items") or []
        items: list[ProductItem] = []
        for entry in raw_items[:limit]:
            basic = entry.get("item_basic") or entry
            name = (basic.get("name") or "").strip()
            shopid = basic.get("shopid")
            itemid = basic.get("itemid")
            raw_price = basic.get("price_min") or basic.get("price")
            if not name or not shopid or not itemid or not raw_price:
                continue

            price = int(raw_price // 100000)
            if price <= 0:
                continue

            raw_orig = basic.get("price_before_discount")
            orig = int(raw_orig // 100000) if raw_orig else None
            if orig is not None and orig <= price:
                orig = None

            img_hash = basic.get("image")
            image_url = f"https://down-tw.img.susercontent.com/file/{img_hash}" if img_hash else None

            items.append(
                ProductItem(
                    platform_id=self.platform_id,
                    platform_name=self.platform_name,
                    title=name,
                    price=price,
                    original_price=orig,
                    url=f"https://shopee.tw/product/{shopid}/{itemid}",
                    image_url=image_url,
                )
            )
        return items
