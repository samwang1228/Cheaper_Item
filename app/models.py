"""Pydantic data models for product items, platform statuses, and API responses."""

from typing import Optional
from pydantic import BaseModel


class ProductItem(BaseModel):
    """Normalized representation of a single product listing from any platform."""

    platform_id: str
    platform_name: str
    source_name: Optional[str] = None
    title: str
    price: int
    original_price: Optional[int] = None
    url: str
    image_url: Optional[str] = None
    description: Optional[str] = None


class PlatformStatus(BaseModel):
    """Execution status and diagnostic metadata for one queried platform."""

    platform_id: str
    platform_name: str
    ok: bool
    count: int
    elapsed_ms: int
    search_url: str
    message: Optional[str] = None


class SearchResponse(BaseModel):
    """Top-level response payload returned by ``GET /api/search``."""

    query: str
    total: int
    min_price: Optional[int] = None
    max_price: Optional[int] = None
    items: list[ProductItem]
    platforms: list[PlatformStatus]
