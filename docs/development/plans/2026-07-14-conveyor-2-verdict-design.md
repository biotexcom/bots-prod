# conveyor-2-verdict (ф5) — design

Phase design derived from the parent map row §4.23-A ф5 of
`docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` (the spec of record — cited
below as «parent §…»; this doc DERIVES, it never re-litigates). Owner decisions taken in this
Design session (2026-07-14):
- **ф5а inserted** (owner 2026-07-14): the full §4.18-A group-dialog engine (debounce batching,
  per-topic FIFO hardening, rebuild-before-send) is NOT in ф5 and NOT in ф9 — it is a new phase
  **ф5а `conveyor-2-group-engine`** between ф5 and ф6. ф5 ships only the two cheap multi-party
  primitives it cannot interrogate without: speaker-attribution prefix + explicit silent pass.
- **Supplement stays empty until ф6** (map-driven; supersedes the hand-off gotcha «ф5 fills the
  supplement»): the doctor-1→doctor-2 forward is §4.1-6..8 = ф6 per the map, so ф5 ships no
  forward and therefore no «Заключение 1-го врача» supplement writer. `supplement=None` (ф4 C13)
  holds one more phase.

## 1. Problem

ф4 delivers a collected girl into the right doctor's group (card + topic + files) and paints the
manager's blue `🔵 🥼 … ждём заключение` line. Nothing can happen next: the doctor's messages in
the topic have no handler, there is no doctor brain, no verdict buttons, no `doctor_verdict`
event — the conveyor delivers but never decides, and `pending_doctor_verdict` blocks the manager's
close forever.

**Drivers:** (a) verdicts must be recorded WITH motivation + evidence («copy of the doctor»
vision — the future AI-verdict corpus); (b) plans must be executable by a non-medic manager
(parent §4.7-4); (c) hard invariants live in code, never in the brain (parent §4.16-B);
(d) reuse the existing dialog/confirm/capture machinery 1:1 — ф5 fills sockets, it does not
invent subsystems; (e) task budget ≤ 16.

**Success:** a doctor (or, rights permitting, главврач) in the girl's topic taps a kind button or
writes free text, the brain interrogates to completeness, ✅ commits a `doctor_verdict` event that
the code refused to write without motivation + evidence; the topic shows the pinned normalized
verdict; the manager card closes the blue line into a bare `🟢/🔴 🥼 {дата}` line and the close
seatbelt releases. Verified by unit + E2E + belt-style brain probes.

**Out of scope:** see §7.

## 2. Decision

No competing architectures — the parent fixed the approach (§4.7/§4.13/§4.16); the only open
call was the §4.18-A depth, settled by the ф5/ф5а split above (2-option call, no matrix:
a full engine inside ф5 breaks the ≤16 budget AND couples the riskiest new subsystem to the
verdict flow; a deferred-to-ф9 engine bloats ф9 past its own budget).

**Reuse verdict:** extend existing components — the dialog engine `libs/flows/brain_dialog`
(`feed_input`/`confirm_turn`, marker-line family, capture via `libs.llm.capture.recorder`), the
surface registry `libs.llm.engine.normalizer_surface` (`SurfaceConfig` + a new builder), the
confirm-gated MCP-tool pattern of `apps/potential/mcp_producer_tools.py` (surface-gated per
`libs.llm.mcp.registry` `surfaces=frozenset(...)`), the seam `libs/doctor_link` (new reverse
port beside `DoctorDispatcher`, mirroring `libs.lab_link.CandidateLabSink`), the card/topic
anchor machinery `apps.doctor.services.board_service` (per its dry card
`apps.lab.services.board_service` sibling pattern), `libs.telegram.group_sender` (dry card:
the ONE forum send/edit gateway), `libs.telegram.colored_button.styled_button` (green kind
buttons), `apps/potential/services/advisor_context.py` `HistoryScope.DOCTOR` (built ф4, awaits
exactly this event) and the fold family `compute_doctor_1st/2nd`. Build new (no catalog
neighbour): the doctor-operator brain files, the `record_response` tool body, the verdict-kind
keyboard state machine — each a per-surface artifact the catalog by design does not share.

## 3. Changes — overview

Present to owner first (done in-session 2026-07-14, «согласен» / «proceed»).

| № | What changes | Files (new *) |
|---|---|---|
| 1 | Verdict vocabulary + event + reverse port: `DoctorVerdictKind`, `VerdictPlanStep`, `DoctorVerdictPayload`, `CandidateDoctorSink` port; `EventType.DOCTOR_VERDICT`; potential-side sink adapter writing the candidate event | `libs/doctor_link/__init__.py`, `apps/potential/models/candidate_event.py`, `apps/potential/adapters/doctor_sink.py`* |
| 2 | Doctor brain (logic pinned per file in §4.2; verbatim text at Execute per `dev-ai-brain` larger-brain path) | `ai/surfaces/doctor-operator/CLAUDE.md`*, `ai/surfaces/doctor-operator/.claude/rules/1-verdict.md`* |
| 3 | Surface wiring: `build_doctor_operator_config` (RU output, no SDK tools, no memory), `DoctorOperatorPool`, DI provider + `DoctorOperatorProcessManager`, `Settings.doctor_operator_project_path`, brain-lock (§4.23-E2) extension | `libs/llm/engine/normalizer_surface.py`, `libs/providers/claude_pools.py`, `apps/doctor/providers/operator.py`*, `libs/core/config.py`, `.env`/`.env.test` |
| 4 | Doctor topic dialog handler (lab-dialog mirror) + speaker-attribution prefix + `[[SILENT:]]` marker support in the engine | `apps/doctor/features/dialog/`*, `libs/flows/brain_dialog.py` |
| 5 | Doctor STATE/HISTORY composition: `CaseHistoryReader` port (potential adapter wraps `AdvisorContextBuilder` DOCTOR scope) + STATE builder off `CollectedSetReader` + snapshot | `libs/doctor_link/__init__.py`, `apps/potential/adapters/doctor_history.py`*, `apps/doctor/services/verdict_context.py`* |
| 6 | Verdict-kind buttons on the topic card: 4-state keyboard machine, tap-confirm, rights toast, `chosen_kind` persisted; rebuild derives keyboard from snapshot | `apps/doctor/features/board/{callbacks,handlers,render}.py`, `apps/doctor/services/board_service.py`, `apps/doctor/repositories/case_repo.py` |
| 7 | `record_response` MCP tool + §4.16-B invariants in code (motivation+evidence non-empty · structural kind · rights by actor id · cure_first needs a closing step · latest-wins) | `apps/doctor/mcp_tools.py`* |
| 8 | Verdict commit: ✅ → CONFIRMED turn → `outcome_ok` = event exists → on_success: post+pin normalized verdict, draft cleanup, caption tails + title glyphs repaint, snapshot `verdict_message_id`, `verdict_committed` case event | `apps/doctor/features/dialog/handlers.py`*, `apps/doctor/services/board_service.py`, `apps/doctor/models/{snapshot,enums}.py` |
| 9 | Manager-side fold + readers: verdict branches in `compute_doctor_1st/2nd` (bare 🟢/🔴 line), `pending_verdict` release, advisor renderer line + `_DOCTOR_EVENTS`, report rows; legacy-replay drift-lock stays byte-identical | `apps/potential/services/track_state/{compute_doctor_1st,compute_doctor_2nd,pending_verdict}.py`, `apps/potential/services/advisor_context.py`, reports |
| 10 | Brain eval probes (belt-style, §4.5-probe list) + E2E happy/failure paths + interface-token drift-locks | `others/acceptance/` scripts, `tests/apps/doctor/`* |
| 11 | Knowledge sync: system spec `verdict.md` + `core.md` amend, manager-skill sync, logging-events registry, timezone row wording | `docs/system/apps/doctor/*`, `ai/surfaces/qa-assistant/potential/skills/*`, `.claude/rules/timezone.md` (registry-row sync exception) |

Estimated Plan size: ~14 tasks (≤ 16 ceiling holds).

## New components/concepts

Probe run (2026-07-14): `uv run python -m tooling.dry.probe.reuse_probe "doctor verdict
record_response MCP tool; doctor-operator brain surface config; verdict kind buttons confirm;
speaker attribution prefix silent pass; doctor_verdict candidate event; manager green red verdict
fold line" --area apps/doctor --area libs/flows --area libs/llm --area apps/potential`

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [registry] `libs.telegram.colored_button` — Coloured inline button helper · libs/telegram/colored_button.py
  [symbols] `styled_button` — styled_button(text, callback_data, url, style) · libs/telegram/colored_button.py:26
  [symbols] `create_text_input_llm_router` — Build the Router for one TextInputWithLLMFlow instance. · libs/flows/text_input_llm.py:139
  (+ config/enum matches — not verdict-adjacent)
  showing 7 of 1157 raw matches
== similar FEATURES ==
  [features] `Role` — You are the operator of a partner DOCTOR's Telegram group… · docs/system/apps/lab/normalizer/doctor-operator.md
  [features] `Track B (analyses, doctor 1st, treatment, doctor 2nd)` · docs/system/apps/potential/track-b.md
  (+ lab general-board, redis-keys — machinery neighbours, reused per §2)
  showing 7 of 41 raw matches
== duplicate families in your area ==
families in your area: 0 (repo total: 34)
```

Report reading: the probe surfaces the button helper, the flow-router family and the RETIRED
archive doctor-operator spec (`docs/system/apps/lab/normalizer/doctor-operator.md` — an old
normalizer-era sketch; the Execute session must NOT treat it as current; ф5's spec home is
`docs/system/apps/doctor/`). No duplicate families in the touched areas. New concepts named
per the glossary: `build_verdict_state` (build a surface), `kind_for_choice` (map value→value),
`ensure_verdict_keyboard` (guard/validate).

## 4. Detail

### 4.1 Event + vocabulary + reverse port (change 1)

- `DoctorVerdictKind(StrEnum)`: `APPROVED = "approved"` · `CURE_FIRST = "cure_first"` ·
  `REJECTED = "rejected"` — home `libs/doctor_link` (shared vocabulary: apps/doctor writes,
  apps/potential folds; cross-app imports forbidden → libs is the only legal home).
- `VerdictPlanStep` (frozen dataclass, libs/doctor_link): `order: int`,
  `step: Literal["treatment", "analyses"]`, `text_ru: str`, `text_uz: str`,
  `drug: str | None`, `dose: str | None`, `duration: str | None`, `closing: bool`.
- `CandidateDoctorSink(Protocol)` (libs/doctor_link, mirror of `CandidateLabSink`):
  `async def doctor_verdict(*, contact_id, case_id, doctor_id, round_no, program, kind,
  motivation, reason_code, evidence_file_ids, evidence_file_nos, plan, clinician_id,
  clinician_kind, created_by) -> None`. Implementation
  `apps/potential/adapters/doctor_sink.py` inserts the `candidate_events` row (payload per
  parent §4.11 — all values English; step texts `text_ru`/`text_uz`) — provider auto-discovered
  in `apps/potential/providers/` (DI §6).
- `EventType.DOCTOR_VERDICT = "doctor_verdict"` lands in `candidate_event.py` in the SAME task
  as (or before) the sink writer — the `EventType(...)` coercion gotcha (ф4 T13→T14 precedent).
- `clinician_kind: Literal["doctor", "nurse", "chief_doctor"]`. §4.1-9 attribution needs nothing
  extra: each doctor's verdict is his own event on his own case with his `clinician_id`.
- `reason_code`: validated against a frozenset seeded from the harvest 26-theme dictionary
  (`others/harvest/data/analysis/` REPORT.md §2 + `reason_themes.json`); home
  `apps/doctor/models/enums.py` (single consumer today — promote if a second appears). Plus the
  honest `"other"` member (a real reason outside the 26 must not block a verdict).
- `doctor_case_events` gains `DoctorCaseEventType.KIND_CHOSEN = "kind_chosen"` and
  `VERDICT_COMMITTED = "verdict_committed"` (StrEnum members; text column, no migration).
- **No DB migration in ф5** — everything rides existing JSONB/text columns (parent §4.10
  extension principle).

### 4.2 Doctor brain (change 2) — logic pinned per file

Per `dev-ai-brain` larger-brain path: (a) decisions pinned PER FILE here; (b) behaviour guarded
by the §4.10 eval probes — so verbatim file text is written at Execute. New brain (no «до»
snapshot needed). House structure; English skeleton; calm imperatives with a one-phrase WHY;
explicit applicability line per rule (parent §4.22-5).

**`CLAUDE.md`** (thin role, lab-operator template):
- Role: operator of a doctor's Telegram group; session per topic. Jobs in strict order:
  (1) record verdicts — kind, interrogation, executable plan, evidence, confirm →
  `record_response`; (2) relay doctor↔manager per shared «Messaging». (Job 3 doctor↔lab = ф7 —
  NOT written yet.) Never judges medicine — the doctor judges; the brain structures.
- Input blocks: PLACE (girl's topic / the «Заключения» board) · ROLE (`[HH:MM] Имя (роль):`
  prefix — roles from the registry, never guessed; the repeat-girl flag rides here — in ф5 it is
  always absent, see §4.7 note) · HISTORY (this topic's chronology) · STATE (§4.5 list) · INPUT.
- Knowledge boundaries: knows only its rules + injected blocks; ambiguous → ask; «I don't know»
  allowed.
- Output discipline (shared «Dialog output» frame): reply is exactly ONE of — a ❓ focused
  question · the verdict confirm screen (body + `[[CONFIRM]]` + one `[[TOAST: …]]`) · a clean
  relay message · an explicit silent pass `[[SILENT: <reason>]]` (group room — people mostly talk
  to each other; speak only when addressed, when an authorized person pronounced a decision, or
  when something must be relayed/recorded). Never silent on a duty-holder's message while the
  case awaits a verdict and the message plausibly bears on it (bare «Ок» IS such a message).
- Language: replies Russian 100% (`OUTPUT-LANGUAGE: ru` fixed); Ukrainian input understood,
  answered in Russian, never asked to switch (parent §4.23-G4); plan-step `text_uz` values are
  the one Uzbek output — Latin script per the shared rule.
- Shared rules included as-is: `conductor.md` · `messaging.md` · `dialog-output.md` ·
  `refusal-tone.md` (no `uzbek-latin.md` — RU surface; ф7 adds it with the lab relay if needed;
  the `text_uz` seam is code-guarded instead, §4.8).

**`.claude/rules/1-verdict.md`** (the heart — one rule file):
1. Interrogation ladder, three depths (parent §4.7-3): «подходит» → ONE light ❓ (verbatim pinned:
   «На чём основано решение — пара слов? Может, что-то и смутило, но некритично?»); prescription →
   clinical rationale + the executability drill; «не подходит» → deepest (which findings close the
   program and why). No question when the doctor's own text already carries the answer.
2. Executability rule + the generalized drill example (parent §4.7-4 `<example>` verbatim,
   plus the live corpus case «поднимать железо, возможно капельницами» §4.23-G3): exactly three
   step forms (drug+dose+duration / NAMED investigation / external doctor WITH the goal); a step
   fitting none is not recorded — ask ONLY for the missing concreteness («❓ Чем поднимать — какой
   препарат, доза, срок?»). NEVER invent options the doctor did not say.
3. Closing-🧪 rule (parent §4.8-6): cure-first must end with a named re-take or an external
   clearance; missing → «Что подтвердит выздоровление — пересдача чего?» («подходит + лечение»
   exempt). The same rule is code-enforced (§4.6) — the brain asks early so the tool never
   refuses late.
4. Evidence pointing (parent §4.7-5): propose the basis by pointing at STATE deviation lines
   with their file numbers («Основание — ПЦР от 29 июня, трихомониаз и уреаплазма положительные —
   файл 7?»); the doctor confirms/corrects; pass NUMBERS only (the F-Z8a belt).
5. Verdict form knowledge (parent §4.23-G2): verdicts arrive in fragments and as bare
   «Ок»/«Можна»/«Вот!»; a CONDITIONAL formulation is not a verdict — continue the ladder; «отказ
   навсегда» goes into motivation text (kind stays 3-valued). Kind ambiguity fallback (verbatim
   pinned): «она уже сейчас подходит, или сначала вылечиться?». A button-chosen kind rides STATE —
   never re-guess it; the doctor's later words may supersede it (ask once if they contradict).
6. Rights (parent §4.5-6): nurse decides only for repeat girls (flag in ROLE; ф5: always
   absent → politely ask to wait for the doctor); главврач = the last word on ADMISSION, never
   on prescriptions (treatment steps come only from doctor-1's words, verbatim). Disagreement →
   «Мнения разошлись — финальное слово за кем?» (parent §4.18-B2).
7. Supersede: a rights-holder may re-pronounce; the new verdict replaces the old everywhere
   (latest-wins); run the same ladder on the new one.
8. Reject continuation stub (parent §4.1-6 — the ф5 slice): after a doctor-1 reject ✅ the brain
   asks the donor question IN WORDS («есть смысл отправить её на донора, или второй врач тоже
   откажет?») ONLY when STATE says the donor age gate is open; the ANSWER is recorded in history —
   the forward/switch machinery is ф6 (no tool call; the brain tells the doctor the transfer
   happens after this phase’s code lands — no false promise of an immediate send). STATE carries
   the age-gate line so the brain never computes age itself.

Few-shot `<example>` set (3–5): the parent §4.7 end-to-end dialog (kind button + drill) ·
the executability drill · a silent-pass lurk case · a bare-«Ок» after a chosen kind.

### 4.3 Surface wiring (change 3)

`build_doctor_operator_config` in `normalizer_surface.py`:
`surface=Surface.DOCTOR_OPERATOR` (enum member exists), `output_language="ru"`, `tools=""`,
`pool=DoctorOperatorPool` (new `ClaudePool` subclass in `libs/providers/claude_pools.py`,
own `asyncio.Semaphore(2)` — DI §15: a distinct key so doctor turns never starve the lab/
normalizer), `model=MODEL_SONNET`, `memory_namespace=None` (STATE/HISTORY rebuilt from DB per
turn — lab pattern), `disallowed_tools=DENY_ALL_FS`, `common=(messaging, conductor,
dialog-output, refusal-tone)`. Provider `apps/doctor/providers/operator.py` —
`DoctorOperatorProcessManager(ClaudeProcessManager)` subclass; fail-loud on empty
`Settings.doctor_operator_project_path` (lab precedent); `yield` + `stop_all()`.
Registered in `SURFACES` via `register_surface` at provider resolution (lab wiring mirrored).
Mechanical guards: the §4.23-E2 brain equality lock + the prompt-build include list gain the
doctor surface (a common rule outside the build list is a dead letter); `.env`/`.env.test` gain
the path var; the gitignored setup script parity is checked at Plan.

### 4.4 Doctor topic dialog (change 4)

`apps/doctor/features/dialog/handlers.py` — mirror of `apps/lab/features/dialog/handlers.py`:
- Text in a personal topic of a doctor group (`DoctorGroupFilter` + `by_thread` case lookup) →
  `feed_input` with `dialog_key=case_id`, `output_language="ru"`, `force_ru()`,
  `capture_meta=DialogMeta(surface=DOCTOR_OPERATOR, party="doctor", dialog_key=case_id, …)`
  (`party_for_surface` already maps it — `libs/llm/capture/model.py:64`).
- Board (General) text: ф5 registers NO General dialog (girl-less asks = ф9; the C26 status quo
  holds). Media in topics: no route until ф7 — logged
  (`doctor_dialog_media_ignored`, INFO) and left unanswered, never crashes.
- **Speaker-attribution prefix** (the ф5 multi-party primitive): every INPUT line is prefixed
  `[HH:MM] {Имя} ({роль}): {текст}` — name+role resolved from the registry
  (`DoctorRegistryRepository`: duty holders / nurses; the OWNER resolves via the `managers`
  table as a named writer — hand-off LOCKED decision; a manager id would resolve too but the
  guard keeps managers read-only, so it cannot reach the brain). Time in Tashkent
  (`now_tashkent()`).
- **`[[SILENT:]]` marker**: new member of the `brain_dialog` marker-line family
  (`split_silent_line` beside `split_toast_line`); when the whole reply is a silent pass the
  turn posts NOTHING, logs `doctor_dialog_silent_pass` (INFO, reason field), state returns to
  `in_dialog`; capture records the turn (auditable misses). Engine change is additive — existing
  surfaces unaffected (drift-locked token pin).
- FSM: `USER_IN_TOPIC` keying accepted for ф5 (Grill-1) — the interrogation is 1:1 in practice;
  ф5а re-keys dialog state per topic.
- Logging: `doctor_dialog_started` / `doctor_dialog_turn` / `doctor_dialog_confirmed` /
  `doctor_dialog_completed` / `doctor_dialog_cancelled` (lab naming family), `module=doctor`
  mapping check in `logging_config._add_module`; `flow_run_id` bound; `contact_id` from the case.

### 4.5 STATE / HISTORY (change 5)

- `CaseHistoryReader(Protocol)` in `libs/doctor_link`:
  `async def case_history(contact_id: int) -> str` — implemented by
  `apps/potential/adapters/doctor_history.py` wrapping `AdvisorContextBuilder` with
  `HistoryScope.DOCTOR` (medical slice only; the scope set + renderer already exist — ф4).
  Boundary: apps/doctor never imports apps/potential.
- `apps/doctor/services/verdict_context.py::build_verdict_state(case, snapshot, cs)` — the
  STATE block, code-composed (first turn only, K-6 pattern):
  `программа` · `раунд {no} ({primary})` · `выбранный тип: {chosen_kind|—}` (from the tap hook) ·
  `панель: {header.checklist}` · deviation lines with file numbers («ОАК от 8 июня: гемоглобин
  90 ↓ — файл 3» — from `CollectedSet.slots[].parameters` `flag != "normal"` +
  `conclusion`/`has_finding` for УЗИ, joined to `snapshot.rounds[].file_refs` ordinals) · the
  CODE-NUMBERED file list (`файл {file_no}: {label_ru}`) · the donor age-gate line (from the
  existing `compute_program_age_block` values, injected as text — §4.2 rule 8 reads it) ·
  `сегодня {business_today()}` · `менеджер {header.manager}`.
  Excluded (ф6+): gates line, ОЖИДАЕТСЯ, plan-step numbering for launch marks.
- `CollectedSet` is re-read live via the existing `CollectedSetReader` port by the round's
  `send_id` — no new lab crossing.

### 4.6 record_response + invariants (change 7)

`apps/doctor/mcp_tools.py` (lab `mcp_tools.py` shape; `surfaces=frozenset({Surface.
DOCTOR_OPERATOR})`; `_not_confirmed` gate first — producer-tools precedent). Args: `kind`
(3 literals) · `motivation` (verbatim RU) · `reason_code` · `evidence_file_nos: list[int]` ·
`plan: list[{order, step, text_ru, text_uz, drug?, dose?, duration?, closing}]`.
Code invariants (parent §4.16-B), each refusing with a brain-facing directive that names the
missing thing:
1. non-empty `motivation` AND non-empty `evidence_file_nos`;
2. `kind` structural — never re-parsed from text downstream;
3. rights by ACTOR id (`ctx.telegram_id`): active duty holder of THIS group · nurse only with
   the repeat flag (ф5: always false → always refused politely) · `verdict_override` duty =
   главврач; anyone else → refusal result;
4. `kind=cure_first` refused unless ≥1 plan step has `closing=true`;
5. latest-wins supersede allowed (same rights check); append-only history;
6. `evidence_file_nos` resolved via the case snapshot to `file_ids` — an unknown number refuses
   with the valid range (F-Z8a: the model never carries internal ids);
7. `text_uz` fields pass `guard_uzbek_latin` at this seam (dry card `libs.core.uzbek_latin` —
   brain-written Uzbek about to be stored).
On pass: `sink.doctor_verdict(...)` inserts the event; the tool sets the code-set outcome flag
(the `deliver_committed` pattern) for `outcome_ok`.

### 4.7 Verdict-kind buttons (change 6)

Topic card keyboard (board card unchanged — `📂/📋` only). `DoctorVerdictCb` CallbackData
(short unique prefix, §15 collision grep at Plan). States per parent §4.7-1 (verbatim labels
pinned): 1 — `[📋 Список]` / `[🟢 Подходит] [🟢🤒 Подходит, лечение]` / `[🤒 Лечение]
[🔴 Не подходит]` (green via `styled_button`); 2 — tap → confirm row naming the choice
(`[✅ Да, подходит]` · `[✅ Да, подходит + лечение]` · `[✅ Да, лечение]` · `[✅ Да, не подходит]`
/ `[◀ Нет]`); 3 — «Да» → `chosen_kind` persisted (snapshot round field — the ф4 placeholder —
values `approved|approved_with_plan|cure_first|rejected`; `kind_chosen` case event; the event
payload merges the first two into `approved`) + keyboard collapses to `[📋 Список]`; 4 — after
commit the kind buttons never return. Tap rights = §4.6 item 3 check (a tap IS pronouncing);
refusal → the plain no-access toast (lab texts, parent §4.16-C — no new wording). Card TEXT
never changes between states 1–3 (keyboard-only edits via `group_sender`).
`ensure_verdict_keyboard(round)` — ONE pure derivation used by tap handlers AND `ensure_topic`
rebuild (Grill-6): no verdict & no choice → state 1; choice pending → state 3; verdict committed
→ state 4. Free text without any tap still works (brain parses; ambiguity → the pinned fallback
question).

### 4.8 Commit flow (change 8)

✅ on the brain's confirm screen → `confirm_turn` (engine) with:
- `outcome_ok` = the code-set flag / latest `doctor_verdict` event for (case, round) exists —
  the DB-outcome seatbelt; the brain's words are never the truth;
- `on_success` (ordering fixed, Grill-R2 — the EVENT is the commit point, UI heals passively):
  (1) post the normalized verdict text (confirm body) into the topic via `group_sender`;
  (2) pin it (pin failure → `logger.error`, degrade); (3) delete the interrogation drafts
  (`delete_messages_chunked` — parent §4.7-9); (4) repaint topic+board caption tails
  (`· 🟢 Подходит` / `· 🟢🤒 Подходит, лечение` / `· 🤒🧪 Лечение и анализы` / `· 🔴 Не подходит`)
  and the topic title glyphs (parent §4.6-3 set: 🟢/🟢🤒/🟢🧪/🟢🤒🧪/🤒/🤒🧪/🧪/🔴 — computed from
  kind + plan step components); (5) snapshot update: `verdict_message_id`, pin id appended;
  (6) `verdict_committed` case event. A crash mid-sequence leaves the event committed + stale
  UI; heal = passive re-render + `ensure_topic` rebuild re-posting the verdict text from the
  LATEST event when `verdict_message_id` is null.
- Every render entrypoint `force_ru()` (ф4 Grill-1 precedent — dispatch runs in the lab's uz
  context; the confirm/commit path runs in the doctor group, still forced).

### 4.9 Manager-side fold + readers (change 9)

- `compute_doctor_1st/2nd`: a `DOCTOR_VERDICT` branch closes `awaiting_conclusion` →
  `approved` → green close (`🟢 🥼 {дата}` — existing date/circle template family);
  `rejected` → negative close (existing `idle_line.py` already forces 🔴 for a negative
  🥼-close — zero new render code); `cure_first` → green close (parent §4.3-B: cure-first is
  GREEN). ф5 renders the BARE line only — no plan expandable, no reject-reason expandable, no
  gates (ф6). Verdict date in Tashkent (`ev.created_at.astimezone(TASHKENT).date()` — the
  existing fold-branch family; timezone.md row wording extended in the same change).
- `pending_verdict.py` releases on the verdict (the existing `awaiting_conclusion` flip does it
  — verify by test, not assumption).
- Readers checklist (K-1 lesson, each an explicit Plan task): `advisor_context.py` — renderer
  line for `DOCTOR_VERDICT` + membership in `_DOCTOR_EVENTS`; reports `detailed_rows.py` /
  `summary_tables.py`; the unseen fold is UNTOUCHED (no `doctor_message` until ф7). Plan runs
  the mandated `grep` over every `candidate_events` consumer.
- Legacy replay drift-lock: fold changes are ADDITIVE; the byte-identical legacy replay test
  (ф4 T13 pattern) must stay green untouched.

### 4.10 Tests + eval probes (change 10)

- Unit: invariants 1–7 of §4.6 (each refusal + the pass path); `ensure_verdict_keyboard`
  derivation matrix; fold branches incl. supersede latest-wins; `kind_chosen` merge mapping.
- E2E (mock_server, `e2e_bot` family): happy path — dispatch (ф4 fixture) → tap 🤒 → «Да» →
  brain stub interrogation → ✅ → event + pins + tails + manager 🟢 line; failure path — tool
  refusal (no evidence) keeps the dialog open; rights path — nurse tap → toast, keyboard stays.
  LLM mocked per testing.md §25 (`AsyncMock(spec=DoctorOperatorProcessManager)`).
- Interface-token drift-locks (testing.md §27): `[[SILENT:` marker · `OUTPUT-LANGUAGE: ` ·
  tool name/arg spelling in the brain files ↔ code.
- Belt-style brain probes (`others/acceptance/`, toolkit style; run at Execute on the real
  brain): (1) bare «Ок» after a chosen kind → verdict, not silence; (2) «подходит» light ladder
  — exactly one ❓; (3) vague prescription → drill, no invented options; (4) cure-first without
  closing step → the closing question; (5) evidence pointing by file numbers; (6) nurse text
  verdict on a non-repeat girl → polite refusal; (7) Ukrainian input → Russian reply;
  (8) silent pass on doctor↔nurse side talk; (9) conditional formulation → ladder continues.

### 4.11 Knowledge sync (change 11)

`docs/system/apps/doctor/verdict.md` (new twin: flow, invariants, keyboard states, event
payload) + `core.md` scope note flip; `docs/system/apps/doctor/logging-events.md` new events;
manager skill (`ai/surfaces/qa-assistant/potential/skills/` track-b doctor line: «врач вынес
вердикт — карточка сама закрывает синюю строку», bare-line semantics); the doctor brain per
§4.2. Drafted with this design, re-reviewed at Plan, finalized at Execute.

## 5. Grill results (pre-mortem design-grill + red-team)

| # | Finding («3 months later it failed because…») | Disposition |
|---|---|---|
| G1 | **Two writers, one topic:** FSM keying is `(chat, user, thread)` (`main.py:138` USER_IN_TOPIC) — the nurse's message opens a SECOND dialog on the same Claude session (`dialog_key=case_id`); `events_isolation` serializes per user, not per topic; a confirm keyboard is answerable only by the FSM owner (другой тапнет — StateFilter молчит). | ACCEPT for ф5 (interrogation is 1:1 in practice; guard whitelist is small) + document in code; the per-topic re-key + FIFO is ф5а's FIRST work item. The brain-side risk (interleaved turns) is bounded by the shared session seeing both users' turns. |
| G2 | **Tap-vs-text race:** doctor taps «Лечение», then writes «вообще-то подходит». | MITIGATE in brain rule 5 (button kind in STATE, later words may supersede, contradiction → one clarifying question) + `chosen_kind` snapshot update is idempotent latest-wins. |
| G3 | **Silent pass eats a verdict:** bare «Ок» classified as chatter. | MITIGATE: brain rule (never silent on a duty-holder's message while a verdict is pending) + probe 1 + every silent pass logged with reason + captured (ф2) — auditable, not invisible. |
| G4 | **Brain passes a wrong/raw file id as evidence.** | MITIGATE in code: tool takes NUMBERS only, resolves via snapshot, refuses unknowns with the valid range (F-Z8a). |
| G5 | **Cure-first refusal loop:** tool keeps refusing a plan the brain keeps re-sending. | MITIGATE: refusal strings are brain-facing directives naming the exact gap; brain rule 3 asks the closing question EARLY; probe 4. |
| G6 | **Rebuild resurrects dead buttons:** a swept topic re-posts the state-1 keyboard on a committed case → a stale tap re-opens choosing. | MITIGATE: `ensure_verdict_keyboard` is the ONE derivation for post AND rebuild; unit matrix covers all 4 states; tap handlers re-check commit state before acting (idempotent). |
| G7 | **Supersede leaves stale UI:** re-pronounce works in the fold but old pinned verdict + old tail confuse. | MITIGATE: commit flow always repaints tails/title and pins the NEW message (old pin stays — history by design, parent §4.8-4); fold is latest-wins by construction. |
| G8 | **A reader renders «?» on the new event** (fix-4 K-1). | MITIGATE: readers checklist is explicit Plan tasks + the mandated consumer grep. |
| G9 | **Interface-token drift:** `[[SILENT:` / tool arg spelling diverge between brain text and code. | MITIGATE: token pin drift-locks (§4.10) in the same change that introduces each token. |
| G10 | **Non-atomic commit:** crash between event insert and pins/tails. | ACCEPT the ф4 at-least-once stance: event = commit point; UI heals passively (ordering fixed in §4.8; rebuild re-posts verdict from the event when `verdict_message_id` is null). |
| R1 | Red-team: a manager (read-only) or stranger taps a kind button. | Covered: guard toasts non-whitelisted; rights check in the tap handler refuses writers-without-duty with the plain toast (parent §4.16-C — no new texts). |
| R2 | Inversion check: what would guarantee failure — improvising brain LOGIC at Execute; skipping probes; sneaking batching into ф5. | All three explicitly forbidden by this doc (logic pinned §4.2; probes §4.10; batching = ф5а). |
| P1 | Prerequisite feasibility: no NEW external setup — groups/registry seeded since ф4; the only env addition is `doctor_operator_project_path` (owner-free, dev-side). | PASS. |

## 6. Self-review

Pass (2026-07-14, author, main context): no duplication with the parent (this doc derives and
cites); no contradictions found after the supplement-gotcha supersede was written down
explicitly; scope re-counted ≈14 tasks ≤ 16; every §3 row has a §4 detail; every Grill finding
has a disposition; conventions checked (StrEnum/frozen/Literal/frozenset — §4.1; structured
logging events — §4.4; errors→topic via engine banners; DI provider-per-file — §4.3; bilingual —
manager-facing strings ride existing `_t` template families, doctor group is deliberately
RU-hardcoded like the lab's UZ). Unproven assumption consciously carried: real-doctor brain
behaviour — bounded by probes + live acceptance, not by this doc.

## 7. Out of scope (ф5)

- **ф5а `conveyor-2-group-engine`** (owner 2026-07-14): §4.18-A debounce batching · per-topic
  FIFO/dialog-state re-key · rebuild-before-send · §4.18-B1/B2 message-id-verified decision
  recording. Seeded by ф5's Post-work.
- ф6: gates ДИФ/Вылет (§4.16-A/D, `gate_verdict.py` extension) · plan hints/expandables
  (§4.3-C..H) · rounds 2+ / re-dispatch (§4.12) · reject branching + donor forward + program
  switch + stop renders (§4.1-6..8) · the «Заключение 1-го врача» supplement writer.
- ф7: `doctor_message` storage · 💬 badges/inbox · `read_case_file` + `deliver_to_topic`
  `file_no` · doctor↔lab relay (brain job 3) · media routing in doctor topics.
- ф8/ф9: triage · girl-less shelf · program questions (§4.14) · assembled decisions §4.18-B3/B4
  + C · repeat-entry flag machinery (until then the nurse's verdict right never activates).
- The dispatch mechanism (ф4 — consumed, not rebuilt); deployment (owner big-bang).
