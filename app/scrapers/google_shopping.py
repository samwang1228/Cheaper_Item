"""Google Shopping aggregator scraper supporting SerpApi (with direct link resolution) and Serper.dev."""

import hashlib
import os
import re
import time
from urllib.parse import quote
import httpx

from app.models import ProductItem
from app.relevance import filter_by_relevance
from app.scrapers.base import BaseScraper, PlatformBlockedError

_CACHE_TTL_SECONDS = 1800  # 30 minutes
_PRICE_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)")

_MERCHANT_SEARCH_URLS: list[tuple[tuple[str, ...], str]] = [
    (("蝦皮", "shopee"), "https://shopee.tw/search?keyword={q}&order=asc&sortBy=price"),
    (("momo",), "https://www.momoshop.com.tw/search/searchShop.jsp?keyword={q}&searchType=2"),
    (("酷澎", "coupang"), "https://www.tw.coupang.com/np/search?q={q}"),
    (("pchome",), "https://24h.pchome.com.tw/search/?q={q}&sort=prc/ac"),
    (("yahoo",), "https://tw.buy.yahoo.com/search/product?p={q}&sort=price"),
    (("博客來", "books"), "https://search.books.com.tw/search/query/key/{q}/cat/all"),
    (("樂天", "rakuten"), "https://www.rakuten.com.tw/search/{q}/?s=2"),
    (("露天", "ruten"), "https://www.ruten.com.tw/find/?q={q}&sort=prc%2Fac"),
    (("家樂福", "carrefour"), "https://online.carrefour.com.tw/zh/search?q={q}"),
    (("東森", "etmall"), "https://www.etmall.com.tw/Search?keyword={q}"),
    (("friday",), "https://shopping.friday.tw/ec2/search?keyword={q}"),
    (("屈臣氏", "watsons"), "https://www.watsons.com.tw/search?text={q}"),
    (("康是美", "cosmed"), "https://shop.cosmed.com.tw/v2/Search?q={q}"),
]


def _resolve_product_url(raw_url: str, query: str, source: str | None) -> str:
    """Resolve a working browser URL from a Google Shopping API result.

    Google Shopping APIs often return internal ``ibp=oshop`` overlay URLs that
    render as blank pages when opened directly in a desktop browser tab. This
    helper keeps genuine merchant URLs and otherwise builds a direct merchant
    price-sorted search link using the user's clean query (avoiding long
    SEO-stuffed seller titles that cause merchant sites to return 0 results).

    Args:
        raw_url: Raw ``link`` or ``product_link`` value from the API.
        query: Clean user search query.
        source: Merchant/store name reported by Google Shopping.

    Returns:
        A browser-accessible URL string.
    """
    url = (raw_url or "").strip()
    is_broken_google_overlay = (
        not url
        or "ibp=oshop" in url
        or "google.com/search" in url
        or "serpapi.com/" in url
    )
    if not is_broken_google_overlay and url.startswith(("http://", "https://")):
        return url

    clean_query = query.replace("/", " ").strip()
    encoded_term = quote(clean_query, safe="")
    source_lower = (source or "").lower()

    for keywords, template in _MERCHANT_SEARCH_URLS:
        if any(kw in source_lower for kw in keywords):
            return template.format(q=encoded_term)

    fallback_query = f"{source} {clean_query}".strip() if source else clean_query
    return f"https://www.google.com/search?q={quote(fallback_query)}&hl=zh-TW&gl=tw"


def _parse_price(raw) -> int | None:
    """Extract a positive integer TWD price from a numeric or formatted currency value.

    Args:
        raw: Raw price value (e.g., ``480``, ``480.0``, ``"NT$1,290"``, ``"$439.00"``).

    Returns:
        Rounded positive integer price, or None if parsing fails.
    """
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        val = int(round(raw))
        return val if val > 0 else None
    m = _PRICE_RE.search(str(raw))
    if not m:
        return None
    try:
        val = int(round(float(m.group(1).replace(",", ""))))
        return val if val > 0 else None
    except ValueError:
        return None


class GoogleShoppingScraper(BaseScraper):
    """Cross-platform Google Shopping scraper backed by Serper.dev and SerpApi."""

    platform_id = "google_shopping"
    platform_name = "Google 購物（跨平台）"

    def __init__(self) -> None:
        """Initialize the in-memory query cache, status notes, and lazy redirect token store."""
        self._cache: dict[str, tuple[float, str, list[ProductItem]]] = {}
        self._last_note: dict[str, str] = {}
        # token_id -> (immersive_page_token, fallback_url, source_name)
        self._token_store: dict[str, tuple[str, str, str | None]] = {}
        self._resolved_urls: dict[str, str] = {}

    def _register_token(
        self, page_token: str, fallback_url: str, source: str | None
    ) -> str:
        """Store a SerpApi immersive product token and return a local redirect path.

        Args:
            page_token: SerpApi ``immersive_product_page_token`` string.
            fallback_url: Fallback URL if live resolution fails.
            source: Expected merchant name used to pick the matching store link.

        Returns:
            Local redirect URL path ``/api/go/{token_id}``.
        """
        token_id = hashlib.sha256(page_token.encode("utf-8")).hexdigest()[:16]
        self._token_store[token_id] = (page_token, fallback_url, source)
        return f"/api/go/{token_id}"

    async def resolve_direct_url(self, token_id: str) -> str | None:
        """Resolve a stored immersive token to the real merchant product URL on click.

        Results are cached in memory so repeated clicks on the same product do not
        consume additional SerpApi credits.

        Args:
            token_id: Short token identifier from ``/api/go/{token_id}``.

        Returns:
            Direct merchant product URL (or fallback URL), or None if unknown token.
        """
        if token_id in self._resolved_urls:
            return self._resolved_urls[token_id]

        entry = self._token_store.get(token_id)
        if not entry:
            return None

        page_token, fallback_url, expected_source = entry
        _, serpapi_key = self._get_keys()
        if not serpapi_key:
            return fallback_url

        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.get(
                    "https://serpapi.com/search.json",
                    params={
                        "engine": "google_immersive_product",
                        "page_token": page_token,
                        "api_key": serpapi_key,
                    },
                )
                resp.raise_for_status()
                data = resp.json()

            stores = (data.get("product_results") or {}).get("stores") or []
            target_url = None
            if expected_source:
                expected_lower = expected_source.lower()
                for st in stores:
                    st_name = (st.get("name") or "").lower()
                    st_link = (st.get("link") or "").strip()
                    if st_link and (expected_lower in st_name or st_name in expected_lower):
                        target_url = st_link
                        break

            if not target_url:
                for st in stores:
                    st_link = (st.get("link") or "").strip()
                    if st_link:
                        target_url = st_link
                        break

            if target_url:
                self._resolved_urls[token_id] = target_url
                return target_url
        except Exception:
            pass

        return fallback_url

    def build_search_url(self, query: str) -> str:
        """Build a Google Shopping Taiwan search URL for the given query.

        Args:
            query: User search keyword.

        Returns:
            Direct Google Shopping search URL.
        """
        return f"https://www.google.com/search?tbm=shop&hl=zh-TW&gl=tw&q={quote(query)}"

    def get_note(self, query: str) -> str | None:
        """Return the latest provider or cache-hit note recorded for a query.

        Args:
            query: User search keyword.

        Returns:
            Status note string if available, otherwise None.
        """
        return self._last_note.get(query.strip().lower())

    def _get_keys(self) -> tuple[str, str]:
        """Read Serper.dev and SerpApi keys from environment variables.

        Returns:
            A tuple of ``(serper_api_key, serpapi_api_key)``.
        """
        serper_key = os.getenv("SERPER_API_KEY", "").strip()
        serpapi_key = os.getenv("SERPAPI_API_KEY", "").strip()
        return serper_key, serpapi_key

    async def _search_serper(
        self, client: httpx.AsyncClient, query: str, limit: int, api_key: str
    ) -> list[ProductItem]:
        """Query Google Shopping Taiwan via the Serper.dev API.

        Args:
            client: Shared async HTTP client.
            query: Search keyword.
            limit: Maximum number of items to return.
            api_key: Serper.dev API key.

        Returns:
            List of parsed ProductItem instances.

        Raises:
            RuntimeError: If the API key is invalid or quota/rate limit is exceeded.
        """
        resp = await client.post(
            "https://google.serper.dev/shopping",
            headers={
                "X-API-KEY": api_key,
                "Content-Type": "application/json",
            },
            json={
                "q": query,
                "gl": "tw",
                "hl": "zh-tw",
                "num": min(max(limit, 20), 40),
            },
        )
        if resp.status_code in (401, 403):
            raise RuntimeError("Serper API Key 無效或額度不足")
        if resp.status_code == 429:
            raise RuntimeError("Serper 查詢頻率或額度已達上限")
        resp.raise_for_status()
        data = resp.json()
        raw_list = data.get("shopping") or []
        return self._parse_serper_items(raw_list, query, limit)

    def _parse_serper_items(
        self, raw_list: list[dict], query: str, limit: int
    ) -> list[ProductItem]:
        """Convert raw Serper.dev shopping entries into ProductItem models.

        Args:
            raw_list: List of raw result dicts from Serper.dev.
            query: Clean user search query used for fallback merchant links.
            limit: Maximum number of items to convert.

        Returns:
            List of normalized ProductItem instances.
        """
        items: list[ProductItem] = []
        for entry in raw_list[:limit]:
            title = (entry.get("title") or "").strip()
            price = _parse_price(entry.get("price"))
            if not title or price is None:
                continue

            source = (entry.get("source") or "").strip() or None
            url = _resolve_product_url(entry.get("link") or "", query, source)
            items.append(
                ProductItem(
                    platform_id=self.platform_id,
                    platform_name=self.platform_name,
                    source_name=source,
                    title=title,
                    price=price,
                    url=url,
                    image_url=(entry.get("imageUrl") or "").strip() or None,
                )
            )
        return items

    async def _search_serpapi(
        self, client: httpx.AsyncClient, query: str, limit: int, api_key: str
    ) -> list[ProductItem]:
        """Query Google Shopping Taiwan via the SerpApi endpoint.

        Args:
            client: Shared async HTTP client.
            query: Search keyword.
            limit: Maximum number of items to return.
            api_key: SerpApi API key.

        Returns:
            List of parsed ProductItem instances.

        Raises:
            RuntimeError: If the API key is invalid, quota is exceeded, or SerpApi returns an error.
        """
        resp = await client.get(
            "https://serpapi.com/search.json",
            params={
                "engine": "google_shopping",
                "q": query,
                "gl": "tw",
                "hl": "zh-tw",
                "num": min(max(limit, 20), 40),
                "api_key": api_key,
            },
        )
        if resp.status_code in (401, 403):
            raise RuntimeError("SerpApi Key 無效或額度不足")
        if resp.status_code == 429:
            raise RuntimeError("SerpApi 每月額度已達上限")
        resp.raise_for_status()
        data = resp.json()
        if data.get("error"):
            raise RuntimeError(f"SerpApi 錯誤：{data['error']}")
        raw_list = data.get("shopping_results") or []
        return self._parse_serpapi_items(raw_list, query, limit)

    def _parse_serpapi_items(
        self, raw_list: list[dict], query: str, limit: int
    ) -> list[ProductItem]:
        """Convert raw SerpApi shopping results into ProductItem models.

        Args:
            raw_list: List of raw result dicts from SerpApi.
            query: Clean user search query used for fallback merchant links.
            limit: Maximum number of items to convert.

        Returns:
            List of normalized ProductItem instances.
        """
        items: list[ProductItem] = []
        for entry in raw_list[:limit]:
            title = (entry.get("title") or "").strip()
            price = _parse_price(entry.get("extracted_price") or entry.get("price"))
            if not title or price is None:
                continue

            orig = _parse_price(entry.get("extracted_old_price") or entry.get("old_price"))
            if orig is not None and orig <= price:
                orig = None

            source = (entry.get("source") or "").strip() or None
            raw_url = entry.get("link") or entry.get("product_link") or ""
            fallback_url = _resolve_product_url(raw_url, query, source)
            page_token = (entry.get("immersive_product_page_token") or "").strip()
            url = (
                self._register_token(page_token, fallback_url, source)
                if page_token
                else fallback_url
            )
            items.append(
                ProductItem(
                    platform_id=self.platform_id,
                    platform_name=self.platform_name,
                    source_name=source,
                    title=title,
                    price=price,
                    original_price=orig,
                    url=url,
                    image_url=(entry.get("thumbnail") or "").strip() or None,
                )
            )
        return items

    async def search(
        self,
        client: httpx.AsyncClient,
        query: str,
        limit: int = 40,
        min_price: int | None = None,
        max_price: int | None = None,
    ) -> list[ProductItem]:
        """Search Google Shopping with 30-minute caching and Serper-to-SerpApi fallback.

        Args:
            client: Shared async HTTP client.
            query: User search keyword.
            limit: Maximum number of items to return.
            min_price: Unused upstream; applied by the backend post-filter so cache is reusable.
            max_price: Unused upstream; applied by the backend post-filter so cache is reusable.

        Returns:
            List of aggregated ProductItem instances.

        Raises:
            PlatformBlockedError: If neither API key is configured or all providers fail.
        """
        cache_key = query.strip().lower()
        now = time.monotonic()

        cached = self._cache.get(cache_key)
        if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
            _, provider_label, cached_items = cached
            self._last_note[cache_key] = f"快取命中（{provider_label}，未扣額度）"
            return list(cached_items)

        serper_key, serpapi_key = self._get_keys()
        if not serper_key and not serpapi_key:
            raise PlatformBlockedError(
                "尚未設定 API Key，請於 .env 填入 SERPER_API_KEY 或 SERPAPI_API_KEY（詳見 README）"
            )

        preferred = os.getenv("GOOGLE_SHOPPING_PROVIDER", "serpapi").strip().lower()
        errors: list[str] = []
        serper_fallback_items: list[ProductItem] = []

        if preferred != "serper" and serpapi_key:
            try:
                items = await self._search_serpapi(client, query, limit, serpapi_key)
                self._cache[cache_key] = (now, "SerpApi", items)
                self._last_note[cache_key] = "來源：SerpApi（點擊直連真實商品頁）"
                return list(items)
            except Exception as exc:
                errors.append(f"SerpApi：{exc}")

        if serper_key:
            try:
                items = await self._search_serper(client, query, limit, serper_key)
                relevant_count = len(filter_by_relevance(items, query, strict=True))
                if relevant_count >= 3 or not serpapi_key or preferred != "serper":
                    self._cache[cache_key] = (now, "Serper.dev", items)
                    note = "來源：Serper.dev（自動備援）" if errors else "來源：Serper.dev"
                    self._last_note[cache_key] = note
                    return list(items)
                serper_fallback_items = items
                errors.append(f"Serper.dev 精準結果過少（{relevant_count} 筆）")
            except Exception as exc:
                errors.append(f"Serper.dev：{exc}")

        if serpapi_key and preferred == "serper":
            try:
                items = await self._search_serpapi(client, query, limit, serpapi_key)
                self._cache[cache_key] = (now, "SerpApi", items)
                note = "來源：SerpApi（自動備援）" if errors else "來源：SerpApi（點擊直連真實商品頁）"
                self._last_note[cache_key] = note
                return list(items)
            except Exception as exc:
                errors.append(f"SerpApi：{exc}")

        if serper_fallback_items:
            self._cache[cache_key] = (now, "Serper.dev", serper_fallback_items)
            self._last_note[cache_key] = "來源：Serper.dev"
            return list(serper_fallback_items)

        raise PlatformBlockedError("；".join(errors))
