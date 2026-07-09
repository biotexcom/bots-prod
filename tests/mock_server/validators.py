"""Mock-server input validators (Phase S8).

Each validator is a pure function — returns `ValidationError | None`.
The route layer (`tests/mock_server/server.py::_route_method`) reads the
return value and constructs the 400 response. This shape exists per
`error-handling-patterns` SKILL §"Exception type is the error code" —
validation-as-parsing returns errors; transport-layer translation does the
raising (aiogram's session converts 400 → `TelegramBadRequest`).

Catches the false-green class of bugs PM-S8-1 / PM-S8-2 explicitly mitigate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, Final

_MAX_CALLBACK_DATA_BYTES: Final = 64
_MAX_TEXT_CHARS: Final = 4096
_MAX_CAPTION_CHARS: Final = 1024

# Telegram HTML allowlist per
# https://core.telegram.org/bots/api#html-style. Does NOT include `tg-spoiler`
# alias `<span class="tg-spoiler">` — only the bare `<tg-spoiler>` tag form.
_ALLOWED_TAGS: Final[frozenset[str]] = frozenset(
    {
        "b",
        "strong",
        "i",
        "em",
        "u",
        "ins",
        "s",
        "strike",
        "del",
        "code",
        "pre",
        "a",
        "tg-emoji",
        "tg-spoiler",
        "blockquote",
    }
)
_KNOWN_ENTITIES: Final[frozenset[str]] = frozenset({"lt", "gt", "amp", "quot"})
_NUMERIC_CHARREF = re.compile(r"^x?[0-9a-fA-F]+$")


@dataclass(frozen=True, slots=True)
class ValidationError:
    error_code: int
    description: str


def validate_callback_data_size(
    reply_markup: dict[str, Any] | None,
) -> ValidationError | None:
    """Reject any inline-keyboard button whose callback_data > 64 UTF-8 bytes."""
    if reply_markup is None:
        return None
    rows = reply_markup.get("inline_keyboard")
    if not rows:
        return None
    for row in rows:
        for button in row:
            cb = button.get("callback_data")
            if cb is None:
                continue
            if len(cb.encode("utf-8")) > _MAX_CALLBACK_DATA_BYTES:
                return ValidationError(
                    error_code=400,
                    description="Bad Request: BUTTON_DATA_INVALID",
                )
    return None


def validate_message_thread_id(raw: Any) -> ValidationError | None:
    """Reject `message_thread_id=1` — the General-topic myth.

    Telegram's General topic has no addressable thread id; a General send must
    OMIT the field (pass None). The real Bot API rejects an explicit `1` with
    «message thread not found». The mock must mirror this or it false-greens a
    thread=1 send (finding F-2A-1) — the exact bug that let a wrong-semantics
    board post pass. Anything but 1 (real topic ids 2+, or None) passes.
    """
    if raw is None:
        return None
    try:
        thread_id = int(raw)
    except (TypeError, ValueError):
        return None
    if thread_id == 1:
        return ValidationError(
            error_code=400,
            description="Bad Request: message thread not found",
        )
    return None


def validate_text_length(text: str | None) -> ValidationError | None:
    """Reject text longer than 4096 chars (Telegram message text limit)."""
    if text is not None and len(text) > _MAX_TEXT_CHARS:
        return ValidationError(
            error_code=400,
            description="Bad Request: MESSAGE_TOO_LONG",
        )
    return None


def validate_caption_length(caption: str | None) -> ValidationError | None:
    """Reject caption longer than 1024 chars (Telegram media caption limit)."""
    if caption is not None and len(caption) > _MAX_CAPTION_CHARS:
        return ValidationError(
            error_code=400,
            description="Bad Request: MEDIA_CAPTION_TOO_LONG",
        )
    return None


class _HTMLValidator(HTMLParser):
    """Minimal HTML allowlist validator that mirrors Telegram's parser.

    Errors that real Telegram raises but `html.parser` tolerates:
    - bare `&` outside an entity reference;
    - unclosed tags;
    - unknown tag names.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.error: str | None = None
        self._stack: list[str] = []

    # short-circuit further parsing once we've recorded the first error.
    def _record(self, msg: str) -> None:
        if self.error is None:
            self.error = msg

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs  # tag-name allowlist is sufficient; Telegram doesn't restrict attrs
        if tag not in _ALLOWED_TAGS:
            self._record(f"unknown tag: {tag}")
            return
        self._stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if not self._stack or self._stack[-1] != tag:
            self._record(f"unmatched close tag: {tag}")
            return
        self._stack.pop()

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        # Self-closing tags like <br/> — Telegram's HTML mode allows none of them.
        if tag not in _ALLOWED_TAGS:
            self._record(f"unknown self-closing tag: {tag}")

    def handle_entityref(self, name: str) -> None:
        if name not in _KNOWN_ENTITIES:
            self._record(f"unknown entity: &{name};")

    def handle_charref(self, name: str) -> None:
        if not _NUMERIC_CHARREF.match(name):
            self._record(f"bad numeric entity: &#{name};")

    def handle_data(self, data: str) -> None:
        # html.parser tolerates bare `&` — Telegram does NOT.
        # An entity reference would have been handled by handle_entityref/charref;
        # anything left in `data` containing `&` is a bare ampersand.
        if "&" in data:
            self._record("bare ampersand outside entity")


def validate_html_parse_mode(text: str | None) -> ValidationError | None:
    """Reject text that real Telegram would refuse with `can't parse entities`."""
    if text is None or text == "":
        return None
    parser = _HTMLValidator()
    parser.feed(text)
    parser.close()
    if parser.error is None and parser._stack:
        parser.error = f"unclosed tag: {parser._stack[-1]}"
    if parser.error is not None:
        return ValidationError(
            error_code=400,
            description="Bad Request: can't parse entities",
        )
    return None
