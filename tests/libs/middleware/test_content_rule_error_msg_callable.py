"""Drift-lock: every `ContentRule(error_msg=…)` must pass a CALLABLE, not a str.

`ContentRule.error_msg` is typed `Callable[[], str]` and is invoked at SEND time
inside `ContentFilterMiddleware._block` (`msg_factory()`), so it can be resolved
per-request under the right `_lang_var`. Passing an already-CALLED template
(`ContentFilterTemplates.send_text()` with parens) hands the rule a plain `str`;
the middleware then tries to CALL that str → live prod `TypeError: 'str' object
is not callable`, and the manager sees no validation reply at all.

Source-grep across every project package for the anti-pattern
`error_msg=<dotted.name>()` — a method/attribute immediately invoked. The correct
form is the bare reference `error_msg=ContentFilterTemplates.send_text` (no
parens). Per testing.md §27/§29 a source-grep drift-lock is more robust than
bootstrapping every feature's registration (qa lives outside the call_bot /
potential auto_discover the existing live-container drift covers).
"""

from __future__ import annotations

import re
from pathlib import Path

# `error_msg=` followed by a dotted reference that is immediately CALLED `()`.
# Matches the bug `error_msg=ContentFilterTemplates.send_text()`; does NOT match
# the correct bare reference `error_msg=ContentFilterTemplates.send_text` nor a
# lambda `error_msg=lambda: ...`.
_CALLED_ERROR_MSG = re.compile(r"error_msg\s*=\s*[A-Za-z_][\w.]*\(\)")

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SOURCE_PACKAGES = ("call_bot", "potential", "ad_telegram", "qa", "libs", "webapp")


def _iter_source_files() -> list[Path]:
    files: list[Path] = []
    for pkg in _SOURCE_PACKAGES:
        pkg_dir = _REPO_ROOT / pkg
        if pkg_dir.is_dir():
            files.extend(pkg_dir.rglob("*.py"))
    return files


def test_no_content_rule_passes_a_called_error_msg() -> None:
    offenders: list[str] = []
    for path in _iter_source_files():
        for lineno, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if _CALLED_ERROR_MSG.search(line):
                rel = path.relative_to(_REPO_ROOT)
                offenders.append(f"{rel}:{lineno}: {line.strip()}")
    assert not offenders, (
        "ContentRule.error_msg must be a CALLABLE (bare method reference), not an "
        "already-called str — the middleware invokes it at send time. Offenders:\n"
        + "\n".join(offenders)
    )
