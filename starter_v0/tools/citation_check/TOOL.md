---
name: citation_check
track: team_added
kind: local_validator
requires_env: []
inputs: [citations, require_source]
outputs: [valid, issues, citation_count]
side_effect: false
---
# citation_check

Validates citation metadata already supplied in the conversation or by a prior tool.

- Use it before citing or publishing a supplied collection of sources.
- Do not use it to discover a source, read a URL, or verify a claim. Use `lookup` to search and `fetch` to read a specific URL.
- `citations` is an array of objects with `title`, `url`, and optional `source` strings.
- URLs must be absolute `http` or `https` URLs. Duplicate URLs, missing titles, malformed URLs, and—when requested—missing source labels are reported by index.
- `require_source` defaults to `false`; set it to `true` only when every citation must explicitly name its publisher/source.
- The tool is local and read-only: it never contacts the URLs, changes data, or needs confirmation.
