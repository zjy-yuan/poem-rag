from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Sequence
from typing import Literal

_WHITESPACE_OR_PUNCTUATION = re.compile(r"[\W_]+", re.UNICODE)


def normalize_lookup(value: str) -> str:
    return unicodedata.normalize("NFKC", value).strip().casefold()


def normalize_content(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return _WHITESPACE_OR_PUNCTUATION.sub("", normalized)


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def evidence_range_issue(
    lines: Sequence[str], start: int, end: int, quote: str
) -> Literal["invalid_line_range", "quote_not_in_lines"] | None:
    if not 1 <= start <= end <= len(lines):
        return "invalid_line_range"
    normalized_quote = "".join(quote.split())
    cited_text = "".join("".join(lines[start - 1 : end]).split())
    if not normalized_quote or normalized_quote not in cited_text:
        return "quote_not_in_lines"
    return None
