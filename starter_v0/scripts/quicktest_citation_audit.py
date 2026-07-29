from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import TOOL_FUNCTIONS


def main() -> None:
    tool = TOOL_FUNCTIONS["citation_audit"]

    clean = tool("AI improves forecasting [Study](https://example.com/study).")
    assert clean["passed"] is True
    assert clean["citation_count"] == 1
    assert clean["citations"][0]["style"] == "markdown"

    insecure = tool("Source: http://example.com/report", require_https=True)
    issue_types = {item["type"] for item in insecure["issues"]}
    assert insecure["passed"] is False
    assert {"insecure_http", "raw_url_without_label"}.issubset(issue_types)

    allowed_http = tool("[Legacy source](http://example.com/report)", require_https=False)
    assert allowed_http["passed"] is True

    print("OK citation_audit: registry, defaults, HTTPS rule, and output contract")


if __name__ == "__main__":
    main()
