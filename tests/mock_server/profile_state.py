"""Bot profile state for the mock server (Phase S8 Task 1.2).

Replaces the no-op `_handle_set_my_*` stubs in `server.py`. Stores
`(language_code, text)` per language so tests can assert RU + UZ + default
all set independently. Per Bot API: empty/missing `language_code` =
default text.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class BotProfile:
    """Per-language storage for setMyName / setMyDescription / setMyShortDescription."""

    name: dict[str, str] = field(default_factory=dict)
    description: dict[str, str] = field(default_factory=dict)
    short_description: dict[str, str] = field(default_factory=dict)

    def reset(self) -> None:
        self.name.clear()
        self.description.clear()
        self.short_description.clear()
