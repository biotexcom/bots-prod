"""Rule-promise guards (audit 2026-07-18 estate: top naked promises get teeth).

Each guard enforces an ABSOLUTE promise a rule makes. Pre-existing violations are
grandfathered in shrink-only allowlists (house ratchet pattern): the debt is visible,
can only shrink, and NEW violations go red. Production fixes for grandfathered items
are dev-cycle work, not harden work.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files

# --- timezone.md CRITICAL 4: NAIVE clock / inline zones are FORBIDDEN outside
# libs/core/timezone.py. Naive = `datetime.now()` with no tz, `date.today()`, inline
# `ZoneInfo(`. An AWARE `datetime.now(tz=...)` is legal (e.g. a UTC log timestamp).
_NAIVE_CLOCK = re.compile(r"datetime\.now\(\s*\)|date\.today\(\)|ZoneInfo\(")
_NAIVE_ALLOWLIST: frozenset[str] = frozenset()


def _rel(path: object) -> str:
    """Repo-relative path — anchored on the ACTUAL root, not on a name guess.

    The old form split on the literal "/clinic-bot/", which silently broke every
    allowlist comparison in a worktree (`.claude/worktrees/<name>/` stayed glued to
    the front), so all six ratchet guards below false-fired there and the park's
    rule guards were effectively dead outside the main checkout.
    """
    return str(path).replace(f"{_REPO_ROOT}/", "", 1)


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


# --- timezone.md «Keep this rule in sync»: the registry table must MATCH the code.
# The selfheal Saturday run is the one estate clock that fires on neither Tashkent nor
# UTC — its systemd unit names Europe/Kyiv — and the registry said nothing about it
# until repair 294. Prose alone would rot the next time the timer is retuned, so the
# zone is read from the UNIT and required to appear in the table's trigger row.
_SATURDAY_TIMER = _REPO_ROOT / "tooling/selfheal/systemd/selfheal-saturday.timer"
_ON_CALENDAR_ZONE = re.compile(r"^OnCalendar=.*\s(\S+/\S+)\s*$", re.MULTILINE)


def test_selfheal_saturday_trigger_zone_is_in_the_timezone_registry() -> None:
    unit = _SATURDAY_TIMER.read_text(encoding="utf-8")
    found = _ON_CALENDAR_ZONE.search(unit)
    assert found is not None, (
        f"{_rel(_SATURDAY_TIMER)} has no OnCalendar line ending in a zone — if the "
        "Saturday run's trigger changed shape, update the selfheal TRIGGER row in "
        ".claude/rules/timezone.md in the SAME change"
    )
    zone = found.group(1)
    registry = (_REPO_ROOT / ".claude/rules/timezone.md").read_text(encoding="utf-8")
    trigger_rows = [
        line
        for line in registry.splitlines()
        if line.startswith("|") and "selfheal-saturday.timer" in line
    ]
    assert len(trigger_rows) == 1, (
        "timezone.md must carry exactly ONE registry row for the selfheal Saturday "
        f"trigger (found {len(trigger_rows)})"
    )
    assert zone in trigger_rows[0], (
        f"the Saturday timer fires on {zone!r}, but the timezone.md trigger row does "
        f"not name it — the table must always match the code:\n{trigger_rows[0]}"
    )


# --- dependency-injection.md HIGH 5: never container.get() in business code.
# Composition BOUNDARIES are legal by their own rules and excluded here:
# providers/ (DI §6) · mcp_*tools (the MCP ctx pattern) · feature __init__ setup()
# startup resolution (main.md 5a) · api routes (DI §12 request.state) · middleware
# (middleware.md §8). Business code = handlers / services / render / flows.
_CONTAINER_GET_EXCLUDED = re.compile(
    r"/providers/|/mcp_\w*tools|/__init__\.py$|/api/|/middleware/"
)
# Pre-existing violations (audit 2026-07-18: "actively violated"). COUNT-PINNED
# ratchet (review 2026-07-20 #7): each entry caps that file's violation count — a NEW
# call in a grandfathered file goes red, and an entry whose file drops to zero goes
# red too (stale pin — delete the entry). Debt can only shrink.
_CONTAINER_GET_PINS: dict[str, int] = {
    "apps/doctor/features/dialog/handlers.py": 5,
    "apps/lab/features/board/handlers.py": 2,
    "apps/potential/features/potential_pipeline/handlers/track_b/"
    "verdict_treatment_flow.py": 1,
    "apps/potential/features/potential_pipeline/render/flow_screen.py": 1,
    "apps/qa/features/qa_assistant/handlers/handler.py": 1,
}


def test_no_container_get_in_business_code() -> None:
    counts: dict[str, int] = {}
    for p in iter_repo_files(suffix=".py", under="apps"):
        if _CONTAINER_GET_EXCLUDED.search(str(p)):
            continue
        n = p.read_text(encoding="utf-8").count("container.get(")
        if n:
            counts[_rel(p)] = n
    offenders = [
        f"{rel}: {n} call(s), pinned {_CONTAINER_GET_PINS.get(rel, 0)}"
        for rel, n in sorted(counts.items())
        if n > _CONTAINER_GET_PINS.get(rel, 0)
    ]
    stale_pins = sorted(set(_CONTAINER_GET_PINS) - set(counts))
    assert offenders == [] and stale_pins == [], (
        "container.get() in business code (dependency-injection.md HIGH 5 — inject "
        "via FromDishka / provider instead). Over-pin:\n"
        + "\n".join(offenders)
        + ("\nstale pins (file is clean — DELETE the entry): " + ", ".join(stale_pins))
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


# --- logging.md §13: "a flow without both *_started AND *_completed events is
# rejected". Park-wide mechanization of the pairing half: every log-emitted event
# named `<base>_started` must have a `<base>_completed` emitted somewhere in prod
# code, and vice versa. (The other half — a flow emitting NO events at all — has no
# deterministic signal park-wide; per-project enumeration tests like
# tests/apps/lab/test_logging_events.py stay the guard for that.) Extraction scopes
# to actual logger-call sites, so enum values / render strings / callback data that
# reuse the suffix (e.g. "period_started", "treatment_completed") do not count.
_LOG_EVENT = re.compile(
    r"\.(?:info|debug|warning|error|exception|critical)\("
    r'\s*"([a-z0-9_]+_(?:started|completed))"'
)
# Pre-existing unpaired names (audit 2026-07-18 estate #2). SHRINK-ONLY — each entry
# is either a flow missing its pair (emit the pair) or a one-shot business event
# misusing the flow suffix (rename off `_started`/`_completed`); both fixes remove
# the entry. No NEW unpaired event name may appear.
_UNPAIRED_EVENT_ALLOWLIST: frozenset[str] = frozenset(
    {
        "ad_lead_started",
        "claude_process_started",
        "coke_finish_picker_started",
        "coke_started",
        "contact_archived_txn_started",
        "contact_joined_program_txn_started",
        "date_picker_flow_started",
        "dif_injected_txn_started",
        "doctor_delivery_completed",
        "flown_txn_started",
        "identity_search_completed",
        "other_complete_picker_started",
        "other_completed",
        "owner_started",
        "period_waiting_completed",
        "pipeline_entry_started",
        "pipeline_flow_started",
        "topic_batch_started",
        "trainee_started",
        "treatment_completed",
        "treatment_done_picker_started",
        "verdict_plan_step_started",
    }
)


def test_flow_log_events_are_paired_started_completed() -> None:
    emitted: dict[str, str] = {}
    for under in ("apps", "libs", "scheduled_jobs.py"):
        for p in iter_repo_files(suffix=".py", under=under):
            for match in _LOG_EVENT.finditer(p.read_text(encoding="utf-8")):
                emitted.setdefault(match.group(1), _rel(p))
    # Positive control (review 2026-07-20 #8): extraction going blind (logger style
    # change, single quotes, constants) must fail loudly, not pass vacuously.
    assert len(emitted) > 20, "log-event extraction broken — found almost none"
    unpaired_allowlist_stale = sorted(
        n for n in _UNPAIRED_EVENT_ALLOWLIST if n not in emitted
    )
    assert unpaired_allowlist_stale == [], (
        "allowlisted event name no longer emitted anywhere — DELETE the entry "
        "(shrink-only): " + ", ".join(unpaired_allowlist_stale)
    )
    started = {n.removesuffix("_started") for n in emitted if n.endswith("_started")}
    completed = {
        n.removesuffix("_completed") for n in emitted if n.endswith("_completed")
    }
    offenders = sorted(
        f"{name}  (first emitted in {emitted[name]})"
        for base in started ^ completed
        for name in (f"{base}_started", f"{base}_completed")
        if name in emitted and name not in _UNPAIRED_EVENT_ALLOWLIST
    )
    now_paired = sorted(
        n
        for n in _UNPAIRED_EVENT_ALLOWLIST
        if n.removesuffix("_started").removesuffix("_completed")
        in (started & completed)
    )
    assert offenders == [] and now_paired == [], (
        "flow log event without its started/completed pair (logging.md §13 — emit "
        "both, or rename a one-shot business event off the flow suffix):\n"
        + "\n".join(offenders)
        + ("\nallowlist entries now PAIRED — DELETE them: " + ", ".join(now_paired))
    )


# --- templates.md §11: every templates file with bilingual content MUST carry a
# test asserting the UZ branch via `_lang_var.set("uz")`. A templates module =
# `templates.py` or any module under a `templates/` dir (apps/ + libs/), excluding
# __init__.py; "bilingual content" = it calls `_t(`. Coverage = some test file that
# sets the UZ branch references the module (dotted import path) or one of its
# template classes by name.
_UZ_TEST_ALLOWLIST: frozenset[str] = frozenset(
    # Pre-existing gaps (audit 2026-07-18 estate #9). SHRINK-ONLY — writing the
    # missing UZ-branch test removes the entry; no NEW naked templates module.
    set()
)


def test_bilingual_templates_modules_have_uz_branch_test() -> None:
    uz_tests = [
        text
        for p in iter_repo_files(suffix=".py", under="tests")
        if '_lang_var.set("uz")' in (text := p.read_text(encoding="utf-8"))
    ]
    assert uz_tests, "no UZ-branch tests found at all — extraction broken"
    offenders = []
    for under in ("apps", "libs"):
        for p in iter_repo_files(suffix=".py", under=under):
            r = _rel(p)
            if p.name == "__init__.py" or (
                p.name != "templates.py" and "/templates/" not in r
            ):
                continue
            src = p.read_text(encoding="utf-8")
            if "_t(" not in src:
                continue
            dotted = r.removesuffix(".py").replace("/", ".")
            classes = re.findall(r"^class (\w+)", src, re.M)
            covered = any(dotted in t or any(c in t for c in classes) for t in uz_tests)
            if not covered and r not in _UZ_TEST_ALLOWLIST:
                offenders.append(r)
            if covered and r in _UZ_TEST_ALLOWLIST:
                offenders.append(f"{r} — now covered, DELETE the allowlist entry")
    assert offenders == [], (
        "bilingual templates module with NO UZ-branch test (templates.md §11 — add "
        'a test asserting the uz branch via _lang_var.set("uz")):\n'
        + "\n".join(offenders)
    )


# --- error-handling.md §4: retry on external-API I/O. The universal quantifier
# ("EVERY call that leaves the process") has no deterministic signal — what counts
# as external is per-boundary judgment the rule itself encodes (asyncpg/redis are
# exempt; gcs/gemini use SDK-native retry, NOT stamina) — so it is proposed for
# demotion to guidance (see others/audit/rule-guards-report.md). What IS guardable:
# the known external-client modules keep the retry mechanism they have today.
# Registry of (module, required marker). A new external client is added here by the
# phase that ships it; deleting a module without updating the row goes red loudly.
_EXTERNAL_RETRY_REGISTRY: tuple[tuple[str, str], ...] = (
    ("apps/call_bot/services/unitalk_service.py", "@stamina.retry"),
    ("libs/llm/gemini/client.py", "retry_options"),
    ("libs/storage/gcs.py", "retry=DEFAULT_RETRY"),
    ("libs/telegram/transient_retry.py", "stamina.retry_context"),
    ("libs/telegram/download.py", "stamina.retry_context"),
    ("tooling/selfheal/versions.py", "@stamina.retry"),
)


def test_known_external_clients_keep_their_retry() -> None:
    by_rel = {_rel(p): p for p in iter_repo_files(suffix=".py")}
    offenders = [
        f"{rel} — missing {marker!r}" + ("" if rel in by_rel else " (file GONE)")
        for rel, marker in _EXTERNAL_RETRY_REGISTRY
        if rel not in by_rel or marker not in by_rel[rel].read_text(encoding="utf-8")
    ]
    assert offenders == [], (
        "external-API client lost its retry mechanism (error-handling.md §4 — "
        "restore it, or update the registry WITH the phase that moved it):\n"
        + "\n".join(offenders)
    )


# --- handlers.md CRITICAL 3: no Telegram types in services — pass primitives,
# never Message / CallbackQuery / User. AST import scan over every apps/*/services/
# module (multi-line and TYPE_CHECKING imports included: an annotation-only
# dependency still couples the service to Telegram shapes).
_TG_TYPES_FORBIDDEN = frozenset({"Message", "CallbackQuery", "User"})
# Pre-existing violation (found by this guard's RED run 2026-07-20). SHRINK-ONLY.
_TG_TYPES_ALLOWLIST: frozenset[str] = frozenset(
    {"apps/doctor/services/board_service.py"}
)


def test_no_telegram_types_in_services() -> None:
    offenders = []
    for p in iter_repo_files(suffix=".py", under="apps"):
        r = _rel(p)
        if "/services/" not in r:
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))
        hits = sorted(
            {
                alias.name
                for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.startswith("aiogram")
                for alias in node.names
                if alias.name in _TG_TYPES_FORBIDDEN
            }
        )
        if hits and r not in _TG_TYPES_ALLOWLIST:
            offenders.append(f"{r} imports {hits}")
        if not hits and r in _TG_TYPES_ALLOWLIST:
            offenders.append(f"{r} — now clean, DELETE the allowlist entry")
    assert offenders == [], (
        "Telegram update types imported in a service (handlers.md CRITICAL 3 — "
        "pass primitives from the handler instead):\n" + "\n".join(offenders)
    )


# --- dev-setup.md «Parallel sessions»: settings.json pins worktree.baseRef =
# "head" so a worktree session branches from the local master tip, not origin/HEAD
# (= prod, ~950 commits behind — proven live 2026-07-12). The pin is one hand-edit
# away from silently vanishing; this asserts it stays.
def test_worktree_base_ref_pinned_to_head() -> None:
    settings_path = Path(__file__).resolve().parent.parent / ".claude/settings.json"
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    assert settings.get("worktree", {}).get("baseRef") == "head", (
        "worktree.baseRef pin lost in .claude/settings.json (dev-setup.md — an "
        "unpinned worktree session silently works on month-old prod code)"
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


# --- testing.md §28: tests/ mypy debt is a SHRINK-ONLY ratchet (selfheal repair
# 16). /lint only checks files changed since the last commit, so the tree-wide
# tests/ mypy debt is invisible per task; this guard makes it visible and blocks
# growth without demanding the pre-existing debt hit zero in one phase.
_TESTS_MYPY_CEILING = 24  # counted 2026-08-16, `mypy tests/` — lower-only
_MYPY_ERROR_LINE = re.compile(r"^tests/.*: error:", re.MULTILINE)
_MYPY_SUMMARY_LINE = re.compile(
    r"^(Found \d+ errors? in \d+ files?|Success: no issues found)", re.MULTILINE
)


def test_tests_dir_mypy_errors_do_not_grow() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "mypy", "tests/"],
        capture_output=True,
        text=True,
        cwd=_REPO_ROOT,
        check=False,
        timeout=180,
    )
    assert _MYPY_SUMMARY_LINE.search(proc.stdout), (
        "mypy did not finish normally (no summary line) — cannot judge the "
        f"ratchet.\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    count = len(_MYPY_ERROR_LINE.findall(proc.stdout))
    assert count <= _TESTS_MYPY_CEILING, (
        f"tests/ mypy errors grew to {count} (ceiling {_TESTS_MYPY_CEILING}, "
        "shrink-only — testing.md §28): fix the new error(s) instead of raising "
        "the ceiling.\n" + proc.stdout
    )


# --- testing.md §19: every E2E/scenario module carries pytest.mark.timeout in
# its module-level pytestmark, else a hung await wedges the whole xdist worker
# (retro 2026-07-18 §11: 8 live violations found before the 2026-07 sweep fixed
# every module — nothing since stopped the next one from shipping without it).
_E2E_GLOBS = (
    "tests/apps/*/scenarios/test_*.py",
    "tests/mock_server/tests/test_e2e*.py",
)
_PYTESTMARK = re.compile(r"^pytestmark\s*=\s*\[(.*?)\]", re.DOTALL | re.MULTILINE)


def test_e2e_modules_carry_timeout_mark() -> None:
    modules = [p for pattern in _E2E_GLOBS for p in sorted(_REPO_ROOT.glob(pattern))]
    assert modules, "E2E/scenario glob matched nothing — extraction broken"
    offenders = []
    for p in modules:
        src = p.read_text(encoding="utf-8")
        m = _PYTESTMARK.search(src)
        if not m or "pytest.mark.timeout" not in m.group(1):
            offenders.append(_rel(p))
    assert offenders == [], (
        "E2E/scenario module missing pytest.mark.timeout in its module-level "
        "pytestmark (testing.md §19):\n" + "\n".join(offenders)
    )


# --- lab-acceptance-queue §8: EVERY lab read carries the response schema.
# The schema is EXHAUSTIVE, so the two facts are one fact: the schema must
# declare every field the code reads (guarded in tests/libs/vision/
# test_perception_contract.py), AND every lab read must actually PASS it —
# a site that forgets it gets an unconstrained answer, which is not wrong but
# is un-guaranteed, so the DOB gate and the slot fill would depend on the eye's
# mood instead of on a contract. Registry of (module, required marker); a NEW
# lab read site adds its row in the phase that ships it.
_LAB_READ_SITES: tuple[tuple[str, str], ...] = (
    ("libs/vision/prefetch.py", "perception_schema_for("),
    ("apps/lab/services/lab_intake_service.py", "perception_schema_for("),
)


def test_every_lab_read_site_passes_the_response_schema() -> None:
    by_rel = {_rel(p): p for p in iter_repo_files(suffix=".py")}
    offenders = [
        f"{rel} — missing {marker!r}" + ("" if rel in by_rel else " (file GONE)")
        for rel, marker in _LAB_READ_SITES
        if rel not in by_rel or marker not in by_rel[rel].read_text(encoding="utf-8")
    ]
    assert offenders == [], (
        "a lab read site stopped passing the response schema (queue §8 — "
        "restore it, or update the registry WITH the phase that moved it):\n"
        + "\n".join(offenders)
    )


# --- main.md «Lifespan startup» 5a + «Mount order»: the TWO orderings whose
# violation breaks production SILENTLY — nothing raises at boot, no other test
# goes red, the damage only shows on a live update / a live GET.
#   1. `setup_dishka_aiogram` must run BEFORE any feature router is discovered
#      or included, else every @inject handler boots with DI unwired.
#   2. `webapp_page_router` must be included BEFORE StaticFiles is mounted on
#      /webapp, else StaticFiles swallows GET /webapp.
# Anchors are the CALL sites, never main.py's import lines; an anchor that no
# longer matches FAILS the guard (re-point it) instead of passing vacuously.
_MAIN_PY = _REPO_ROOT / "main.py"
_DISHKA_AIOGRAM_CALL = re.compile(r"setup_dishka_aiogram\(\s*container=")
_FEATURE_DISCOVERY_CALL = re.compile(r"dp\.include_router\(|\bdiscover_\w+_features\(")
_WEBAPP_PAGE_ROUTE = re.compile(r"app\.include_router\(\s*webapp_page_router\s*\)")
_WEBAPP_STATIC_MOUNT = re.compile(
    r"app\.mount\(\s*[\"']/webapp[\"']\s*,\s*StaticFiles\("
)


def test_main_boot_order_critical_pairs() -> None:
    src = _MAIN_PY.read_text(encoding="utf-8")

    def _offset_of(pattern: re.Pattern[str], what: str) -> int:
        match = pattern.search(src)
        assert match is not None, (
            f"anchor drifted — re-point this guard: {what} no longer matches "
            f"{pattern.pattern!r} anywhere in main.py"
        )
        return match.start()

    dishka_at = _offset_of(
        _DISHKA_AIOGRAM_CALL, "the setup_dishka_aiogram(container=...) call"
    )
    features_at = _offset_of(
        _FEATURE_DISCOVERY_CALL,
        "the first feature-discovery call (dp.include_router(...) / "
        "discover_*_features(...))",
    )
    assert dishka_at < features_at, (
        "main.py boot order broken (main.md «Lifespan startup» 5a): feature "
        "routers are discovered/included BEFORE setup_dishka_aiogram, so every "
        "@inject handler boots with DI UNWIRED — startup stays green and each "
        "handler blows up on the first real update instead."
    )

    page_at = _offset_of(
        _WEBAPP_PAGE_ROUTE, "the app.include_router(webapp_page_router) call"
    )
    mount_at = _offset_of(
        _WEBAPP_STATIC_MOUNT, 'the app.mount("/webapp", StaticFiles(...)) call'
    )
    assert page_at < mount_at, (
        "main.py mount order broken (main.md «Mount order»): StaticFiles is "
        "mounted on /webapp BEFORE webapp_page_router is included, so "
        "StaticFiles SWALLOWS GET /webapp and the Mini App page never renders."
    )
