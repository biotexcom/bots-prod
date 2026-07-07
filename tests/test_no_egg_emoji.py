"""Owner 2026-07-06: 👶 replaces 🥚 EVERYWHERE (one visual language).

Drift-lock — a source-grep over apps/ + libs/ `.py` so a re-introduced egg
badge fails CI. Scope is code only; other phases' design DOCS are owner-governed.
"""

from pathlib import Path


def test_no_egg_emoji_in_code() -> None:
    offenders = [
        f"{p}:{n}"
        for root in ("apps", "libs")
        for p in Path(root).rglob("*.py")
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1)
        if "\U0001f95a" in line  # 🥚
    ]
    assert offenders == [], "\n".join(offenders)
