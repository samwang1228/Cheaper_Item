"""Unit count extraction and per-unit price calculation for Taiwanese e-commerce titles."""

import re
import unicodedata
from app.models import ProductItem

_BASE_UNITS = "入|瓶|罐|包|袋|顆|粒|片|支|條|盒|桶|杯|捲|卷|抽"
_OUTER_UNITS = "箱|盒|組|袋|串|包|打"
_OPT_PARENS = r"(?:\s*(?:\([^)]{1,24}\)|\[[^\]]{1,24}\]|【[^】]{1,24}】))*"

# Priority 1: explicit total count, e.g. "(共36入)", "(共2箱24入)"
_EXPLICIT_TOTAL_RE = re.compile(
    rf"共\s*(?:\d{{1,3}}\s*(?:{_OUTER_UNITS})\s*)?(\d{{1,4}})\s*({_BASE_UNITS})"
)

# Priority 2A: inner pack count followed by multiplier, e.g. "(24入/箱)(環保無標籤版)x2箱"
_PACK_TIMES_OUTER_RE = re.compile(
    rf"(?<![0-9.])(\d{{1,4}})\s*({_BASE_UNITS})"
    rf"(?:\s*/\s*(?:{_OUTER_UNITS}))?"
    rf"\s*[\)\]）】]*"
    rf"{_OPT_PARENS}"
    rf"\s*[x*]\s*(\d{{1,3}})\s*(?:{_OUTER_UNITS})?"
)

# Priority 2B: outer multiplier followed by inner pack count, e.g. "2箱x24入"
_OUTER_TIMES_PACK_RE = re.compile(
    rf"(?<![0-9.])(\d{{1,3}})\s*(?:{_OUTER_UNITS})\s*[x*]\s*(\d{{1,4}})\s*({_BASE_UNITS})"
)

# Priority 2C: inner pack count with "1+1組" / "2+1箱" combo
_COMBO_ADD_RE = re.compile(rf"(?<![0-9])(\d{{1,2}})\s*\+\s*(\d{{1,2}})\s*(?:{_OUTER_UNITS}|組合)")

# Priority 3: single pack count, e.g. "24入/箱", "600mlx24瓶", "12入"
_SINGLE_PACK_RE = re.compile(rf"(?<![0-9.])(\d{{1,4}})\s*({_BASE_UNITS})")

# Priority 4: explicit single item, e.g. "單瓶", "單入", "單包"
_SINGLE_UNIT_WORD_RE = re.compile(rf"單\s*({_BASE_UNITS})")


def _normalize_title(title: str) -> str:
    """Normalize a product title for consistent regex unit-count parsing.

    Args:
        title: Raw product title string.

    Returns:
        NFKC-normalized lowercase string with multiplication symbols standardized.
    """
    norm = unicodedata.normalize("NFKC", title).lower()
    return norm.replace("×", "x").replace("✕", "x").replace("＊", "*")


def extract_unit_count(title: str) -> tuple[int, str] | None:
    """Extract total item quantity and unit label from a product title.

    Handles common Taiwanese e-commerce packaging formats such as
    ``(24入/箱)(環保無標籤版)x2箱``, ``(24入X3箱)``, ``1500ml(12入/箱)_1+1組合(共2箱24入)``,
    ``600ml*24瓶``, and ``單瓶``.

    Args:
        title: Product title string.

    Returns:
        A tuple of ``(total_count, unit_label)`` if a valid count is found,
        otherwise None.
    """
    norm = _normalize_title(title)

    # 1. Explicit total count (most authoritative, e.g. "共72入")
    m = _EXPLICIT_TOTAL_RE.search(norm)
    if m:
        total = int(m.group(1))
        if 1 <= total <= 2000:
            return total, m.group(2)

    # 2A. Pack count * outer boxes/sets (e.g. "(24入/箱)(環保無標籤版)x2箱")
    m = _PACK_TIMES_OUTER_RE.search(norm)
    if m:
        per_pack = int(m.group(1))
        multiplier = int(m.group(3))
        total = per_pack * multiplier
        if 1 <= per_pack <= 500 and 1 <= multiplier <= 50 and 2 <= total <= 2000:
            return total, m.group(2)

    # 2B. Outer boxes/sets * pack count (e.g. "2箱x24入")
    m = _OUTER_TIMES_PACK_RE.search(norm)
    if m:
        multiplier = int(m.group(1))
        per_pack = int(m.group(2))
        total = multiplier * per_pack
        if 1 <= per_pack <= 500 and 1 <= multiplier <= 50 and 2 <= total <= 2000:
            return total, m.group(3)

    # 3. Single pack count (optionally multiplied by "1+1組" / "2+1箱")
    m = _SINGLE_PACK_RE.search(norm)
    if m:
        count = int(m.group(1))
        unit = m.group(2)
        if 1 <= count <= 1000:
            combo = _COMBO_ADD_RE.search(norm)
            if combo:
                total = count * (int(combo.group(1)) + int(combo.group(2)))
                if total <= 2000:
                    return total, unit
            return count, unit

    # 4. Explicit single-item wording (e.g. "單瓶")
    m = _SINGLE_UNIT_WORD_RE.search(norm)
    if m:
        return 1, m.group(1)

    return None


def enrich_unit_prices(items: list[ProductItem]) -> list[ProductItem]:
    """Populate ``unit_count``, ``unit_label``, and ``unit_price`` on product items in place.

    Args:
        items: List of ProductItem instances to enrich.

    Returns:
        The same list with unit-price fields populated where parseable.
    """
    for item in items:
        parsed = extract_unit_count(item.title)
        if not parsed:
            continue
        count, label = parsed
        item.unit_count = count
        item.unit_label = label
        item.unit_price = round(item.price / count, 1)
    return items
