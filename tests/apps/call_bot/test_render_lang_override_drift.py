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

_REPO_ROOT = Path(__file__).resolve().parents[3]

# Files swept for the forbidden override (the design's render layer).
_SCOPE = (
    "apps/call_bot/services/tab_render_coordinator.py",
    "apps/call_bot/features/trainee/handlers/card.py",
    "apps/call_bot/api/routes/webapp/form.py",
    "apps/call_bot/api/routes/webapp/contact.py",
)

# The ONE permitted site (legitimate webhook language boundary).
_ALLOWLIST = ("apps/call_bot/services/webhook_card_renderer.py",)

# Direct override form. `[^)]*` spans newlines, so a multi-line set() call
# (`_lang_var.set(\n    data.call_state.lang\n)`) is matched too.
_OVERRIDE = re.compile(r"_lang_var\.set\([^)]*call_state\.lang")
# Any read of the token at all — catches the aliased bypass the direct regex
# misses (`lang = data.call_state.lang` then `_lang_var.set(lang)`).
_BARE_READ = re.compile(r"call_state\.lang")


def _strip_comments(text: str) -> str:
    """Drop ``#`` comments so an explanatory comment naming ``call_state.lang``
    in a scope file can't trip the bare-token scan (prose is not code)."""
    return "\n".join(line.split("#", 1)[0] for line in text.splitlines())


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


def test_render_layer_has_no_call_state_lang_read_at_all() -> None:
    # Stronger than the direct-override check: the render layer must not read
    # call_state.lang in ANY form, so the aliased two-statement bypass
    # (`lang = call_state.lang; _lang_var.set(lang)`) cannot slip through.
    offenders: list[str] = []
    for rel in _SCOPE:
        code = _strip_comments((_REPO_ROOT / rel).read_text(encoding="utf-8"))
        if _BARE_READ.search(code):
            offenders.append(rel)
    assert not offenders, (
        "Forbidden call_state.lang read found in the render layer: "
        f"{offenders}. Language comes from the transport boundary; do not derive "
        "it from a stale per-contact value, even via a local alias."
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
