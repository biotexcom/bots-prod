"""Rule-promise guards (audit 2026-07-18 estate: top naked promises get teeth).

Each guard enforces an ABSOLUTE promise a rule makes. Pre-existing violations are
grandfathered in shrink-only allowlists (house ratchet pattern): the debt is visible,
can only shrink, and NEW violations go red. Production fixes for grandfathered items
are dev-cycle work, not harden work.
"""

from __future__ import annotations

import re

from tests.boundary_helpers import iter_repo_files

# --- timezone.md CRITICAL 4: NAIVE clock / inline zones are FORBIDDEN outside
# libs/core/timezone.py. Naive = `datetime.now()` with no tz, `date.today()`, inline
# `ZoneInfo(`. An AWARE `datetime.now(tz=...)` is legal (e.g. a UTC log timestamp).
_NAIVE_CLOCK = re.compile(r"datetime\.now\(\s*\)|date\.today\(\)|ZoneInfo\(")
_NAIVE_ALLOWLIST: frozenset[str] = frozenset()


def _rel(path: object) -> str:
    return str(path).split("/clinic-bot/", 1)[-1]


def test_no_naive_clock_outside_timezone_module() -> None:
    offenders = [
        _rel(p)
        for under in ("apps", "libs")
        for p in iter_repo_files(suffix=".py", under=under)
        if _rel(p) != "libs/core/timezone.py"
        and _rel(p) not in _NAIVE_ALLOWLIST
        and _NAIVE_CLOCK.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == [], (
        "naive clock / inline ZoneInfo outside libs/core/timezone.py "
        "(timezone.md CRITICAL 4):\n" + "\n".join(offenders)
    )


# --- dependency-injection.md HIGH 5: never container.get() in business code.
# Composition BOUNDARIES are legal by their own rules and excluded here:
# providers/ (DI §6) · mcp_*tools (the MCP ctx pattern) · feature __init__ setup()
# startup resolution (main.md 5a) · api routes (DI §12 request.state) · middleware
# (middleware.md §8). Business code = handlers / services / render / flows.
_CONTAINER_GET_EXCLUDED = re.compile(
    r"/providers/|/mcp_\w*tools|/__init__\.py$|/api/|/middleware/"
)
# Pre-existing violations (audit 2026-07-18: "actively violated"). SHRINK-ONLY — a
# dev-cycle refactor removes entries; no NEW file may appear. Debt is frozen + visible.
_CONTAINER_GET_ALLOWLIST: frozenset[str] = frozenset(
    {
        "apps/doctor/features/dialog/handlers.py",
        "apps/lab/features/board/handlers.py",
        "apps/lab/features/dialog/handlers.py",
        "apps/potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py",
        "apps/potential/features/potential_pipeline/render/flow_screen.py",
        "apps/qa/features/qa_assistant/handlers/handler.py",
    }
)


def test_no_container_get_in_business_code() -> None:
    offenders = [
        f"{_rel(p)}:{n}"
        for p in iter_repo_files(suffix=".py", under="apps")
        if not _CONTAINER_GET_EXCLUDED.search(str(p))
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1)
        if "container.get(" in line and _rel(p) not in _CONTAINER_GET_ALLOWLIST
    ]
    assert offenders == [], (
        "container.get() in business code (dependency-injection.md HIGH 5 — inject "
        "via FromDishka / provider instead):\n" + "\n".join(offenders)
    )


# --- testing.md §21: every module defining a fire_and_forget_* render MUST be
# named in tests/mock_server/client.py::_drain_all_renders (no auto-discovery).
_DRAIN_ALLOWLIST: frozenset[str] = frozenset()


def test_fire_and_forget_render_modules_are_drained() -> None:
    client_text = next(
        p for p in iter_repo_files(under="tests/mock_server") if p.name == "client.py"
    ).read_text(encoding="utf-8")
    offenders = [
        _rel(p)
        for p in iter_repo_files(suffix=".py", under="apps")
        if re.search(r"^def fire_and_forget_\w+", p.read_text(encoding="utf-8"), re.M)
        and p.stem not in client_text
        and _rel(p) not in _DRAIN_ALLOWLIST
    ]
    assert offenders == [], (
        "fire_and_forget render module not drained in mock client "
        "(testing.md §21 — add it to _drain_all_renders):\n" + "\n".join(offenders)
    )


# --- middleware.md security checklist: every feature package that registers a
# router (setup()) carries an access layer somewhere in its tree — the manager
# gate, the inverse public filter, or an explicit guard.
_ACCESS_MARKERS = re.compile(
    r"ManagerAccessMiddleware|NotManager|TopicGroupGuard|PrivateChatFilter|manager_access"
)
_ACCESS_ALLOWLIST: frozenset[str] = frozenset()


def test_feature_router_packages_carry_an_access_layer() -> None:
    features: dict[str, list[str]] = {}
    for p in iter_repo_files(suffix=".py", under="apps"):
        parts = str(p).split("/")
        if "features" in parts:
            i = parts.index("features")
            if len(parts) > i + 2:
                pkg = "/".join(parts[: i + 2])
                features.setdefault(pkg, []).append(p.read_text(encoding="utf-8"))
    offenders = [
        _rel(pkg)
        for pkg, texts in sorted(features.items())
        if any(re.search(r"^def setup\(", t, re.M) for t in texts)
        and not any(_ACCESS_MARKERS.search(t) for t in texts)
        and _rel(pkg) not in _ACCESS_ALLOWLIST
    ]
    assert offenders == [], (
        "feature package registers a router but carries NO access layer "
        "(middleware.md security checklist — a real regression):\n"
        + "\n".join(offenders)
    )
