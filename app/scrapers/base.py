"""Base scraper interface and shared HTTP defaults."""

from abc import ABC, abstractmethod
import httpx
from app.models import ProductItem

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
}


class PlatformBlockedError(Exception):
    """Raised when a platform blocks automated requests (e.g., WAF or login wall)."""


class BaseScraper(ABC):
    """Abstract base class defining the contract for all platform scrapers."""

    platform_id: str
    platform_name: str

    @abstractmethod
    def build_search_url(self, query: str) -> str:
        """Build a direct browser-accessible search URL for this platform.

        Args:
            query: User search keyword.

        Returns:
            Full URL string to the platform's web search page.
        """

    @abstractmethod
    async def search(
        self,
        client: httpx.AsyncClient,
        query: str,
        limit: int = 20,
        min_price: int | None = None,
        max_price: int | None = None,
    ) -> list[ProductItem]:
        """Fetch matching product listings from this platform.

        Args:
            client: Shared async HTTP client.
            query: User search keyword.
            limit: Maximum number of items to return.
            min_price: Optional minimum price filter in TWD.
            max_price: Optional maximum price filter in TWD.

        Returns:
            List of normalized ProductItem instances.
        """
