"""Seed the first repair queue (design §3-A).

Two sources, both of which DIE later — so every `red_evidence` below is
self-contained, not a pointer:
- the K-remainder of the rule-guards session (`others/audit/rule-guards-report.md`,
  2026-07-20, gitignored and main-checkout-only);
- retro proposals P2-P15 (the 2026-07-18 retro report, deleted at ф4 — git log
  is the archive), unparked by the owner 2026-07-21 (`d2d96b7d`).

Rerunning is safe: `meta.seed_key` is a partial-unique index, duplicates return
None from the store.

Run: uv run python -m tooling.selfheal.seed_repairs
"""

from __future__ import annotations

import asyncio

import asyncpg
import structlog

from libs.core.logging_config import setup_logging
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.model import FoundBy, RepairStatus
from tooling.selfheal.store import RepairSeed, SelfhealStore

logger = structlog.get_logger(__name__)

_K_REMAINDER: tuple[RepairSeed, ...] = (
    RepairSeed(
        seed_key="k-handlers-fsm-strategy",
        found_by=FoundBy.CHECKER,
        repair_class="rule_text_stale",
        artifact_path=".claude/rules/handlers.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "handlers.md §8 says FSMStrategy.USER_IN_TOPIC; reality is "
            "CHAT_TOPIC (main.py:146, asserted by "
            "tests/apps/call_bot/test_main.py:136, plus doctor/ad_telegram/"
            "flows tests). The rule's own guard already knows the truth; only "
            "the text is stale — a one-word fix behind the rules door (f2)."
        ),
    ),
    RepairSeed(
        seed_key="k-security-csv-ghost",
        found_by=FoundBy.CHECKER,
        repair_class="rule_describes_absent_code",
        artifact_path=".claude/rules/security.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "security.md CRITICAL 1 (CSV sanitization) describes code that "
            "does not exist: grep -rln 'import csv|to_csv|\\.csv' apps libs → "
            "zero hits; the only mention is a phone-provenance docstring in "
            "libs/templates/phone_block.py. Delete the row or mark it "
            "future-feature."
        ),
    ),
    RepairSeed(
        seed_key="k-error-handling-universal-retry",
        found_by=FoundBy.CHECKER,
        repair_class="rule_demotion_proposal",
        artifact_path=".claude/rules/error-handling.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "error-handling.md §4 «EVERY call that leaves the process MUST "
            "have retry» has no deterministic 'external' signal: a universal "
            "grep guard either false-fires on delegation (call_service.py is "
            "covered via unitalk_service's stamina) or excludes everything; "
            "gcs.py and gemini/client.py deliberately use SDK-native retry. "
            "Proposal: reword the universal claim to guidance and keep the "
            "_EXTERNAL_RETRY_REGISTRY ratchet as the mechanical part."
        ),
    ),
    RepairSeed(
        seed_key="k-process-subagents-demote",
        found_by=FoundBy.CHECKER,
        repair_class="rule_demotion_proposal",
        artifact_path=".claude/rules/process.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "process.md «subagents FORBIDDEN for the WORK of Design/Plan/"
            "Execute» is judgment-shaped: no deterministic signal separates "
            "stage work from the sanctioned research/review dispatches, and a "
            "hook cannot know the session's stage. Proposal: demote to "
            "guidance — it already reads as a process norm."
        ),
    ),
    RepairSeed(
        seed_key="k-logging-flow-enumeration",
        found_by=FoundBy.CHECKER,
        repair_class="naked_promise",
        artifact_path=".claude/rules/logging.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "logging.md §13 promises a PER-PROJECT flow-enumeration drift-lock, "
            "but only lab has one (tests/apps/lab/test_logging_events.py). "
            "call_bot, potential, doctor and ad_telegram owe theirs; a flow "
            "emitting NO events at all is invisible to the park-wide pairing "
            "guard, so the 100% capture promise is unenforced for them."
        ),
    ),
    RepairSeed(
        seed_key="k-database-applied-migration",
        found_by=FoundBy.CHECKER,
        repair_class="naked_promise",
        artifact_path=".claude/rules/database.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "database.md §18 «never edit an applied migration» has no guard: "
            "checking it needs the applied-set from a LIVE database, which no "
            "repo-only test can read. Not attempted by the rule-guards session "
            "(2026-07-20) — needs a design for where the applied-set comes from."
        ),
    ),
    RepairSeed(
        seed_key="k-devsetup-botapi-dir-match",
        found_by=FoundBy.CHECKER,
        repair_class="naked_promise",
        artifact_path=".claude/rules/dev-setup.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "dev-setup.md promises TG_BOT_API_DIR == LAB__BOT_API_WORK_DIR "
            "(«the two dir vars MUST match — else every intake parks»), but "
            "both values live in the gitignored .env.test and are therefore "
            "invisible to every repo guard. Needs a runtime/startup check "
            "instead of a repo test."
        ),
    ),
    RepairSeed(
        seed_key="k-main-boot-order",
        found_by=FoundBy.CHECKER,
        repair_class="naked_promise",
        artifact_path=".claude/rules/main.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "main.md's boot-order promises (lifespan steps 1-8 in a fixed "
            "sequence) are naked, but a guard would pin implementation order "
            "prose to a brittle source grep. Proposal: demote to guidance or "
            "design a narrow guard for the two orderings that actually break "
            "things (dishka wiring before auto_discover; webapp router before "
            "StaticFiles)."
        ),
    ),
    RepairSeed(
        seed_key="k-middleware-redis-ttl",
        found_by=FoundBy.CHECKER,
        repair_class="naked_promise",
        artifact_path=".claude/rules/middleware.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "middleware.md §16 promises RedisStorage state_ttl/data_ttl of 7 "
            "days, unasserted against the production provider. Feasible via a "
            "Dishka container boot + introspection of the built storage, but "
            "that needs a dedicated session — not attempted 2026-07-20."
        ),
    ),
    RepairSeed(
        seed_key="k-handlers-potential-except-star",
        found_by=FoundBy.CHECKER,
        repair_class="naked_promise",
        artifact_path=".claude/rules/handlers-potential.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "handlers-potential.md's except*-unwrap path (TaskGroup errors "
            "arrive wrapped in ExceptionGroup, so a plain except misses them) "
            "has no guard; the rule-guards session listed it under 'not "
            "attempted, remains naked' on 2026-07-20."
        ),
    ),
    RepairSeed(
        seed_key="k-unpaired-log-events",
        found_by=FoundBy.CHECKER,
        repair_class="grandfathered_debt",
        status=RepairStatus.PROPOSAL,
        meta={"target": "tests/test_rule_guards_drift.py"},
        red_evidence=(
            "25 logger-emitted *_started / *_completed event names ship "
            "unpaired (19 started-only, 6 completed-only vs 38 paired) and are "
            "grandfathered in the shrink-only allowlist of "
            "test_flow_log_events_are_paired_started_completed. Each needs its "
            "missing pair emitted, or a rename off the suffix if it is a "
            "one-shot business event."
        ),
    ),
    RepairSeed(
        seed_key="k-uz-test-missing-templates",
        found_by=FoundBy.CHECKER,
        repair_class="grandfathered_debt",
        status=RepairStatus.PROPOSAL,
        meta={
            "target": (
                "apps/call_bot trainee archive.py; apps/lab dialog/templates.py; "
                "apps/potential doctor_1st_templates.py + track_d.py; report "
                "caption.py"
            )
        },
        red_evidence=(
            "5 of 38 bilingual templates modules ship without the mandatory "
            "UZ-branch test (templates.md §11): trainee archive.py, lab "
            "dialog/templates.py, potential doctor_1st_templates.py and "
            "track_d.py, report caption.py — grandfathered in the shrink-only "
            "frozenset of test_bilingual_templates_modules_have_uz_branch_test."
        ),
    ),
    RepairSeed(
        seed_key="k-board-service-message-import",
        found_by=FoundBy.CHECKER,
        repair_class="grandfathered_debt",
        status=RepairStatus.PROPOSAL,
        meta={"target": "apps/doctor/services/board_service.py"},
        red_evidence=(
            "apps/doctor/services/board_service.py imports aiogram's Message "
            "inside a SERVICE, violating handlers.md CRITICAL 3 (no Telegram "
            "types in services). It is the single grandfathered entry of the "
            "AST scan test_no_telegram_types_in_services — pass primitives and "
            "un-allowlist it."
        ),
    ),
    RepairSeed(
        seed_key="k-lab-intake-container-get",
        found_by=FoundBy.CHECKER,
        repair_class="grandfathered_debt",
        status=RepairStatus.PROPOSAL,
        meta={"target": "apps/lab/services/lab_intake_service.py"},
        red_evidence=(
            "apps/lab/services/lab_intake_service.py calls "
            "container.get(BaseStorage) in business code (DI rule §5). It was "
            "committed 75 minutes AFTER the guard shipped (f8c t7 4a241b22, "
            "07-19 14:38 vs guard e8b72e44, 13:23) because that Execute session "
            "ran only its own test subset, so it was allowlisted rather than "
            "fixed. Inject the dependency and un-allowlist it."
        ),
    ),
)

_RETRO_PROPOSALS: tuple[RepairSeed, ...] = (
    RepairSeed(
        seed_key="retro18-p2-settled-not-verified",
        found_by=FoundBy.CHECKER,
        repair_class="process_skill_edit",
        artifact_path=".claude/skills/dev-plan",
        status=RepairStatus.PROPOSAL,
        meta={"also": "dev-system-spec, dev-hand-off"},
        red_evidence=(
            "Retro 2026-07-18 §2 «Settled != verified»: a claim about HOW THE "
            "SYSTEM IS (a keying identity, a symbol name, an external-API "
            "limit, a carried-over debt item) is written from memory and reads "
            "as settled; 4 cases in one window (dialog_key claim, dp.fsm."
            "strategy attribute, the false 48h delete cap in a LOCKED block, a "
            "stale carried test-debt item). Fix: dev-system-spec — an identity/"
            "keying claim carries the file:line of the key WRITE site; dev-plan "
            "GROUND-TRUTH — 'verified at source' means the symbols the plan's "
            "own code TOUCHES, not the neighbourhood; dev-hand-off §Integrity — "
            "a LOCKED external-API limit without a cited source is tagged "
            "'claim — verify at Design', and a carried-over item is re-verified "
            "at the moment it is carried."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p3-mypy-tests-ratchet",
        found_by=FoundBy.CHECKER,
        repair_class="guard_addition",
        artifact_path=".claude/rules/testing.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "Retro 2026-07-18 §3: /lint is git-diff-scoped and ruff-first, and "
            "tests/ carries ~71 pre-existing mypy errors, so new test-file type "
            "debt is invisible per task and lands as a pile at Post-work (f5: "
            "29 errors, f7: 62 — all in the phase's own tests, prod genuinely "
            "0). Fix: a tests/-scoped SHRINK-ONLY mypy ratchet in testing.md "
            "(mirror of the noqa/SIZE ratchet — the 71 are the ceiling), plus "
            "dev-execute scoping the 'clean' claim to 'prod clean over apps/+"
            "libs/; the phase's own new/changed test files linted per file'."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p4-provider-dep-blast",
        found_by=FoundBy.CHECKER,
        repair_class="process_skill_edit",
        artifact_path=".claude/skills/dev-plan",
        status=RepairStatus.PROPOSAL,
        meta={"also": ".claude/rules/dependency-injection.md §6, dev-execute"},
        red_evidence=(
            "Retro 2026-07-18 §4: Dishka validates the WHOLE container graph at "
            "build, so a provider gaining a cross-app dependency reds every "
            "hand-assembled test container with GraphMissingFactoryError; the "
            "plan's BLAST-GREP counts CONSTRUCTOR call-sites and misses them "
            "(f4 LabSinkProvider → ~7 test files; f5 DoctorDialogProvider → 4 "
            "containers, an explicit second occurrence). Fix: BLAST-GREP gains "
            "'a NEW cross-app provider DEPENDENCY → grep every "
            "make_async_container that includes the depending provider'; DI §6 "
            "gains 'zero edits elsewhere covers PROD auto-discovery ONLY'; "
            "dev-execute — adding a provider mid-phase re-runs the BLAST list."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p5-plan-self-consistency",
        found_by=FoundBy.CHECKER,
        repair_class="process_skill_edit",
        artifact_path=".claude/skills/dev-plan",
        status=RepairStatus.PROPOSAL,
        meta={"also": "dev-design §6 sibling bullet"},
        red_evidence=(
            "Retro 2026-07-18 §5: dev-plan self-verify compares SECTIONS, so a "
            "plan contradicting itself WITHIN a section survives (an invariant "
            "no task implements; a teardown iterating a SUBSET of a tracked "
            "set; an expected sequence whose length disagrees with its own "
            "prose; a typed signature omitting a return the prose depends on — "
            "4 cases). Fix: a self-consistency bullet cluster in dev-plan §6 "
            "(every invariant realized by >=1 named task step; subset flush "
            "justified or widened; hand-written sequence lengths derived from "
            "the flow) + dev-design §6 — every typed signature re-read against "
            "the behaviour prose that consumes it."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p6-dry-gates-per-task",
        found_by=FoundBy.CHECKER,
        repair_class="gate_timing",
        artifact_path=".claude/skills/dry",
        status=RepairStatus.PROPOSAL,
        meta={"also": "dev-execute per-task DoD"},
        red_evidence=(
            "Retro 2026-07-18 §6: check.sh runs once at Post-work and is partly "
            "report-only, so intra-phase twin code and stale cards pile up "
            "(f5a: 4 dry failures surfaced at once at T12; the radar caught a "
            "byte-identical helper written into two sibling adapters — the "
            "first recorded probe MISS; f7: 9 cards stale, one teaching a dead "
            "API). Fix: a card whose scoped path changed in the commit but "
            "whose stamp is stale becomes RED (not report-only), plus a "
            "dev-execute per-task run of pytest tests/tooling/dry after a task "
            "that adds a public symbol/provider/noqa or mirrors a sibling task."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p7-selfverify-false-match",
        found_by=FoundBy.CHECKER,
        repair_class="hook_false_fire",
        artifact_path=".claude/hooks/require-selfverify.sh",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "Retro 2026-07-18 §7: the bypass guard greps the WHOLE command text "
            "for git add/commit, so a heredoc or echo payload merely QUOTING "
            "those words trips it whenever a plan/design doc is dirty (3 cases, "
            "one forcing an accumulator row to be written with the file tool); "
            "and R4 reads only the FIRST '^Reuse verdict:' LINE, so a verdict "
            "whose keys wrap to the next line is blocked. Fix: match "
            "command-INITIAL git positions ((^|[;&|])\\s*git) or strip quoted/"
            "heredoc segments; scan the verdict's whole PARAGRAPH for the "
            "backticked key, or name the line scope in the block message."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p8-aux-session-signal",
        found_by=FoundBy.CHECKER,
        repair_class="hook_addition",
        artifact_path=".claude/hooks/session-start.sh",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "Retro 2026-07-18 §8 (rework of retro-P1): nothing tells a NEW "
            "ad-hoc session, started mid-someone-else's Execute, that it is "
            "auxiliary and must EnterWorktree before writing. Confirmed "
            "recurrence 2026-07-15: a research session's 3 staged doc files "
            "were swept into Execute commit f85d63de, which now carries 368 "
            "lines of unrelated content under a misleading message. Fix: the "
            "SessionStart hook checks for another live Claude PID on the main "
            "checkout plus a mid-Execute hand-off and tells the new session "
            "«a cycle stage owns this checkout — EnterWorktree before any file "
            "write»."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p9-brain-cyrillic-guard",
        found_by=FoundBy.CHECKER,
        repair_class="guard_addition",
        # was dev-ai-brain, dissolved into harden (selfheal f2)
        artifact_path=".claude/skills/harden-skill",
        status=RepairStatus.PROPOSAL,
        meta={"also": "/test-quality oracle note"},
        red_evidence=(
            "Retro 2026-07-18 §9: absolute brain promises («zero Cyrillic, "
            "always») are enforced by prose and kept leaking — the owner "
            "interrupted twice over Russian in brain files, and latinize_uzbek's "
            "test asserted not contains_cyrillic(latinize_uzbek(x)), a tautology "
            "scanning only U+0400-04FF, so 251 of 507 Cyrillic codepoints passed "
            "through green. Fix: dev-ai-brain self-review greps the brain DIFF "
            "for Cyrillic outside quoted human-visible strings; an ABSOLUTE "
            "promise needs a deterministic guard in the constraint layer; and a "
            "validator/detector's property-test oracle must come from an "
            "INDEPENDENT source, never the module's own predicate."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p10-complexity-gate",
        found_by=FoundBy.CHECKER,
        repair_class="gate_gap",
        artifact_path=".claude/skills/dry",
        status=RepairStatus.PROPOSAL,
        meta={"also": "dev-execute lint gate"},
        red_evidence=(
            "Retro 2026-07-18 §10: the SIZE ratchet counts '# noqa: C901/"
            "PLR09xx' LITERALS, not actual ruff violations, so a function pushed "
            "over threshold WITHOUT a noqa is invisible, and /lint is "
            "diff-scoped so an unchanged debt file is never re-flagged "
            "(compute_doctor_1st C901 12>10 and compute_doctor_2nd PLR0912 "
            "14>12 shipped green; main.py::lifespan is latently over on HEAD). "
            "Fix: count real C901/PLR09xx VIOLATIONS in the ratchet, and give "
            "dev-execute a 'pre-existing latent violation, unchanged by this "
            "diff → note-and-proceed in the ledger' branch."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p11-e2e-timeout-lock",
        found_by=FoundBy.CHECKER,
        repair_class="naked_promise",
        artifact_path=".claude/rules/testing.md",
        status=RepairStatus.PROPOSAL,
        red_evidence=(
            "Retro 2026-07-18 §11: testing.md §19 mandates pytestmark = [..., "
            "pytest.mark.timeout(30)] on every E2E module but nothing enforced "
            "it, so a hung E2E hangs the whole suite instead of failing it; a "
            "sweep found 8 live violations (both doctor scenario modules plus 6 "
            "pre-existing potential/lab ones). Fix: a drift-lock walking "
            "tests/apps/*/scenarios/test_*.py asserting the marker, with §19 "
            "pointing at it. NOTE: the rule-guards session 2026-07-20 reports "
            "tests/test_scenarios_have_timeouts.py now EXISTS — re-verify "
            "before repairing; this row may already be closed."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p12-wiring-test-clause",
        found_by=FoundBy.CHECKER,
        repair_class="process_skill_edit",
        artifact_path=".claude/skills/dev-plan",
        status=RepairStatus.PROPOSAL,
        meta={"also": "dev-execute"},
        red_evidence=(
            "Retro 2026-07-18 §12: unit tests mock the substrate, so a "
            "session-continuity pointer or a concurrency predicate has NO "
            "verification class between 'unit with mock' and live human "
            "acceptance (f5 shipped a doctor dialog with no working multi-turn "
            "memory — session_store=None, key = group chat id; f5a's "
            "_queue_non_empty predicate was semantically wrong yet all 17 unit "
            "tests passed). Fix: a plan-SPECIFIED continuity/concurrency "
            "predicate owes ONE deterministic wiring test against the REAL "
            "substrate, stubbing only the outermost transport."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p13-brain-skill-trigger",
        found_by=FoundBy.OWNER,
        repair_class="covered_by_construction",
        # was dev-ai-brain, dissolved into harden (selfheal f2)
        artifact_path=".claude/skills/harden-skill",
        status=RepairStatus.WAITING,
        meta={
            "covered_by": (
                "selfheal-f2 harden reform (dev-ai-brain dissolves into harden; "
                "mechanical path trigger)"
            )
        },
        red_evidence=(
            "Retro 2026-07-18 §13 (owner-added): the knowledge-sync gate lists "
            "dev-ai-brain for 'any LLM-surface brain', but the decision 'does "
            "this phase touch a brain?' is recall-based judgement made at "
            "session end, so a small brain edit inside a large diff ships "
            "without the skill's self-review pass. Direction: make the trigger "
            "MECHANICAL — if the phase diff touches any brain-owned path, the "
            "stage MUST invoke dev-ai-brain and the ledger names the "
            "invocation. The skill's CONTENT rework waits for the owner's own "
            "direction."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p14-right-size-testing",
        found_by=FoundBy.OWNER,
        repair_class="covered_by_construction",
        artifact_path=".claude/skills/dev-execute",
        status=RepairStatus.WAITING,
        meta={
            "covered_by": (
                "selfheal D24 goal-function hypothesis (targeted test groups; "
                "trend-verified)"
            )
        },
        red_evidence=(
            "Retro 2026-07-18 §14 (owner-added): testing effort is not scoped "
            "to the moment — full-suite runs happen where a tight subset would "
            "do (mid-task loops) while debt only the full run catches surfaces "
            "late, forcing repeat full runs at Post-work; window signal is "
            "Execute output tokens +121% vs baseline. Direction: define WHICH "
            "scope runs WHEN, once, in the stage skills — tight subset while "
            "iterating, ONE full pytest tests/ at the task green claim, full "
            "suite at Post-work steps 0 and 7 only. Wording to be agreed "
            "per-point with the owner."
        ),
    ),
    RepairSeed(
        seed_key="retro18-p15-first-pass-clean",
        found_by=FoundBy.OWNER,
        repair_class="covered_by_construction",
        artifact_path=".claude/skills/dev-plan",
        status=RepairStatus.WAITING,
        meta={
            "covered_by": (
                "selfheal D24 goal-function hypothesis (plan-level typed "
                "signatures; trend-verified)"
            )
        },
        red_evidence=(
            "Retro 2026-07-18 §15 (owner-added): lint/type debt is created at "
            "writing time and paid at Post-work (the 29/62-error piles of §3), "
            "and the owner has TWICE declined end-of-Execute lint gates — so "
            "the lever is UPSTREAM at Plan, not another checker. Candidate "
            "levers: plan code blocks carry exact typed signatures for "
            "everything a task creates (including test helpers/fixtures, where "
            "the piles live); plan self-verify checks its own code blocks would "
            "pass ruff/mypy; GROUND-TRUTH covers the typed surface the task "
            "touches. Wording to be agreed per-point with the owner."
        ),
    ),
)

SEED_REPAIRS: tuple[RepairSeed, ...] = _K_REMAINDER + _RETRO_PROPOSALS


async def seed_repairs(pool: asyncpg.Pool) -> int:
    """Insert every seed row that is not already queued; return how many."""
    logger.info("repairs_seed_started", run_label="f1-provision")
    store = SelfhealStore(pool)
    inserted = 0
    for seed in SEED_REPAIRS:
        if await store.insert_repair_seed(seed) is not None:
            inserted += 1
    logger.info(
        "repairs_seed_completed",
        run_label="f1-provision",
        inserted=inserted,
        total=len(SEED_REPAIRS),
    )
    return inserted


async def _main() -> None:
    setup_logging(json_logs=False)
    async with open_selfheal_pool() as pool:
        inserted = await seed_repairs(pool)
    print(f"repairs inserted: {inserted} of {len(SEED_REPAIRS)}")


if __name__ == "__main__":
    asyncio.run(_main())
