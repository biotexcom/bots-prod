"""Drift-lock: render paths must not override _lang_var from call_state.lang.

Language is resolved per transport boundary (Telegram=LangMiddleware,
webapp=get_telegram_user). The ONLY legitimate site that derives language
from call_state is the Unitalk webhook renderer (no live language signal).
Any new `_lang_var.set(... call_state.lang ...)` outside that allowlist
reintroduces the uz->ru flip — fail loudly.
"""

from __future__ import annotations

import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

# Files swept for the forbidden override (the design's render layer).
_SCOPE = (
    "call_bot/services/tab_render_coordinator.py",
    "call_bot/features/trainee/handlers/card.py",
    "call_bot/api/routes/webapp/form.py",
    "call_bot/api/routes/webapp/contact.py",
)

# The ONE permitted site (legitimate webhook language boundary).
_ALLOWLIST = ("call_bot/services/webhook_card_renderer.py",)

# `_lang_var.set( ... call_state.lang ... )` on a single line.
_OVERRIDE = re.compile(r"_lang_var\.set\([^)]*call_state\.lang")


def test_render_layer_has_no_call_state_lang_override() -> None:
    offenders: list[str] = []
    for rel in _SCOPE:
        text = (_REPO_ROOT / rel).read_text(encoding="utf-8")
        if _OVERRIDE.search(text):
            offenders.append(rel)
    assert not offenders, (
        "Forbidden _lang_var.set(...call_state.lang...) found in: "
        f"{offenders}. Language must come from the transport boundary, not a "
        "stale per-contact value."
    )


def test_allowlisted_webhook_site_still_sets_from_call_state() -> None:
    # The webhook renderer is the one legitimate call_state.lang language
    # source — assert it stays, so we never silently lose the webhook's
    # only language signal.
    text = (_REPO_ROOT / _ALLOWLIST[0]).read_text(encoding="utf-8")
    assert _OVERRIDE.search(text), (
        "webhook_card_renderer must keep _lang_var.set(...call_state.lang...) "
        "— it is the webhook's only language source."
    )
