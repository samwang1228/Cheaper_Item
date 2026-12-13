"""PChome 24h scraper using its public v4.3 search JSON endpoint."""

import asyncio
from urllib.parse import quote
import httpx

from app.models import ProductItem
from app.scrapers.base import BaseScraper, DEFAULT_HEADERS


class PChomeScraper(BaseScraper):
    """Scraper for PChome 24h product listings."""

    platform_id = "pchome"
    platform_name = "PChome 24h"

    def build_search_url(self, query: str) -> str:
        """Build a PChome 24h price-ascending web search URL.

        Args:
            query: User search keyword.

        Returns:
            Direct PChome 24h search URL.
        """
        return f"https://24h.pchome.com.tw/search/?q={quote(query)}&sort=prc/ac"

    async def _fetch_page(
        self,
        client: httpx.AsyncClient,
        query: str,
        page: int,
        min_price: int | None,
        max_price: int | None,
    ) -> list[dict]:
        """Fetch a single relevance-sorted page from the PChome v4.3 search API.

        Args:
            client: Shared async HTTP client.
            query: Search keyword.
            page: 1-based page number to request.
            min_price: Optional minimum price bound in TWD.
            max_price: Optional maximum price bound in TWD.

        Returns:
            List of raw product dicts from the API response.
        """
        params: dict[str, object] = {"q": query, "page": page, "sort": "rnk/dc"}
        if min_price is not None or max_price is not None:
            low = min_price if min_price is not None else 0
            high = max_price if max_price is not None else 9999999
            params["price"] = f"{low}-{high}"

        resp = await client.get(
            "https://ecshweb.pchome.com.tw/search/v4.3/all/results",
            params=params,
            headers=DEFAULT_HEADERS,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("Prods") or data.get("prods") or []

    async def search(
        self,
        client: httpx.AsyncClient,
        query: str,
        limit: int = 40,
        min_price: int | None = None,
        max_price: int | None = None,
    ) -> list[ProductItem]:
        """Fetch and normalize PChome 24h products across up to two relevance-sorted pages.

        Args:
            client: Shared async HTTP client.
            query: User search keyword.
            limit: Maximum number of products to return.
            min_price: Optional minimum price filter in TWD.
            max_price: Optional maximum price filter in TWD.

        Returns:
            List of normalized ProductItem instances.
        """
        pages = [1, 2] if limit > 20 else [1]
        page_results = await asyncio.gather(
            *[self._fetch_page(client, query, p, min_price, max_price) for p in pages]
        )
        prods: list[dict] = []
        seen_ids: set[str] = set()
        for batch in page_results:
            for prod in batch:
                pid = prod.get("Id")
                if pid and pid not in seen_ids:
                    seen_ids.add(pid)
                    prods.append(prod)

        items: list[ProductItem] = []
        for prod in prods[:limit]:
            prod_id = prod.get("Id")
            name = (prod.get("Name") or "").strip()
            price_raw = prod.get("Price")
            if not prod_id or not name or price_raw is None:
                continue

            try:
                price = int(float(price_raw))
            except (TypeError, ValueError):
                continue
            if price <= 0:
                continue

            orig_raw = prod.get("OriginPrice")
            original_price = None
            if orig_raw is not None:
                try:
                    orig_val = int(float(orig_raw))
                    if orig_val > price:
                        original_price = orig_val
                except (TypeError, ValueError):
                    pass

            pic = prod.get("PicB") or prod.get("PicS") or ""
            image_url = None
            if pic:
                image_url = pic if pic.startswith("http") else f"https://cs-a.ecimg.tw{pic}"

            items.append(
                ProductItem(
                    platform_id=self.platform_id,
                    platform_name=self.platform_name,
                    title=name,
                    price=price,
                    original_price=original_price,
                    url=f"https://24h.pchome.com.tw/prod/{prod_id}",
                    image_url=image_url,
                    description=(prod.get("Describe") or "").strip() or None,
                )
            )
        return items
