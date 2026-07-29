---
name: citation_audit
track: core
kind: local_formatter
requires_env: []
inputs: [text, require_https]
outputs: [passed, citation_count, citations, issues]
side_effect: false
---
# citation_audit

Audits citation and URL formatting in text that the user has already supplied.
Use it when the user asks to check, inspect, or audit citations, links, or source
formatting in a draft.

Do not use this tool to search for sources, open or summarize a URL, verify that
a claim is true, or judge the authority of a source. Use `lookup` to research,
`fetch` to read a supplied URL, and `policy` for company citation rules.

## Arguments

- `text` (required): copy the complete draft or passage verbatim, whether it is
  in the current request or an earlier user turn. Preserve every word, Markdown
  link (`[label](URL)`), URL, and terminal punctuation; never pass only a link
  label or URL. Never invent missing text; use `clarify` with
  `response_type: text` instead.
- `require_https` (optional, default `true`): when true, plain `http://` links
  are reported as insecure. Set it to false only when the user explicitly says
  HTTP links are acceptable.

This tool is read-only and has no external side effect, so it never requires
confirmation.

## Direct quicktest

Run from `starter_v0`:

```powershell
python scripts/quicktest_citation_audit.py
```

Expected evidence:

```text
OK citation_audit: registry, defaults, HTTPS rule, and output contract
```
