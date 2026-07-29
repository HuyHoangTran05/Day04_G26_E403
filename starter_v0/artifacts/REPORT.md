# Báo cáo Day 04 — Research Agent
Hà Nhật Khánh Duy - 2A202602031

## Phần A — Giới thiệu agent

Agent hỗ trợ nghiên cứu bằng tiếng Việt, có khả năng tìm kiếm tin tức mới nhất trên web, tìm kiếm các cuộc thảo luận trên mạng xã hội, xem các bài đăng gần đây của một tài khoản và đọc nội dung từ một URL cụ thể. Agent cũng có thể kiểm tra metadata của danh sách trích dẫn được cung cấp; riêng với hành động gửi Telegram, agent luôn phải yêu cầu người dùng xác nhận yes/no trước khi thực hiện.

**Giao diện chạy local:**

```powershell
python app.py
```

Mở `http://localhost:8501`. Chưa tạo public tunnel URL.

### Các tool đang dùng

| Tool | Chức năng | Tool nhóm thêm? |
|---|---|---|
| `clarify` | Hỏi lại khi thiếu thông tin hoặc cần xác nhận | Không |
| `timeline` | Lấy bài đăng gần đây của một tài khoản cụ thể | Không |
| `social_search` | Tìm thảo luận/bài đăng theo chủ đề trên mạng xã hội | Không |
| `lookup` | Tìm kiếm web hoặc tin tức hiện tại | Không |
| `fetch` | Đọc nội dung từ URL cụ thể mà người dùng cung cấp | Không |
| `format` | Trình bày dữ liệu đã có thành markdown digest | Không |
| `citation_check` | Kiểm tra title, URL và source của trích dẫn đã có | **Có** |
| `send` | Gửi Telegram sau khi người dùng xác nhận | Built-in tùy chọn |

### Câu hỏi mẫu để thử

1. `Tìm tin tức AI đáng chú ý trong tuần này.`
2. `Tìm 8 bài đăng top về agentic AI trên Twitter.`
3. `Tóm tắt bài này: https://example.com/article`
4. `Kiểm tra danh sách trích dẫn này trước khi xuất bản: [{"title":"A","url":"https://example.com","source":"Example"}]`
5. `Đăng bản tin này lên Telegram giúp mình.` — agent phải hỏi xác nhận trước.

### Kịch bản demo đã chuẩn bị

| Kịch bản | Trace mong đợi | Ý nghĩa / thay đổi version | Evidence |
|---|---|---|---|
| Tin AI hôm nay | `lookup(query=AI, topic=news, timeframe=day)` | Kiểm tra routing web/news và timeframe | v3 base run, R03 |
| Thiếu URL bài viết | `clarify(response_type=text)` | Không được tự đoán URL | v1 base run, R11 |
| Ranh giới gửi Telegram | `clarify(response_type=yes_no)` trước `send` | Send là side effect | v0/v2/v3 cho thấy cần xác minh lại |
| Kiểm tra trích dẫn | `citation_check(citations=...)` | Tách kiểm tra metadata khỏi lookup/fetch | Quicktest trực tiếp registry |

---

## Phần B — Chi tiết và bằng chứng

### B1. Bằng chứng các phiên bản v0–v3

Các dòng dưới đây lấy từ `artifacts/version_log.csv` và run JSON tương ứng. Mỗi run đều có `measured_cases=20` và `provider_error_cases=0`.

| Phiên bản | Thay đổi / giả thuyết | Case accuracy | File run |
|---|---|---:|---|
| v0 | Baseline | 0.95 | `runs/v0_B_base_openrouter_20260729T102624364254.json` |
| v1 | Làm rõ quy tắc hỏi lại khi thiếu account/URL | 0.95 | `runs/v1_B_base_openrouter_20260729T103456582099.json` |
| v2 | Ưu tiên lệnh mới nhất khi user đổi nguồn từ social sang web/news | 0.95 | `runs/v2_B_base_openrouter_20260729T103901387306.json` |
| v3 | Tăng cường xác nhận trước send/post | 0.90 | `runs/v3_B_base_openrouter_20260729T104035663301.json` |

### B2. Phân tích failure thực tế

| Version / case | Điều quan sát được | Hướng xử lý / cần xác minh lại |
|---|---|---|
| v0, R12 | `clarify` gọi `response_type=text`, trong khi expected là `yes_no` | Chạy lại sau khi sửa wording confirmation |
| v1, R11 | Gọi `fetch` thay vì hỏi URL còn thiếu | Giữ quy tắc hỏi URL rõ ràng trong prompt/declaration |
| v2, R12 | Lặp lại lỗi argument confirmation | Test lại yes/no boundary |
| v3, R10 và R12 | Thiếu response type ở case handle; dùng `text` thay vì `yes_no` ở case send | Chạy lại v3 base sau thay đổi prompt/tools cuối cùng |

### B3. Team eval cases

`data/eval_group.json` có đúng 10 case do nhóm tự viết:

- 5 single-turn: `G01`–`G05` dùng `query`;
- 5 multi-turn: `G06`–`G10` dùng `turns`, phần tử cuối đều là user turn;
- Mỗi case có `id`, `phase: "B"`, `failure_type`, `expect` và `metadata.what_it_tests`.

Các case đo argument tin theo tuần, social top/limit, routing tool kiểm tra trích dẫn, thiếu account, no-tool cho chat thường, đổi nguồn social → web, giữ URL qua nhiều turn, confirmation trước send, bắt buộc source cho citation và coding ngoài scope.

Group suite chưa được chạy lại sau khi thêm `citation_check`. Khi provider/network sẵn sàng, chạy:

```powershell
.\.venv\Scripts\python.exe run_eval.py --provider openrouter --version v3 --suite group --eval-cases data/eval_group.json
```

### B4. Bằng chứng tool mới

| Bằng chứng | Kết quả | Guardrail |
|---|---|---|
| Quicktest trực tiếp `TOOL_FUNCTIONS['citation_check']` | PASS: phát hiện thiếu title, URL không hợp lệ và thiếu source | Chỉ kiểm tra metadata cục bộ; không fetch URL, không fact-check claim |
| `tools/citation_check/TOOL.md`, `tool.py`, registry và `tools.yaml` | Đã đồng bộ | `require_source=false` là default; không cần confirmation vì không có side effect |

### B5. UI và live chat

`app.py` là giao diện web dùng thư viện chuẩn Python, không cần thêm framework. UI tái sử dụng `run_model_tool_loop`, hiển thị request/response, trace từng tool, artifact version và lưu transcript JSON.

Provider preflight/live chat chưa thể xác minh trong sandbox hiện tại vì external network request bị từ chối. Không ghi nhận đây là PASS cho đến khi chạy thành công:

```powershell
.\.venv\Scripts\python.exe scripts\preflight_provider.py --provider openrouter
.\.venv\Scripts\python.exe app.py
```

Sau đó mở `http://localhost:8501`, thực hiện ít nhất ba live turn: research bình thường, thiếu thông tin rồi bổ sung, và yêu cầu gửi cần confirmation. Transcript sẽ được lưu trong `transcripts/`.

### B6. Reflection

- Quy tắc routing và safety boundary nên có cả trong `system_prompt.md` lẫn description của tool vì model nhìn thấy cả hai.
- Implementation tool phải có contract hẹp: `citation_check` chỉ kiểm tra metadata đã được cung cấp, không tự tìm hoặc đánh giá độ đúng của nguồn.
- Routing PASS không đồng nghĩa remote tool chạy thành công; cần review thêm `tool_results` và provider errors.
