# Research Agent UI demo

The Streamlit UI is an inspectable trace surface, not only a chat screen. It
uses `run_model_tool_loop` from `chat.py` and exposes request, final response,
round-by-round tool events, artifact identity, version comparison, run JSON,
and transcript JSON.

## Local setup

From `starter_v0`:

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

Open `http://localhost:8501`.

The UI reads provider credentials from `.env`. It never displays credential
values. A live request is capped by `UI_MAX_REQUESTS_PER_SESSION` (default 10).

## Suggested showdown flow

1. Open **Version Showdown** and select `R12_confirm_before_send`.
2. Compare the actual tool call and failure evidence across v0–v3.
3. Open **Evidence Archive**, select the final group run, and show its
   `artifact_version`, hashes, `10/10` result, request, response, and tool event.
4. Select the final v3 transcript and show the normal research turn,
   missing-information follow-up, and Telegram confirmation boundary.
5. If a live API demo is necessary, return to **Live Console** and run one
   pre-approved, non-sensitive request.

## Temporary public demo

Prefer a read-only public tunnel. Existing run and transcript evidence remains
fully inspectable, while strangers cannot consume the provider key.

PowerShell:

```powershell
$env:DEMO_READ_ONLY="true"
streamlit run app.py
```

In another terminal:

```powershell
cloudflared tunnel --url http://localhost:8501
```

If the presenter must run live requests through the public UI, use a temporary
access code instead of read-only mode:

```powershell
$env:DEMO_READ_ONLY="false"
$env:DEMO_ACCESS_CODE="replace-with-a-temporary-code"
$env:UI_MAX_REQUESTS_PER_SESSION="5"
streamlit run app.py
```

Do not commit the access code or place it in screenshots, transcripts, prompts,
or shared logs.

## Verification and shutdown

- Open the generated `trycloudflare.com` URL from another browser or device.
- Check all three UI tabs and download one evidence JSON.
- Never enter sensitive data into a public demo.
- The tunnel URL is temporary and only works while the process is running.
- Stop both Streamlit and `cloudflared` with `Ctrl+C` immediately after the
  demo.
- Clear temporary environment variables before the next shell session if
  needed:

```powershell
Remove-Item Env:DEMO_READ_ONLY -ErrorAction SilentlyContinue
Remove-Item Env:DEMO_ACCESS_CODE -ErrorAction SilentlyContinue
Remove-Item Env:UI_MAX_REQUESTS_PER_SESSION -ErrorAction SilentlyContinue
```
