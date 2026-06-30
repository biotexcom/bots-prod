from __future__ import annotations

import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "_apps_move_rewrite",
    Path(__file__).resolve().parents[2] / "scripts" / "_apps_move_rewrite.py",
)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)
rewrite_text = _MOD.rewrite_text


def test_from_dotted_import() -> None:
    assert (
        rewrite_text("call_bot", "from call_bot.services.x import Y")
        == "from apps.call_bot.services.x import Y"
    )


def test_from_package_import() -> None:
    assert (
        rewrite_text("call_bot", "from call_bot import errors")
        == "from apps.call_bot import errors"
    )


def test_import_dotted_with_alias() -> None:
    assert (
        rewrite_text("call_bot", "import call_bot.features as f")
        == "import apps.call_bot.features as f"
    )


def test_bare_import_becomes_from_apps() -> None:
    assert rewrite_text("qa", "import qa") == "from apps import qa"


def test_quoted_patch_target_rewritten() -> None:
    assert (
        rewrite_text("call_bot", 'patch("call_bot.services.foo.bar")')
        == 'patch("apps.call_bot.services.foo.bar")'
    )


def test_sql_schema_not_touched() -> None:
    assert (
        rewrite_text("call_bot", "SELECT 1 FROM call_bot.contacts")
        == "SELECT 1 FROM call_bot.contacts"
    )


def test_quoted_sql_identifier_not_touched() -> None:
    assert rewrite_text("call_bot", '"call_bot.contacts"') == '"call_bot.contacts"'


def test_xdist_group_not_touched() -> None:
    src = 'pytestmark = pytest.mark.xdist_group("call_bot_db")'
    assert rewrite_text("call_bot", src) == src


def test_boundary_regex_literal_not_touched() -> None:
    # The _FORBIDDEN alternation `(call_bot|...)` has no dot/quote-adjacency,
    # so the mechanical tool leaves it for the manual Task-8 edit.
    src = r'_F = re.compile(r"^\s*(from|import)\s+(call_bot|potential)\b")'
    assert rewrite_text("call_bot", src) == src
