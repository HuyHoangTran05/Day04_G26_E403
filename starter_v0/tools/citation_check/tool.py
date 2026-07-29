from __future__ import annotations

from typing import Any
from urllib.parse import urlparse


def _valid_http_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def check_citations(citations: list[dict[str, Any]] | None = None, require_source: bool = False) -> dict[str, Any]:
    """Validate supplied citation metadata only; this function never fetches URLs."""
    supplied = citations if isinstance(citations, list) else []
    issues: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for index, citation in enumerate(supplied):
        item = citation if isinstance(citation, dict) else {}
        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        source = str(item.get("source") or "").strip()
        item_issues: list[str] = []
        if not title:
            item_issues.append("missing_title")
        if not _valid_http_url(url):
            item_issues.append("invalid_url")
        elif url.lower() in seen_urls:
            item_issues.append("duplicate_url")
        else:
            seen_urls.add(url.lower())
        if require_source and not source:
            item_issues.append("missing_source")
        if item_issues:
            issues.append({"index": index, "issues": item_issues})

    return {
        "tool": "citation_check",
        "citation_count": len(supplied),
        "require_source": require_source,
        "valid": not issues,
        "issues": issues,
        "checked_fields": ["title", "url"] + (["source"] if require_source else []),
        "boundary": "Metadata validation only; URLs were not fetched and claims were not fact-checked.",
    }
