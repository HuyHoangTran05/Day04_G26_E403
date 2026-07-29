from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse


MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
RAW_URL_RE = re.compile(r"https?://[^\s<>\])]+")
TRAILING_PUNCTUATION = ".,;:!?"


def _clean_url(value: str) -> str:
    return value.rstrip(TRAILING_PUNCTUATION)


def _is_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def audit_citations(text: str = "", require_https: bool = True) -> dict[str, Any]:
    """Audit citation/link formatting without fetching or validating sources."""
    markdown_matches = MARKDOWN_LINK_RE.findall(text or "")
    markdown_targets = {_clean_url(target) for _, target in markdown_matches}

    citations: list[dict[str, Any]] = []
    seen: set[str] = set()
    for label, target in markdown_matches:
        url = _clean_url(target)
        if url in seen:
            continue
        seen.add(url)
        citations.append({"url": url, "label": label, "style": "markdown"})

    for match in RAW_URL_RE.findall(text or ""):
        url = _clean_url(match)
        if url in seen:
            continue
        seen.add(url)
        citations.append({"url": url, "label": None, "style": "raw_url"})

    issues: list[dict[str, str]] = []
    for _, target in markdown_matches:
        url = _clean_url(target)
        if not _is_http_url(url):
            issues.append({"type": "invalid_url", "value": url})

    for citation in citations:
        url = citation["url"]
        if not _is_http_url(url):
            if url not in markdown_targets:
                issues.append({"type": "invalid_url", "value": url})
            continue
        if require_https and urlparse(url).scheme == "http":
            issues.append({"type": "insecure_http", "value": url})
        if citation["style"] == "raw_url":
            issues.append({"type": "raw_url_without_label", "value": url})

    if not citations and not markdown_matches:
        issues.append({"type": "no_citations_found", "value": ""})

    return {
        "tool": "citation_audit",
        "passed": not issues,
        "citation_count": len(citations),
        "citations": citations,
        "issues": issues,
        "require_https": bool(require_https),
        "scope": "format_only_no_network_or_fact_verification",
    }
