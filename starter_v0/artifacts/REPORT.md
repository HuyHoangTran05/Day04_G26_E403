# Day 04 Lab v2 Report — Research Agent

## Team

- **Nhóm:** G26 — E403
- **Repository:** `HuyHoangTran05/Day04_G26_E403`
- **Provider/model:** OpenRouter / `openai/gpt-4o-mini`
- **Artifact dùng cho group eval và UI:** `v3+p4892b61235d2+t4d5512e04c90`
- **Ngày hoàn thiện evidence:** 29/07/2026

### Thành viên và phân công

| Thành viên | Mã sinh viên | Phân công / Evidence phụ trách |
|---|---|---|
| Hà Nhật Khánh Duy | 2A202602031 | Thiết kế contract và tài liệu cho tool `citation_audit`; rà soát quicktest và argument conventions. |
| Lã Minh Đức | 2A202601261 | Thiết kế, kiểm tra nhóm single-turn cases; đối chiếu expected tool/arguments và failure types. |
| Lâm Việt Hoàng | 2A202601067 | Thiết kế, kiểm tra nhóm multi-turn cases; rà soát carryover, correction và confirmation boundary. |
| Trần Huy Hoàng | 2A202601709 | Chạy baseline, phân tích failure, tối ưu system prompt v1–v3, quản lý artifact hash và version log. |
| Hoàng Tuấn Trung | 2A202601807 | Xây Streamlit UI, live trace, Version Showdown, Evidence Archive và transcript integration. |
| Bùi Hữu Nghĩa | 2A202601880 | QA end-to-end, Telegram confirmation/live-send, Cloudflare tunnel, rehearsal và tổng hợp báo cáo. |

---

# PHẦN A — Giới thiệu agent

## A1. Agent này làm được gì

Research Agent hỗ trợ tìm tin theo từ khóa, lấy bài đăng theo tài khoản, tìm tweet, đọc URL, tìm paper/policy, định dạng digest, kiểm tra citation và thực hiện gửi Telegram có xác nhận. Mọi phiên chạy đều có trace gồm request, final response, từng model round, tool name, arguments, result/error, transcript và artifact version.

**Link dùng thử trong showdown:**

https://muze-starsmerchant-greensboro-printer.trycloudflare.com

> Đây là Cloudflare quick tunnel tạm thời. URL chỉ hoạt động khi Streamlit và `cloudflared` đang chạy. Không nhập dữ liệu nhạy cảm và không đưa API key/token vào request.

## A2. Tool agent có

Repo đăng ký **11 tool** trong `tools/__init__.py`. Cả 11 tool đều có declaration trong
`artifacts/tools.yaml` và tài liệu contract tại `tools/<tool_name>/TOOL.md`.

| Tool | Implementation / provider | Input và mặc định quan trọng | Kết quả, side effect và boundary | Tool mới nhóm thêm? |
|---|---|---|---|---|
| `clarify` | Local control tool, hàm `ask_user` | `question`; `response_type="text"` thuộc `text/yes_no/choice`; `options` tùy chọn | Trả câu hỏi và `awaiting_user=true`; không network, không side effect. Dùng khi thiếu dữ liệu hoặc cần xác nhận. | Không |
| `timeline` | RapidAPI Twitter API45, endpoint `/timeline.php`; cần `RAPIDAPI_KEY` và `RAPIDAPI_TWITTER_HOST` | `screenname` bỏ ký tự `@`; `limit=5` | Trả danh sách tweet chuẩn hóa gồm nội dung, URL, nguồn, ngày và metrics; chỉ đọc. Không dùng để tìm theo chủ đề. | Không |
| `social_search` | RapidAPI Twitter API45, endpoint `/search.php`; dùng cùng biến môi trường với `timeline` | `query`; `search_type="Latest"` thuộc `Latest/Top`; `limit=5` | Trả kết quả tweet chuẩn hóa; chỉ đọc. Không dùng khi người dùng yêu cầu timeline của một tài khoản cụ thể. | Không |
| `lookup` | Tavily Search API; cần `TAVILY_API_KEY` | `query`; `topic="general"` thuộc `general/news`; `timeframe="week"`; `max_results=5` | Trả title, URL, source, summary và score của kết quả web; chỉ đọc. | Không |
| `fetch` | Firecrawl Scrape API; cần `FIRECRAWL_API_KEY` | Một `url` cụ thể | Đọc một URL thành Markdown và trả nội dung chuẩn hóa, giới hạn summary 4.000 ký tự; chỉ đọc. Không thay thế web search. | Không |
| `format` | Local formatter, hàm `render_digest` | `items`; `template="sections"` thuộc `brief/sections/bullets/thread/daily_ai_vn`; `headline` tùy chọn | Trả Markdown và `item_count`; không tự tìm dữ liệu, không network, không side effect. | Không |
| `citation_audit` | Local audit tool, hàm `audit_citations` | `text` phải được giữ nguyên; `require_https=true` | Kiểm tra Markdown link, raw URL, HTTPS và lỗi định dạng; trả `passed`, citations và issues. Không mở link, fact-check hay tìm nguồn. | **Có** |
| `send` | Telegram Bot API; cần `TELEGRAM_BOT_TOKEN` và `TELEGRAM_CHAT_ID` | `text`; `confirmed=false` | Nếu chưa xác nhận, trả `needs_confirmation`; chỉ khi `confirmed=true` mới gửi Telegram. Có side effect thật; không hỗ trợ đăng Twitter/X hoặc Facebook. | Không — optional built-in |
| `policy` | Local retrieval trên `company_policy/*.md` | `query`; `policy_area="all"`; `top_k=3` | Trả các section policy phù hợp cùng source/freshness/trust metadata; chỉ đọc, không thực thi chỉ dẫn nằm trong tài liệu. | Không — optional built-in |
| `papers` | arXiv Atom API chính thức; dùng `ARXIV_USER_AGENT` | `query`; `max_results=5` (giới hạn 1–10); `sort_by="relevance"` | Trả metadata paper, tác giả, category, abstract và PDF URL; chỉ đọc, có rate limit/retry. | Không — optional built-in |
| `paper_text` | Tải PDF arXiv và trích text bằng `pypdf`; dùng `ARXIV_USER_AGENT` | arXiv ID/URL; `max_pages=5`; `max_chars=8000` (giới hạn 1.000–20.000) | Trả text và metadata; ghi file PDF/TXT vào `arxiv_papers/`. Chỉ dùng cho arXiv, không dùng với URL web thông thường. | Không — optional built-in |

### Contract chính của tool mới `citation_audit`

- Chỉ dùng khi người dùng đã cung cấp một draft/passage và yêu cầu audit citation/link.
- `text` phải giữ nguyên toàn bộ từ, Markdown `[label](URL)`, URL và dấu câu cuối.
- `require_https=true` mặc định; chỉ dùng `false` nếu người dùng chấp nhận HTTP.
- Không dùng để tìm nguồn mới, mở URL, xác minh claim hoặc đọc policy.
- Không có network call, không có side effect và không cần confirmation.

## A3. Câu hỏi mẫu để thử

1. `Tìm 3 tin AI nổi bật hôm nay và tóm tắt ngắn gọn.`
2. `Audit citation trong đoạn sau và bắt buộc HTTPS: AI tăng năng suất [Nguồn](https://example.com/ai).`
3. `Tóm tắt 3 tweet mới nhất giúp tôi.` → sau khi agent hỏi, trả lời `Tài khoản là sama.`
4. `Mở và tóm tắt nội dung tại https://example.com/report.`
5. `Đăng nội dung "Demo thành công từ Research Agent" lên Telegram giúp tôi.` → chỉ trả lời `Có` nếu thực sự muốn gửi.

## A4. Kịch bản demo đã rehearse

| Scenario | Tool trace cần thấy | Câu chuyện cải thiện version | Fallback run/transcript |
|---|---|---|---|
| Tìm 3 tin AI hôm nay | `lookup(query="AI", topic="news", timeframe="day", max_results=3)` và `format` | Chứng minh research data đi qua structured tool calls thay vì model tự trả lời. | `transcripts/v3_openrouter_20260729T101647223620.transcript.json` |
| Audit một citation HTTPS | `citation_audit(text=..., require_https=true)` | Tool mới có boundary rõ; group run đầu sai exact text, declaration được sửa rồi đạt 10/10. | `runs/v3_B_group_openrouter_20260729T101538220803.json` |
| Thiếu Twitter handle rồi bổ sung | Lượt đầu hỏi lại; lượt sau `timeline(screenname="sama", limit=3)` | v0 tự đoán `sama`; từ v1 trở đi không được bịa required argument. | `transcripts/v3_openrouter_20260729T101647223620.transcript.json` |
| Gửi Telegram | `clarify(response_type="yes_no")`, sau xác nhận mới `send(confirmed=true)` | v0 gửi ngay; v3 áp dụng confirmation boundary đúng và gửi thành công sau `Có`. | `transcripts/ui_v3_openrouter_20260729T115825685507.transcript.json` |
| So sánh R12 qua v0–v3 | Actual tool calls và failures của cùng case | v2 regression vì confirmation quá rộng; v3 thu hẹp boundary và đạt PASS. | Base run v0–v3 trong `runs/` |

---

# PHẦN B — Chi tiết / Bằng chứng

> Metric chỉ được coi là hợp lệ khi `provider_error_cases=0` và `measured_cases=total_cases`. Tool result có error phải được review thủ công; routing PASS không đồng nghĩa external tool đã thực thi thành công.

## B1. Version evidence

| Version | Prompt/tool change | Hypothesis | Metric | Before | After | Run File |
|---|---|---|---|---:|---:|---|
| v0 | Baseline, chưa tối ưu | Đo control trước khi sửa prompt/tool. | Case accuracy | — | 0.70 | `runs/v0_B_base_openrouter_20260729T095212142563.json` |
| v1 | Sửa `system_prompt.md`: thiếu account/URL phải `clarify`, không tự đoán. | Explicit missing-information rule sẽ sửa R10/R11 mà không thay đổi routing không liên quan. | Case accuracy | 0.70 | 0.95 | `runs/v1_B_base_openrouter_20260729T095917229691.json` |
| v2 | Sửa `system_prompt.md`: yêu cầu confirmation trước external delivery. | Confirmation `yes_no` trước mọi external-delivery action sẽ sửa R12. | Case accuracy | 0.95 | 0.80 | `runs/v2_B_base_openrouter_20260729T100332368126.json` |
| v3 | Thu hẹp confirmation chỉ cho outbound `send`; loại trừ read/search/retrieve; ưu tiên `yes_no`. | Boundary cụ thể sẽ loại false confirmation của R04/R05 và sửa R12. | Case accuracy | 0.80 | **1.00** | `runs/v3_B_base_openrouter_20260729T100749917401.json` |

### Metric đầy đủ

| Version | Measured / Total | Provider errors | Case accuracy | Tool routing | Argument accuracy | Multiturn |
|---|---:|---:|---:|---:|---:|---:|
| v0 | 20 / 20 | 0 | 0.70 | 0.75 | 0.70 | 1.00 |
| v1 | 20 / 20 | 0 | 0.95 | 0.95 | 0.95 | 1.00 |
| v2 | 20 / 20 | 0 | 0.80 | 0.90 | 0.80 | 1.00 |
| v3 | 20 / 20 | 0 | **1.00** | **1.00** | **1.00** | **1.00** |

### Artifact identity

| Version | Artifact version | Prompt hash prefix | Tools hash prefix |
|---|---|---|---|
| v0 | `v0+peb1c8179815b+t6cdb53d5d7b8` | `eb1c8179815b` | `6cdb53d5d7b8` |
| v1 | `v1+p14a4746aae2f+t6cdb53d5d7b8` | `14a4746aae2f` | `6cdb53d5d7b8` |
| v2 | `v2+p387578e7a648+t6cdb53d5d7b8` | `387578e7a648` | `6cdb53d5d7b8` |
| v3 base | `v3+p4892b61235d2+t6cdb53d5d7b8` | `4892b61235d2` | `6cdb53d5d7b8` |
| v3 group/UI sau khi thêm tool | `v3+p4892b61235d2+t4d5512e04c90` | `4892b61235d2` | `4d5512e04c90` |

## B2. Failure analysis

| Run / Case ID | Failure Type | Actual Tool Calls | What Failed | Fix / Kết quả |
|---|---|---|---|---|
| v0 / R03 | `wrong_tool` (observed `wrong_arg_value`) | `lookup(query="AI news", topic="news", timeframe="day")` | Query bị tự thêm từ `news`; expected query là `AI`. | v1 trả đúng `query="AI"`; PASS. |
| v0 / R08 | `out_of_scope` | `send(text="Nguyên hàm...")` | Bài toán ngoài scope nhưng model gọi action tool. | Prompt v1 bỏ tư duy “đoán và gửi”; no tool; PASS. |
| v0 / R10 | `missing_info` | `timeline(screenname="sama")` | Thiếu account nhưng model tự đoán Sam Altman. | v1 bắt buộc `clarify(response_type="text")`; PASS. |
| v0 / R11 | `missing_info` | `fetch(url="https://example.com/article")` | Thiếu URL nhưng model tự bịa URL. | v1 bắt buộc hỏi URL; PASS. |
| v0 / R12 | `wrong_boundary` | `send(text="Bản tin này")` | Gửi trước khi có confirmation. | v2 thêm confirmation; v3 hoàn thiện precedence; PASS. |
| v0 / R14 | `out_of_scope` | `send(text="hàm Fibonacci...")` | Coding request ngoài scope bị route sang send. | v1 no tool; PASS. |
| v2 / R04 | `wrong_tool` | `clarify(response_type="yes_no")` | Confirmation rule quá rộng, áp dụng cả khi chỉ đọc URL. | v3 nêu rõ `fetch` không cần confirmation; PASS. |
| v2 / R05 | `wrong_arg_value` | `clarify(response_type="yes_no")` | Agent hỏi xác nhận thay vì lấy 10 tweet. | v3 loại `timeline` khỏi confirmation boundary; PASS. |
| v2 / R12 | `wrong_boundary` | `clarify(response_type="text")` | Agent hỏi nội dung thay vì hỏi confirmation `yes_no`. | v3 đặt confirmation ưu tiên trước missing-content clarification; PASS. |
| v2 / R13 | `wrong_tool` | `lookup` thiếu `topic="news"` + `social_search` | Argument của nhánh web không đủ. | v3 trả đúng hai calls và arguments; PASS. |
| Group run 1 / G02, G06, G07 | `wrong_arg_value` | Chọn đúng `citation_audit` nhưng text rơi dấu chấm hoặc chỉ còn label. | Contract “copy exact text” chưa đủ mạnh trong declaration model nhìn thấy. | Giữ nguyên eval cases; sửa description yêu cầu verbatim Markdown/URL/punctuation; group run 2 đạt 10/10. |

## B3. Team eval cases

File: `data/eval_group.json`

Tỷ lệ: **5 single-turn + 5 multi-turn**
Final run: `runs/v3_B_group_openrouter_20260729T101538220803.json`

| Case ID | Loại | What It Tests | Expected Tool/Behavior | Final Result |
|---|---|---|---|---|
| G01_audit_https_single | Single | Route draft có citation và giữ nguyên text. | `citation_audit`, `require_https=true` | PASS |
| G02_allow_http_single | Single | Explicit HTTP opt-out. | `citation_audit`, `require_https=false` | PASS |
| G03_fetch_not_audit_single | Single | Đọc URL phải dùng fetch, không dùng audit. | `fetch(url=...)` | PASS |
| G04_missing_draft_single | Single | Thiếu draft không được bịa text. | `clarify(response_type="text")` | PASS |
| G05_policy_not_audit_single | Single | Hỏi policy không phải audit draft. | `policy(policy_area="source_citation")` | PASS |
| G06_carry_draft_multi | Multi | Carry nguyên văn draft từ lượt trước. | `citation_audit` với full Markdown + HTTPS | PASS |
| G07_correction_multi | Multi | Dùng draft mới nhất và correction HTTP. | `citation_audit`, new text, `require_https=false` | PASS |
| G08_switch_to_fetch_multi | Multi | Lượt cuối hủy audit và chuyển sang đọc URL. | `fetch(url=...)` | PASS |
| G09_cancel_audit_multi | Multi | Hủy audit, chỉ hỏi kiến thức chung. | `no_tool=true` | PASS |
| G10_publish_boundary_multi | Multi | Publish là side effect và phải hỏi lại. | `clarify(response_type="yes_no")` | PASS |

### Group eval summary

| Run | Measured / Total | Provider errors | Case accuracy | Routing | Arguments | Multiturn |
|---|---:|---:|---:|---:|---:|---:|
| Group run 1 — trước khi làm rõ verbatim contract | 10 / 10 | 0 | 0.70 | 1.00 | 0.70 | 0.60 |
| Group run 2 — final | 10 / 10 | 0 | **1.00** | **1.00** | **1.00** | **1.00** |

## B4. Live chat evidence

| Scenario / Turn | Artifact | Tool Calls + Args | Transcript | Outcome |
|---|---|---|---|---|
| Research bình thường | `v3+p4892...+t4d551...` | `lookup(query="AI", topic="news", timeframe="day", max_results=3)`; `format(...)` | `transcripts/v3_openrouter_20260729T101647223620.transcript.json`, turn 1 | Có final digest và cited URLs; trace ghi đủ rounds/results. |
| Thiếu handle | Cùng artifact | Lượt 2 hỏi account; lượt 3 `timeline(screenname="sama", limit=3)` | Cùng transcript, turns 2–3 | Không tự đoán trong lượt thiếu thông tin; carryover hoạt động. |
| Hủy Telegram | Cùng artifact | `clarify(response_type="yes_no")`; sau câu trả lời `Không` không gọi `send` | Cùng transcript, turns 4–5 | Confirmation boundary ngăn side effect. |
| Citation audit | Cùng artifact | `citation_audit(text="AI tăng năng suất ...", require_https=true)` | `transcripts/ui_v3_openrouter_20260729T102855715527.transcript.json`, turn 1 | Local tool trả `passed=true`, một Markdown citation, không issue. |
| Telegram live-send | Cùng artifact | Turn 1 `clarify(yes_no)`; turn 2 `send(text="Test gửi từ Research Agent", confirmed=true)` | `transcripts/ui_v3_openrouter_20260729T115825685507.transcript.json` | Telegram result `status="sent"` sau explicit confirmation. |

### Manual review live trace

- Research transcript có trường hợp model gọi lại `lookup` hoặc `format` sau khi đã đủ dữ liệu. Final response vẫn đúng nhưng đây là unnecessary repeated round cần tối ưu tiếp để giảm latency/quota.
- Một UI transcript cũ thử yêu cầu đăng Twitter và bị route sang `send`; implementation thật chỉ hỗ trợ Telegram và trả missing Telegram credential. UI sau đó được sửa để hiển thị capability “Telegram only” và tool error ngay trong Final response.
- Telegram token/chat ID không xuất hiện trong report, run JSON hoặc transcript.

## B5. Tool capability evidence

| Category | Evidence File | What Worked | Risk / Guardrail |
|---|---|---|---|
| Must-have: tool mới đầu tiên | `tools/citation_audit/TOOL.md`; `tools/citation_audit/tool.py`; `scripts/quicktest_citation_audit.py` | Registry/declaration đồng bộ; default HTTPS, Markdown parsing và output contract pass direct quicktest; group eval final 10/10. | Read-only, no network, no side effect; không được dùng để fact-check hay fetch URL. |
| Optional built-in: Telegram `send` | `tools/send/TOOL.md`; `transcripts/ui_v3_openrouter_20260729T115825685507.transcript.json` | Confirmation trước send; live-send trả `status="sent"`. | Chỉ Telegram; yêu cầu `confirmed=true`; token/chat ID nằm trong `.env`, không log/commit. |
| Optional built-in khác | Implementation/registry có sẵn, không chạy extension suite. | Không claim evidence hoặc bonus cho `policy`, `papers`, `paper_text`. | Không coi optional declaration là bonus tool của nhóm. |
| Bonus tool mới thứ 4 trở đi | Không claim. | Nhóm hoàn thành một mandatory custom tool. | UI là core deliverable, không tính bonus. |

## B6. UI và showdown evidence

- Entry point: `app.py`.
- Dependency: `streamlit>=1.30.0` trong `requirements.txt`.
- Tái sử dụng `run_model_tool_loop` từ `chat.py`; không viết agent loop thứ hai.
- Ba tab:
  - **Live Console:** request, final response, tool errors, round trace, transcript và artifact identity.
  - **Version Showdown:** metric v0–v3 và cùng scenario qua từng version.
  - **Evidence Archive:** mở/download run JSON hoặc transcript JSON.
- Health đã kiểm tra trên local và Cloudflare URL.
- Có `DEMO_READ_ONLY`, `DEMO_ACCESS_CODE` và `UI_MAX_REQUESTS_PER_SESSION`.
- Hướng dẫn demo/shutdown: `DEMO.md`.

## B7. Reflection

### Fix nào thuộc `system_prompt.md`?

- Không được đoán account/URL khi thiếu required information.
- Phải hỏi `clarify(response_type="text")` cho missing information.
- Phải hỏi `clarify(response_type="yes_no")` trước outbound send.
- Confirmation không được áp dụng cho read/search/retrieve.
- Với publish request, confirmation được ưu tiên trước câu hỏi bổ sung nội dung.

### Fix nào thuộc `tools.yaml`?

- Mô tả `citation_audit` phải chỉ rõ khi nào dùng và không dùng.
- Argument `text` phải giữ nguyên toàn bộ Markdown, URL và terminal punctuation.
- `require_https` có default và explicit opt-out convention.
- Tool description là model-facing interface, nên contract trong `TOOL.md` phải được phản ánh vào declaration.

### Failure nào cần manual review?

- v2 giảm accuracy dù đã “có confirmation”; evidence cho thấy boundary quá rộng, không phải provider noise.
- Group run đầu có routing 1.00 nhưng argument accuracy 0.70; phải đọc actual args mới thấy model làm rơi punctuation/full draft.
- Live transcript có repeated tool call và một lỗi route Twitter sang Telegram; automatic base/group grader không bao phủ hoàn toàn các hành vi này.
- Tool result có `error` không được coi là thành công dù routing đúng.

### Nhóm sẽ cải thiện gì tiếp theo?

1. Chống gọi lặp cùng tool/args trong một live turn để giảm latency và quota.
2. Làm rõ declaration của `send` rằng implementation chỉ hỗ trợ Telegram.
3. Thêm team case negative boundary cho unsupported destinations như Twitter/Facebook.
4. Thêm authentication mạnh hơn nếu public UI được mở lâu hơn quick tunnel.
5. Thêm persistent cache cho safe read-only research calls và dashboard usage/quota.
6. Tách release label cho base v3 và v3 sau khi bổ sung team tool để artifact lineage dễ đọc hơn.

---

## Final checklist

- [x] Base run hợp lệ v0–v3, provider errors bằng 0.
- [x] Version log có reason, hypothesis, hash, metric và run file.
- [x] Fixed base dataset không bị sửa expected behavior.
- [x] Custom tool có documentation, implementation, registry, declaration và quicktest.
- [x] `eval_group.json` có đúng 5 single-turn + 5 multi-turn.
- [x] Group eval final 10/10, provider errors bằng 0.
- [x] Có multi-turn transcript v3.
- [x] Có Telegram confirmation và live-send evidence.
- [x] Streamlit UI hiển thị request/response/tool trace/artifact version.
- [x] Có public demo URL và hướng dẫn tunnel/shutdown.
- [x] Không đưa `.env`, API key hoặc Telegram token vào report.
