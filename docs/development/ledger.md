# Ledger — tooling-dry · Design (2026-07-08)

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL, full chain; concept pre-agreed (seed doc), Design resolves §8 tails.
- [x] Step 2 (Appetite): DONE — one session/day; spikes timeboxed to minutes each.
- [x] Step 3 (Discover): DONE — repo read IN FULL: 4 dev-* SKILL.md + dev-hand-off, `require-selfverify.sh` + `dev-ledger-gate.sh` + `settings.json`, `tests/boundary_helpers.py`, `card_ops.py`, `send_service.py:330-390`, `pyproject.toml`, `.dockerignore`, libs inventory (19 pkgs/114 modules), `installed_plugins.json` (skill-creator present). External-dependency checks (authoritative/live): ast-grep 0.44.1 run via `uvx --from ast-grep-cli` · jscpd 5.0.12 run via `npx -y` (Node v22.22.1) · grimp 3.15 via `uv run --with grimp` · Ponytail URL via WebFetch (77.8k★ confirmed) · `/usr/bin/sg` = util-linux, NOT ast-grep. SPIKES (`others/spike-dry/`, all run 2026-07-08): ast-grep — wrong-CWD silent 0-hits/exit 0 reproduced, warning→exit 0 / error→exit 1, gitignore-walker skip, `[Missing]` FN class, `--skip-snapshot-tests` semantics; jscpd — config `path` resolves config-relative (silent 0 files), weak 86 clones/107 ms, `fragment` empty 85/85, `position` = byte offset, pair slices non-identical (60-63/85) → union-find grouping; grimp — 536-module graph in 0.04 s, `group_sender` 11 consumers all apps.lab, file:line details. Owner confirmation of a research plan: N/A — owner's session brief mandates autonomous verify-mode; web research base pre-done at concept (7 agents, seed §5).
- [x] Step 4 (Define): DONE — design §1 (drivers/success/out-of-scope).
- [x] Step 5 (Clarify): DONE — every seed-§8 tail enumerated and resolved in design §2 (15-row decision table); owner questions = 0 per the session brief (only LOCKED-breaking findings may escalate; none found).
- [skip] Step 6 (Brainstorm skill): SKIPPED — the approach is LOCKED by the owner-approved concept; only per-tail 2-option calls remained (weighed in §2 with reasons); `superpowers:brainstorming`'s approval discipline requires owner interaction, excluded by the brief.
- [skip] Step 7 (Weighted matrix): SKIPPED — no ≥3-option ≥4-criteria decision existed; per-tail choices are 2-option with one dominant criterion (reasons stated in §2).
- [x] Step 8 (Grill): DONE — design §5: ≥5 failure causes + red-team + inversion + prerequisite feasibility (skill-creator plugin verified installed, fallback stated); pre-mortem SKILL read, its full workflow N/A for a doc-only phase (observation row logged), its fragility catalogue applied → 3 fixes (baseline `schema` field · orphan-card lock · mode into config).
- [x] Step 9 (Write doc): DONE — `docs/development/plans/2026-07-08-tooling-dry-design.md` (§1–§7, numbered changes 1–12, part-5 diff texts §4.8).
- [x] Step 10 (Self-review): DONE — design §6 (contradiction/duplication/scope/assumption pass; 2 concept sketches corrected on evidence and marked).
- [x] Step 11 (Finish): DONE — owner-mandated adversarial refuter run INSTEAD of live owner review (session brief): fresh zero-context agent, blind authorship, evidence-mandatory → 6 findings, ALL fixed inline (§5.12); ledger written; hand-off `docs/development/handoff/tooling-dry.md` created (NEXT: Plan); backlog row synced; committed.

---

## Maintenance — orphan deletion (conveyor-1-fix-2b Post-work follow-up, 2026-07-08)

Owner-ordered ("удали оба") after the fix-2b Post-work surfaced both files as backlog-orphans.
Appended, not overwriting the tooling-dry ledger above — a separate, non-cycle maintenance commit.

- [x] citation-sweep: `2026-07-02-whatsapp-meta-setup-owner-checklist.md` · `2026-06-25-medtrack-conduit-reuse-plan-archive.md` → grepped across `docs/ .claude/ ai/ apps/ libs/ tests/`. **3 live hits found and repointed** (they were NOT dangling orphans): `handoff/whatsapp-intake.md:11` + `:95` (the runbook a PENDING phase names as its go-live prerequisite) and `plans/2026-06-18-lab-system-unified-design.md:23` (cites the archive as its full engineering layout). All three now resolve via `git show 0ccdf97d:<path>`. Zero hits in `.claude/` or `ai/` → no owner-governed citation touched. Both files were git-tracked, so `git log` is a real archive.
- [x] Same commit also repoints the THIRD stale `libs/logging_config.py` citation (`tests/mock_server/helpers.py:187`) found by a repo-wide grep after `78af6dc4`; the old path now has zero hits outside `.git/.venv/others`.
