"""Yahoo Taiwan Shopping Center scraper parsing embedded JSON state and JSON-LD."""

import json
from urllib.parse import quote
from bs4 import BeautifulSoup
import httpx

from app.models import ProductItem
from app.scrapers.base import BaseScraper, DEFAULT_HEADERS


def _parse_int_price(value) -> int | None:
    """Parse a Yahoo price field into a positive integer TWD value.

    Args:
        value: Raw numeric or currency-formatted price value.

    Returns:
        Positive integer price, or None if invalid.
    """
    if value is None:
        return None
    if isinstance(value, (int, float)):
        v = int(value)
        return v if v > 0 else None
    cleaned = str(value).replace(",", "").replace("$", "").replace("NT", "").strip()
    try:
        v = int(float(cleaned))
        return v if v > 0 else None
    except ValueError:
        return None


class YahooScraper(BaseScraper):
    """Scraper for Yahoo Taiwan Shopping Center search results."""

    platform_id = "yahoo"
    platform_name = "Yahoo 購物中心"

    def build_search_url(self, query: str) -> str:
        """Build a Yahoo Shopping Center price-sorted web search URL.

        Args:
            query: User search keyword.

        Returns:
            Direct Yahoo Shopping Center search URL.
        """
        return f"https://tw.buy.yahoo.com/search/product?p={quote(query)}&sort=price"

    async def search(
        self,
        client: httpx.AsyncClient,
        query: str,
        limit: int = 20,
        min_price: int | None = None,
        max_price: int | None = None,
    ) -> list[ProductItem]:
        """Fetch Yahoo Shopping search HTML by relevance and extract product listings.

        Args:
            client: Shared async HTTP client.
            query: User search keyword.
            limit: Maximum number of products to return.
            min_price: Optional minimum price bound in TWD.
            max_price: Optional maximum price bound in TWD.

        Returns:
            List of normalized ProductItem instances.
        """
        params: dict[str, object] = {"p": query, "sort": "rel"}
        if min_price is not None:
            params["minp"] = min_price
        if max_price is not None:
            params["maxp"] = max_price

        resp = await client.get(
            "https://tw.buy.yahoo.com/search/product",
            params=params,
            headers={
                **DEFAULT_HEADERS,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
            follow_redirects=True,
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        items = self._parse_embedded_state(soup, limit)
        if not items:
            items = self._parse_ld_json(soup, limit)
        return items

    def _parse_embedded_state(self, soup: BeautifulSoup, limit: int) -> list[ProductItem]:
        """Extract product hits from Yahoo's embedded JSON state script tag.

        Args:
            soup: Parsed BeautifulSoup document of the Yahoo search page.
            limit: Maximum number of items to extract.

        Returns:
            List of normalized ProductItem instances, or an empty list if not found.
        """
        for script in soup.find_all("script"):
            txt = (script.string or "").strip()
            if not txt.startswith("{") or "ec_price" not in txt:
                continue
            try:
                data = json.loads(txt)
            except json.JSONDecodeError:
                continue

            hits = data.get("search", {}).get("ecsearch", {}).get("hits", [])
            if not hits:
                hits = self._find_hits_list(data)
            if not hits:
                continue

            items: list[ProductItem] = []
            for hit in hits:
                if not isinstance(hit, dict):
                    continue
                title = (hit.get("ec_title") or "").strip()
                price = _parse_int_price(hit.get("ec_price"))
                url = (hit.get("ec_item_url") or "").strip()
                if not title or price is None or not url:
                    continue

                orig = _parse_int_price(hit.get("ec_listprice"))
                if orig is not None and orig <= price:
                    orig = None

                img = hit.get("ec_image") or hit.get("ec_pic")
                if isinstance(img, list):
                    img = img[0] if img else None

                items.append(
                    ProductItem(
                        platform_id=self.platform_id,
                        platform_name=self.platform_name,
                        title=title,
                        price=price,
                        original_price=orig,
                        url=url,
                        image_url=img,
                    )
                )
                if len(items) >= limit:
                    break
            if items:
                return items
        return []

    def _find_hits_list(self, obj) -> list:
        """Recursively locate a list of product hit dicts containing ``ec_price`` and ``ec_title``.

        Args:
            obj: Arbitrary decoded JSON structure.

        Returns:
            The first matching list of hit dicts, or an empty list if none is found.
        """
        if isinstance(obj, list):
            if obj and isinstance(obj[0], dict) and "ec_price" in obj[0] and "ec_title" in obj[0]:
                return obj
            for elem in obj:
                res = self._find_hits_list(elem)
                if res:
                    return res
        elif isinstance(obj, dict):
            for val in obj.values():
                res = self._find_hits_list(val)
                if res:
                    return res
        return []

    def _parse_ld_json(self, soup: BeautifulSoup, limit: int) -> list[ProductItem]:
        """Fallback parser that extracts products from Schema.org ``application/ld+json`` blocks.

        Args:
            soup: Parsed BeautifulSoup document of the Yahoo search page.
            limit: Maximum number of items to extract.

        Returns:
            List of normalized ProductItem instances.
        """
        items: list[ProductItem] = []
        for script in soup.find_all("script", type="application/ld+json"):
            txt = (script.string or "").strip()
            if not txt:
                continue
            try:
                data = json.loads(txt)
            except json.JSONDecodeError:
                continue

            blocks = data if isinstance(data, list) else [data]
            for block in blocks:
                if not isinstance(block, dict) or block.get("@type") != "ItemList":
                    continue
                for entry in block.get("itemListElement", []):
                    prod = entry.get("item", {}) if isinstance(entry, dict) else {}
                    title = (prod.get("name") or "").strip()
                    offers = prod.get("offers") or {}
                    price = _parse_int_price(offers.get("price"))
                    url = (offers.get("url") or "").strip()
                    if not title or price is None or not url:
                        continue

                    img = prod.get("image")
                    if isinstance(img, list):
                        img = img[0] if img else None

                    items.append(
                        ProductItem(
                            platform_id=self.platform_id,
                            platform_name=self.platform_name,
                            title=title,
                            price=price,
                            url=url,
                            image_url=img,
                            description=(prod.get("description") or "").strip() or None,
                        )
                    )
                    if len(items) >= limit:
                        return items
        return items
