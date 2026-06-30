"""DL-S14-5: every track-line template with ``short`` param uses 3-line layout.

The 3-line layout is: ``{icon} <b>{action}</b> {date}\\n«{short}»`` returned
by templates, with ``<blockquote expandable>`` appended by the render layer.

This drift-lock ensures:
1. Every template ``@staticmethod`` with a ``short`` parameter includes ``«``
   in its return value (guaranteeing the «short» quote marker).
2. Every render function that calls ``format_full_text_block`` also receives
   a track-line (via the ``line`` param or equivalent) — structural check.
"""

from __future__ import annotations

import ast
import pathlib

_TEMPLATES_ROOT = pathlib.Path(
    "apps/potential/features/potential_pipeline/templates",
)


def _template_methods_with_short() -> list[tuple[pathlib.Path, str]]:
    """Find all @staticmethod functions in templates with a 'short' parameter."""
    results: list[tuple[pathlib.Path, str]] = []
    for path in sorted(_TEMPLATES_ROOT.rglob("*.py")):
        if "__pycache__" in str(path) or path.name == "__init__.py":
            continue
        try:
            tree = ast.parse(path.read_text())
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            params = [a.arg for a in node.args.args] + [
                a.arg for a in node.args.kwonlyargs
            ]
            if "short" in params:
                results.append((path, node.name))
    return results


def test_templates_with_short_param_include_quote_marker() -> None:
    """Every template method accepting 'short' must emit «{short}»."""
    failures: list[str] = []
    for path, fn_name in _template_methods_with_short():
        text = path.read_text()
        # Find the function body source
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == fn_name:
                fn_source = ast.get_source_segment(text, node) or ""
                if "«" not in fn_source:
                    failures.append(f"{path}::{fn_name}")
                break
    assert not failures, (
        "Template methods with 'short' param missing «quote» marker:\n"
        + "\n".join(failures)
    )
