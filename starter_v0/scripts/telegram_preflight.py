from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import requests


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from env_loader import load_lab_env


TIMEOUT = 20
UPDATE_FIELDS = (
    "message",
    "edited_message",
    "channel_post",
    "edited_channel_post",
)


def api_call(token: str, method: str) -> dict[str, Any]:
    response = requests.get(
        f"https://api.telegram.org/bot{token}/{method}",
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(payload.get("description") or f"Telegram {method} failed")
    return payload


def chats_from_updates(updates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chats: dict[str, dict[str, Any]] = {}
    for update in updates:
        for field in UPDATE_FIELDS:
            message = update.get(field)
            chat = message.get("chat") if isinstance(message, dict) else None
            if not isinstance(chat, dict) or chat.get("id") is None:
                continue
            chat_id = str(chat["id"])
            chats[chat_id] = {
                "id": chat["id"],
                "type": chat.get("type"),
                "username": chat.get("username"),
                "title": chat.get("title"),
                "first_name": chat.get("first_name"),
            }
    return list(chats.values())


def main() -> None:
    load_lab_env(ROOT)
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token or token == "...":
        raise SystemExit(
            "Missing TELEGRAM_BOT_TOKEN in starter_v0/.env. "
            "Create a fresh token in BotFather and save it without quotes."
        )

    try:
        identity = api_call(token, "getMe").get("result", {})
        print(f"Bot token valid for: @{identity.get('username', '<unknown>')}")

        updates = api_call(token, "getUpdates").get("result", [])
        chats = chats_from_updates(updates)
        if not chats:
            print(
                "No chat ID found. Open the bot in Telegram, press Start, "
                "send a new message, wait a few seconds, then run this script again."
            )
            return

        print("Available chat IDs:")
        for chat in chats:
            label = (
                chat.get("username")
                or chat.get("title")
                or chat.get("first_name")
                or "unnamed"
            )
            print(f"- id={chat['id']} type={chat.get('type')} name={label}")
        print("Copy the intended id into TELEGRAM_CHAT_ID in .env.")
    except requests.RequestException as exc:
        raise SystemExit(f"Telegram API request failed: {exc}") from exc
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(f"Telegram API response error: {exc}") from exc


if __name__ == "__main__":
    main()
