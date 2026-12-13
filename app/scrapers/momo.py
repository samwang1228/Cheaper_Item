"""momo Shopping direct scraper with graceful handling for Akamai HTTP 403 blocks."""

from urllib.parse import quote
import httpx

from app.models import ProductItem
from app.scrapers.base import BaseScraper, DEFAULT_HEADERS, PlatformBlockedError


def _parse_price(raw) -> int | None:
    """Parse a momo price field into a positive integer TWD value.

    Args:
        raw: Raw numeric or currency-formatted price string.

    Returns:
        Positive integer price, or None if invalid.
    """
    if raw is None:
        return None
    cleaned = str(raw).replace(",", "").replace("$", "").replace("NT", "").strip()
    try:
        val = int(float(cleaned))
        return val if val > 0 else None
    except ValueError:
        return None


class MomoScraper(BaseScraper):
    """Direct scraper for momo Shopping search API."""

    platform_id = "momo"
    platform_name = "momo 購物網"

    def build_search_url(self, query: str) -> str:
        """Build a momo Shopping price-ascending web search URL.

        Args:
            query: User search keyword.

        Returns:
            Direct momo Shopping search URL.
        """
        return f"https://www.momoshop.com.tw/search/searchShop.jsp?keyword={quote(query)}&searchType=2"

    async def search(
        self,
        client: httpx.AsyncClient,
        query: str,
        limit: int = 20,
        min_price: int | None = None,
        max_price: int | None = None,
    ) -> list[ProductItem]:
        """Query momo's search API and normalize returned product entries.

        Args:
            client: Shared async HTTP client.
            query: User search keyword.
            limit: Maximum number of items to return.
            min_price: Optional minimum price bound in TWD.
            max_price: Optional maximum price bound in TWD.

        Returns:
            List of normalized ProductItem instances.

        Raises:
            PlatformBlockedError: If momo rejects the request with HTTP 403.
        """
        resp = await client.post(
            "https://apisearch.momoshop.com.tw/momoSearchCloud/moec/textSearch",
            headers={
                **DEFAULT_HEADERS,
                "Content-Type": "application/json",
                "Origin": "https://www.momoshop.com.tw",
                "Referer": "https://www.momoshop.com.tw/",
            },
            json={
                "host": "momoshop",
                "flag": "searchEngine",
                "data": {
                    "searchValue": query,
                    "curPage": "1",
                    "priceS": str(min_price if min_price is not None else 0),
                    "priceE": str(max_price if max_price is not None else 9999999),
                    "searchType": "1",
                    "cateLevel": "-1",
                    "cp": "N",
                    "NAM": "N",
                    "first": "N",
                    "freeze": "N",
                    "superstore": "N",
                    "tvshop": "N",
                    "china": "N",
                    "tomorrow": "N",
                    "stockYN": "N",
                    "prefere": "N",
                    "threeHours": "N",
                    "video": "N",
                    "cycle": "N",
                    "cod": "N",
                    "superstorePay": "N",
                    "showType": "chessboardType",
                },
            },
        )
        if resp.status_code == 403:
            raise PlatformBlockedError(
                "momo 購物網目前啟用連線防護（HTTP 403），可點擊右側連結直接前往原站比價"
            )
        resp.raise_for_status()
        data = resp.json()
        goods_list = data.get("rtnSearchData", {}).get("goodsInfoList") or []

        items: list[ProductItem] = []
        for g in goods_list[:limit]:
            code = g.get("goodsCode")
            title = (g.get("goodsName") or "").strip()
            price = _parse_price(g.get("goodsPrice") or g.get("SALE_PRICE"))
            if not code or not title or price is None:
                continue

            orig = _parse_price(g.get("marketPrice") or g.get("CUST_PRICE"))
            if orig is not None and orig <= price:
                orig = None

            img_urls = g.get("imgUrlArray") or []
            img = img_urls[0] if img_urls else g.get("imgUrl")

            items.append(
                ProductItem(
                    platform_id=self.platform_id,
                    platform_name=self.platform_name,
                    title=title,
                    price=price,
                    original_price=orig,
                    url=f"https://www.momoshop.com.tw/goods/GoodsDetail.jsp?i_code={code}",
                    image_url=img,
                )
            )
        return items
