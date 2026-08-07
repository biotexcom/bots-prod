"""Lock the docs/system/ end-state (Phase: docs-reorg).

`docs/` collapses to two buckets: `docs/development/` (untouched) and
`docs/system/{apps/<proj>, libs/<code-path mirror>}`. `apps/` is a CONCEPTUAL
grouping of every project's technical doc-tree; `libs/` is a LITERAL mirror of
the `libs/` code tree. The 31 manager specs now live ONLY under `ai/` (a
separate lock holds that home). These assert WHERE files live after the move —
they go green only once Task 4 (the relocation + cross-link repoint) has run.
"""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]  # tests/libs/docs/ -> repo root
_DOCS = _ROOT / "docs"
_APPS = _DOCS / "system" / "apps"
_LIBS = _DOCS / "system" / "libs"


def test_repo_root_resolved() -> None:
    assert (_DOCS).is_dir(), f"docs/ not found from {_ROOT}"


# --- ai/ brain relocations (kept from the ai-brain-bundles phase — still valid) ---


def test_assistant_prompt_relocated_to_ai() -> None:
    # The assistant brain is now an ai/ surface (system_prompt injected by the
    # engine), no longer a docs/ file.
    assert (_ROOT / "ai" / "surfaces" / "qa-assistant" / "CLAUDE.md").is_file()
    assert not (_DOCS / "qa" / "system" / "assistant-claude.md").exists()


def test_normalizer_brain_relocated_to_ai() -> None:
    ai = _ROOT / "ai" / "surfaces" / "potential-normalizer"
    assert (ai / "CLAUDE.md").is_file()
    assert {p.name for p in (ai / ".claude" / "rules").glob("*.md")} == {
        "1-formatting.md",
        "2-glossary.md",
        "3-examples.md",
        "4-actions.md",
        "5-reason-quality.md",
        "6-pipeline-knowledge.md",
        "7-treatment.md",
        "8-producer.md",  # 1c §4.11 — the producer dialog rules
        "9-responsibility-map.md",  # f9 §4.15-8 — what runs itself vs by hand
    }


def test_lab_and_vision_brains_relocated_to_ai() -> None:
    assert (_ROOT / "ai" / "surfaces" / "lab-operator" / "CLAUDE.md").is_file()
    assert (_ROOT / "ai" / "mcp" / "document-reader" / "CLAUDE.md").is_file()
    assert (_ROOT / "ai" / "common" / "rules" / "messaging.md").is_file()
    assert (_ROOT / "ai" / "common" / "rules" / "purchase-control.md").is_file()
    assert not (_DOCS / "libs" / "vision" / "document-reader.md").exists()
    assert not (_DOCS / "libs" / "normalizer" / "messaging.md").exists()


def test_call_rules_removed() -> None:
    # docs/call/system/rules.md was a meta "how to write a spec" doc that merely
    # duplicated CLAUDE.md + the dev-cycle rules (development-plan.md, since
    # dissolved). Deleted in the call-skills-rewrite phase. It must not reappear
    # at the flat OR system level.
    assert not (_DOCS / "call" / "rules.md").exists()
    assert not (_DOCS / "call" / "system" / "rules.md").exists()


# --- docs/system/{apps,libs} end-state ---


def test_system_tree_exists() -> None:
    assert _APPS.is_dir() and _LIBS.is_dir(), "docs/system/{apps,libs}/ missing"


def test_apps_projects_present_and_non_empty() -> None:
    for proj in (
        "ad_telegram",
        "call",
        "doctor",
        "lab",
        "potential",
        "qa",
        "webapp",
        "visa",
    ):
        d = _APPS / proj
        assert d.is_dir(), f"missing docs/system/apps/{proj}/"
        assert list(d.rglob("*.md")), f"docs/system/apps/{proj}/ is empty"


def test_libs_mirror_files_present() -> None:
    for rel in (
        "flows/topic-turns.md",  # ф5а: the per-topic queue + conductor
        "llm/capture.md",
        "llm/engine/pool.md",
        "llm/engine/surfaces.md",
        "llm/mcp/surface-gate.md",
        "llm/mcp/tools/read-file-service.md",
        "middleware/dispatcher/logging-events.md",
        "middleware/feature/group-guard.md",
        "models/laboratory-role.md",
        # T45: the two-rooms machinery — registry, feed, roster, tags,
        # translator, mirror. Shared by apps/lab today and apps/doctor later,
        # which is why it is a libs twin rather than an app one.
        "rooms.md",
        "topics/topic-service.md",
        "vision/vision-capture.md",
    ):
        assert (_LIBS / rel).is_file(), f"missing docs/system/libs/{rel}"


def test_potential_system_twins_relocated_and_present() -> None:
    sys = _APPS / "potential"
    for stem in (
        "list",
        "main-card",
        "track-a",
        "track-b",
        "track-c",
        "track-d",
        "terminal",
        "llm-normalization",
        "pipeline-overview",
        "transfer",
        "redis-keys",
        "card-modes",
        "events-catalog",
        "db-schema",
        "logging-events",
    ):
        assert (sys / f"{stem}.md").is_file(), f"missing apps/potential/{stem}.md"


def test_potential_normalizer_twins_present() -> None:
    norm = _APPS / "potential" / "normalizer"
    for stem in (
        "analyses",
        "history-scoping",
        "potential-normalizer-lifecycle",
        "program-panels",
    ):
        assert (norm / f"{stem}.md").is_file(), (
            f"missing apps/potential/normalizer/{stem}.md"
        )


# Every potential system twin authored/refreshed in the potential-skills phase.
# The phase's premise is "all technical detail lives in system/ ONLY", so an empty
# or truncated twin is silent data loss that the is_file() locks above cannot see.
# Hold a content floor: a real twin has an H1 and a substantive body.
_POTENTIAL_SYSTEM_TWINS = (
    "list",
    "main-card",
    "track-a",
    "track-b",
    "track-c",
    "track-d",
    "terminal",
    "llm-normalization",
    "pipeline-overview",
    "transfer",
    "redis-keys",
    "card-modes",
    "events-catalog",
    "db-schema",
    "logging-events",
)


def test_potential_system_twins_are_non_empty() -> None:
    sys = _APPS / "potential"
    for stem in _POTENTIAL_SYSTEM_TWINS:
        f = sys / f"{stem}.md"
        assert f.is_file(), f"missing apps/potential/{stem}.md"
        lines = [ln for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert len(lines) >= 10, (
            f"apps/potential/{stem}.md is a stub ({len(lines)} lines) — twin lost"
        )
        assert any(ln.startswith("# ") for ln in lines), (
            f"apps/potential/{stem}.md has no H1"
        )


def test_flat_manager_specs_deleted() -> None:
    # The 31 manager specs live ONLY under ai/ now; the docs/<proj>/ source dirs
    # are gone (single home is ai/).
    gone = ("ad_telegram", "call", "lab", "potential", "qa", "webapp", "visa", "libs")
    for proj in gone:
        assert not (_DOCS / proj).exists(), f"docs/{proj}/ should be gone"


# --- docs/system/tooling/ — the machine-facing third branch (selfheal ф4) ---
# Not an app feature and not a libs mirror, so the FEATURES index (which scans
# apps/ + libs/ only) never sees it; this floor is what keeps it honest.


def test_tooling_specs_present_and_substantive() -> None:
    tooling = _DOCS / "system" / "tooling"
    # T45: the owner-invoked room-estate tool joins the machine-facing branch —
    # it is neither an app feature nor a libs mirror, so only this floor sees it.
    for stem in ("selfheal", "tg-rooms-mcp"):
        spec = tooling / f"{stem}.md"
        assert spec.is_file(), f"missing docs/system/tooling/{stem}.md"
        lines = [
            ln for ln in spec.read_text(encoding="utf-8").splitlines() if ln.strip()
        ]
        assert len(lines) >= 40, (
            f"docs/system/tooling/{stem}.md is a stub ({len(lines)} lines)"
        )
        assert lines[0].startswith("# "), f"tooling/{stem}.md has no H1"


def test_selfheal_spec_carries_the_owner_section() -> None:
    # design SK: the spec MUST tell the owner how to read Saturday's results,
    # veto a repair, and reopen the doors — in copy-ready commands.
    text = (_DOCS / "system" / "tooling" / "selfheal.md").read_text(encoding="utf-8")
    assert "## For the owner" in text
    for command in ("FROM runs ORDER BY id DESC", "git revert", "WHERE key = 'doors'"):
        assert command in text, f"owner section lost its {command!r} recipe"
