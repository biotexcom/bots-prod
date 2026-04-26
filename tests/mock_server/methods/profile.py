"""Stateful handlers for setMyName / setMyDescription / setMyShortDescription.

Replaces the no-op stubs in `server.py:_handle_set_my_*`. Stores the text
under `profile.<field>[language_code]`. Empty/missing `language_code` is
stored under the empty-string key (Telegram default-language convention).
"""

from __future__ import annotations

from typing import Any

from tests.mock_server.profile_state import BotProfile
from tests.mock_server.responses import make_true_response


def _lang(data: dict[str, Any]) -> str:
    """Empty/missing `language_code` → default key `""`."""
    return data.get("language_code") or ""


def handle_set_my_name(data: dict[str, Any], profile: BotProfile) -> dict[str, Any]:
    profile.name[_lang(data)] = data.get("name", "")
    return make_true_response()


def handle_set_my_description(
    data: dict[str, Any], profile: BotProfile
) -> dict[str, Any]:
    profile.description[_lang(data)] = data.get("description", "")
    return make_true_response()


def handle_set_my_short_description(
    data: dict[str, Any], profile: BotProfile
) -> dict[str, Any]:
    profile.short_description[_lang(data)] = data.get("short_description", "")
    return make_true_response()


def handle_get_my_name(data: dict[str, Any], profile: BotProfile) -> dict[str, Any]:
    return {"ok": True, "result": {"name": profile.name.get(_lang(data), "")}}


def handle_get_my_description(
    data: dict[str, Any], profile: BotProfile
) -> dict[str, Any]:
    return {
        "ok": True,
        "result": {"description": profile.description.get(_lang(data), "")},
    }


def handle_get_my_short_description(
    data: dict[str, Any], profile: BotProfile
) -> dict[str, Any]:
    return {
        "ok": True,
        "result": {
            "short_description": profile.short_description.get(_lang(data), "")
        },
    }
