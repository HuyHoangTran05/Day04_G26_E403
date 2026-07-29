from __future__ import annotations

import json
import secrets
from datetime import datetime
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from chat import ARTIFACTS_DIR, ROOT, now_iso, run_model_tool_loop, safe_slug, trim_history, write_transcript
from providers import make_provider
from tools import load_tool_declarations, to_openai_tools
from versioning import artifact_version_dict, build_artifact_version


HOST, PORT = "127.0.0.1", 8501
SESSIONS: dict[str, dict[str, Any]] = {}


def html_page() -> str:
    return """<!doctype html><html lang='vi'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>
<title>Trợ lý nghiên cứu</title><style>
body{font:16px system-ui,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;background:#f7f8fb;color:#152033}h1{margin-bottom:4px}.muted{color:#5d6878}form,.turn{background:white;border:1px solid #dce1e8;border-radius:10px;padding:16px;margin:16px 0}textarea{width:100%;min-height:90px;box-sizing:border-box}select,button{padding:8px;margin:8px 4px 0 0}button{background:#2563eb;color:white;border:0;border-radius:6px;cursor:pointer}pre{white-space:pre-wrap;overflow:auto;background:#0f172a;color:#e2e8f0;padding:12px;border-radius:6px}.user{font-weight:700}.error{color:#b42318}</style>
<h1>🔎 Trợ lý nghiên cứu</h1><p class='muted'>Tìm tin web, thảo luận mạng xã hội, đọc URL, kiểm tra trích dẫn và xác nhận trước khi gửi.</p>
<form id='chat'><label>Phiên bản <select name='version'><option>v0</option><option>v1</option><option>v2</option><option selected>v3</option></select></label>
<label>Nhà cung cấp <select name='provider'><option selected>openrouter</option><option>openai</option><option>anthropic</option><option>gemini</option></select></label>
<label>Mô hình (không bắt buộc) <input name='model' placeholder='Để trống để dùng mặc định'></label><br><textarea name='message' required placeholder='Nhập yêu cầu, ví dụ: Tìm tin AI hôm nay…'></textarea><br><button>Gửi yêu cầu</button><button type='button' id='reset'>Cuộc trò chuyện mới</button></form>
<main id='turns'></main><script>
const turns=document.querySelector('#turns'), form=document.querySelector('#chat');
function esc(s){const e=document.createElement('div');e.textContent=s||'';return e.innerHTML}
function show(t){const trace=(t.rounds||[]).map(r=>`Lượt xử lý ${r.round}\n`+JSON.stringify({tool_calls:r.tool_calls,tool_results:r.tool_results},null,2)).join('\n\n');turns.insertAdjacentHTML('beforeend',`<section class='turn'><div class='user'>Bạn: ${esc(t.user)}</div><p class='${t.error?'error':''}'>Trợ lý: ${esc(t.assistant_text||t.error)}</p>${trace?`<details><summary>Xem chi tiết các tool đã gọi</summary><pre>${esc(trace)}</pre></details>`:''}<small class='muted'>${esc(t.artifact_version||'')}</small></section>`);window.scrollTo(0,document.body.scrollHeight)}
form.onsubmit=async e=>{e.preventDefault();const data=Object.fromEntries(new FormData(form));form.message.value='';const r=await fetch('/chat',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(data)});show(await r.json())};
document.querySelector('#reset').onclick=async()=>{await fetch('/reset',{method:'POST'});turns.innerHTML=''};
</script></html>"""


def session_id(handler: BaseHTTPRequestHandler) -> tuple[str, bool]:
    cookie = SimpleCookie(handler.headers.get("Cookie"))
    current = cookie.get("research_agent_session")
    if current and current.value in SESSIONS:
        return current.value, False
    value = secrets.token_urlsafe(18)
    SESSIONS[value] = {"history": [], "turns": [], "transcript_path": None}
    return value, True


def save_transcript(path: Path, artifact: Any, provider: str, model: str | None, turns: list[dict[str, Any]]) -> None:
    write_transcript(path, {"transcript_id": path.stem, **artifact_version_dict(artifact), "provider": provider,
        "model": model, "system_prompt": str(ARTIFACTS_DIR / "system_prompt.md"), "tools": str(ARTIFACTS_DIR / "tools.yaml"),
        "created_at": now_iso(), "turns": turns})


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, *_: Any) -> None:
        return

    def respond(self, status: HTTPStatus, payload: str, content_type: str, sid: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if sid:
            self.send_header("Set-Cookie", f"research_agent_session={sid}; HttpOnly; SameSite=Lax; Path=/")
        self.end_headers()
        self.wfile.write(payload.encode("utf-8"))

    def do_GET(self) -> None:
        if self.path != "/":
            self.respond(HTTPStatus.NOT_FOUND, "Not found", "text/plain; charset=utf-8")
            return
        sid, new = session_id(self)
        self.respond(HTTPStatus.OK, html_page(), "text/html; charset=utf-8", sid if new else None)

    def do_POST(self) -> None:
        sid, new = session_id(self)
        if self.path == "/reset":
            SESSIONS[sid] = {"history": [], "turns": [], "transcript_path": None}
            self.respond(HTTPStatus.NO_CONTENT, "", "text/plain", sid if new else None)
            return
        if self.path != "/chat":
            self.respond(HTTPStatus.NOT_FOUND, "Not found", "text/plain; charset=utf-8", sid if new else None)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(size).decode("utf-8"))
            user = str(body.get("message") or "").strip()
            if not user:
                raise ValueError("Nội dung yêu cầu không được để trống.")
            version = str(body.get("version") or "v3")
            if version not in {"v0", "v1", "v2", "v3"}:
                raise ValueError("Phiên bản chỉ có thể là v0, v1, v2 hoặc v3.")
            provider_name = str(body.get("provider") or "openrouter")
            model = str(body.get("model") or "").strip() or None
            system_prompt = (ARTIFACTS_DIR / "system_prompt.md").read_text(encoding="utf-8")
            declarations = load_tool_declarations(ARTIFACTS_DIR / "tools.yaml")
            artifact = build_artifact_version(version, ARTIFACTS_DIR / "system_prompt.md", ARTIFACTS_DIR / "tools.yaml")
            state = SESSIONS[sid]
            record: dict[str, Any] = {"started_at": now_iso(), "user": user, "rounds": [], "tool_events": []}
            result = run_model_tool_loop(provider=make_provider(provider_name), messages=[{"role": "system", "content": system_prompt}, *trim_history(state["history"], 5), {"role": "user", "content": user}], tools=to_openai_tools(declarations), model=model, max_tool_rounds=4)
            record.update(result)
            state["history"] += [{"role": "user", "content": user}, {"role": "assistant", "content": result["assistant_text"]}]
            record["artifact_version"] = artifact.artifact_version
        except Exception as exc:
            record = {
                "user": locals().get("user", ""),
                "error": "Không thể xử lý yêu cầu. Hãy kiểm tra nhà cung cấp, API key trong .env và kết nối mạng rồi thử lại.",
                "error_detail": f"{type(exc).__name__}: {exc}",
                "rounds": [],
                "artifact_version": "",
            }
            artifact = build_artifact_version("v3", ARTIFACTS_DIR / "system_prompt.md", ARTIFACTS_DIR / "tools.yaml")
            provider_name, model = "unknown", None
        record["ended_at"] = now_iso()
        state = SESSIONS[sid]
        state["turns"].append(record)
        if state["transcript_path"] is None:
            stamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
            state["transcript_path"] = ROOT / "transcripts" / f"{safe_slug(artifact.version)}_{safe_slug(provider_name)}_{stamp}.transcript.json"
        save_transcript(state["transcript_path"], artifact, provider_name, model, state["turns"])
        self.respond(HTTPStatus.OK, json.dumps(record, ensure_ascii=False), "application/json; charset=utf-8", sid if new else None)


if __name__ == "__main__":
    print(f"Giao diện Trợ lý nghiên cứu: http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), AppHandler).serve_forever()
