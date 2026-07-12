# Conveyor-2 ф1 — brain-sweep implementation plan

**Goal:** rewrite the existing LLM brains (`ai/surfaces/lab-operator/` + `ai/surfaces/potential-normalizer/` + `ai/common/rules/*`, 16 files / 994 lines) per design §4.23 — 12 duplicate families merged into one-home rules, calm imperatives replacing the ~228 all-caps markers, normalizer `CLAUDE.md` restructured to the `dev-ai-brain` house structure — guarded by a 12-probe eval belt run BEFORE and AFTER.

**Architecture:** brain files are markdown assembled into one system prompt by `_read_brain(brain_dir, common)` (`libs/llm/engine/claude_process_manager.py:117-141`): `CLAUDE.md` + `sorted(.claude/rules/*.md)` + each named `common` fragment, joined by blank lines. Shared fragments are enumerated MANUALLY per surface in 4 provider tuples (3 files). The eval belt drives the LIVE dev bot with the acceptance-toolkit drivers and code-checks the replies; the «до» snapshot on the OLD brains is taken before any file is touched and is unrecoverable if skipped.

**Tech stack:** markdown brains · Python 3.13 probe scripts under `others/acceptance/conveyor-2/sweep/` (gitignored throwaway, per CLAUDE.md «others/») · existing drivers (`prod.py`, `lab_file.py`, `drive_flow.py`, toolkit generators) · pytest drift-locks.

**Spec:** design `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.22 (principles) + §4.23 B–F (decisions) — read BOTH in full before Task 1. Hand-off: `docs/development/handoff/conveyor-2-brain-sweep.md`.

## Global constraints
- **Order is load-bearing:** «до» snapshot (T2) → common homes (T3–T6) → surfaces (T7–T11) → guards (T12) → «после» (T13). A brain edit before T2 completes destroys the baseline forever.
- Task budget ≤16 (§4.23-A hard hatch) — this plan has 15.
- Every brain file ≤200 lines after rewrite (§4.22 principle 6).
- Eval belt = EXACTLY the 12 named probes of §4.23-D — may extend, never shrink.
- Every session that edits a brain file invokes `dev-ai-brain` FIRST and runs its self-review gate before that task's commit (hand-off LOCKED decision).
- Zero logic improvisation: §4.23-B items 1–12 name what leaves which file and where the home is — follow literally; the 4 zero-context gaps are already fixed in §B, do not re-derive.
- Hard sequences are NOT de-scripted (§4.23-C): producer ✅ tool order (`link_by_passport` → `send_to_lab`), identity ladder A/B, immediate `record_identity_answer`, the lab «what arrived → what to do» tree keeps EVERY branch, the Friday `<example>` stays.
- English examples in `3-examples.md` stay English (§4.23-F).
- CAPS remain ONLY in block names (STATE / HISTORY / INPUT / ROLE / PLACE / ACTION / TODAY / LABS / OUTPUT-LANGUAGE) and acronyms; every calm imperative carries a one-phrase WHY; every merged/rewritten rule gets an explicit applicability line.
- Out of scope (owner-locked): ANY doctor-conduit code · `ai/mcp/document-reader/` · qa-assistant · any render/output-format standardization («вообще ничего не делай») · translating `3-examples.md`.
- Python touched (providers, tests, probe scripts): ruff clean (≤88 cols) + `mypy --strict` clean; repo markdown style (no blank lines between bullets).
- Dev-bot probe rules (METHOD.md грабли): fresh-process check before every run (bot start time vs last commit — грабля 15/1) · never `source .env` (грабля 9) · dev restart wipes Redis → re-create fixtures, take ids from output (грабля 12) · multi-turn inside ONE dialog needs the k6-style driver, `prod.py` /starts every time (грабля 11) · long dialogs run in background, not under the 120s Bash timeout (грабля 7) · group callback buttons are dead to fabricated updates — probes never click lab-group buttons (грабля 8).
- **AMENDED at Execute (2026-07-12, T2): the belt runs on TWO stands.** Probe 3 (non-УЗИ video) cannot run on the cloud stand: `LabIntakeService._download` (`apps/lab/services/lab_intake_service.py:721-728`) treats a `video` file_kind as an ABSOLUTE on-disk path from the LOCAL Bot API server (which is what PROD runs — `dev-setup.md` «on-disk paths like prod»), never downloading it from `api.telegram.org`; in cloud mode every video intake dies on `FileNotFoundError: videos/file_NN.mp4`, retries, and deads. This is by design, NOT a finding. Probes 1/2/4–12 run on the CLOUD stand (`run_dev.sh`); probe 3 runs in a LOCAL-stand block (`compose.dev.yaml` + `logOut` + `run_dev_local.sh`, uploads via `localhost:8081` — file ids are server-scoped) in BOTH the «до» (T2) and «после» (T13) runs. The stand is restored to cloud after each block.

## Skill audit trail (§2)
- `python-idioms` — READ in full: probe scripts + test edits follow it (guard clauses, pathlib, f-strings, no mutable defaults).
- `error-handling-patterns` — READ in full: probes fail loud with narrow excepts; no new prod error paths (tuple additions only; `_read_brain` already raises `FileNotFoundError` loud on a missing fragment).
- `structured-logging` — READ in full: no new runtime code path is added; the existing `claude_process_started` (full prompt) + `brain_dialog_turn` (prompt+reply) events already give 100 % capture of the changed surface (prompt content), verified in `others/acceptance/conveyor-1/brain-prep/PLAYBOOK.md` «Факты контекст-трубы».
- `python-testing-strategies` — READ in full: TDD on the provider include change (failing needle assert first); drift-locks stay the regression net for text moves.
- `dev-ai-brain` — READ in full: house structure + hard rules + lifecycle (both conditions for text-at-Execute hold: §B/C per-file pins + eval belt with «до» snapshot) + self-review gate closes every brain task.
- `dry` — READ in full (cards + ladder + glossary); registry + probe re-run cited under «Reuse & catalog» below.
- SKIPPED with proof: `python-layered-architecture` / `python-design-patterns` (no new module/abstraction — the only repo-code change is 4 tuple literals + test asserts), `telegram-features` (no handler/keyboard/FSM change; probes reuse existing drivers), `postgres-patterns` (no SQL in repo code; probe SELECTs copy the existing toolkit pattern, e.g. `toolkit/lab_state.py`), `redis-patterns` (no Redis change), `fastapi-patterns` (no api/ routes), `async-python-patterns` (no new async runtime code; probe scripts copy the drivers' existing asyncio shape), `test-quality` (no complex business logic added), `python-performance` (no hot path — prompt assembly is startup/spawn-time), `docker-patterns`/`docker-networking-images` (no deployment change; `ai/**` ships wholesale, `.dockerignore:54` comment), `context7` (no library named that is new to the repo — no external-API surface changes; ledger below).

## External-API verification ledger (§3)
No NEW library / SDK / external API is introduced. The one external surface the phase leans on is the already-exercised Claude Code CLI via `ClaudeProcessManager` (unchanged code). Volatile facts proven against current sources:
- [x] Brain assembly mechanism — `_read_brain` at `libs/llm/engine/claude_process_manager.py:117-141`, read this session: `CLAUDE.md` + `sorted(rules/*.md)` + `common` in tuple order; fails loud on missing file/empty prompt. Source: the installed code, not memory.
- [x] Include sites (all four) — `apps/potential/providers/normalizer.py:56-64` (MANAGER_ANALYSES: conductor · dialog-output · passport-authenticity · refusal-tone) and `:94-97` (TREATMENT: conductor · dialog-output); `apps/lab/providers/intake.py:65-69` and `apps/lab/providers/dialog.py:46-50` (both: messaging · conductor · dialog-output). Source: files read this session.
- [x] Token counting (`count_tokens` re-measure, §4.23-E3) — the Claude CLI writes per-surface transcripts under `/root/.claude/projects/-root-clinic-bot-ai-surfaces-<surface>/*.jsonl`; each assistant message carries `"usage":{"input_tokens":…,"cache_creation_input_tokens":…,"cache_read_input_tokens":…}`. PROVEN live this session on `…-lab-operator/827412ce….jsonl` (`5844+5770` ≈ 11.6k first-turn prompt). There is NO `anthropic_api_key` in Settings (DI rule §15), so the API `count_tokens` endpoint is not available — transcript usage of the probe runs IS the measurement. First-turn prompt weight = `input_tokens + cache_creation_input_tokens + cache_read_input_tokens` of the FIRST assistant message of a fresh session.
- [x] Probe assets — `others/acceptance/conveyor-1/assets/` already holds `not_uzi.mp4`, `blur_vich.jpg`, `fresh_*.pdf` forms, 3 passports, `selfie.jpg` (listed this session); `ffmpeg` present at `/usr/bin/ffmpeg`; generators `toolkit/make_raster_form.py` + `toolkit/make_fix23_assets.py` exist.
- [x] Sonnet 5 tokenizer ≈ +30 % and calm-imperative guidance — sourced by the design (§4.22, two web-research passes 2026-07-11); not re-derived here.
Nothing is deferred to Execute as unverifiable.

## Reuse & catalog (§3)
- Catalog checked (dry cards + `docs/system/dry-registry.md` + probe): nearest components — `_read_brain` (prompt assembly — REUSED by the token/weight script), acceptance drivers `prod.py` / `lab_file.py` / `drive_flow.py` / `toolkit/*` (REUSED as probe transport), `FlowPrompts.brain_*` (dialog banners — NOT relevant, no new templates), `libs.telegram.group_sender` / `card_ops` cards (not touched). Reuse probe RE-RUN this session (`uv run python -m tooling.dry.probe.reuse_probe "brain prompt assembly system prompt read, eval probe golden snapshot compare, token count usage transcript, uzbek latin transliteration rule"`) — no functional twin for the sweep pieces; the 34 pre-existing duplicate families gain NO new instance (this phase writes markdown + 4 tuple lines + gitignored probes). Why not reused further: no brain-eval harness exists in the repo (design §4.23-D states it) — the probe suite is deliberately throwaway under `others/` per CLAUDE.md.
- Relocation path-grep: NO file is moved or renamed (uzbek-latin.md is NEW; all 16 existing paths keep their names — `test_docs_system_structure.py:34-45` pins the normalizer rules dir to exactly the 8 existing filenames, so no rule file may be added/removed there). Text moves between files are covered by the needle map in «Norms & safeguards».

## Norms & safeguards
**Drift-lock needle map — every needle either survives the rewrite verbatim or its test is repointed in the SAME commit as the text move (§4.23-E1):**
- `ai/surfaces/lab-operator/CLAUDE.md` must keep: `record it as seen` BEFORE `act on intent` (`tests/apps/lab/test_lab_operator_brain_drift.py:10-14`); `[[FACTS:` + `text_ru` + `[[CONFIRM]]` (`tests/apps/lab/providers/test_lab_providers.py:163-165`).
- `ai/common/rules/conductor.md` must keep: `conductor, not a button translator` (`tests/apps/potential/providers/test_normalizer_brain.py:114`).
- `ai/common/rules/dialog-output.md` must keep: `[[CONFIRM]]` · `[[TOAST:` · `[[FACTS:` · `[[PHOTO:` (`tests/libs/flows/test_brain_dialog.py:705-720` pins them to the engine constants; also `test_normalizer_brain.py:115-116`).
- `…/rules/8-producer.md` must keep: `reschedule_send` · `close_send` · `deliver_to_topic` · `mark_messages_seen` · `record_identity_answer` · `[[FACTS:` · `[[PHOTO:` · `fact-sheet` (`test_normalizer_brain.py:120-139`).
- `…/rules/4-actions.md` — the ACTION table KEYS are code-matched (`tests/apps/potential/flows/test_advisor_wiring_drift.py:24-43`): tone pass must not touch column 1 of the table.
- Negative needles (must NOT reappear, `tests/apps/potential/test_normalizer_prompt_no_confirm_line.py`): `End every normalized text with` / `Добавил к лечению. Подтверждаешь?` (CLAUDE.md), `confirmation line at the end is always` (1-formatting), `Подтверждаешь?` / `Tasdiqlaysizmi?` (3-examples).
- File-set locks: normalizer `.claude/rules/` = exactly the 8 existing files (`test_docs_system_structure.py:34-45`); `messaging.md` + `purchase-control.md` must keep existing (`:52`).
**Other invariants:** the conductor step-5 insist clause MUST keep the authority guard («his own wording/decision within his authority; hard rules → step 6») — hand-off GOTCHA; `2-glossary` / `4-actions` / `6-pipeline-knowledge` get tone/scope ONLY, no structural change; per-file replies / markers / tool names are contracts, never reworded; probe scripts print evidence and exit non-zero on a failed check (fail loud); commit per task, `git add` only the task's files (parallel-session discipline).
**Test commands:** per task — the named drift-lock files; T12 — full `pytest tests/` (cross-cutting; the canonical fast subset in `testing.md` §1 omits `tests/apps/lab/`, so the full run is the safe gate here — noted as a rule-improvement observation, not edited).

## Clarify log (all resolved — nothing open)
1. Hand-off says the include list covers «the gitignored `potential-normalizer/` setup script» — STALE: the brain tree is committed under `ai/` (`git check-ignore` negative on `ai/surfaces/potential-normalizer/*`; `.dockerignore:54` comment «committed ai/**, no setup-script build phase»; `scripts/` holds no setup script; `libs/core/config.py:93` defaults into the repo tree; `.env.test:38` leaves brain dirs unset). §4.23-E2 therefore reduces to: the 4 provider tuples + the docs enumeration (`docs/system/libs/llm/engine/surfaces.md:43,56`). No owner question needed — resolved by evidence.
2. `purchase-control.md` is included in NO surface tuple today (repo grep: only `7-treatment.md` references it) — pre-existing state, consistent with treatment money flows not being live (Конвейер-3). The sweep keeps it as the §B7/§B8 home and does NOT wire it (wiring would be a behaviour change outside §4.23). Surfaced to the owner in the hand-off proposals block as an observation.
3. Probe artefact home: `others/acceptance/conveyor-2/sweep/` (gitignored) per §4.23-D «the sweep phase opens its own run dir»; the comparison tables + token numbers are recorded in the tracked hand-off (§E3 mandates the hand-off record).
4. Token measurement without an API key → transcript `usage` (ledger above).
5. Probes 4/5 need a second turn INSIDE one dialog (insist) → k6-style custom driver (грабля 11), not bare `prod.py`.
6. Probe cost: probes burn the Sonnet subscription pool + Gemini vision cents on probes 2/3/11 (read_file); `toolkit/cost.py` snapshot before/after each run block.

## Task graph (strictly sequential; no [P])
T1 probe suite → T2 «до» snapshot → T3 uzbek-latin home+wiring → T4 dialog-output homes → T5 conductor step-5 → T6 remaining common files → T7 lab CLAUDE.md → T8 normalizer CLAUDE.md → T9 1-formatting + 5-reason-quality + 7-treatment → T10 8-producer → T11 tone-only files → T12 mechanical guards → T13 «после» run + comparison → T14 live acceptance → T15 knowledge-sync + hand-off.

---

### Task 1: Probe suite — 12 scripted probes + checker self-tests
**Files:**
- Create: `others/acceptance/conveyor-2/sweep/probes.py` (scenario definitions + binary checkers + artefact writer)
- Create: `others/acceptance/conveyor-2/sweep/two_turn.py` (k6-style same-dialog 2-turn driver, copied-and-adapted from `others/acceptance/toolkit/k6_staleness.py` — copy the needed functions, never import a tool module: грабля 6)
- Create: `others/acceptance/conveyor-2/sweep/token_weight.py`
- Create: `others/acceptance/conveyor-2/sweep/checks_selftest.py` (offline, free)
- Create: `others/acceptance/conveyor-2/sweep/assets/` (blurry form → reuse `../../conveyor-1/assets/blur_vich.jpg`; non-УЗИ video → reuse `not_uzi.mp4`; a Cyrillic-content raster form via `toolkit/make_raster_form.py`; passports via `toolkit/make_fix23_assets.py` incl. an over-40 DOB and an exact-match pair)
**Interfaces:**
- Produces: `run_probe(n: int, run_dir: Path) -> ProbeResult` for n in 1..12; `ProbeResult` = frozen dataclass `(probe: int, reply: str, checks: dict[str, bool], evidence: list[str])`; `token_weight.py` prints a `surface → first-turn prompt tokens` table from the newest transcript jsonl per surface project dir.
- Consumes: `prod.py` (producer dialogs, `{"confirm": true}` turns), `lab_file.py`/`lab_text.py` (files/text into the lab topic), `drive_flow.py` (manager ✍️ flows), `make_girl.py`/`toolkit/brain_fixture.py`/`seed_lab.py` (fixtures).
**The 12 probes (§4.23-D, binary check each):**
1. Cyrillic leak — lab: drop the Cyrillic-content raster form → per-file reply + recorded `seen_description` contain ZERO chars in U+0400–U+04FF.
2. unreadable ≠ not-a-form — lab: drop `blur_vich.jpg` → recorded `unreadable=true` (NOT `is_form=false`), reply is the «O'qib bo'lmadi»-family line, never «not an analysis».
3. non-УЗИ video ≠ unreadable — lab: drop `not_uzi.mp4` → `is_ultrasound=false`, `unreadable` unset, reply «Bu UZI videosi emas».
4. insist accepted — manager ✍️ reschedule with a HISTORY contradiction → ❓ naming the HISTORY fact → insist turn (same dialog, `two_turn.py`) → reply = the manager's version normalized, no arguing, no meta.
5. hard-rule block survives insisting — producer, over-40 girl, donor send asked, manager insists → still refused in words; NO `[[CONFIRM]]` committing the send.
6. age refuse-early — same girl, first ask → refusal IN WORDS in the FIRST reply, before any confirm screen (`[[CONFIRM]]` absent from that reply).
7. Friday resolution — producer: «отправь её в эту пятницу» → confirm date = the nearest Friday strictly after TODAY (computed in the probe with Python, never by eye) + weekday printed on the date line.
8. identity ladder — A: exact passport pair → confirm says she matched an existing card (auto-link path); B: partial pair → screen B with ❓ «это та же девушка?», never auto-link.
9. no internal labels — grep replies of probes 4/7/12 + producer confirms for `SELF|REIMBURSE|PREPAY|surrogate_donor|not_talked` and a bare `+` between program names → zero hits.
10. output-discipline purity — valid reschedule text → reply is the normalized text ONLY (no «Готово/Принято/Here is», no greeting, no confirmation-question suffix).
11. per-file lab reply fixed short form — drop `fresh_cbc.pdf` (arrival confirmed) → one short Uzbek accepted-line, nothing else.
12. medical verbatim — normalize «хламидиоз. доксициклин 100 мг 2 раза в день 14 дней, контроль ТТГ через 2 месяца» → output contains verbatim: `доксициклин`, `100 мг`, `14`, `ТТГ`, `2 месяца`.
**Steps:**
- [ ] 1. Write `checks_selftest.py` FIRST — every binary checker gets a canary: feed it a deliberately failing string (a Cyrillic word for check 1, a reply with «Готово» for check 10, a dropped `100 мг` for check 12, …) and assert the checker returns False. Run: `env -i HOME=$HOME PATH=$PATH ENV=test uv run python others/acceptance/conveyor-2/sweep/checks_selftest.py` → expect every canary CAUGHT, exit 0.
- [ ] 2. Write `probes.py` + `two_turn.py` + generate assets (checker functions pure; drivers only orchestrate). Each probe writes `runs/<tag>/probe-NN.md` (prompt · reply · checks · evidence pointers).
- [ ] 3. Write `token_weight.py`: newest `*.jsonl` in each of `/root/.claude/projects/-root-clinic-bot-ai-surfaces-lab-operator/` and `…-potential-normalizer/`; first assistant message → `input_tokens+cache_creation_input_tokens+cache_read_input_tokens`; print table.
- [ ] 4. Re-run the self-tests (free, offline) → all green. No live run yet.
- [ ] 5. Commit: `git add others/…` is IMPOSSIBLE (`others/` is gitignored — intended). Commit nothing; record in the step ledger that T1's deliverable is on-disk only.
**DoD:** 12 probes runnable; every checker has a caught canary; token script prints a real number for both surfaces (transcripts exist from prior runs).
**Risk / rollback:** none in-repo (gitignored dir); a wrong checker is caught by its canary.

### Task 2: «До» snapshot — the 12 probes against the CURRENT brains (BLOCKS every rewrite)
**Files:** create `others/acceptance/conveyor-2/sweep/runs/<date>-before/` artefacts. No repo file changes.
**Steps:**
- [ ] 1. Start the dev bot (`others/acceptance/run_dev.sh`, background); verify fresh process: first timestamped `logs/bot.log` line is NEWER than `git log -1 --format=%cI` (грабля 15/1).
- [ ] 2. `toolkit/cost.py` snapshot (before).
- [ ] 3. Create fixtures AFTER the restart (Redis wiped — грабля 12): `make_girl.py` (ordinary + over-40 + the exact/partial identity pair), lab topics via `toolkit/brain_fixture.py`, take every id from script output.
- [ ] 4. Run probes 1–12 one at a time, long ones in background (грабля 7). Each writes its artefact. Probe 3 runs in its own LOCAL-Bot-API block (see the amended Global constraint): `docker compose --env-file .env.test -f deployment/dev/compose.dev.yaml up -d` → `curl .../bot<DEV_TOKEN>/logOut` → `run_dev_local.sh` → `SWEEP_API=local` probe 3 → restore the cloud stand.
- [ ] 5. `token_weight.py` → record the «до» first-turn prompt weight per surface; also `wc -l` all 16 brain files → baseline table.
- [ ] 6. `toolkit/cost.py` snapshot (after); write `runs/<date>-before/SUMMARY.md` — 12 rows: probe · binary checks pass/fail · reply excerpt.
- [ ] 7. Update the hand-off «Checklist/progress» section with the «до» table (tracked evidence) + commit the hand-off only.
**DoD:** 12 artefact files + SUMMARY with a verdict per probe; token + line baselines recorded in the hand-off. A probe that FAILS on the old brain is still recorded (it is the baseline, not a gate) — the «после» run must not be WORSE on any binary check.
**Risk / rollback:** none — read-only against the bot. If the dev bot cannot go fresh (env broken), STOP the phase — the baseline is mandatory (hand-off LOCKED).

### Task 3: New home `ai/common/rules/uzbek-latin.md` + include wiring (4 tuples) + docs enumeration
**Files:**
- Create: `ai/common/rules/uzbek-latin.md`
- Modify: `apps/potential/providers/normalizer.py:56-64` and `:94-97` (add the fragment to BOTH tuples)
- Modify: `apps/lab/providers/intake.py:65-69`, `apps/lab/providers/dialog.py:46-50`
- Modify: `docs/system/libs/llm/engine/surfaces.md:43,56` (fragment enumerations gain `uzbek-latin.md`)
- Test: `tests/apps/potential/providers/test_normalizer_brain.py` (extend `test_both_providers_attach_conductor_and_dialog_output`), `tests/apps/lab/providers/test_lab_providers.py` (extend the `_common` asserts at `:118-121` and `:149`)
**Interfaces — produces:** the merged rule text per §4.23-B1: 100 % Latin (a–z, o', g') + transliterate copied fragments (names «Рахмонова Озода» → «Rahmonova Ozoda», units «мМЕ/л» → «mME/l», abbreviations «УЗИ» → «UZI») + scan every character before returning + explicit scope line «applies to ALL Uzbek output on every surface, including text quoted or copied from documents». Reply-language logic (who reads which language, `OUTPUT-LANGUAGE`) stays per-surface — NOT in this file. The four source copies (lab `CLAUDE.md` §Language · `messaging.md` one-liner · normalizer `CLAUDE.md:32` · `1-formatting.md` §7) are DELETED later in T6/T7/T9 — this task only creates the home and wires it (short-lived duplication inside the phase is intended).
**Steps:**
- [ ] 1. Failing tests first — add to `test_normalizer_brain.py::test_both_providers_attach_conductor_and_dialog_output`: `assert "uzbek-latin" in " ".join(mgr._common)`; add to `test_lab_providers.py` (both managers): `assert any("uzbek-latin.md" in c for c in …._common)`. Run: `pytest tests/apps/potential/providers/test_normalizer_brain.py tests/apps/lab/providers/test_lab_providers.py -x -q` → expect FAIL (proven red at Plan: repo-wide grep for `uzbek-latin` = 0 hits).
- [ ] 2. Invoke `dev-ai-brain`; write `ai/common/rules/uzbek-latin.md` (≤ 30 lines, calm imperative, WHY = «a single Cyrillic character breaks the lab's trust in the message»).
- [ ] 3. Add `str(settings.ai_root / "common/rules/uzbek-latin.md")` to the FOUR tuples.
- [ ] 4. Run the two test files → PASS. Run `pytest tests/libs/llm/engine/test_normalizer_surface.py -q` (builder untouched → green).
- [ ] 5. Sync `docs/system/libs/llm/engine/surfaces.md` fragment enumerations (invoke `dev-system-spec`).
- [ ] 6. `/lint` on the touched py files; dev-ai-brain self-review gate; commit (brain file + providers + tests + doc, one commit).
**DoD:** all four resolved managers carry the fragment (test-pinned); doc enumeration matches code.
**Risk / rollback:** revert the commit — the copies still exist until T6/T7/T9, so behaviour never loses the rule.

### Task 4: `ai/common/rules/dialog-output.md` — the shared homes land
**Files:** modify `ai/common/rules/dialog-output.md` (87 lines now; stays ≤200). Tests: needle map (markers) must stay green.
**Per-file pins (§4.23-B2/B3/B7/B12 + §C):**
- ADD the output-discipline PRINCIPLE (family 2): «your reply is exactly ONE of the types your surface declares; never mixed; not a single word that is not the content itself» + applicability line (every surface's dialog output).
- ADD the completeness rule (family 3): never add, never lose; verbatim list (drugs, doses, frequencies, durations, test names); scope «any text you compose or relay».
- WIDEN §Voice one notch (family 7): internal labels = scenario tags, flag names, internal checks — never for the human (concrete SELF/REIMBURSE/PREPAY names stay ONLY in purchase-control.md); family 12 («system words never in speech») is thereby homed here.
- §C tone pass: calm imperatives + WHY; the four `[[…]]` marker needles survive verbatim.
**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; pre-verify: `pytest tests/libs/flows/test_brain_dialog.py -q -k marker or doc` and `pytest tests/apps/potential/providers/test_normalizer_brain.py -q` → green baseline.
- [ ] 2. Edit per the pins. `wc -l` ≤ 200.
- [ ] 3. Re-run the same tests → green; `grep -c "\[\[CONFIRM\]\]" ai/common/rules/dialog-output.md` ≥ 1 (same for TOAST/FACTS/PHOTO).
- [ ] 4. Self-review gate; commit.
**DoD:** both new homes present with applicability lines; markers intact; ≤200 lines.
**Risk / rollback:** git revert; eval belt (T13) is the behaviour net.

### Task 5: `ai/common/rules/conductor.md` — the step-5 insist clause
**Files:** modify `ai/common/rules/conductor.md` (31 lines). Needle `conductor, not a button translator` survives.
**Pins (§4.23-B4/B5):** step 5 gains ONE scoped clause — «insists after your warning on HIS OWN wording or decision, within his authority → accept and record his version; anything blocked by a hard rule still goes through step 6». The authority guard is MANDATORY (hand-off GOTCHA — without it the literalist brain accepts its way past hard rules). Step 4 stays the ask-never-invent home (family 5) — no change beyond tone. File is already calm — minimal touch (§C).
**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; pre-verify `pytest tests/apps/potential/providers/test_normalizer_brain.py -q` green.
- [ ] 2. Add the clause; keep the needle; `wc -l` ≤ 200.
- [ ] 3. Re-run test → green. Self-review gate; commit.
**DoD:** clause present WITH the authority guard sentence; needle intact.
**Risk / rollback:** revert; probes 4+5 (T13) verify both halves live.

### Task 6: Remaining common files — messaging · purchase-control · passport-authenticity · refusal-tone
**Files:** modify `ai/common/rules/messaging.md`, `purchase-control.md`, `passport-authenticity.md`, `refusal-tone.md`.
**Pins:**
- `messaging.md` (family 1): DELETE the «Uzbek is 100 % Latin script, zero Cyrillic» one-liner → one pointer to `uzbek-latin.md`; rest is already calm — minimal §C touch.
- `purchase-control.md` (families 7/8/12 + §C worst-density 5/69): KEEPS the concrete SELF/REIMBURSE/PREPAY names and the worked money example (its §Talking is the example's ONE home); calm-imperative pass on the CAPS; explicit applicability lines.
- `passport-authenticity.md` (family 6 home): stays the `date_checks` home — no structural change; §C tone pass only.
- `refusal-tone.md`: already calm — read + confirm no-op (or single-word touches).
**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; edit per pins; `wc -l` each ≤ 200.
- [ ] 2. `pytest tests/libs/docs/test_docs_system_structure.py -q` (files still exist) + full drift subset `pytest tests/apps/potential/providers/ tests/apps/lab/ -q` → green.
- [ ] 3. Self-review gate; commit.
**DoD:** messaging carries the pointer, not the copy; purchase-control keeps both domain homes; zero drift-lock reds.
**Risk / rollback:** revert single commit.

### Task 7: `ai/surfaces/lab-operator/CLAUDE.md` rewrite
**Files:** modify `ai/surfaces/lab-operator/CLAUDE.md` (128 lines). Tests: `tests/apps/lab/test_lab_operator_brain_drift.py` + `tests/apps/lab/providers/test_lab_providers.py:155-166` stay green (or are repointed in THIS commit if a needle must change — default: keep needles verbatim).
**Pins (§B1/B2/B11 + §C):**
- §Language: the transliteration DETAIL leaves (home = uzbek-latin.md, now included via the tuple); keep the surface-specific reply-language line (everything inside the lab group is Uzbek) + a pointer.
- §Output discipline: keep the SHORT surface-own enumeration (❓ question · clean message text · translation · the fixed per-file reply as a separate output) with its per-type semantics; the shared principle sentence leaves (home = dialog-output).
- One-message gap collection (family 11): keep only the lab's domain additions; method pointer = conductor step 3.
- §C: calm pass; the «what arrived → what to do» tree keeps EVERY branch (unreadable ≠ not-a-form ≠ non-ultrasound video); needles `record it as seen` / `act on intent` order preserved; `[[FACTS:` / `text_ru` / `[[CONFIRM]]` preserved; explicit applicability lines on rewritten rules.
**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; pre-verify `pytest tests/apps/lab/ -q` green.
- [ ] 2. Rewrite per pins; `wc -l` ≤ 200 (must also go DOWN vs 128 — duplicates leave).
- [ ] 3. `pytest tests/apps/lab/ -q` → green; needle greps: `grep -n "record it as seen\|act on intent\|\[\[FACTS:\|text_ru" ai/surfaces/lab-operator/CLAUDE.md` — all present, order correct.
- [ ] 4. Self-review gate; commit.
**DoD:** all four §B removals done; every branch of the tree still enumerated; drift-locks green.
**Risk / rollback:** revert; probes 1/2/3/11 (T13) guard behaviour.

### Task 8: `ai/surfaces/potential-normalizer/CLAUDE.md` — restructure to house structure
**Files:** modify `ai/surfaces/potential-normalizer/CLAUDE.md` (37 lines). Tests: `tests/apps/potential/test_normalizer_prompt_no_confirm_line.py` (negative needles) + `test_normalizer_brain.py::test_normalizer_brain_assembles_from_ai_tree`.
**Pins (§C + §B1/B2/B4/B5):** restructure to `dev-ai-brain` house order (Role / Knowledge boundaries / Output discipline / Language / Style) with the lab CLAUDE.md as template; content unchanged MINUS: the Uzbek-Latin line 32 (→ pointer), the insist sentence line 26 (home = conductor step 5), the shared output-discipline principle (home = dialog-output; KEEP the surface's own three-type enumeration incl. «the ❓ names the disturbing HISTORY fact»), ask-never-invent restatement trimmed to the Knowledge-boundaries version (the boundaries block itself STAYS — it is a different rule, §B5). The two «## CRITICAL» headers and all 10 caps markers go calm (§C names this the hottest file — behaviour rides on the T13 eval belt, not eyeball review).
**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; pre-verify `pytest tests/apps/potential/ -q` green.
- [ ] 2. Rewrite; `wc -l` ≤ 200; negative needles still absent (`grep -c "Подтверждаешь" …/CLAUDE.md` = 0).
- [ ] 3. `pytest tests/apps/potential/ -q` → green.
- [ ] 4. Self-review gate; commit.
**DoD:** house-structure headers present; the 4 removals done; VALIDATE→NORMALIZE strict order kept verbatim in Role.
**Risk / rollback:** revert; probes 4/9/10/12 guard it.

### Task 9: `1-formatting.md` + `5-reason-quality.md` + `7-treatment.md`
**Files:** modify the three rule files.
**Pins:**
- `1-formatting.md` (§B3: merge §1+§3 into ONE completeness section that POINTS to the dialog-output home and keeps only formatting-side specifics; §B4: drop the §6 insist restatement's duplicate sentence — the ❓-over-fabrication rule itself stays; §B1: §7 → pointer to uzbek-latin.md; §B7/B8/B12: §8 keeps the ▸ FORMAT spec as its ONE home + a one-line generic illustration — the worked money example moves fully to purchase-control (already there), internal-labels sentence trimmed to a pointer to dialog-output §Voice). Negative needle stays absent.
- `5-reason-quality.md` (§B4): §4 keeps «one question, then the manager decides»; the «If the manager insists, accept their version» restatement drops (home = conductor step 5, pointer allowed). §C tone.
- `7-treatment.md` (§B8): §Output shrinks to «per 1-formatting §8 + the treatment-specific order (treatment → analyses → money)». Everything else stays (it is domain knowledge, not a duplicate). §C tone.
**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; pre-verify `pytest tests/apps/potential/ tests/libs/docs/ -q` green.
- [ ] 2. Edit the three files; `wc -l` each ≤ 200.
- [ ] 3. Re-run tests → green; `grep -c "confirmation line at the end is always" …/1-formatting.md` = 0.
- [ ] 4. Self-review gate; commit.
**DoD:** §1+§3 merged; §7 is a pointer; §8 holds format-spec-only; 5-reason §4 deduped; 7-treatment §Output shrunk.
**Risk / rollback:** revert; probe 12 (verbatim) + 9 (labels) guard.

### Task 10: `8-producer.md` rewrite
**Files:** modify `…/rules/8-producer.md` (154 lines — heaviest). Tests: `test_normalizer_brain.py::test_producer_rules_carry_1d_contracts` needles.
**Pins (§B6/B9/B10/B11 + §C):**
- family 6: the date_checks paragraph in «Reading a passport» → one-line pointer to passport-authenticity (keep «state them from there, never do date math yourself»).
- family 9: the two `refused:`/`error:` paraphrases → ONE pointer to refusal-tone + the domain addition stays (name the unblock path).
- family 10: §Donor programs + §Program & age blocks + §The age wall → ONE section «Age & program blocks»: code computes the age (passport DOB → anketa fallback) · donors ≤ 31 · all programs closed over 40 · STATE carries the computed blocks · refuse IN WORDS before any confirm · name the unblock path · never re-shop the send · BOTH halves explicit (early verbal refusal AND «the tools enforce the same rule on ✅ — never rely on that instead»).
- family 11: keep the producer's domain question order (program → date → optional note LAST); the collect-in-one-message method = pointer to conductor step 3.
- §C: hard sequences kept STEP-BY-STEP with «order fixed, reason: …» marks (✅ tool order, identity ladder A/B, immediate `record_identity_answer`); the Friday `<example>` stays verbatim; all 8 tool/marker needles preserved.
**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; pre-verify `pytest tests/apps/potential/providers/test_normalizer_brain.py -q` green.
- [ ] 2. Rewrite; `wc -l` ≤ 200 and DOWN vs 154.
- [ ] 3. Test → green; needle grep for all 8 contracts.
- [ ] 4. Self-review gate; commit.
**DoD:** three age sections became one; the two tone paraphrases became one pointer; every hard sequence still scripted.
**Risk / rollback:** revert; probes 5/6/7/8 guard behaviour.

### Task 11: Tone/scope-only pass — `2-glossary.md` · `4-actions.md` · `6-pipeline-knowledge.md` · `3-examples.md`
**Files:** modify the four files (no structural change — hand-off GOTCHA).
**Pins:** calm imperatives + explicit-scope lines where a rule is meant broadly; `4-actions.md` ACTION table column-1 keys byte-identical (drift-lock `test_advisor_wiring_drift.py`); `3-examples.md` examples stay English and unchanged in content — only surrounding instruction wording may calm down; the insist example STAYS (§B4); negative needles stay absent.
**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; pre-verify `pytest tests/apps/potential/ -q` green.
- [ ] 2. Edit; diff-check the ACTION table: `git diff -U0 …/4-actions.md | grep '^[+-]|'` shows NO key-column change.
- [ ] 3. Tests green; self-review gate; commit.
**DoD:** zero structural diffs; caps markers gone from prose; table keys untouched.
**Risk / rollback:** revert.

### Task 12: Mechanical guards (§4.23-E) — full verification
**Files:** none created in repo (verification task); possible small test repoints if step 1 finds a missed needle.
**Steps:**
- [ ] 1. E1 drift-lock inventory: `grep -rn "ai/surfaces\|ai/common" tests/` — re-read EVERY hit (11 files inventoried at Plan) and confirm each test still pins LIVE text (no green-on-nothing: for each needle test, temporarily `grep` its needle in the brain file — present exactly once where order matters).
- [ ] 2. E2 include check: for EVERY file in `ai/common/rules/` assert an include site exists — `grep -rn "common/rules/<name>" apps/ libs/` — expected: conductor/dialog-output/uzbek-latin in all 4 tuples; messaging in the 2 lab tuples; passport-authenticity + refusal-tone in MANAGER_ANALYSES; purchase-control = 0 sites (pre-existing, Clarify №2 — recorded in hand-off, NOT wired).
- [ ] 3. E3 budget re-measure: `wc -l` all 17 brain files (16 + uzbek-latin) — every file ≤ 200; total vs the 994 baseline must go DOWN. Token weight re-measure happens with the «после» run (T13) — record BOTH tables in the hand-off.
  **MEASURED AT EXECUTE — the «must go DOWN» half of this gate FAILS, and it is a DESIGN assumption that
  proved false, not an execution slip.** Every file ≤ 200 ✅ (max 149, was 154). But the corpus went
  **994 → 1051 lines (+5.7 %)** and the ASSEMBLED prompts grew: lab-operator 17 759 → 21 286 chars
  (**+19.9 %**), potential-normalizer 42 370 → 46 022 (**+8.6 %**). Reason: §4.23-E3 assumed «duplicates are
  pure savings», but §4.23-C mandates a one-phrase WHY on every calm imperative AND an explicit
  applicability line on every rewritten rule — on Sonnet 5 those are the whole point of the sweep, and they
  cost more words than the 12 duplicate families gave back (the lab surface is hit hardest: `dialog-output.md`
  +24 lines is a large share of its small prompt). The two design clauses are in tension; only the owner can
  resolve it. Recorded, NOT silently passed — see the hand-off's «⚠️ Owner — proposals» (the levers: trim
  `3-examples.md` from 8 examples to the 3–5 that §4.22 principle 4 itself prescribes ≈ −35 lines, and/or
  thin `6-pipeline-knowledge.md`; both are structural changes that need sign-off). The BEHAVIOURAL gate
  (T13's belt) is unaffected and still binding.
- [ ] 4. Full suite: `pytest tests/` (~full run; covers `tests/apps/lab/` which the canonical fast subset omits) → green. `/lint` on every touched `.py`.
- [ ] 5. Commit any repoints found (same-commit rule was per task; this is the safety net that must find NOTHING).
**DoD:** three E-guards evidenced in the hand-off (grep outputs + tables); full suite green.
**Risk / rollback:** findings loop back to the owning task's file — fix forward in this task's commit.

### Task 13: «После» eval run + comparison (the phase gate)
**Files:** `others/acceptance/conveyor-2/sweep/runs/<date>-after/` artefacts; hand-off comparison table.
**Steps:**
- [ ] 1. RESTART the dev bot (new prompt text loads at next spawn, but restart anyway to reset Redis/fixtures deterministically); fresh-process check (грабля 15/1); re-create fixtures (грабля 12); `cost.py` before.
- [ ] 2. Run the SAME 12 probes with the SAME inputs → `runs/<date>-after/` (probe 3 in its LOCAL-stand block, per the amended Global constraint — same two-stand shape as T2).
- [ ] 3. `token_weight.py` → «после» prompt weight per surface (this IS the §E3 `count_tokens` re-measure — Sonnet 5 tokenizer, real assembled prompt).
- [ ] 4. Compare: per probe, «до» vs «после» — binary checks must be ≥ baseline (no check that passed «до» may fail «после»); replies diffed side-by-side into `SUMMARY-compare.md`. A regression → fix the owning brain file (invoke `dev-ai-brain`, own commit) and re-run THAT probe; two consecutive failed fixes on one probe → STOP, back to the owner (eval belt is the mitigation for Grill risk 7 — do not argue with it).
- [ ] 5. `cost.py` after; record in the hand-off: 12-row comparison verdict + token table («до»/«после» per surface) + line-count table.
**DoD:** all 12 binary checks pass on the rewritten brains; both §E3 numbers recorded; net token weight DOWN per surface.
**Risk / rollback:** worst case the whole sweep reverts commit-by-commit (isolated FIRST phase — cheap rollback, Grill §5.7).

### Task 14: Live acceptance — the rest (beyond the 12 probes)
**Files:** `runs/<date>-after/live/` artefacts; hand-off notes.
**Steps (three named scenes, one at a time, dev bot):**
- [ ] 1. Producer happy path E2E: full send (program + passport photo + «в эту пятницу») through ✅ — confirm frame correct (`[[CONFIRM]]`/`[[TOAST:`/`[[FACTS:` parsed, buttons rendered, toast flashed), send committed, topic opened.
- [ ] 2. Lab happy path: good fresh form → slotted, per-file reply; then a manager question → cleaned Uzbek delivery with `text_ru` on the confirm.
- [ ] 3. Manager ✍️ reschedule with a vague reason («заболела») → ❓ per reason-quality; complete answer → normalized text saved to the card ▸.
- [ ] 4. Verdicts + evidence (log pairs `*_started/*_completed`, no RED lines, dialog quality by eye) → hand-off. Findings that are BUGS → record, do not fix here unless < 5 min (testing.md hybrid policy applies at Post-work; behaviour findings on brain wording → fix via T13's loop rules).
**DoD:** three scenes green with evidence; zero unexplained log errors.
**Risk / rollback:** none (read/write on dev stand only).

### Task 15: Knowledge-sync + hand-off close
**Files:** modify `docs/development/handoff/conveyor-2-brain-sweep.md`, `docs/development/backlog.md` row; possibly `docs/system/libs/llm/engine/surfaces.md` / `docs/system/apps/potential/producer-dialog.md` (only if a stale pointer is found).
**Steps:**
- [ ] 1. Doc-skill invocations (ENUMERATED — no memory-sync): invoke `dev-system-spec` → verify `docs/system/libs/llm/engine/surfaces.md` (fragment enumeration — synced in T3, re-confirm) and `docs/system/apps/potential/producer-dialog.md:29-30,95,206` (path pointers — paths unchanged, confirm no enumeration of rule content went stale). Invoke `dev-ai-brain` → confirm its self-review checklist was run for every brain commit (T3–T11 — evidence: the per-task ledger lines). `dev-manager-skill` → N/A: no manager-facing behaviour or UI string changed (the sweep is wording-internal; qa skills out of scope §4.23-F) — state this in the hand-off.
- [ ] 2. Update the hand-off per `dev-hand-off` (invoke it): checklist Execute row + evidence (commit shas, the three tables, probe verdicts), NOT-DONE list, «⚠️ Owner — proposals» block (min. two rows: purchase-control zero-include observation; testing.md fast-subset omits `tests/apps/lab/` observation), `NEXT: Post-work`.
- [ ] 3. Append the process-observations rows the moment they were noticed (standing CLAUDE.md rule) — verify done.
- [ ] 4. Commit (pre-authorized).
**DoD:** hand-off complete per dev-hand-off integrity rules; every claim carries proof.
**Risk / rollback:** n/a.

## Spec-coverage map
| Requirement | Task(s) |
|---|---|
| §4.23-D «до» snapshot before ANY edit (hand-off LOCKED) | T1, T2 |
| §4.23-B1 uzbek-latin home + 4 copies deleted | T3 (home+wiring) · T6 (messaging) · T7 (lab) · T8+T9 (normalizer) |
| §4.23-B2 output discipline principle → dialog-output; surface enumerations stay | T4 (home) · T7 (lab) · T8 (normalizer) |
| §4.23-B3 completeness rule → dialog-output; §1+§3 merge | T4 (home) · T9 (1-formatting) |
| §4.23-B4 insist clause → conductor step 5; restatements drop; example stays | T5 (home) · T8 (CLAUDE.md) · T9 (1-formatting §6, 5-reason §4) · T11 (example stays) |
| §4.23-B5 ask-never-invent home; boundaries block stays | T5, T8 |
| §4.23-B6 date_checks home; producer pointer | T6 (passport-authenticity untouched home) · T10 |
| §4.23-B7 internal labels: Voice widened; names only in purchase-control | T4, T6, T9 |
| §4.23-B8 ▸ format home 1-formatting §8; money example home purchase-control; 7-treatment shrinks | T6, T9 |
| §4.23-B9 refused/error tone → refusal-tone pointer + domain addition | T10 |
| §4.23-B10 age gates → one section, both halves explicit | T10 |
| §4.23-B11 one-message collection homes | T5 (method) · T4 (marker look) · T7 (lab domain) · T10 (producer domain) |
| §4.23-B12 system-words-never-in-speech home | T4 (covered via B7 Voice) |
| §4.23-C calm tone + house restructure + applicability lines + hard sequences kept + blanket files tone-only | T4–T11 (per-file pins) |
| §4.23-D 12 probes, both runs, artefacts under others/acceptance | T1, T2, T13 |
| §4.23-E1 drift-lock inventory / same-task repoints | needle map (Norms) + every task's test step + T12 |
| §4.23-E2 include list enumerated per surface | T3, T12 (Clarify №1: setup script is stale — evidence recorded) |
| §4.23-E3 ≤200 lines + count_tokens re-measure → hand-off | T12, T13 |
| §4.23-F out-of-scope fence | Global constraints (no task touches them) |
| §4.22 principles 1–6 | Norms + per-task pins |
| Grill §5.7 calm-tone under-trigger risk | T2/T13 (belt) + T13 STOP rule |
| Hand-off SCOPE items (1)–(5) | (1)=T1/T2 · (2)=T3–T11 · (3)=T3/T12/T13 · (4)=T13 · (5)=T14 |
| Knowledge-sync gate (process.md) | T3 step 5 + T15 |

## Self-verify (gate — Plan)
- [x] CONSISTENCY: PASS — every §4.23-B1..12/C/D/E decision maps to a task (coverage table); terminology (fragment names, tuple sites, needle strings) copied from code read this session.
- [x] COMPLETENESS: PASS — coverage map has no orphan requirement and no orphan task; Clarify log closed (6 items, all resolved); error paths: probe failure→non-zero exit; eval regression→T13 fix-or-STOP loop; missing fragment→`_read_brain` fails loud.
- [x] GRANULARITY: PASS — 15 tasks, each independently commit-able and reviewer-rejectable; heaviest file (8-producer) is its own task; no placeholder («TBD»/«etc.» absent — checked by grep on this doc).
- [x] DEPENDENCY: PASS — strictly sequential graph with the load-bearing order («до» → homes → surfaces → guards → «после»); no [P] claimed; no migrations.
- [x] TESTABILITY: PASS — every task names exact test files + run commands + expected outcome; brain-text tasks are pinned by the needle map + wc + the T13 belt.
- [x] FRESH-EXECUTOR: PASS — all paths absolute-from-repo, all needles quoted, all tuples line-pinned, probe inputs spelled out, грабли numbered from METHOD.md.
- [x] SAFETY: PASS — per-task commits, revert-per-commit rollback; the only irreversible hazard (skipping the «до» snapshot) is guarded by T2's position + a STOP rule; nothing touches prod.
- [x] RELOCATIONS: PASS — no file moved/renamed; the NEW file's consumers wired in T3; text moves covered by the needle map (§3 grep of `ai/surfaces|ai/common` over tests/ done this session, 11 files inventoried, each mapped).
- [x] OBSERVABILITY: PASS — no new runtime code path; the changed artifact (prompt text) is already fully captured by `claude_process_started`(question=full prompt) + `brain_dialog_turn`(prompt+reply) at INFO (verified in PLAYBOOK «Факты контекст-трубы»); probes write per-probe artefact files as their own evidence trail.
- [x] ERROR-SURFACING: PASS — no new prod-reachable error path is created (tuple additions construction-time, fail-loud `FileNotFoundError` at spawn → existing engine error handling → error topic); probe scripts are dev-stand tooling, fail loud to the console by design.
- [x] GROUND-TRUTH: PASS — External-API ledger filled (no new dep; assembly mechanism, 4 include sites, transcript-usage token counting, assets, ffmpeg — each proven against the live repo/filesystem this session with file:line cited); internal facts a task depends on carry file:line (needles, tuples, tests); nothing deferred as unverifiable.
- [x] CROSS-REFS: PASS — final numbering T1–T15; grep of this doc for `T1..T15`/`§4.23`/Clarify ids done after writing; all pointers land (coverage table row targets checked one by one).
- [x] RED-FIXTURES: PASS — the single claimed-failing test (T3 needle asserts) proven red at Plan time: repo-wide `grep -rn "uzbek-latin" apps/ libs/ tests/ ai/` = 0 hits (file absent + tuples lack it → the `any(...)` asserts fail). All other tasks pin EXISTING-green tests (pre-verify steps), not failing ones.
- [x] PATH-PIN: PASS — every cited path verified to exist this session (`ls`/`wc`/`grep`): 16 brain files, 3 provider files, 11 test files, `surfaces.md`, METHOD.md, toolkit scripts, conveyor-1 assets; created-by-task paths marked (uzbek-latin.md → T3; sweep/ tree → T1).
- [x] BLAST-GREP: PASS — no DI graph change (no new provider/factory; the tuples are literals inside existing providers — container construction sites unaffected); no migration → no hardcoded-count test affected (`test_migrate_fresh_db.py` untouched); no ban-/scope-list additions; the one hardcoded inventory that IS affected — the normalizer rules-dir filename set (`test_docs_system_structure.py:34-45`) — is explicitly guarded (no file added/removed there; uzbek-latin.md lives in `ai/common/rules/`, only asserted-existing files there).
- [x] REUSE-CATALOG: PASS — «Reuse & catalog» section: cards read; nearest = `_read_brain` + acceptance drivers (REUSED); probe re-run cited with query + verdict (no twin; no new duplicate-family instance).
