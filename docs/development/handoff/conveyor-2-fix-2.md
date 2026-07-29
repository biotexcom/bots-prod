# Hand-off — conveyor-2-fix-2

**Backlog row:** `docs/development/backlog.md` → ### potential → "conveyor-2-fix-2".
**Design:** `docs/development/plans/2026-07-29-conveyor-2-fix-2-design.md` (the full spec).
**Plan:** `docs/development/plans/2026-07-29-conveyor-2-fix-2-plan.md` — **the WHOLE
phase, all 15 changes, 23 tasks** (Part I = T1–T9; Part II = T10–T23).

## Checklist
- [x] Design · commit `f55c6e360` — amended `47743aa6e` + `24daee15b`
- [x] Plan (Part I slice) · commit `06e7a8930`
- [x] Plan (whole phase, changes 1–15) · commit `665d28f88`
- [ ] Execute · **PARTIAL — 17 of 23 tasks shipped**, `4110cf538 … c753c3f07`
      (20 commits). Remaining: T16 · T18 · T19 · T21 · T22 · T23.
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Turn the 11 owner findings of the 2026-07-28/29 live run
(`others/acceptance/conveyor-2/conveyor-2-fix-2.md` — gitignored, MAIN checkout,
readable by absolute path) into shipped behaviour: human bot voice, ONE
thread-message per correspondence (manager↔lab/doctor) with temp file links,
unified 💬N badges and ✅ buttons, instant confirm redraw with an
unfinished-confirms net, and the brain bans.

## SHIPPED so far (each green, each its own commit)
| Task | Commit | What landed |
|---|---|---|
| T1 | `4110cf538` | the thinking bubble has no keyboard; the `placeholder_markup` seam deleted |
| T2 | `36e6a6277` | one idle prompt «Что делаем дальше?» / «Endi nima qilamiz?» |
| T3 | `dfe9723d8` | age plural at BOTH sites; `format_card_header` also went bilingual |
| T4 | `9beaba819` | the group confirm reads «✅ Подтвердить» / «✅ Tasdiqlash» |
| — | `e074d7d24` | **DRY:** `libs/flows/press_toast.py` extracted at the 3rd duplicate + ast-grep rule + card |
| T5 | `3a8489a4c` | the lab ✅ toasts on all 3 outcomes; `LabConfirmDeps` bundle; refusal toasts revived |
| — | `b021e436e` | the dead `_require_lab_operator` removed |
| T6 | `55dac999b` | `compose_relayed_speech` converts Markdown; `md_to_telegram_html(quote=)` |
| T7 | `f5fe665f9` | inbox item text is HTML (no `**`, no parse crash) |
| T8 | `64539bd04` | the display-boundary drift-lock, mutation-proven |
| T9 | `2a196d87f` | Part-I docs + dry cards synced; 4 stale prose claims rewritten |
| T10 | `c48816a0e` | `CONVERSATION_READ` + the conversation fold; badge counts re-sourced (C17) |
| T11 | `cd1779d2e` | `unfinished_confirms` migration + repo + provider (49 migrations) |
| T12 | `773fe62be` | `LinkTokenService` + libs provider (MANUAL list) |
| T13 | `b16ac2051` | `GET /files/{token}`, both fetch branches, 4 failure shapes |
| T14 | `07300e64e` | the thread-message renderer + `ThreadCb` + thread templates |
| T17 | `beb9ef236` | 💬N everywhere, one counting source |
| T15 | `ad0e7e2e6` | thread lifecycle: fresh post, read, reply, 3 s debounce, drain wired |
| T20 | `b2e0eb287` | the brain's voice section + the 4 producer rewrites + `test_brain_rules_drift.py` |
| — | `c753c3f07` | self-audit fix: the link-token parse guard |

## LOCKED decisions
Carried from Design (never re-litigate):
- Conversation = event-fold over `candidate_events` + `CONVERSATION_READ`; NO
  conversation tables (design §2, D6). **Shipped in T10.**
- [Прочитано] = conversation closed; the next message starts a FRESH thread.
- Files in threads are word-links via `GET /files/{token}`; tokens die on
  [Прочитано] + safety TTL; NO Google Cloud in this path. **Shipped T12/T13/T14.**
- ONE bot serves every surface — file_id fetch works across groups/DM.
- The untracked «plain message» delivery kind is REMOVED — one conversation
  shape; `mark_messages_seen` and the dialog re-telling retire with it. **T16/T21.**
- The question line, its expandable and the «💬 есть ответ — спроси меня» line are
  REMOVED everywhere; `question_state.py` bookkeeping STAYS. **T18.**
- Correspondence is its OWN layer, decoupled from actions.
- Confirm buttons: ✅ + word everywhere; every confirm press toasts. **T4/T5.**
- Universal idle prompt on the 4 action surfaces ONLY; mid-flow prompts stay. **T2.**
- Instant ✅: toast → sync `unfinished_confirms` INSERT → immediate redraw +
  Redis binding → background work; failures page + repaint; a startup lifespan
  step pages stale rows. No replay machinery. **T11 shipped the trace; T19 wires it.**
- Brain texts are owner-approved verbatim; the ledger's calibration examples
  NEVER enter the brain. **T20 shipped; T21 remains.**
- Native private-chat topics and Mini App chat: rejected/deferred.

Added by THIS Execute session (bind the remaining tasks):
- **`flash_press_toast` / `answer_once` live in `libs/flows/press_toast.py`** and are
  the ONLY sanctioned way to answer a ✅ press. An ast-grep rule
  (`use-flash-press-toast.yml`) errors on a hand-rolled `data.get("confirm_toast")`
  read. **T19 must call it, not re-inline the four lines.**
- **A handler that answers with TEXT must carry `@flags.callback_answer(pre=False)`
  AND disable the deferred answer.** Under the global `pre=True` the query is
  already answered with no text before the handler runs. Without `disable()` the
  middleware's UNWRAPPED `finally` answers twice and RAISES into
  `TelegramErrorMiddleware`. This is why T5 grew beyond its plan text.
- **Dishka reads `FromDishka[...]` annotations at RUNTIME** — every injected type
  must be a real import, never `TYPE_CHECKING`-only. Cost ~28 E2E errors in T15
  before it was spotted; `thread.py` now imports them at module level.
- **The dry symbol shards must be regenerated** (`uv run python -m
  tooling.dry.symbols.build_symbols`) whenever a public symbol or its first
  docstring line moves — the checker ignores the sha stamp, so any drift it
  reports is real.
- **The noqa ratchet counts the literal token in PROSE too** — a docstring saying
  `# noqa: PLR0913` grows the count and reds `test_noqa_counts_do_not_grow`.
  Describe the suppression instead of spelling it (the `_RelayPress` docstring
  is the precedent).
- **Brains are English-ONLY, examples included** (`test_operator_brains_are_pure_english`,
  owner 2026-07-28). T20's approved Russian examples were replaced by English
  descriptions of the reply's SHAPE, per the R2 rider (resolve toward the
  principles, record it, never ask the owner back). **T21's texts face the same
  pin — write its examples in English from the start.**
- **`tests/test_brain_rules_drift.py` EXISTS** (created by T20 with two tests).
  T21 EXTENDS it — do not recreate it.
- **T8's `_COMPOSERS` already contains the thread composer** (added by T14). T18
  must REMOVE the `inbox_item` entry when it deletes that renderer.

## SCOPE of next step
**Execute, continued** — the plan's T16 → T18 → T19 → T21 → T22 → T23, in that
order (the dependency graph in the plan's §4 still holds: T21 after T16+T18
because its greps assert absence; T22 after T15+T18).

The next session should re-read the plan's task bodies for those six; everything
they depend on is shipped and green.

## READ-FIRST
1. `docs/development/plans/2026-07-29-conveyor-2-fix-2-plan.md` — §3 clarify log
   **C13–C28** (every remaining judgment call is pre-decided there), then the
   bodies of T16, T18, T19, T21, T22, T23.
2. This hand-off's **LOCKED decisions → "Added by THIS Execute session"** — six
   traps that cost this session real time.
3. `others/acceptance/conveyor-2/conveyor-2-fix-2.md` — the owner-verbatim
   findings. Read before touching any user-facing string.
4. `apps/potential/features/potential_pipeline/handlers/track_b/thread.py` and
   `render/thread_message.py` — T16/T18/T22 all hang off these.

## GOTCHAS
For the remaining tasks specifically:
- **T16's `send_named_dm` decision.** The design says the doctor relay reaches
  the manager as a THREAD repost instead of a bare DM, but `send_named_dm`
  itself STAYS (other consumers). Re-point `RelayExecutor._deliver_manager`, do
  not delete the helper.
- **T16 step 1's grep is the belt, not the design's caller map** — run
  `grep -rn "LAB_MESSAGE\|DOCTOR_MESSAGE" --include=*.py apps/ | grep -v test |
  grep append` and stamp EVERY writer found, not just the named four.
- **T18 must not touch `question_state.py`** — DoD is a `git diff --stat` proof.
  Only its RENDER consumers die.
- **T18's ladder re-map is the subtle half** (grill §5.10): a ladder-winning open
  question must fall through to the performer's own stage line, not vanish.
- **T18 deletes `render/inbox_items.py`** — T8's `_COMPOSERS` tuple and
  `tests/libs/telegram/test_brain_text_display_boundary.py`'s `_lab_message`
  helper both reference it, and `test_inbox.py` has three tests T7 added.
- **T19 must reuse `flash_press_toast`** (see LOCKED above) and must NOT restructure
  the brain's On-✅ tool order (C18 — code-only).
- **T19's `SessionRoute.silent`** goes on the frozen kw_only dataclass in
  `claude_runner.py`; T1 already removed `placeholder_markup` from it, so the
  field list is `thread_id`, `session_tid` — add the third there.
- **T21's `mark_messages_seen` grep** will stay RED until T16 deletes the tool:
  `tests/apps/potential/providers/test_normalizer_brain.py` still pins
  `"mark_messages_seen"` as a required needle in the producer rules. T16 or T21
  must retire that needle in the same commit that removes the words.
- **T22's blast-grep is mandatory** — the cancel-handler `_SCOPE` tuple, the
  content-filter drift-lock walk, `card.py` dispatch arms and the E2E scenarios
  all name the doomed flows.
- **T22 keeps `verdict_treatment_flow.py`** — only its doctor-screen entry filter
  goes; `enter_conveyor_treatment` + its `submenu_handler.py:306` caller survive,
  or 🤒 Лечение breaks.

Carried, still true:
- `libs/flows/brain_dialog.py` is at ~989/1000 lines. T21's ❓ strip adds ~6 —
  if the cap trips, house the helper in `brain_markers.py` (its scrub family).
- The findings ledger is GITIGNORED — it exists only in the main checkout.
- Removing the untracked delivery kind: migrate EVERY caller in the same phase
  or doctor relays break at runtime.
- Cloud Bot API getFile caps at 20 MB; prod streams from the local Bot API disk.
- The `unfinished_confirms` startup check goes into `main.py` lifespan next to
  migrations, not into a feature router.
- **Design §3's file columns are not trustworthy** (C1 proved it) — grep-verify.

## NOT DONE / residual (mandatory)
- **SIX tasks remain: T16, T18, T19, T21, T22, and T23's whole-phase half.** The
  phase is NOT ready for Post-work. Stopping point chosen deliberately: the four
  remaining code tasks are each large, and starting one without the budget to
  finish it would have left a half-written tree plus a stale hand-off.
- **T23's knowledge sync is only PARTIALLY done.** T9 synced Part I. Still owed:
  `events-catalog.md` (+`CONVERSATION_READ`, +`performer`/`file_kinds`),
  `redis-keys.md` (+`pot:thread:*`, +`link:*`/`linkset:*`), `db-schema.md`
  (+`unfinished_confirms`), `logging-events.md` (the new events —
  `conversation_read`, `thread_reposted`, `thread_reply_opened`,
  `file_link_served`, `file_link_fetch_failed`, `link_token_created`,
  `link_tokens_killed`, `lab_confirm_toast_shown`), `track-b.md`, `list.md`,
  `lab-receive.md`, `doctor/observer.md`. Cards for `conversation_state` and the
  thread renderer are also still owed (`link_tokens`, `api.routes.files` and
  `thread_speech` cards SHIPPED — the registry gate forced them early).
- **`test_normalizer_brain.py` still pins `mark_messages_seen`** as a required
  needle. Correct today (the tool exists); it MUST be retired with the tool.
- **The doctor E2E flake is NOT fixed** —
  `test_verdict_flow_e2e.py::test_two_writers_one_dialog_citation_double_lock_and_fold_close`
  fails roughly 1 full-suite run in 5. Root-caused (the test needs both `_write`
  calls inside the conductor's 3.0 s wall-clock debounce; xdist load can break
  that) and journalled as **selfheal repair 224** (`waiting`). Pre-existing —
  this phase changed no file on that enqueue path.
- **No live acceptance run.** Everything is proven by the suite; nothing has been
  driven by a human on the stand.
- **Not deployed, not merged to `main`** — and no push was made.
- **Selfheal journal: 1 observation** — repair 224 (the flaky doctor E2E).
- **Model:** this session ran on **Opus 5 + max effort**, not the hand-off's
  Fable + xhigh. Flagged to the owner in one line at session start per
  `agent-models.md`; he said to proceed.
- **The `others/harden/marker.md` pipeline was never entered** — correctly: the
  write-gate hook exempts `ai/surfaces/**` (its own line 8), and the `dry` skill
  is an owner-granted autonomous exception. Nothing was bypassed.

## Self-review (mandatory)
- **What I MISSED until it bit me:** that Dishka resolves `FromDishka[...]`
  annotations at RUNTIME. I put the injected types under `TYPE_CHECKING` in
  `thread.py` out of habit and got 28 E2E errors. Lesson for the remaining tasks:
  a type that appears in an injected handler signature is a runtime import, full
  stop — the `if TYPE_CHECKING` block is only for types used in plain annotations.
- **What I did TWICE:** regenerated the dry symbol shards after nearly every
  task, each time as a surprise failure at the end of a full-suite run. It should
  have been part of the per-task loop from task two onward. ~8 wasted suite runs.
- **What could be SIMPLER:** the `.claude/skills/dry/cards-*.md` 250-line house
  cap forced a shard split mid-task (T5) and three Cyrillic-removal round-trips
  across T5/T9/T12/T14. Writing a card English-only and ≤16 lines FIRST would
  have avoided all of it — the gates are knowable up front, not discoveries.
- **Where TIME leaked worst:** chasing the doctor E2E flake. Three full-suite
  runs to notice it was intermittent, then six more to reproduce it with output.
  The cheaper move — which is what finally settled it — was reading
  `QUIET_WINDOW_S` and the test's two `_write` calls and reasoning about whether
  my diff could possibly touch that path. Read for attribution BEFORE trying to
  reproduce a flake.
- **The most valuable thing I did:** the retired-behaviour sweep in T9. Four
  prose claims describing the OLD world survived a fully green suite and a
  symbol-grep — including a spec that still promised the Cancel button T1 had
  just removed. The symbol gate cannot see prose; only the phrase sweep can.

## NEXT
**Execute (continued)** — invoke `dev-execute` → work the plan's T16 → T18 → T19
→ T21 → T22 → T23. At T23 set `NEXT: Post-work`.

## OUT of scope
Anything the plan does not name. Specifically: the 🤒 Лечение surface and
everything conveyor-3 (its sub-card, its three buttons, its flows, the
doctor-plan treatment launch — the KNOWN GAP stays open BY DESIGN,
`feedback_conveyor_no_interim_stubs`; never patch it with a stub). Mini App chat
view; native private-chat topics; general-topic conversation history; every
surface outside потенциальные/lab/doctor correspondence. No deploy, no push, no
merge to `main`.
