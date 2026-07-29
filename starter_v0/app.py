from __future__ import annotations

import html
import hmac
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

from chat import now_iso, run_model_tool_loop, safe_slug, trim_history, write_transcript
from env_loader import load_lab_env
from providers import make_provider
from tools import load_tool_declarations, to_openai_tools
from versioning import artifact_version_dict, build_artifact_version


ROOT = Path(__file__).parent
ARTIFACTS_DIR = ROOT / "artifacts"
RUNS_DIR = ROOT / "runs"
TRANSCRIPTS_DIR = ROOT / "transcripts"
SYSTEM_PROMPT_PATH = ARTIFACTS_DIR / "system_prompt.md"
TOOLS_PATH = ARTIFACTS_DIR / "tools.yaml"
DEFAULT_VERSION = "v3"

load_lab_env(ROOT)


def env_flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_positive_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, str(default))))
    except ValueError:
        return default


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://api.fontshare.com/v2/css?f[]=cabinet-grotesk@400,500,700,800&display=swap');

        :root {
            --ink: #101820;
            --muted: #60707c;
            --paper: #f4f1e8;
            --panel: rgba(255, 255, 255, 0.82);
            --lime: #c7ff48;
            --orange: #ff6b3d;
            --blue: #3f64ff;
            --line: rgba(16, 24, 32, 0.14);
        }

        html, body, [class*="css"] {
            font-family: "Cabinet Grotesk", "Segoe UI", sans-serif;
        }

        .stApp {
            color: var(--ink);
            background:
                radial-gradient(circle at 12% 5%, rgba(199, 255, 72, 0.34), transparent 26rem),
                radial-gradient(circle at 92% 18%, rgba(63, 100, 255, 0.16), transparent 28rem),
                linear-gradient(180deg, #f8f6ef 0%, #eee9dd 100%);
        }

        .block-container {
            max-width: 1500px;
            padding-top: 1.4rem;
            padding-bottom: 7rem;
        }

        [data-testid="stSidebar"] {
            background: #101820;
            border-right: 1px solid rgba(255,255,255,0.08);
        }

        [data-testid="stSidebar"] * {
            color: #f7f3e8;
        }

        [data-testid="stSidebar"] .stButton button {
            width: 100%;
            background: var(--lime);
            color: #101820;
            border: 0;
            font-weight: 800;
        }

        .topline {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            padding: 0.7rem 1rem;
            border: 1px solid var(--line);
            border-radius: 999px;
            background: rgba(255,255,255,0.68);
            backdrop-filter: blur(18px);
            box-shadow: 0 12px 40px rgba(16,24,32,0.06);
        }

        .wordmark {
            font-weight: 800;
            letter-spacing: -0.03em;
        }

        .topline-meta {
            color: var(--muted);
            font-size: 0.78rem;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }

        .hero {
            position: relative;
            overflow: hidden;
            padding: clamp(5rem, 10vw, 9rem) 1rem clamp(4rem, 8vw, 7rem);
            text-align: center;
        }

        .hero h1 {
            position: relative;
            z-index: 2;
            max-width: 1180px;
            margin: 0 auto;
            font-size: clamp(3.2rem, 7vw, 7.4rem);
            line-height: 0.88;
            letter-spacing: -0.075em;
            font-weight: 800;
        }

        .hero h1 span {
            color: var(--blue);
        }

        .hero p {
            max-width: 760px;
            margin: 2rem auto 0;
            color: var(--muted);
            font-size: clamp(1rem, 1.6vw, 1.35rem);
            line-height: 1.55;
        }

        .hero-orbit {
            position: absolute;
            left: 50%;
            top: 49%;
            width: min(72vw, 880px);
            height: 190px;
            transform: translate(-50%, -50%) rotate(-6deg);
            border: 1px solid rgba(63,100,255,0.24);
            border-radius: 50%;
            box-shadow: inset 0 0 80px rgba(199,255,72,0.14);
            animation: breathe 6s ease-in-out infinite;
        }

        @keyframes breathe {
            0%, 100% { transform: translate(-50%, -50%) rotate(-6deg) scale(0.96); opacity: 0.55; }
            50% { transform: translate(-50%, -50%) rotate(-2deg) scale(1.04); opacity: 1; }
        }

        .marquee-shell {
            overflow: hidden;
            margin: 0 0 3rem;
            border-block: 1px solid var(--line);
            padding: 0.78rem 0;
        }

        .marquee-track {
            display: flex;
            width: max-content;
            gap: 3rem;
            color: var(--muted);
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            animation: marquee 22s linear infinite;
        }

        @keyframes marquee {
            from { transform: translateX(0); }
            to { transform: translateX(-50%); }
        }

        .metric-card {
            min-height: 150px;
            padding: 1.25rem;
            border: 1px solid var(--line);
            border-radius: 22px;
            background: var(--panel);
            box-shadow: 0 18px 55px rgba(16,24,32,0.06);
        }

        .metric-card .label {
            color: var(--muted);
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.1em;
            text-transform: uppercase;
        }

        .metric-card .value {
            margin-top: 0.8rem;
            font-size: clamp(1.55rem, 3vw, 2.8rem);
            line-height: 1;
            letter-spacing: -0.045em;
            font-weight: 800;
            overflow-wrap: anywhere;
        }

        .metric-card.accent {
            color: #11170c;
            background: var(--lime);
        }

        .request-box, .response-box {
            min-height: 180px;
            padding: 1.3rem 1.4rem;
            border-radius: 22px;
            border: 1px solid var(--line);
        }

        .request-box {
            background: #101820;
            color: #f7f3e8;
        }

        .response-box {
            background: rgba(255,255,255,0.82);
        }

        .box-kicker {
            margin-bottom: 0.9rem;
            color: #9ca8b0;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
        }

        .response-box .box-kicker {
            color: var(--muted);
        }

        .status-chip {
            display: inline-block;
            padding: 0.28rem 0.55rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }

        .status-ok { background: rgba(199,255,72,0.48); color: #263409; }
        .status-error { background: rgba(255,107,61,0.18); color: #9c2d0b; }
        .status-wait { background: rgba(63,100,255,0.14); color: #2442a6; }

        div[data-testid="stExpander"] {
            border: 1px solid var(--line);
            border-radius: 18px;
            background: rgba(255,255,255,0.68);
            overflow: hidden;
        }

        div[data-testid="stForm"] {
            padding: 1.25rem;
            border: 1px solid var(--line);
            border-radius: 22px;
            background: rgba(255,255,255,0.72);
        }

        .showdown-title {
            max-width: 1000px;
            margin: 5rem 0 1.5rem;
            font-size: clamp(2.3rem, 5vw, 5rem);
            line-height: 0.95;
            letter-spacing: -0.06em;
            font-weight: 800;
        }

        .sticky-note {
            position: sticky;
            top: 1rem;
            padding: 1rem 1.2rem;
            border-left: 4px solid var(--orange);
            background: rgba(255,255,255,0.72);
        }

        .footer-cta {
            margin-top: 8rem;
            padding: clamp(2rem, 7vw, 6rem);
            border-radius: 32px;
            color: white;
            background: #101820;
        }

        .footer-cta h2 {
            max-width: 1000px;
            margin: 0;
            font-size: clamp(2.2rem, 5vw, 5.4rem);
            line-height: 0.94;
            letter-spacing: -0.06em;
        }

        .footer-cta p {
            color: #aeb8bf;
            font-size: 1rem;
        }

        .stTabs [data-baseweb="tab-list"] {
            gap: 0.35rem;
            padding: 0.35rem;
            border-radius: 999px;
            background: rgba(255,255,255,0.7);
        }

        .stTabs [data-baseweb="tab"] {
            border-radius: 999px;
            padding-inline: 1.2rem;
        }

        @media (max-width: 720px) {
            .topline-meta { display: none; }
            .hero { padding-top: 4rem; }
            .hero h1 { font-size: clamp(3rem, 17vw, 5rem); }
            .hero-orbit { width: 110vw; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


def status_class(status: str) -> str:
    if status in {"answered", "pass", "ok"}:
        return "status-ok"
    if status in {"waiting_for_user", "waiting"}:
        return "status-wait"
    return "status-error"


def render_status(status: str) -> None:
    st.markdown(
        f'<span class="status-chip {status_class(status)}">{status.replace("_", " ")}</span>',
        unsafe_allow_html=True,
    )


def render_tool_event(event: dict[str, Any], index: int) -> None:
    result = event.get("result")
    is_error = isinstance(result, dict) and bool(result.get("error"))
    status = "error" if is_error else "ok"
    left, right = st.columns([1, 3])
    with left:
        st.markdown(f"**Tool {index}: `{event.get('tool', 'unknown')}`**")
        render_status(status)
    with right:
        st.caption("Arguments")
        st.code(json_text(event.get("args", {})), language="json")
        st.caption("Result" if not is_error else "Error")
        st.json(result, expanded=False)


def turn_tool_errors(turn: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    for event in turn.get("tool_events", []):
        result = event.get("result")
        if not isinstance(result, dict) or not result.get("error"):
            continue
        errors.append(
            {
                "tool": str(event.get("tool", "unknown")),
                "error": str(result.get("error")),
                "message": str(result.get("message", "Tool execution failed.")),
            }
        )
    return errors


def render_round_trace(rounds: list[dict[str, Any]]) -> None:
    if not rounds:
        st.info("No model rounds recorded yet.")
        return
    for round_data in rounds:
        calls = round_data.get("tool_calls", [])
        label = f"Round {round_data.get('round')} · {len(calls)} tool call(s)"
        with st.expander(label, expanded=round_data.get("round") == len(rounds)):
            if round_data.get("assistant_text"):
                st.caption("Assistant reasoning output")
                st.markdown(round_data["assistant_text"])
            events = round_data.get("tool_results", [])
            if not calls:
                st.caption("No tool selected. The model returned the final response.")
            for index, call in enumerate(calls, start=1):
                event = events[index - 1] if index <= len(events) else {
                    "tool": call.get("name"),
                    "args": call.get("args", {}),
                    "result": {"status": "not_executed"},
                }
                render_tool_event(event, index)


def current_artifact(version: str) -> Any:
    return build_artifact_version(version, SYSTEM_PROMPT_PATH, TOOLS_PATH)


def new_transcript(
    *,
    provider_name: str,
    model: str | None,
    version: str,
    history_window: int,
    max_tool_rounds: int,
) -> tuple[Path, dict[str, Any]]:
    artifact = current_artifact(version)
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    transcript_id = "_".join(["ui", safe_slug(version), safe_slug(provider_name), timestamp])
    path = TRANSCRIPTS_DIR / f"{transcript_id}.transcript.json"
    payload: dict[str, Any] = {
        "transcript_id": transcript_id,
        **artifact_version_dict(artifact),
        "surface": "streamlit",
        "provider": provider_name,
        "model": model,
        "system_prompt": str(SYSTEM_PROMPT_PATH),
        "tools": str(TOOLS_PATH),
        "history_window": history_window,
        "max_tool_rounds": max_tool_rounds,
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "turns": [],
    }
    write_transcript(path, payload)
    return path, payload


def ensure_live_state(
    *,
    provider_name: str,
    model: str | None,
    version: str,
    history_window: int,
    max_tool_rounds: int,
) -> None:
    config = (provider_name, model or "", version, history_window, max_tool_rounds)
    if st.session_state.get("live_config") == config:
        return
    st.session_state.live_config = config
    st.session_state.live_history = []
    st.session_state.live_turns = []
    st.session_state.live_transcript_path = None
    st.session_state.live_transcript = None


def reset_live_state() -> None:
    for key in (
        "live_config",
        "live_history",
        "live_turns",
        "live_transcript_path",
        "live_transcript",
    ):
        st.session_state.pop(key, None)


def execute_live_request(
    *,
    user_text: str,
    provider_name: str,
    model: str | None,
    version: str,
    history_window: int,
    max_tool_rounds: int,
) -> None:
    ensure_live_state(
        provider_name=provider_name,
        model=model,
        version=version,
        history_window=history_window,
        max_tool_rounds=max_tool_rounds,
    )
    system_prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
    tools = to_openai_tools(load_tool_declarations(TOOLS_PATH))
    provider = make_provider(provider_name)
    history = st.session_state.live_history
    if st.session_state.live_transcript is None:
        path, transcript = new_transcript(
            provider_name=provider_name,
            model=model,
            version=version,
            history_window=history_window,
            max_tool_rounds=max_tool_rounds,
        )
        st.session_state.live_transcript_path = str(path)
        st.session_state.live_transcript = transcript
    messages = [
        {"role": "system", "content": system_prompt},
        *trim_history(history, history_window),
        {"role": "user", "content": user_text},
    ]
    started_at = now_iso()
    try:
        result = run_model_tool_loop(
            provider=provider,
            messages=messages,
            tools=tools,
            model=model,
            max_tool_rounds=max_tool_rounds,
        )
        turn = {
            "turn_index": len(st.session_state.live_turns) + 1,
            "started_at": started_at,
            "ended_at": now_iso(),
            "user": user_text,
            **result,
        }
        assistant_text = result.get("assistant_text", "")
        history.extend(
            [
                {"role": "user", "content": user_text},
                {"role": "assistant", "content": assistant_text},
            ]
        )
    except Exception as exc:
        turn = {
            "turn_index": len(st.session_state.live_turns) + 1,
            "started_at": started_at,
            "ended_at": now_iso(),
            "user": user_text,
            "status": "provider_error",
            "assistant_text": "",
            "rounds": [],
            "tool_events": [],
            "error": f"{type(exc).__name__}: {exc}",
        }
    st.session_state.live_turns.append(turn)
    st.session_state.live_transcript["turns"].append(turn)
    write_transcript(
        Path(st.session_state.live_transcript_path),
        st.session_state.live_transcript,
    )


def load_runs() -> list[tuple[Path, dict[str, Any]]]:
    payloads: list[tuple[Path, dict[str, Any]]] = []
    for path in RUNS_DIR.glob("*.json"):
        try:
            payloads.append((path, read_json(path)))
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(payloads, key=lambda item: item[0].stat().st_mtime, reverse=True)


def load_transcripts() -> list[tuple[Path, dict[str, Any]]]:
    payloads: list[tuple[Path, dict[str, Any]]] = []
    for path in TRANSCRIPTS_DIR.glob("*.transcript.json"):
        try:
            payloads.append((path, read_json(path)))
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(payloads, key=lambda item: item[0].stat().st_mtime, reverse=True)


def latest_base_runs(
    runs: list[tuple[Path, dict[str, Any]]],
    provider_name: str,
) -> dict[str, tuple[Path, dict[str, Any]]]:
    latest: dict[str, tuple[Path, dict[str, Any]]] = {}
    for path, payload in runs:
        if payload.get("suite") != "base" or payload.get("provider") != provider_name:
            continue
        version = str(payload.get("version", ""))
        latest.setdefault(version, (path, payload))
    return latest


def version_sort_key(value: str) -> tuple[int, str]:
    if value.startswith("v") and value[1:].isdigit():
        return int(value[1:]), value
    return 10_000, value


def result_for_case(payload: dict[str, Any], case_id: str) -> dict[str, Any] | None:
    return next((item for item in payload.get("results", []) if item.get("id") == case_id), None)


def render_live_console(
    *,
    provider_name: str,
    model: str | None,
    version: str,
    history_window: int,
    max_tool_rounds: int,
    live_access: bool,
    live_access_message: str,
    request_limit: int,
) -> None:
    ensure_live_state(
        provider_name=provider_name,
        model=model,
        version=version,
        history_window=history_window,
        max_tool_rounds=max_tool_rounds,
    )
    artifact = current_artifact(version)
    st.markdown('<div class="showdown-title">Send a request. Inspect every decision.</div>', unsafe_allow_html=True)

    artifact_col, transcript_col, state_col = st.columns([2, 2, 1])
    with artifact_col:
        st.markdown(
            f'<div class="metric-card accent"><div class="label">Artifact version</div>'
            f'<div class="value">{artifact.artifact_version}</div></div>',
            unsafe_allow_html=True,
        )
    with transcript_col:
        transcript_name = (
            Path(st.session_state.live_transcript_path).name
            if st.session_state.live_transcript_path
            else "Created on first request"
        )
        st.markdown(
            f'<div class="metric-card"><div class="label">Live transcript</div>'
            f'<div class="value">{transcript_name}</div></div>',
            unsafe_allow_html=True,
        )
    with state_col:
        st.markdown(
            f'<div class="metric-card"><div class="label">Turns</div>'
            f'<div class="value">{len(st.session_state.live_turns)}</div></div>',
            unsafe_allow_html=True,
        )

    with st.form("live_request_form", clear_on_submit=True):
        user_text = st.text_area(
            "Request",
            placeholder="Ask for research, audit a citation, or test a confirmation boundary...",
            height=120,
        )
        request_limit_reached = len(st.session_state.live_turns) >= request_limit
        submitted = st.form_submit_button(
            "Run traced request",
            width="stretch",
            disabled=not live_access or request_limit_reached,
        )
    st.caption(
        "External action capability: `send` posts to a configured Telegram channel only. "
        "Twitter/X publishing is not implemented in this project."
    )
    if not live_access:
        st.info(live_access_message)
    elif request_limit_reached:
        st.warning(
            f"This UI session reached its {request_limit}-request safety limit. "
            "Start a new trace session only if another live request is necessary."
        )
    if submitted:
        if not user_text.strip():
            st.warning("Enter a request before running the trace.")
        else:
            with st.spinner("Running the shared agent loop..."):
                execute_live_request(
                    user_text=user_text.strip(),
                    provider_name=provider_name,
                    model=model,
                    version=version,
                    history_window=history_window,
                    max_tool_rounds=max_tool_rounds,
                )

    turns = st.session_state.live_turns
    if not turns:
        st.info("No request has been sent in this UI session. The archive tabs remain fully usable without an API call.")
        return

    selected_turn_number = st.selectbox(
        "Inspect live turn",
        options=[turn["turn_index"] for turn in reversed(turns)],
    )
    turn = next(item for item in turns if item["turn_index"] == selected_turn_number)
    request_col, response_col = st.columns(2)
    with request_col:
        st.markdown(
            f'<div class="request-box"><div class="box-kicker">Request · turn {turn["turn_index"]}</div>'
            f'{html.escape(turn.get("user", ""))}</div>',
            unsafe_allow_html=True,
        )
    with response_col:
        with st.container(border=True):
            st.markdown('<div class="box-kicker">Final response</div>', unsafe_allow_html=True)
            tool_errors = turn_tool_errors(turn)
            for error in tool_errors:
                st.error(
                    f"Tool `{error['tool']}` failed: {error['message']} "
                    f"({error['error']})"
                )
            if turn.get("assistant_text"):
                st.markdown(turn["assistant_text"])
            elif turn.get("error"):
                st.error(turn["error"])
            render_status("tool_error" if tool_errors else turn.get("status", "unknown"))

    st.subheader("Round trace")
    render_round_trace(turn.get("rounds", []))
    with st.expander("Transcript record and artifact identity"):
        st.code(st.session_state.live_transcript_path)
        st.json(
            {
                **artifact_version_dict(artifact),
                "provider": provider_name,
                "model": model or "provider default",
                "turn_index": turn["turn_index"],
            }
        )


def render_showdown(runs: list[tuple[Path, dict[str, Any]]], provider_name: str) -> None:
    st.markdown('<div class="showdown-title">One scenario. Four artifacts. Visible progress.</div>', unsafe_allow_html=True)
    latest = latest_base_runs(runs, provider_name)
    versions = sorted(latest, key=version_sort_key)
    if not versions:
        st.warning(f"No base run JSON found for provider `{provider_name}`.")
        return

    rows: list[dict[str, Any]] = []
    for version in versions:
        path, payload = latest[version]
        summary = payload.get("summary", {})
        rows.append(
            {
                "version": version,
                "case_accuracy": summary.get("case_accuracy"),
                "tool_routing": summary.get("tool_routing_accuracy"),
                "argument_accuracy": summary.get("argument_accuracy"),
                "multiturn": summary.get("multiturn_accuracy"),
                "provider_errors": summary.get("provider_error_cases"),
                "artifact_version": payload.get("artifact_version"),
                "run_file": path.name,
            }
        )

    st.dataframe(rows, width="stretch", hide_index=True)
    chart_data = {
        row["version"]: {
            "case_accuracy": row["case_accuracy"],
            "tool_routing": row["tool_routing"],
            "argument_accuracy": row["argument_accuracy"],
        }
        for row in rows
    }
    st.line_chart(chart_data)

    case_sets = [
        {item.get("id") for item in latest[version][1].get("results", [])}
        for version in versions
    ]
    shared_cases = sorted(set.intersection(*case_sets)) if case_sets else []
    if not shared_cases:
        st.info("These runs do not share a scenario ID.")
        return
    case_id = st.selectbox("Same scenario across versions", shared_cases)
    version_columns = st.columns(len(versions))
    for column, version in zip(version_columns, versions):
        path, payload = latest[version]
        case = result_for_case(payload, case_id)
        if case is None:
            continue
        result = case.get("result", {})
        with column:
            with st.container(border=True):
                st.caption(version.upper())
                st.markdown(f"### {'PASS' if result.get('passed') else 'FAIL'}")
                render_status("pass" if result.get("passed") else "error")
                st.caption(payload.get("artifact_version", ""))
                st.markdown("**Actual tool calls**")
                st.code(json_text(result.get("actual_tool_calls", [])), language="json")
                if result.get("failures"):
                    st.markdown("**Evidence**")
                    for failure in result["failures"]:
                        st.error(failure)
                st.caption(path.name)


def render_run_archive(path: Path, payload: dict[str, Any]) -> None:
    summary = payload.get("summary", {})
    cols = st.columns(4)
    metrics = [
        ("Case accuracy", summary.get("case_accuracy", "n/a")),
        ("Routing", summary.get("tool_routing_accuracy", "n/a")),
        ("Arguments", summary.get("argument_accuracy", "n/a")),
        ("Provider errors", summary.get("provider_error_cases", "n/a")),
    ]
    for column, (label, value) in zip(cols, metrics):
        with column:
            st.metric(label, value)
    st.json(
        {
            "run_file": path.name,
            "artifact_version": payload.get("artifact_version"),
            "prompt_hash": payload.get("prompt_hash"),
            "tools_hash": payload.get("tools_hash"),
            "provider": payload.get("provider"),
            "model": payload.get("model"),
            "suite": payload.get("suite"),
            "generated_at": payload.get("generated_at"),
        },
        expanded=False,
    )
    results = payload.get("results", [])
    if results:
        selected_id = st.selectbox("Inspect request/case", [item.get("id") for item in results])
        item = next(result for result in results if result.get("id") == selected_id)
        request_col, response_col = st.columns(2)
        with request_col:
            st.markdown("#### Request")
            st.json(item.get("input"))
            st.markdown("#### Expected")
            st.json(item.get("expect"))
        with response_col:
            st.markdown("#### Response")
            st.json(item.get("result"))
        with st.expander("Tool events and results", expanded=True):
            events = item.get("tool_results", [])
            if not events:
                st.caption("No tool event was executed for this case.")
            for index, event in enumerate(events, start=1):
                render_tool_event(event, index)


def render_transcript_archive(path: Path, payload: dict[str, Any]) -> None:
    st.json(
        {
            "transcript_file": path.name,
            "artifact_version": payload.get("artifact_version"),
            "prompt_hash": payload.get("prompt_hash"),
            "tools_hash": payload.get("tools_hash"),
            "provider": payload.get("provider"),
            "model": payload.get("model"),
            "created_at": payload.get("created_at"),
            "updated_at": payload.get("updated_at"),
        },
        expanded=False,
    )
    turns = payload.get("turns", [])
    if not turns:
        st.info("This transcript contains no completed turns.")
        return
    turn_number = st.selectbox("Inspect transcript turn", [turn.get("turn_index") for turn in turns])
    turn = next(item for item in turns if item.get("turn_index") == turn_number)
    request_col, response_col = st.columns(2)
    with request_col:
        st.markdown("#### Request")
        st.write(turn.get("user"))
    with response_col:
        st.markdown("#### Final response")
        st.write(turn.get("assistant_text") or turn.get("error"))
        render_status(turn.get("status", "unknown"))
    st.markdown("#### Round trace")
    render_round_trace(turn.get("rounds", []))


def render_evidence_archive(
    runs: list[tuple[Path, dict[str, Any]]],
    transcripts: list[tuple[Path, dict[str, Any]]],
) -> None:
    st.markdown('<div class="showdown-title">Evidence that survives the demo.</div>', unsafe_allow_html=True)
    source = st.radio("Evidence source", ["Run JSON", "Transcript"], horizontal=True)
    payloads = runs if source == "Run JSON" else transcripts
    if not payloads:
        st.warning(f"No {source.lower()} files found.")
        return
    names = [path.name for path, _ in payloads]
    selected_name = st.selectbox("Artifact file", names)
    path, payload = next(item for item in payloads if item[0].name == selected_name)
    st.download_button(
        "Download evidence JSON",
        data=path.read_bytes(),
        file_name=path.name,
        mime="application/json",
    )
    if source == "Run JSON":
        render_run_archive(path, payload)
    else:
        render_transcript_archive(path, payload)


def main() -> None:
    st.set_page_config(
        page_title="Research Agent Trace",
        page_icon=None,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_styles()

    artifact = current_artifact(DEFAULT_VERSION)
    st.markdown(
        f"""
        <div class="topline">
            <div class="wordmark">Research Agent / Trace</div>
            <div class="topline-meta">{artifact.artifact_version} · inspectable by design</div>
        </div>
        <section class="hero">
            <div class="hero-orbit"></div>
            <h1>Every answer leaves an <span>evidence trail.</span></h1>
            <p>Run the shared agent loop, inspect each tool decision, and replay the same scenario across prompt versions without hiding failures.</p>
        </section>
        <div class="marquee-shell">
            <div class="marquee-track">
                <span>request</span><span>response</span><span>tool args</span><span>tool result</span><span>artifact hash</span><span>version delta</span>
                <span>request</span><span>response</span><span>tool args</span><span>tool result</span><span>artifact hash</span><span>version delta</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.markdown("## Runtime")
        provider_name = st.selectbox(
            "Provider",
            ["openrouter", "openai", "anthropic", "gemini"],
            index=0,
        )
        model_input = st.text_input("Model override", value="", placeholder="Use provider default")
        model = model_input.strip() or None
        history_window = st.slider("History pairs", min_value=1, max_value=10, value=5)
        max_tool_rounds = st.slider("Max tool rounds", min_value=1, max_value=8, value=4)
        request_limit = env_positive_int("UI_MAX_REQUESTS_PER_SESSION", 10)
        read_only = env_flag("DEMO_READ_ONLY", False)
        expected_access_code = os.getenv("DEMO_ACCESS_CODE", "")
        supplied_access_code = ""
        if expected_access_code and not read_only:
            supplied_access_code = st.text_input(
                "Demo access code",
                type="password",
                help="Required for live API requests. The value is checked locally and never written to a transcript.",
            )
        if read_only:
            live_access = False
            live_access_message = "Public demo is in read-only mode. Run and transcript evidence remain available."
        elif expected_access_code and not hmac.compare_digest(
            supplied_access_code,
            expected_access_code,
        ):
            live_access = False
            live_access_message = "Enter the demo access code in the sidebar to enable live API requests."
        else:
            live_access = True
            live_access_message = ""
        st.markdown("---")
        st.caption("The UI reads API credentials from the local .env. It never renders credential values.")
        st.warning("A public tunnel is temporary. Do not enter sensitive data during a public demo.")
        if st.button("Start a new trace session"):
            reset_live_state()
            st.rerun()
        st.markdown("---")
        st.caption(f"Prompt hash: {artifact.prompt_hash[:12]}")
        st.caption(f"Tools hash: {artifact.tools_hash[:12]}")
        st.caption(f"Live request limit: {request_limit} per session")

    runs = load_runs()
    transcripts = load_transcripts()
    live_tab, showdown_tab, archive_tab = st.tabs(
        ["Live Console", "Version Showdown", "Evidence Archive"]
    )
    with live_tab:
        render_live_console(
            provider_name=provider_name,
            model=model,
            version=DEFAULT_VERSION,
            history_window=history_window,
            max_tool_rounds=max_tool_rounds,
            live_access=live_access,
            live_access_message=live_access_message,
            request_limit=request_limit,
        )
    with showdown_tab:
        render_showdown(runs, provider_name)
    with archive_tab:
        render_evidence_archive(runs, transcripts)

    st.markdown(
        """
        <section class="footer-cta">
            <h2>Show the trace. Defend the version.</h2>
            <p>For a remote showdown, run Streamlit locally, open a temporary Cloudflare tunnel, verify it from another device, then close the tunnel immediately after the demo.</p>
        </section>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
