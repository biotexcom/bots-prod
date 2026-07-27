# conveyor-2-fix — design (6 phases over the acceptance fix ledger)

## 1. Problem

The conveyor-2 live-acceptance campaign (2026-07-21..24) produced a single fix ledger —
`others/acceptance/conveyor-2/conveyor-2-fix.md` (1922 lines, F2-PRE1..F2-69) — where EVERY
entry already carries the owner's decision. ~47 findings are CODE-class and must become
shipped code; ~12 are BRAIN-class and already live in the Conveyor-5 case bank
(`docs/development/conveyor-5-brain-case-bank.md`); the bank is APPLIED by the dedicated
brain phase fix-6 (owner 2026-07-26 — see §4.5b), the polygon then polishes.

Decision drivers (owner, session 2026-07-24):
- **Standardize** — many findings are explicitly «общее правило везде»: they must become
  named repo-wide invariants with ONE implementation + a guard, not N point fixes.
- **Belts for repeating errors** — the existing hook in libs (`ClaimGuard`,
  `libs/llm/hooks/claim_guard.py`) is extended so the brain's known lie-shapes are
  mechanically contained, not re-litigated per surface.
- **Brain texts written correctly at once** — every engine-contract change lands its final
  brain wording in the case bank in the same phase, so the polygon receives complete,
  current contracts.
- **Zero contradictions at polish time** — the ledger's decisions supersede each other
  (F2-68 > F2-67 > F2-65 §5; F2-47 > F2-21-placeholder; F2-37 > old 3-button standard);
  the design must pin the reconciled truth once.

Success criteria: every ledger finding has exactly one disposition (phase N / polygon /
closed / deploy-note); phases are medium-sized and Plan-able without new Design sessions;
the standards have guards; the case bank stays contract-complete.

Out of scope: see §7.

## 2. Decision

**Slicing.** Options weighed with the owner in chat (2026-07-24): 2 phases (rejected —
~24 findings per Execute, unplannable/unreviewable), 6 phases (workable, most overhead),
4 phases (doctor+lab merged — two-Execute monster phase), **5 phases (CHOSEN, owner:
«5 давай»)** — manager-card machine and the F2-68 four-cases wiring merge into one phase
because F2-68 rewrites parts of F2-65: building them apart means building twice. No
weighted matrix — the option space was one-dimensional (granularity) and the owner decided
directly.

**Mode.** ONE design (this doc) serves all six phases — the ledger already carries the
owner's per-finding decisions and F2-68 is the owner-closed design anchor. Each phase runs
Plan → Execute → Post-work referencing this doc + the ledger; a new Design session happens
only if a phase uncovers a genuine decision hole. (Foundation-design precedent:
`2026-07-02-conduit-0-foundation-design.md`.)

**Order.** fix-1 rails & belts → fix-2 group dialog → fix-3 lab board → fix-4 doctor
delivery & cards → fix-5 manager card & four cases → fix-6 brain repair, conveyors 1+2
(added by owner order 2026-07-26 — §4.5b; fix phases 1–5 stay code-only). Rails first because phases 2–5 ride
them (retry, idempotency, file-type discipline, formatting boundary, guard triggers);
lab before doctor because doctor delivery consumes what the lab collects (the UZI-video slot
F2-56 must exist before the delivery album F2-55-доп-2 packs it).

Reuse verdict: extend `libs.llm.hooks.claim_guard` (new trigger shapes), extend
`libs.telegram.group_sender` + `libs.telegram.media_albums` (caption-last, kind-safe
re-upload), extend `libs.telegram.board_card` (shared card layout F2-60), extend
`libs.flows.observer_proposals` (DONOR_ANSWER kind, unknown→CLARIFY default), wire the
existing `md_to_telegram_html` (`libs/telegram/markdown_html.py`) as the single formatting
boundary; build new ONLY the transient-retry layer and the idempotent-posting helper
(no catalog neighbour — no aiogram-session retry or multi-step post-ledger exists in the
repo; probe report below).

## New components/concepts

Probe run (2026-07-24): `uv run python -m tooling.dry.probe.reuse_probe "telegram send
retry transient network, idempotent multi-step dispatch remember posted message ids,
markdown to telegram html converter, strip brain markers from human text, reply marker
reply_parameters engine, claim guard trigger narration excuse composed text, relayed
speech format role icon bold name, accordion full text parity card list, board card visit
date close date, background send watchman retry until success, file reupload bytes gcs
file_id kind normalize, delete telegram service messages cleanup, single blue confirm
button group dialog, program age pinned at process entry, list blue waiting state shared
rule"` — full output archived at `others/acceptance/conveyor-2/reuse-probe-2026-07-24.txt`.

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols == (7 of 2388 raw shown)
  [registry] `libs.core.i18n` — bilingual helpers · libs/core/i18n.py
  [symbols] `md_to_telegram_html` — libs/telegram/markdown_html.py:57 (exists — wire, not build)
== similar FEATURES == (7 of 59 raw shown)
  [features] `General board (system reference)` — docs/system/apps/lab/general-board.md
  [features] Logging event registries (lab / potential / dispatcher)
== duplicate families in your area ==
repo-wide duplicate families: 34 — dominated by apps/potential/features/potential_pipeline/
  handlers/track_a..d/ flow clones, e.g.:
  - confirm-flow family of 8 (coke_extend/coke_stop/period_cancel/period_reschedule/
    doctor_reschedule/treatment_prolong/verdict_treatment/other_reschedule) — fix-5 edits
    these exact files → extraction moment lands IN fix-5's Plan;
  - picker families of 4–5 (track_d dif/flight pickers; sub_* renders family of 5) — same.
```

Probe verdict feeding §2: the rails concepts have NO existing symbol homes (build new is
honest for retry + idempotency helper); the manager-card concepts collide with live
duplicate families — fix-5's Plan MUST schedule the family extraction as its preparatory
refactor task (dry ladder: the edit adds the N+1th instance).

## 3. Changes — overview

Presented to the owner in chat 2026-07-24 (map + «чего не хватает?») before detailing;
owner approved 5 phases.

| № | Phase | Contents (ledger items) | Size |
|---|---|---|---|
| 1 | **fix-1 rails & belts** — repo-wide standards + guard extensions (libs + engine) | F2-01 · F2-03 · F2-04 · F2-10 · F2-13 · F2-16 · F2-18 · F2-21 · F2-22 · F2-27 · F2-28(intake) · F2-38(+доп) · F2-46 · F2-47 · F2-55(caption-core) · F2-59(belt) · F2-63 | 17 items, mostly S/M |
| 2 | **fix-2 group dialog** — the F2-53 unified mechanism + its satellites | F2-06 · F2-12 · F2-45 · F2-49(route) · F2-52(seams) · F2-53 · F2-61 | 7 items, one XL |
| 3 | **fix-3 lab board** — lab dates/topics/cards/routing/video slot | F2-28(«позже» texts) · F2-29 · F2-30 · F2-32 · F2-34(+доп) · F2-35 · F2-40 · F2-50 · F2-51 · F2-54 · F2-56(slot+gate) · F2-60(lab) | 12 items |
| 4 | **fix-4 doctor delivery & cards** — dispatch, delivery format, doctor cards | F2-08 · F2-11 · F2-55-доп-2 · F2-56(delivery) · F2-57 · F2-58 · F2-59(doctor) · F2-60(doctor) · F2-62 · F2-64 · F2-67(verdict vocab) · F2-68(case-2 topic/delivery standards) | 12 items |
| 5 | **fix-5 manager card & four cases** — card machine + F2-68 wiring (code only) | F2-24 · F2-33 · F2-37 · F2-39 · F2-41 · F2-42 · F2-43 · F2-44 · F2-59(manager) · F2-65 · F2-67(route) · F2-68(cases 1/3/4 + question accordion) | 12 items, two XL |
| 6 | **fix-6 brain repair, conveyors 1+2** (owner 2026-07-26, §4.5b) — applies the ENTIRE case bank to all brains; Конвейер-5 becomes polish-only | the case bank in full: brain halves of F2-06/12/22/33/49/52/53/65/68 · F2-PRE1 · F2-14/15/19/20/31/36/48 · role-separation + preliminary teaching (2026-07-26) · conveyor-1 normalizer findings (selfheal 78 etc.) | 1 dedicated brain phase |

Non-phase dispositions (completeness — every remaining ledger entry):
- **Already fixed:** F2-05 (`0510223a`, live-proven) · F2-07 (harness).
- **Closed, no action:** F2-PRE2 (harness) · F2-23 (downgraded — deploy-order constraint;
  row added to backlog «Pre-big-bang-deploy» block: lab NEVER ships before doctor) ·
  F2-25 (not a defect).
- **Brain-class (in the case bank — APPLIED at fix-6, owner 2026-07-26; polygon polishes):**
  F2-PRE1 · F2-14 · F2-15 · F2-19 · F2-20 · F2-31 · F2-36 · F2-48 · brain halves of
  F2-06/12/22/33/49/52/53/65/68. Exception staying POLYGON: F2-17 — the Sonnet→Opus
  builder switch (owner: «чинить НА ПОЛИГОНЕ», validated via the bake-off; a model choice,
  not brain text).
- **Deferred (F2-69):** six undiscussed topics (voice verdicts, fragment verdicts,
  conditional verdicts, doctor files, nurse/head-doctor roles, silence watchman vs new
  scheme) → polish / Conveyor-5.

## 4. Detail

### 4.0 The standards layer (what «standardize» means mechanically)

| Invariant | Rule (one line) | Home | Guard |
|---|---|---|---|
| Transient-retry | every outgoing Telegram call survives a connection reset (2 retries, short backoff); never silence to the user on final failure | aiogram session middleware, `libs/telegram/` (fix-1) | unit + `_EXTERNAL_RETRY_REGISTRY` row |
| Idempotent multi-step posting | any multi-step send remembers what was posted (persisted message ids) and re-sends ONLY the failed part | helper + rule line in `architecture.md` (fix-1) | per-flow tests; each later phase's Plan ticks the invariant for its new flows |
| file_id type discipline | a file_id's type is frozen: re-send by recorded kind, or re-upload bytes; passports normalized to photo at intake | intake + `media_albums` (fix-1) | mock-server validator: media kind vs file_id kind → 400 |
| One formatting boundary | every brain→human text passes `md_to_telegram_html`; raw `[[…]]` never reaches a human | engine display path (fix-1) | grep-registry drift test |
| Group sends via GroupSender | no raw `bot.send_*`/`edit_*` toward forum groups; groups get NO thinking placeholder | engine + sweep (fix-1) | grep drift test |
| One page per stuck problem | a permanently failing row pages once (0→1), then silence until state changes | dispatch sweep + lab watchman (fix-1/3) | unit |
| Brain-duty belts | every mandatory brain action has a named belt (tool validation / outcome seatbelt / ClaimGuard trigger) or an explicit «polygon-only» mark; one free retry, then ONE page | `libs/llm/hooks/claim_guard.py` + tools (fix-1) | belt-coverage map + drift test |
| Speech format | relayed human words = role icon + bold real name + blank line + text, HTML-escaped | composer in `libs/telegram/` (fix-2) | UZ/RU template tests |
| Name style | «**Sartbayeva** U.A.» in texts (`board_card.short_name`), Title Case at passport save | fix-3/4 | template tests |
| Accordion parity | card and list render the SAME accordion text via one substitution function | fix-5 | drift test |
| Bold source labels | «**Лаборатория:** …» — label+colon bold, everywhere | templates sweep (fix-5) | template tests |

### 4.1 fix-1 — rails & belts (fully detailed; first to execute)

1. **Transient network retry (F2-38 + доп).** An aiogram SESSION middleware in
   `libs/telegram/` retrying `TelegramNetworkError` (+`TelegramServerError`) — 2 attempts,
   ~0.5s backoff. Split by idempotency: edits/deletes/pins/answerCallback retry freely —
   this alone covers all four live failures of 2026-07-22 (10:27, 10:58, 11:54, 15:19 —
   every one an edit/render); SENDS retry only behind a posted-state re-check (the
   idempotent-posting memory, item 2) or where a rare duplicate is harmless (a list
   re-render), so a retried send can never duplicate a confirm screen. `TelegramRetryAfter` stays GroupSender's
   (never retried here). Inbound path hardening (`brain_dialog.feed_input`): cosmetic
   steps (old-keyboard strip) never block the brain hand-off — any error there is logged
   and skipped; total failure → bilingual «⚠️ не получилось, отправь ещё раз» + ◀ (reuse
   the existing cancel callback) + error-topic page. Registry row in
   `_EXTERNAL_RETRY_REGISTRY`.
2. **Idempotent multi-step posting (F2-27, universal).** Pattern: before each surface
   step, consult persisted state (snapshot/DB message ids — doctor case snapshot already
   stores anchor/card ids); skip done steps; bind created topics to their case BEFORE
   heavy posting (the orphan-topic third example). Applied in fix-1 to the two bleeding
   flows: `dispatch_case` (anchor/pin/board-card/files/finalize) + doctor topic recreate;
   `create_send` (lab half-send F2-28) gets the same treatment. One rule line lands in
   `.claude/rules/architecture.md` via the rules-gate (guard: the per-flow retry tests).
3. **file_id type discipline (F2-18 + F2-28 intake).** (a) `media_albums`: a non-document
   file entering a DOCUMENT album is re-uploaded as a document from GCS bytes (the D6
   video branch precedent); bytes absent (gs_uri NULL) → separate photo album, dispatch
   never dies. (b) Passport intake: a document-type passport is re-uploaded as a PHOTO at
   save (`link_by_passport` path) — downstream code keeps photo semantics. (c) Every
   re-send of a stored file goes by its RECORDED kind. (d) Mock-server validator rejecting
   kind-mismatched media (+ mock-feature test + `/mock-sync`) — kills the false-green that
   let both bugs reach live groups.
4. **One formatting boundary (F2-63).** Every send/edit of brain-authored text routes
   through `md_to_telegram_html` (escape-at-boundary, parse_mode=HTML): group topic
   replies, verdict records, file captions, accordion sources. Grep-registry drift test:
   every brain-text send site is enumerated; a site outside the registry fails.
5. **Marker hygiene + order tolerance (F2-16 + F2-46).** In `brain_dialog`: parse markers
   FIRST (strip TOAST/FACTS/known markers, then run the CONFIRM-sentinel check —
   `brain_dialog.py:716-718` reorder) so any ordering of whole-line markers is legal;
   then the DISPLAY path strips ALL residual `[[…]]` lines (unknown marker → stripped +
   WARN log). A raw marker on a human screen becomes an impossible event; tests cover the
   three live orderings + an unknown-marker line.
6. **Group send routing (F2-21 ∩ F2-47 — reconciled).** Groups get NO placeholder at all
   (`run_once` becomes route-aware; DM keeps today's placeholder+animation). The F2-21
   residue: grep every remaining raw group send in the engine → route via GroupSender.
7. **ClaimGuard trigger extension (F2-13 + F2-22).** Two new claim shapes beside
   `claim_substring`: (a) tool-call NARRATION patterns (`[calling <tool>`,
   `<invoke name="<tool>"` …) without a real call — trigger regardless of the trailing
   marker; (b) unavailability EXCUSE («инструмент … недоступен» / «не получилось
   отправить») with ZERO tool attempts that turn. Same one-retry-then-page loop; per-shape
   `alert_event` so noise stays attributable. Patterns are narrow (must name a real tool)
   — false-positive risk handled in §5.
8. **Composed-text belt (F2-59, mechanism half).** Enforced at the MCP TOOL boundary, not
   a Stop hook: the recording tools for «all normal» / bare «подходит» REJECT an
   empty/missing composed summary (the model retries in-turn — same UX as existing
   validation refusals); the stored text is what cards/lists later render. Stop-hook
   backstop not needed — «tool never called» is already the outcome seatbelt's job.
   Fallback strings live in CODE (lab: today's «Отклонений не обнаружено…»; doctor:
   «Врач посмотрел — подходит, замечаний нет» / UZ twin) shown only when the brain is
   down.
9. **One page per stuck row (F2-01).** `run_sweep_once` escalates per-row on the 0→1
   transition (conductor precedent), re-arms when the row unsticks or a NEW row sticks.
10. **Group logging attribution (F2-04).** `LoggingContextMiddleware` binds `chat_id` +
    `message_thread_id` for non-private chats.
11. **Riders.** F2-10: add «timed out» to `classify_error` substrings (DM surfaces only —
    scope per the corrected blast radius). F2-03: drop «+ the owner» from the dialog
    feature docstring. F2-55 core: `media_albums` caption moves to the LAST album item
    (proven by live probe «ПРОБА-2»); callers updated.
12. **Belt-coverage map (owner 2026-07-24: «везде где мозг не отработал надо вешать
    хуки»).** Enumerate EVERY mandatory brain duty on every surface (record the verdict ·
    raise the relay · compose the summary text · deep-read before a file verdict ·
    deliver answers to the manager · …) and pin each duty to its belt tier:
    (a) tool-boundary validation (the tool refuses incomplete input — strongest, args
    visible), (b) press outcome seatbelt (`outcome_ok`), (c) ClaimGuard Stop-trigger
    (said-vs-done shapes, incl. the two new triggers) — or an honest «polygon-only» mark
    where the code cannot SEE the failure (collapse into another action,
    misclassification: no said-vs-done contradiction exists — `claim_guard.py` docstring).
    Escalation contract on every belt: one free in-turn retry, then exactly ONE
    error-topic page (never a stream). The map ships as a table in the fix-1 plan +
    a drift test asserting every ENFORCEABLE row has its wired guard.

Case-bank duties (fix-1): CONFIRM-order tolerance note (engine now tolerant — brain rule
stays «CONFIRM last» as insurance; entry exists), composed-text belt contract (which turns
must carry composed text).

### 4.2 fix-2 — group dialog (the F2-53 mechanism)

Scope: `libs/flows/brain_dialog.py` + `topic_turns` + `observer_proposals` mechanics +
both group surfaces. The eight F2-53 points become the engine contract: free-form
questions with NO buttons; ONE final message with a single blue «Подтвердить» (no cancel);
button temporarily lifts when someone writes after it, brain re-judges on the full
picture (new confirm OR button returns — rides the per-topic conductor lock, no races);
albums: 2+ files never carry the button (button follows as its own message, caption on
last item); toasts stay brain-authored; bot messages in groups are NEVER deleted — the
old ✅/✏️/◀ proposal cards, popups and delete-at-press screen cleanup RETIRE (reconciled
in §4.6). Satellites: F2-12 reply marker (`[[REPLY:#id]]`-style whole line, precedent
`[[PHOTO:]]`; engine validates the id against the topic's speaker map — the
`authorized_by_message_id` guard precedent — foreign id → ignore + WARN); F2-45 speech
composer (icons pinned via `SpeakerRole`); F2-49 route lab-General→manager (verify C26
deliver-only design actually carries it; add if missing); F2-52 reply-on-file seams;
F2-61 service-message cleanup (delete all deletable service messages immediately;
`forum_topic_created` excluded — API forbids; needs `can_delete_messages` in all three
groups — owner setup); F2-06 `DONOR_ANSWER` kind + `_classify_reply` branch + unknown-kind
default flips VERDICT/confident → CLARIFY/unsure (immunizes the family).

Case-bank duties: reply-marker vocabulary + «smart reply» judgment rule (ДОП-3); the
question/confirm voice (no ❓ icons); button-return semantics; the F2-53 8-point contract
as the brain-facing text (entry exists — verify complete after engine lands).

### 4.3 fix-3 — lab board

F2-32 no eager topic at send (remove `_maybe_eager_topic` from `create_send` ONLY; the
blue-button fast-shell mechanics stay; auto-create on «Keldi» / first delivered question;
sync the fix-2a spec + `general-board.md`); F2-34+доп live card shows VISIT date, closed
card shows CLOSE date (Tashkent); F2-35 reschedule/program-change deletes the OLD board
card (history lives in topic+DB); F2-40 closed send has NO topic button (both repaint +
toggle sites; spec row sync; dev cleanup: delete stray thread 442); F2-29 background send
after ✅ (instant main-card redraw; background delivery retries to success; 10 minutes
undelivered (owner 2026-07-24) → ONE error-topic page — the F2-01 pattern; watchman reads
`lab_sends.status`+`sent_to_lab`); F2-28 tail: the «попробуйте позже» class of manager
texts dies with backgrounding — verify none remain; F2-30 Title Case at passport save
(hyphens/compound names; MRZ stays caps); F2-50 bold verdict word in all 12
`_STATUS_LINES` members (verdict-coverage test exists); F2-51 glance=router only,
deep-read wins, files auto-re-route both directions, UZI protocol → analyses path;
F2-54 card auto-refresh preserves expanded/collapsed state (persist expansion state —
today nowhere); F2-56 UZI-video slot: recognized at intake, stored, checklist position,
«собрано» gate requires it, human ask when missing; F2-60 lab card layout (bold
«Фамилия И.О. + дата» header, one date in header, status without date, blank lines,
3-block checklist — shared geometry additions to `libs.telegram.board_card`).

Case-bank duty: the collection-gate voice line («пришлите видео УЗИ») principles ride the
existing lab voice entries.

### 4.4 fix-4 — doctor delivery & cards

F2-11 persist dispatch date per round + question-card ask date (additive snapshot fields;
read, never derive); F2-64 the anketa joins the numbered evidence list (reject-by-anketa
becomes possible — frequent real case) + fix the false «round 1 (secondary)» mark (pairs
with F2-27 idempotency); F2-55-доп-2 the full delivery format (batches ≤10 renamed files —
names = panel positions, one naming source for checklist+files+summaries; summary under
the LAST batch; UZI one album: 5 PDFs + video AS DOCUMENT last (fresh bytes from GCS —
mandatory path), full UZI text as the video caption; anketa album + hard-facts digest;
deviations variant: ⚠️ lines first with value+norm, no double-listing; space separator,
no dots); F2-56 delivery side (no video → not collected → never dispatched); F2-57 name
style sweep in doctor+lab texts; F2-58 auto-crosscheck (8 corpus-backed checks: per-file
at intake — fix-3 carries those seams; cross-doc at package assembly here; output = ⚠️
first lines); F2-59 doctor side (verdict message never pinned; stored brain-composed
texts render on cards); F2-60 doctor card layout + the redraw-loses-verdict bug (any
repaint composes the FULL caption from state); F2-62 twin cards (board+pinned topic copy)
always sync; a lost copy is RECREATED + error-paged, never skipped (check the lab
`_sync_cards` «benign» branch for the same rule); F2-67 verdict vocabulary: «предварительно
подходит» member (exists ONLY on incomplete panels) + F2-68 case-2 standards: topic-title
glyph grammar (🔵/🟢/🟢🤒/🟢🧪/🟢🤒🧪/🤒/🧪/🤒🧪/🔴), in-topic message order, verdict not
pinned; F2-08 plan hints grouped by TYPE, doctor labels dropped (attribution lives in the
brain).

Case-bank duties: delivery summary voice (groups, never comma walls — entry exists);
verdict vocabulary pin («предварительно подходит») so the FACTS drift-lock starts
guarding it.

### 4.5 fix-5 — manager card & four cases (internal split: two Execute tracks)

**Track A — card machine:** F2-65 buttons never removed (closed action = RED + human-toast
with reason; full stop keeps 3 live buttons; f9 §4.8 3-button branch deleted; F2-65 §3's
«спросить врача-1 „может быть донором?"» branch is SUPERSEDED by role separation — that
ask now runs as a case-3 transition to the DONOR doctor, the door machine reads recorded
verdicts only, no doctor-1 donor gate); age gates
with passport-over-anketa (existing `program_age_block.py`) + NEW age PINNED at process
entry (anchor = the active cycle's send-to-lab moment; re-entry re-pins; birthday
mid-process closes nothing; daily recompute only pre-process; the pinned age is the
PASSPORT age — the send runs on the passport, so a later passport cannot normally
contradict the pin; BELT, owner 2026-07-27 «паспорт закрывает»: if a passport surfacing
mid-process DOES reveal an over-limit age → full stop immediately, the pin shields
birthdays, never a discovered truth); F2-37 DM dialog: ✏️
removed, ◀ eternal on every live brain message, buttons only on the LAST reply, ❓ icon
gone (memory `feedback_passport_lab_standard_buttons` ALREADY updated 2026-07-22 — no
fix-5 task); F2-39 ◀ during «мозг
думает» = real cancel (kill exists; add the `normalizing`-state handler; «Сессия истекла»
only for truly dead buttons); F2-44 ◀ never removed on the girl card (incl. thinking);
F2-43 lab no-show keeps both analysis buttons GREEN until the manager closes with a
reason; F2-41 accordion parity card↔list via ONE substitution source + drift test;
F2-42 bold «label:» sweep; F2-33 store ALL reschedule reasons + `important` flag
(accordion renders important only); F2-24 the shared 🔵-rule: waiting-not-on-manager =
ACTIVE list line («ожидает <кого>») — audit ALL blue states on conveyor-shaped data
(doctor-1/2 proven broken; analyses CONFIRMED by reading 2026-07-26: the list builder
knows only `appointment_date`, so a came-and-waiting girl shows as an overdue `⚠️`
appointment while the card says «ждём результат N дн.»; treatment still suspected), belt
cases on `scheduled_date=None` fixtures. **Owner 2026-07-26, verbatim sharpening of
F2-24 («да записывай»):** «список должен показывать точно так же, как и карточка —
единообразно: как жёлтый показывается, так же должен показываться синий; неважно,
лаборатория или врач — синие единственные, где ждут не менеджера». Mechanically: the
LIST row line IS the CARD line — ONE shared builder renders a girl's stage line for both
surfaces, every colour through the same pipe; list-only line copies are forbidden (the
`track_b_stage_view.py` builders converge with the card renderers, not get patched
beside them). Preparatory refactor: the probe's confirm-flow/picker
duplicate families (§ New components) — extraction lands FIRST.

**F2-65 door-machine toast texts — authored 2026-07-26 by owner delegation («а тут придумай
сам!»), R1-ready verbatim for this phase's Plan.** All via `_t(ru, uz)`, self-dismissing
toast (`show_alert=False`, middleware.md §5); the reason substitution is the doctor's own
words, clipped only to the 200-char callback-answer transport limit:
- Closed by a doctor's ruling (reject verdict or a «нельзя» question answer):
  ru `⚠️ Врач отказал: {причина}` · uz `⚠️ Shifokor rad etdi: {sabab}`.
- Age, surrogate door: ru `⚠️ Девушка старше 40, не может быть сурмамой` ·
  uz `⚠️ Qiz 40 yoshdan katta, surmama bo'la olmaydi` (mirrors the shipped donor pair).
- Age, donor door + doctor-2 donor refusal: the SHIPPED pairs stay unchanged
  (`popup_donor_age_limit` / `popup_donor_rejected_2nd`, `analysis_templates.py`).
- Full stop (girl closed): ru `⚠️ Работа с девушкой завершена — действие недоступно` ·
  uz `⚠️ Qiz bilan ish yakunlangan — amal mavjud emas`.

**Track B — four cases (F2-68):** question mechanism reworked (💬 counters/unread marks
removed; a doctor's question lands IN the doctor-line accordion with the doctor's bold
name; the answer thread accumulates there until the verdict replaces it; answers to
pre-analysis questions close the action into the accordion — never a DM message;
**owner 2026-07-26: the OPEN question line carries the same growing day counter as the
doctor wait line** — «🔵 🥼 23 июл. вопрос врачу 7 дн.», no counter on the ask day,
mirroring `waiting_conclusion` / `waiting_conclusion_days` in shape — today
`build_question_line` shows the bare ask date forever; the line text is «вопрос врачу» in
EVERY question state, open and closed — supersedes F2-68 case-1's «ждём вердикт» tail
(§4.6 row);
**owner 2026-07-26, verbatim: «всегда без исключений одно действие в списке»** — the
list renders EXACTLY ONE action line per girl, by hierarchy, NO exceptions: the f9
«open question always visible» rule (clarify 11, `_append_question_line` riding beside
the winner in every `list_view` arm) is REVOKED — the open question becomes a REGULAR
action competing in the ladder (mechanical default: it ranks at the asked doctor's rung,
within-rung by date, senior rung wins — «если второй врач по иерархии старше — значит
он»); the question that loses the ladder lives on the card only;
**owner 2026-07-27, the QUESTION model — manager-asked, doctor AND lab («делай это в
fix-5»):**
- a question is NOT its own action when the asked performer already has an ACTIVE line
  for the girl — it drops into that line's accordion; the answer lands there too, as
  «Вопрос: … / Ответ: …» with NO role tag ANYWHERE `question_answer_full` renders (own
  line, host accordion, 💤 winner — supersedes f9's «(врач)» clinician tail); the host
  line's colour is untouched (a 🟡 waiting-for-girl lab line stays 🟡);
- ONE line per performer, always — the CARD model; the LIST still renders exactly ONE
  ladder winner per girl, no exceptions. A question gets its OWN line only when the
  asked performer has no active business with the girl (scout ask to the donor doctor
  while doctor-1 reviews → on the CARD a 🥼🥼 question line beside the 🥼 wait line —
  different performers; the LIST picks one by the ladder);
- **TWO histories (owner 2026-07-27, FINAL — «вопрос во время действия держит его
  открытым; вопрос после закрытия — новое действие, которое перезаписывает»):**
  **История А — the question was asked WHILE the performer's action was open:** the
  question keeps the action OPEN — a landed verdict does NOT close it while the answer
  is owed. Stages: (1) ask → the wait line unchanged, question in its accordion;
  (2) verdict lands, question unanswered → the line becomes «🔵 … вопрос врачу N дн.»
  (ask date; counter = days since the ask, the owner's counter rule) and its accordion
  shows the VERDICT IN FULL (bold label + prescriptions) with the open question below —
  the manager never loses the verdict; (3) the answer arrives → the action closes
  WHOLE: the normal verdict line (colour and date of the verdict) whose accordion is
  the verdict on top and «Вопрос: / Ответ:» below. Mirror for the lab (result collected
  + question unanswered → the blue question line with the result readable in the
  accordion);
  **История Б — the question was asked AFTER the action closed:** it is a NEW action
  and REWRITES the line whole — the owner's UNIVERSAL LAW («так ведёт себя любое
  действие — неважно, другое, ДИФ, вылет»): any entity's line shows only its CURRENT
  state, the displaced verdict leaves the surface into `candidate_events` history and
  the brain retells it on ask. Open → «🔵 … вопрос врачу N дн.»; answered → «можно» 🟢
  / «нельзя» 🔴 (F2-68 case-1 + shipped `_CIRCLE_BY_KIND`), accordion «Вопрос: /
  Ответ:»; as the newest closed state it holds the line until anything newer lands; a
  girl with nothing open falls to 💤 whose winner may be this ruling (f9 §4.10 idle
  rule unchanged). The plan hints (ф6 §4.3-E, untouched) keep riding under the girl's
  list row throughout, so prescriptions stay reachable even inside История Б's question
  window;
- NEW FEATURE «вопрос лаборатории» — formal question→answer mirroring the doctor one:
  girl-bound ask rides the active 🧪 line's accordion; no active lab line → own line
  «🔵 🧪 … вопрос лаборатории N дн.» ranking at the 🧪 ANALYSES rung of the ladder
  (owner-confirmed: a lab question is the same kind of action as analyses); answered →
  🟢 with the answer in the accordion; a NON-girl question goes to the lab's GENERAL
  topic and never touches cards;
- the day counter lives on a question LINE only — a question inside an accordion has no
  counter, the host line counts its own days;
- history: every question/answer is a `candidate_events` row — accordions show the
  current slice, brains read the full history (case-bank duty: the lab-question ask/answer
  voices join the question-accordion voice);
case-1 pre-analysis question flow (card+topic per F2-68 §1; **owner 2026-07-26 «запиши:
если предварительные анализы были»** — when the girl HAS submitted analyses by ask time,
ANY doctor-bound question about her — a scout «можно ей …?» ask included, transition
decided or not — carries them ALL beside the pinned card + passport: the cycle's
submissions by dates + the prior doctor's conclusion verbatim when one exists, i.e. the
same package as case-3; no analyses on hand → card + passport only, the original case-1
shape. The doctor-side view is IDENTICAL for a scout ask and a decided transition — the
difference is manager-side only: the program changes only on a confirmed switch. Today's
`ask_doctor` sends card+passport only — fix-5 closes this); case-3 program transitions
(brain gates by age/refusals — producer brain, taught at fix-6; code: auto-forward ALL documents
+ prior verdict verbatim + question to the NEW program's doctor; prior doctor line never
touched; program shown as TEXT on card / icon in list; **owner 2026-07-26 EXPLICIT — role
separation is absolute**: the ф6 donor-try node RETIRES here — engine tool
`record_donor_answer` (`apps/doctor/mcp_tools_donor.py`) + `EventDonorTrySink`
(`apps/potential/adapters/donor_try_sink.py` + its provider) + the doctor-1 brain's
donor-try dialog [brain text removed at fix-6]; a donor question NEVER reaches the surrogate doctor nor
vice versa, not even as a yes/no gate; the forward package is ALL of the cycle's
submissions — the `donor_slice` filter (`apps/lab/adapters/collected_set.py:44`) retires
with the node; see §4.6 last row); case-4 queen (full combined
panel, sequential auto-routing doctor-1 → doctor-2 after ANY verdict — incl.
`preliminary_approved` and `rejected`: the `_FORWARD_PENDING_SQL` kind filter
(`apps/potential/services/doctor_dispatch.py:85`) retires, which RESOLVES fix-4's open
donor-forward decision; the owner explicitly ordered the belt line early («делай»,
2026-07-26): `preliminary_approved` joined the kind list in `ca9d84aa` — this phase
replaces the list with ANY verdict, per-doctor
treatments never merge — the rare chain `_both_doctors_flight` §4.4-1 RETIRES per
F2-67 «УПРОЩЕНИЕ» kept by F2-68); F2-59 manager side (verdict accordion formats per F2-68
§2.3 — F2-68 wins where F2-59 differs; **owner 2026-07-27, two format rulings («записывай»):**
(1) the doctor-verdict accordion OPENS with a BOLD verdict label on its own line, naming
the outcome in full — «Подходит» / «Подходит и лечение» / «Подходит и досдача» /
«Предварительно подходит» / «Сначала лечение» / «Не подходит» — the doctor's words and
prescriptions follow below in regular font, each plan paragraph keeping its icon (🤒/🧪);
identical on card and list (F2-41 parity); the RENDER bolds the label — code, since fix
phases 1–5 stay code-only (the brain-writes-bold branch is off the table); (2) plan-paragraph ORDER confirmed as the
code renders today: 🤒 treatment ABOVE 🧪 analyses — supersedes F2-68 case-2's «всё
вместе: анализы выше лечения», see §4.6); F2-67 residue: rejected cases never re-approved,
brain never switches programs/dispatches (enforced by tool gating — proposals only).

Case-bank duties: producer transition-gate dialogs (entry exists as F2-65/F2-68 anchors —
verify contract-complete); the question-accordion voice.

### 4.5b fix-6 — brain repair, conveyors 1+2 (added by owner order 2026-07-26)

**Scope: ALL brain work, one dedicated phase after fix-5; fix phases 1–5 stay code-only.**
Applies the ENTIRE case bank (`docs/development/conveyor-5-brain-case-bank.md`) to every
brain it names:
- **doctor-operator** — the donor-try dialog REMOVED (role separation, §4.6 last row);
  «предварительно подходит» + «Досдать» composition taught (two situations only, prior
  verdict irrelevant); scout-ask answering over the full package; all accumulated doctor
  cases (fabrications, resurrections, taxonomy leaks, marker order…).
- **producer** — the case-3 transition-gate dialog (refusal/age doors, «объединить или
  полный переход?»), scout-ask flow, accumulated producer cases.
- **lab-operator** — its accumulated cases + engine-contract entries.
- **potential-normalizer** — the conveyor-1 findings (e.g. the numbered-list threshold
  self-contradiction, selfheal 78).
Texts are authored VERBATIM at this phase's Plan (rider R1) and land for the OWNER's
approval before Execute applies them — `ai/**` stays his button (CLAUDE.md doors); this
phase exists by his 2026-07-26 order. Stated dev-window fact (do NOT «fix» ad hoc): between
fix-5 (new code) and fix-6 (brains taught) the dev stand runs new code with old brain
texts — e.g. the doctor-1 brain still names the deleted donor-try tool; acceptable,
dev-only, the big-bang deploy comes after; fix-6 follows fix-5 immediately.
**Proof duties (owner 2026-07-26: «проверить, что противоречий в мозгу нет… не просто
написать текст — реально он отработал; посмотреть формулировки, которые реально работали,
и использовать для других частей»):**
- **No-contradiction gate per brain:** every edited brain artifact gets a WHOLE-artifact
  contradiction sweep including its paired files (R2 extended from per-edit to per-brain);
  a found contradiction is resolved in the same edit or escalated — never left standing.
- **Every edit proven by a RUN, not by text:** each applied case is exercised on the real
  brain via the probe harness (the observer belt `probe_lib.py` precedent — fresh-session
  tid fix mandatory) and judged on BEHAVIOUR (tool called / row exists / shape correct),
  2–3 runs per case (the nondeterminism rule). Text written without a green run = NOT DONE.
- **Reuse proven formulations:** mine the phrasings that DEMONSTRABLY worked in live runs
  (worked-example anchoring beats prose — the F2-15/F2-20 lesson; the claim-guard retry
  wording) and apply the same shapes to the other brain parts, instead of inventing fresh
  wording per brain.
**Конвейер-5 afterwards is polish-only:** frozen-judge polygon runs over the repaired
brains, fixing only what the runs prove defective.

### 4.6 Reconciliation table (the no-contradictions gate)

| Conflict | Reconciled truth |
|---|---|
| F2-21 (placeholder via GroupSender) vs F2-47 (no placeholders in groups) | Groups: placeholder REMOVED (F2-47 wins). F2-21 residue: remaining raw group sends → GroupSender. DM unchanged. |
| F2-67 route vs F2-68 | F2-68 главнее (ledger already marks F2-67 replaced): doctor's answer → accordion, not a DM message; question = the entry to the new program's doctor; «предварительно подходит» only on incomplete panels. |
| F2-65 §5 treatment-via-doctor-1 vs F2-67 «УПРОЩЕНИЕ» vs F2-68 case 4 | Each doctor owns HIS treatment; `_both_doctors_flight` rare chain retires. |
| F2-59 §2 verdict accordion vs F2-68 §2.3 formats | F2-68's exact formats win; F2-59 keeps «accordion everywhere / never pinned / stored live texts». AMENDED 2026-07-27: the owner's BOLD verdict-label opener (§4.5) is ADDED ON TOP of F2-68 §2.3 — where an F2-68 example opens without a label («Сначала лечение» opens straight with the 🤒 paragraph), the bold label line is inserted above it. |
| F2-68 case-1 «ждём вердикт» line tail vs the owner's 2026-07-26 counter ruling | The question line reads «вопрос врачу N дн.» in EVERY state — F2-68 case-1's «ждём вердикт» tail is superseded; closed question states keep the «вопрос врачу» text with 🟢/🔴 per the answer (История Б) or close into the verdict line (История А). |
| F2-53 §8 «bot messages never deleted» vs delete-at-press cleanup (`collect_dialog_screen_ids`) | New mechanism: buttons are LIFTED, messages stay; delete-at-press + ✅/✏️/◀ cards retire in fix-2. Dev stands may hold in-flight old-style proposals at deploy — drain/expire them (prod is empty pre-big-bang). |
| F2-37 vs memory `feedback_passport_lab_standard_buttons` (✅/✏️/◀ standard) | Owner replaced the standard 2026-07-22: ✅/◀ + always-writable; memory ALREADY updated 2026-07-22 — no fix-5 task. |
| F2-32 vs fix-2a «eager topic» item 6 | Owner re-scoped: fix-2a was about BUTTON speed (kept); eager-create-at-send retires. Spec synced in fix-3. |
| F2-40 vs `general-board.md` «[📂 Mavzu] iff topic_created» | Closed sends lose the button; spec row updated in fix-3. |
| F2-16(a) engine reorder vs F2-46(2) displaced-CONFIRM tolerance | One implementation in fix-1 item 5 (parse-first, then tolerance, then display-strip). |
| F2-56 mandatory video vs LAB2d UZI slotting design | Video becomes a mandatory panel position; LAB2d design is the mechanism, F2-56 the policy. |
| F2-01 page-once vs F2-29 watchman | Same «one problem — one page» standard; two appliers. |
| F2-68 case-2 «всё вместе: анализы (🧪-абзац) ВЫШЕ лечения (🤒-абзац)» vs the shipped hint order (🤒 above 🧪) | Owner re-decided LIVE 2026-07-27 («да пусть так и будет — лечение выше анализов»): 🤒 ABOVE 🧪 stays; the F2-68 sentence is superseded on this one point. |
| ф6 donor-try node (doctor-1 pronounces the donor try; `donor_slice` forward; kind-filtered sweep) vs F2-68 cases 3–4 role separation | F2-68 wins — made EXPLICIT by owner in chat 2026-07-26: a donor question NEVER reaches the surrogate doctor (nor vice versa); the ф6 node (`record_donor_answer` + `EventDonorTrySink` [code, fix-5] + the doctor-1 brain donor-try dialog [brain text, fix-6]) RETIRES; transition/queen forwards carry ALL cycle submissions + the prior verdict verbatim (`donor_slice` retires); the queen sweep fires after ANY verdict incl. `preliminary_approved` — resolves fix-4's open donor-forward decision (belt line shipped early by owner order, `ca9d84aa`; fix-5 replaces the list with ANY verdict). Brain half: case-bank entry 2026-07-26. |

**Ledger intake rule (live ledger).** The acceptance campaign continues; any NEW F2 entry
after this design gets a phase-assignment line in its Status, and every phase's Plan opens
with a ledger-delta sweep (entries newer than 2026-07-24 → assign or defer explicitly).

### 4.7 Plan-stage rules — owner riders at approval (2026-07-24)

- **R1 — model asymmetry: Plans carry the full artifacts.** Phase Plans are authored on
  the session's strongest model (Fable 5); Execute may run on Opus 4.8. Therefore every
  phase's Plan writes IN FULL, verbatim and copy-pasteable: (a) every guard / belt /
  drift-lock TEST the phase owes — especially anything testing brain contracts or rules;
  (b) every brain-contract text and rule wording the phase owes the case bank. Execute
  implements against ready tests and ready texts — it never authors brain or rule wording
  itself.
- **R2 — contradiction-first editing.** No append-only edits to any brain file, rule, or
  spec: every such edit STARTS with a contradiction sweep of the whole target artifact +
  its paired files (rule-vs-example, general-rule-vs-local-loophole — the F2-20 / F2-36
  class, selfheal ruler #2). A found contradiction is resolved in the same edit or
  escalated — never left standing beside new text.
- **R3 — the belt map is a LIVING table.** The fix-1 belt-coverage map (§4.1 item 12) is
  updated by EVERY later phase that adds or changes a mandatory brain duty — same phase,
  same commit; the drift test keeps every enforceable row wired. «Модель отрабатывает
  всегда» can never be silently forgotten for a new duty.

### 4.8 Brain-text protocol

REPLACED by owner order 2026-07-26 (was: «brains change ONLY at the Conveyor-5 polygon»).
The new order: fix phases 1–5 stay CODE-only; ALL brain repair — the mechanics' brain
pieces AND the accumulated case bank of conveyors 1+2 — lands at the dedicated phase
fix-6 (§4.5b); Конвейер-5 afterwards POLISHES against the frozen judge, fixing only what
its runs prove defective. Unchanged: what each fix phase OWES the case bank is the
finalized CONTRACT text for every engine mechanism it ships (listed per phase above as
«case-bank duties») — recorded in the same phase, so fix-6 applies wording against true,
current engine behaviour and meets zero contradictions. Findings are still recorded into
the bank AT FIND TIME, never applied ad hoc mid-phase. The reconciliation table (§4.6) is
fix-6's and the polygon's cross-check input.

## 5. Grill results (pre-mortem, design-grill mode)

1. **Retry double-sends** — session-level retry of `sendMessage` after a reset that landed
   server-side duplicates messages (worst: duplicated confirm screens → double presses).
   MITIGATED: retry layer and idempotency ledger designed together (fix-1 items 1+2);
   edits/deletes retry freely (all four live failures were edit-class); sends retry only
   behind a posted-state re-check or where a duplicate is harmless — a confirm screen can
   never double.
2. **Idempotency as point-fixes** — the 4th multi-step flow (fix-5 auto-forward) regresses
   into the 2000-message night. MITIGATED: invariant gets a rules line + the standards
   table names every multi-step flow; later phases' Plans tick it for new flows.
3. **Over-stripping markers** — a display-strip regex eating legitimate text or future
   markers before parsing. MITIGATED: parse-first order pinned in fix-1 item 5; one
   central marker grammar shared by parser and stripper; unknown-marker test.
4. **ClaimGuard false positives** — narration/excuse patterns matching honest replies →
   retry burns + page noise. MITIGATED: patterns must name a real tool; one-retry cap
   stays; per-shape alert events; incidence watched on the polygon belt before widening.
5. **Composed-text belt at the wrong layer** — a Stop-hook can't see tool args.
   MITIGATED: design moved enforcement to the MCP tool boundary (reject empty summary);
   outcome seatbelt already covers «tool never called».
6. **fix-5 stalls (two XL items)** — MITIGATED: pre-declared internal split (Track A/B),
   independent commits; the polygon waits only for what it needs.
7. **Live ledger drifts past the design** — MITIGATED: ledger intake rule (§4.6).
8. **Case bank receives half-contracts** — MITIGATED: per-phase case-bank duties named;
   Post-work knowledge-sync gate covers them.
9. **Sweep-standards regress silently** — MITIGATED: grep-registry drift tests for the
   converter boundary and group-send routing (estate precedent:
   `_EXTERNAL_RETRY_REGISTRY`).
10. **Age-pin anchor wrong on re-entry** — a girl re-entering a new cycle must re-pin.
    MITIGATED: pin per ACTIVE cycle's send-to-lab moment (fix-5 Track A).
Inversion check: the guaranteed-failure moves (one giant phase; brain edits outside the
polygon; wording iteration against a 3-probe belt; building F2-65 before reconciling
F2-68; skipping the mock validator) are each explicitly avoided above. Prerequisite
feasibility: only owner-side setup is `can_delete_messages` in three groups (trivial);
GCS-bytes absence has an owner-decided fallback.

## 6. Self-review

Passed 2026-07-24 (author, main context): duplication — none found (each finding has ONE
implementing phase; shared standards extracted to §4.0); contradictions — swept into
§4.6; ambiguity — phase assignments for split findings (F2-28/55/56/57/58/59/60/67/68)
name both halves explicitly; scope — 5 medium phases + one pre-split XL phase, none
super-large; edge cases — grill items 1/3/10 cover the found ones; unproven assumptions —
none load-bearing: all external facts are live-probed campaign artifacts («ПРОБЫ 1–7»,
Bot API 10.2 agent check, claim-guard live firings), all code facts verified by reading
(`md_to_telegram_html` exists at `libs/telegram/markdown_html.py:57`; GroupSender handles
RetryAfter only — `group_sender.py:496-510`; ClaimGuard shape — `claim_guard.py`).

## 7. Out of scope

- Brain-text changes inside fix phases 1–5 (code-only phases; ALL brain repair = fix-6,
  §4.5b — owner 2026-07-26). Still polygon-only: the Sonnet→Opus builder switch (F2-17,
  owner: «чинить НА ПОЛИГОНЕ», validated via the bake-off).
- F2-69's six deferred topics; the re-collection / re-testing («досдача») mechanics
  (Conveyors 3–4).
- F2-23: no code — deploy-order row in the backlog pre-deploy block.
- The potential-pipeline duplicate-family extraction beyond what fix-5's edits touch
  (rule of three applies only where the phase adds instances).
- Telephony, obzvon, WhatsApp lines — untouched.
