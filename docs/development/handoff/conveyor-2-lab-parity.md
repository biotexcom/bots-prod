# Hand-off — conveyor-2-lab-parity (f8c)

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "f8c conveyor-2-lab-parity".
**Design:** `docs/development/plans/2026-07-17-conveyor-2-triage-buttons-design.md` (READ
FIRST — the owner-APPROVED spec for ALL THREE f8 phases; f8c = §3 rows 24–31, detail
§4.11–§4.13; §3.1 records the owner resolutions R1–R4). This hand-off is a BRIEFING with
pointers — the design is normative.
**Plan:** — not written yet

## Checklist
- [ ] Design · commit `575ddf4c` (shared f8 design; f8c slice = rows 24–31 — already done)
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Third and last of the three f8 phases (owner slice R1) — LAB PARITY: silent intake (the
⏳ anchor ladder dies, ONE outcome reply per drop, row 24) · ONE 3 s quiet window
(row 25) · known-file reuse — the intake's first step is a DB hash lookup (row 26) ·
non-analysis glance fork at capture-time classify (row 27) · material-quality complaint +
panel-gap invariant in the lab brain (row 28) · the lab-General observer with R4
origin-routing (a girl-less relay to the doctor is allowed by the QUESTION's origin; the
shared «Заключения» topic is a new delivery target) + files in General pass an allowed
operator (rows 29–30) · ONE CARD CORE extracted to `libs/` (row 31). The Dusbaeva probe
anchor is the acceptance reference.

## LOCKED decisions
- Design §4.11–§4.13 + §3.1 are the LOCKED content; brain-touching tasks follow §4.16
  (English-only zero Cyrillic, `dev-ai-brain` BEFORE editing, interface tokens
  byte-identical — `test_brain_contract.py` / `test_lab_operator_brain_drift.py`).
- Single-tier Sonnet 5 observer; big-bang — never merge to `main`
  (`feedback_conveyor_no_interim_stubs`); NO interim stubs.
- NO nightly cleanup of abandoned drafts; typing indicator DECLINED — do not re-propose.
- f8b substrate this phase builds ON (all shipped, `735ba7ab..eb0c5bff`): the
  `call_bot.delivered_refs` deliveries map + `recent_manager_senders` (built FOR the f8c
  asking-manager resolution, row 29 ← row 16) · reply→file resolution
  (`resolve_delivered_refs` degrading read + `reply_line_suffix`) · typed proposal
  payloads (`parse_payload`, `TriggerSpan`) · evidence albums (`libs/telegram/
  media_albums.py`) · `FileKind` Literal threads the media 3-way (the `lab_link` port
  spells it LOCALLY — stdlib-only port boundary, structural identity).
- Delete-at-press (owner revision 2026-07-18, `8576fadc`) is the press substrate: screens
  deleted AT the press, background record, failure pages the error topic, verdict record
  always posted fresh + pinned, `write_confirmed_fate` = the one fate writer.

## SCOPE of next step (Plan)
Invoke `dev-plan`: read the design §4.11–§4.13 + rows 24–31 in full, the lab intake code
(`apps/lab/services/intake_batch*`, `board_service.py`, `features/dialog/`), the f8b
substrate above, and write the zero-context TDD plan. The f8a/f8b precedent: ≤16 tasks,
per-task pathspec commits, brain tasks draft rules in English at Plan.

## READ-FIRST
1. `docs/development/plans/2026-07-17-conveyor-2-triage-buttons-design.md` §4.11–§4.13 —
   the normative f8c content (+ §3 rows 24–31, §3.1 R1–R4).
2. `apps/lab/services/` + `apps/lab/features/dialog/` — the intake/board/dialog code the
   phase rewires; `libs/flows/delivered_refs.py` (row 29 reads
   `recent_manager_senders`).
3. `.claude/skills/dry/cards-lab.md` + `cards-libs-flows.md` + `cards-libs.md` — the
   reuse cards for every component this phase touches (all restamped `5323a4de`+).
4. `memory/project_conveyor2_f9_questions.md` — RECORD-KEEPING ONLY here; the f8c
   Post-work moves this pointer into the f9 seed (do NOT act on it in f8c).

## GOTCHAS (standing traps + f8b Post-work findings)
- **Reviewer-worktree CWD trap (f8b Post-work incident, 2026-07-18):** a worktree-isolated
  reviewer ran `git checkout --` with CWD=/root/clinic-bot and wiped the session's
  uncommitted fixes (recovered from context; process-observations row filed). When
  dispatching mutating agents: pin every git/pytest command to the worktree path in the
  prompt AND commit your own uncommitted work BEFORE dispatch.
- **PARALLEL-SESSION COMMIT SWEEP still standing:** a retro session shares the checkout;
  its staged deletion (`.claude/commands/test.md`) slipped into a post-work commit and had
  to be reset out (f8b step 6). Stage with explicit pathspecs; stage and commit in
  SEPARATE Bash calls; NEVER `git add` a directory that may carry foreign staged state.
- **The belt is gitignored** (`others/acceptance/conveyor-2/observer/` — PLAYBOOK.md holds
  probe oracles + grablas: fresh epoch-tid per run, scratch DB `observer_probe_f7` on
  :5433). Probe harness builds `TriggerSpan(...)` and passes `delivered=` since f8b.
- **Relay-reliability (headline OPEN item, routed):** the observer brain does not reliably
  turn an imperative "send this to …" into a `propose_relay` CALL — it emits
  `[[SILENT: proposal posted]]` with NO tool call (probes 06/15/16a) or collapses into a
  verdict (probe_06 variant). The f8b Post-work applied the owner's one-shot wording
  recipe (marker-only-after-returned-call + imperative-hand-off-is-a-relay + both-halves
  rule, commit `eb0c5bff`) and smoke-ran the 3 probes ONCE: still FAIL. Per the
  owner-agreed discipline it was NOT iterated (reward-hack guard) — judged by the OWNER
  live acceptance on fresh phrasings; still flaky → f10 `conveyor-2-brain-polish` nightly
  polygon (the wording stays as the f10 base). The CODE path executor→row→delivery is
  pytest-proven and probe_16b (combined ask) PASSES.
- **Shared fate write:** `write_confirmed_fate` (`libs/flows/observer_proposals.py`) is
  the ONE CONFIRMED/EDITED_CONFIRMED writer — new press paths ride it, never a copy; the
  C8 `album_msg_ids` strip lives inside it.
- **Fail-closed press gate:** a decision row with no resolvable presser refuses + pages
  (`observer_press_refused_no_designated_presser`).
- **FileKind:** the media 3-way is `libs.models.enums.FileKind`; `libs/lab_link` spells
  the SAME Literal locally (stdlib-only port, drift-locked `test_port_boundary`) — keep
  them in sync if the 3-way ever grows.
- **delivered_refs error levels:** write (`delivered_ref_record_failed`) and read
  (`delivered_ref_resolve_failed`) failures page at ERROR (post-work reviewer finding);
  registries updated. `recent_manager_senders` spells `thread_id = $4` / `IS NULL` as two
  WHERE variants — `IS NOT DISTINCT FROM` cannot probe the index (EXPLAIN-proven); do not
  "simplify" it back.
- **Coverage-twin discipline (pr-test-analyzer systemic finding):** whenever one twin of a
  sibling pair gets a test (confirm↔cancel, fresh↔resume, dispatch↔rebuild, doctor↔lab),
  write the twin's test in the SAME task — f8b shipped 7 such gaps, all closed at
  Post-work.
- **mypy per-file scope trap (f8b post-work):** Execute's shift-left ran mypy per-task on
  prod code; 9 test-side errors surfaced only when the whole phase file set was checked
  together at Post-work. Run the full changed-set check before claiming clean.

## NOT DONE / residual (mandatory)
- **LIVE acceptance of f7+f8a+f8b on the real Telegram dev bot still OWED, owner-run** —
  the aiogram press/keyboard/media glue over a real group is pytest-proven, not
  group-live-proven. Restart the dev bot AFTER any merge (METHOD trap 1). Includes
  judging the relay-reliability fix on fresh phrasings (see GOTCHAS). The single biggest
  residual, carried from f8b.
- **Voice transcription never exercised against a real Telegram voice file** (unit +
  fixture proven only) — carried; the f8b bare-file capture path shares it.
- **Relay path 3-probe smoke still red** — routed (GOTCHAS), deliberately not iterated.
- process-observations appended by the f8b Post-work session: **1** (the
  reviewer-worktree CWD incident).

## ⚠️ Owner — proposals (f8b Post-work; owner decides)
- **RESOLVED, drop:** the f8a `pip-audit` mcp CVE proposal — `mcp 1.28.1` is installed,
  `pip-audit` clean (f8b post-work evidence).
- **NEW — type-design deferrals (reviewer, verified, deliberately not applied):**
  (a) `DeliveredRef.ref` typed per-kind models (`FileRef`/`ManagerMsgRef`/`LabAnswerRef`)
  mirroring `parse_payload` — NATURAL f8c WORK since f8c adds the `lab_answer` writer;
  (b) `GateCause` split into `DifCause`/`FlightCause` Literals (the flat 8-member union
  lets a flight-only cause reach the dif table as a KeyError — safe today only by
  producer discipline); (c) `ProposalPressSide` split when a 3rd consumer appears;
  (d) `capture_and_classify` unlabeled 3-tuple → NamedTuple.
- **NEW — worktree-reviewer incident hardening** (process-observations row filed):
  dev-post-work §6 should pin per-command worktree CWD and/or a hook should block
  `git restore/checkout --` in the main checkout from agent shells.
- Carried from f8a (still pending): `_validate_relay`/`_run_propose_relay`/`toggle_list`
  cosmetic splits · watchman heartbeat blast radius (per-topic granularity later) ·
  `WORKING_DAY` NamedTuple · the untracked `docs/development/retro-reports/2026-07-18.md`
  cites the deleted f8a hand-off · pr-test-analyzer f7 coverage gaps · pre-existing debt
  (`action_blocked_popup` unregistered; repo-wide ~41 E501/B008/F401) · applied-sync rows
  (f6 `timezone.md` CALENDAR-strip + `main.md` lifespan; f8a `timezone.md` watchman row).
- Pre-existing `observer_proposals` topic queries use `IS NOT DISTINCT FROM` → the
  chat_id-prefix-only index probe was implicitly accepted at f7's db-audit (index 008);
  fine at current volumes — same two-variant treatment as `delivered_refs` if it ever
  shows in EXPLAIN.

## f9 QUESTIONS PROTOCOL — pointer (record-keeping home)
The owner-decided f9 questions protocol lives in project memory:
`memory/project_conveyor2_f9_questions.md` (single source of truth for f9 verbatims;
discussion ONGOING — the owner adds items there). RECORD-KEEPING ONLY for f8c; the f8c
Post-work moves this pointer into the f9 seed.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-<dd>-conveyor-2-lab-parity-plan.md`.

## OUT of scope
- f9 (the QUESTIONS pointer above is record-keeping only) · f10 brain-polish (owns the
  relay-reliability nightly polygon).
- Conveyor-3 treatment execution; the manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.
