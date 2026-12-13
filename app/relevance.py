"""Relevance tokenization and filtering for CJK and alphanumeric product queries."""

import re
import unicodedata
from app.models import ProductItem

# Match contiguous CJK Unified Ideographs or contiguous ASCII alphanumeric runs
_TOKEN_RE = re.compile(r"[\u4e00-\u9fff]+|[a-z0-9]+(?:\.[0-9]+)?")
# Match number + unit like 600ml, 1.5l, 500g, 128gb
_NUM_UNIT_RE = re.compile(r"^(\d+(?:\.\d+)?)([a-z]+)$")


def normalize_text(text: str) -> str:
    """Normalize full-width characters to half-width and convert to lowercase.

    Args:
        text: Input string to normalize.

    Returns:
        NFKC-normalized lowercase string.
    """
    return unicodedata.normalize("NFKC", text).lower()


def compact_text(text: str) -> str:
    """Normalize text and strip whitespace and common punctuation for CJK matching.

    Args:
        text: Input string to compact.

    Returns:
        Normalized string with spaces and punctuation removed.
    """
    norm = normalize_text(text)
    return re.sub(r"[\s\-_/\\()（）【】\[\]「」『』,，.。:：;；!！?？~～+＋*＊・·]", "", norm)


def extract_query_parts(query: str) -> tuple[list[str], list[str]]:
    """Split a search query into contiguous CJK chunks and ASCII alphanumeric tokens.

    Args:
        query: Raw user search query.

    Returns:
        A tuple of ``(cjk_chunks, ascii_tokens)``.
    """
    norm = normalize_text(query)
    cjk_chunks: list[str] = []
    ascii_tokens: list[str] = []

    for tok in _TOKEN_RE.findall(norm):
        if "\u4e00" <= tok[0] <= "\u9fff":
            cjk_chunks.append(tok)
        else:
            ascii_tokens.append(tok)

    return cjk_chunks, ascii_tokens


def _ascii_token_matches(token: str, norm_title: str, compact_title: str) -> bool:
    """Check whether an ASCII or number-unit token matches a normalized product title.

    Args:
        token: Lowercase ASCII/alphanumeric token (e.g., ``600ml``, ``pro``, ``2``).
        norm_title: NFKC-normalized lowercase product title.
        compact_title: Normalized title with spaces and punctuation removed.

    Returns:
        True if the token matches the title with appropriate numeric boundaries.
    """
    m = _NUM_UNIT_RE.match(token)
    if m:
        num, unit = m.group(1), m.group(2)
        pattern = rf"(?<![0-9]){re.escape(num)}\s*{re.escape(unit)}(?![a-z])"
        return bool(re.search(pattern, norm_title))

    if token.isdigit():
        pattern = rf"(?<![0-9]){re.escape(token)}(?![0-9])"
        return bool(re.search(pattern, norm_title))

    return token in norm_title or token in compact_title


def _cjk_chunk_score(chunk: str, compact_title: str) -> tuple[bool, float]:
    """Evaluate strict match status and similarity score for a CJK chunk.

    Args:
        chunk: Contiguous CJK substring extracted from the query.
        compact_title: Compacted product title without spaces or punctuation.

    Returns:
        A tuple of ``(strict_ok, score)`` where ``score`` is in ``[0.0, 1.0]``.
    """
    length = len(chunk)
    if length == 0:
        return True, 1.0

    if chunk in compact_title:
        return True, 1.0

    unique_chars = list(dict.fromkeys(chunk))
    char_hits = sum(1 for ch in unique_chars if ch in compact_title)
    char_ratio = char_hits / len(unique_chars)

    if length <= 2:
        return False, char_ratio

    bigrams = [chunk[i : i + 2] for i in range(length - 1)]
    bigram_hits = sum(1 for bg in bigrams if bg in compact_title)
    bigram_ratio = bigram_hits / len(bigrams)

    min_bigrams = max(1, (length // 2))
    strict_ok = (char_hits == len(unique_chars)) and (bigram_hits >= min_bigrams)
    score = 0.5 * char_ratio + 0.5 * bigram_ratio
    return strict_ok, score


def is_relevant(title: str, query: str, strict: bool = True) -> bool:
    """Determine whether a product title is relevant to the user's search query.

    Args:
        title: Product title string.
        query: User search query.
        strict: If True, require all ASCII tokens and CJK chunks to match strictly.
            If False, require an average token match score of at least 0.6.

    Returns:
        True if the title satisfies the relevance criteria.
    """
    cjk_chunks, ascii_tokens = extract_query_parts(query)
    if not cjk_chunks and not ascii_tokens:
        return True

    norm_title = normalize_text(title)
    compact_title = compact_text(title)

    if strict:
        for tok in ascii_tokens:
            if not _ascii_token_matches(tok, norm_title, compact_title):
                return False
        for chunk in cjk_chunks:
            ok, _ = _cjk_chunk_score(chunk, compact_title)
            if not ok:
                return False
        return True

    scores: list[float] = []
    for tok in ascii_tokens:
        scores.append(1.0 if _ascii_token_matches(tok, norm_title, compact_title) else 0.0)
    for chunk in cjk_chunks:
        _, sc = _cjk_chunk_score(chunk, compact_title)
        scores.append(sc)

    avg_score = sum(scores) / len(scores)
    return avg_score >= 0.6


def filter_by_relevance(
    items: list[ProductItem], query: str, strict: bool = True
) -> list[ProductItem]:
    """Filter a list of products to keep only titles relevant to the query.

    Args:
        items: Candidate product items fetched from platforms.
        query: User search query.
        strict: Whether to apply strict relevance matching.

    Returns:
        Filtered list of relevant ProductItem instances.
    """
    return [it for it in items if is_relevant(it.title, query, strict=strict)]
