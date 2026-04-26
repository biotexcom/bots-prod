"""Stateless handler for sendChatAction (Phase S8 Task 1.2).

Returns 200 ok no-op. Tracker captures the request for assertions.
"""

from __future__ import annotations

from typing import Any

from tests.mock_server.responses import make_true_response


def handle_send_chat_action(data: dict[str, Any]) -> dict[str, Any]:
    del data  # state-less; tracker records via _route_method
    return make_true_response()
