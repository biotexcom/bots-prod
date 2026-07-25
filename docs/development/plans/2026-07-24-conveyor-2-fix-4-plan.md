# conveyor-2-fix-4 — doctor delivery & cards — Plan

**Authored on Opus 5** (2026-07-25). Supersedes the first draft (`bcb9242d`), which was
authored on Sonnet 5 in violation of the owner's stage-model policy of 2026-07-25
(Design + Plan + Execute → Opus 5). The prior draft's factual base was largely sound and its
verified findings are carried forward and re-attributed below; **§0 lists what this rewrite
CHANGES and why** — read it first, then the plan.

**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` §4.0 (standards) ·
§4.4 (fix-4 detail) · §4.6 (reconciliation) · §4.7 (riders R1–R3).
**Ledger (the owner's verbatim decisions — the wording source for every caption):**
`others/acceptance/conveyor-2/conveyor-2-fix.md` §§F2-08 (L173-188), F2-11 (L214-230),
F2-55 (L1289-1300), F2-55-доп-2 (L1323-1411), F2-56 (L1302-1321), F2-57 (L1413-1424),
F2-58 (L1426-1449), F2-59 (L1451-1487), F2-60 (L1489-1521), F2-62 (L1548-1566),
F2-64 (L1581-1606), F2-67 (L1719-1776), F2-68 case-2 (L1808-1847) + СКВОЗНЫЕ (L1893-1906).
**Hand-off:** `docs/development/handoff/conveyor-2-fix-4.md`.

---

## 0. What this rewrite changes (and the evidence)

Seven substantive corrections. Each was found by doing at Plan time the verification the
prior draft deferred to Execute.

| # | Prior draft | This plan | Evidence |
|---|---|---|---|
| 0.1 | F2-58: "6 of 8 checks feasible; checks 4 (вес) + 5 (спираль) NOT DONE — no data source" | **4 feasible, 4 NOT DONE — a different split.** Check 5 (спираль) **IS** feasible; checks 2, 3, 7 are **NOT** | The prior grep looked for a *field* named `спираль`/`iud`. The check needs the УЗИ **free-text conclusion**, which exists: `CollectedSlot.conclusion` (`libs/lab_link/__init__.py:183`), populated from `Slot.conclusion` (`apps/lab/models/snapshot.py:58`) via `apps/lab/adapters/collected_set.py:85`. Conversely checks 2/3/7 need **parsed анкета fields**, and the анкета is a `_doc(...)` panel item (`apps/lab/features/board/panels.py:50-62`) whose slot carries **zero** `parameters` — verified end-to-end |
| 0.2 | Анкета hard-facts digest: "verify at Execute; if no structured fields, document the gap" | **NOT DONE, proven now.** No анкета parsing exists anywhere | Same chain as 0.1. `_collect_files` (`collected_set.py:113-115`) returns анкета **files only**; no reader writes `parameters` for a document slot |
| 0.3 | Analyses summary "grouped by MEDICAL CATEGORY … grep-verify `panels.py` for a category field before inventing one" | **`PanelItem` has NO category field — it must be authored.** The full 10-category × 30-slot map is written out in §2.3 of this plan | `PanelItem` fields are `id, display, kind, label_ru, is_document` only (`panels.py:31-41`). The map is validated by the owner's own «28 позиций»: the surrogate panel has **exactly 28** non-document analysis slots |
| 0.4 | *(absent)* | **NEW Task 12 — the 1024-char caption cap.** The new summaries ride as album captions; over-cap = `TelegramBadRequest` in prod AND a 400 from the mock validator in E2E | `tests/mock_server/validators.py:113` rejects >1024. The doctor delivery path has **no** guard; three house precedents do (`libs/telegram/dm_files.py:39`, `libs/flows/group_confirm.py:79,92`, `libs/flows/brain_dialog.py:341`). The УЗИ-with-findings variant realistically exceeds 1024 |
| 0.5 | Task 2: "`status` = the existing status/verdict line, unchanged text" | **There is no existing doctor status line.** F2-60 §5's five doctor states are new vocabulary this phase must author | `board_caption` (`apps/doctor/features/board/render.py:74-81`) emits `{emoji} {name} · {date}` and nothing else; the verdict arrives only as a `verdict_tail` suffix |
| 0.6 | Task 2 never mentions the checklist shape | **F2-60 §3's three-block checklist is scoped in.** Today `checklist_block` is a flat `✅ {label}` list | `render.py:132-135` — one flat join, no grouping |
| 0.7 | «Собираем N/34» | **35 / 37 / 12** — the real panel sizes | `uv run python -c "from apps.lab.features.board.panels import PANEL_ITEMS; ..."` → surrogate 35, surrogate_donor 37, donor 12. «34» is the owner's illustration, not a constant |

Carried forward from the prior draft, re-verified true this session: `applied == 48`
(`tests/libs/test_migrate_fresh_db.py:77`) · `tests/apps/doctor/features/board/test_templates_uz.py`
exists · the fold guard tuples at `compute_doctor_1st.py:110` / `compute_doctor_2nd.py:84` ·
`_CONVEYOR_SUCCESS` at `track_b_doctor_1st_line.py:32` / `track_b_doctor_2nd_line.py:25` ·
`plan_hint_texts` has **3** call sites · `board_caption` has **5** · `record_round` has 11
(1 prod + 10 test) · aiogram **3.29.1**, `FSInputFile(path, filename=None, chunk_size=65536)`.

---

## 1. Context briefing

### 1.1 What this phase is

fix-4 is the doctor half of the conveyor-2 acceptance fix: delivery composition, card layout,
verdict vocabulary and rendering, and cross-document validation. It rides fix-1's rails
(idempotent posting F2-27, transient retry, the `md_to_telegram_html` boundary, `media_albums`
caption-last) and fix-3's mechanisms (lazy lab topics, the `board_card.py` layout core, the
watchman pattern).

Twelve ledger items: F2-08 · F2-11 · F2-55-доп-2 · F2-56 · F2-57 · F2-58 · F2-59 · F2-60 ·
F2-62 · F2-64 · F2-67 · F2-68 (case-2 only).

**Out of scope** (design §7 + hand-off): every brain-TEXT change (Conveyor-5 polygon; Execute
never touches `ai/**`) · F2-68 cases 1/3/4 and the question-accordion mechanism (fix-5) ·
F2-65 card machine (fix-5) · DM surfaces / F2-37 (fix-5) · the pre-existing repo-wide
ruff/format debt · **F2-58 checks 2, 3, 4, 7 and the анкета digest** (no data source — §2.4,
escalated to the owner, never faked).

### 1.2 Architecture — verified by reading this session

Every claim below carries the file:line it was read from. Nothing here is from memory.

**Snapshot / persistence.** `DoctorCaseSnapshot` (`apps/doctor/models/snapshot.py:85-123`) is
the jsonb source of truth: `CaseRound` per round (`:33-50`), `CaseHeader` once (`:53-70`),
`PendingSurface` resume memory (`:73-82`). Every field is additive Pydantic with a default —
a new field needs **no migration** (database.md §20). Confirmed: `tests/libs/test_migrate_fresh_db.py:77`
pins `applied == 48` and **no task in this plan touches SQL**.
The `_file_nos_are_unique` validator (`:108-123`) is the invariant every file-touching task
must keep green; `record_round` (`board_service.py:1327`) is the ONE `file_no` assignment site.

**Render / cards.** `apps/doctor/features/board/render.py`:
- `board_caption` (`:74-81`) → `f"{program_emoji(program)} {html.escape(girl_name)} · {format_day_month(dispatch_date)}"`.
  **One line. No status line, no blocks.** 5 call sites, all in `board_service.py`: `_question_caption`
  (`:203`), `_post_board_card` (`:549`), `_post_anchor` (`:583`), `_repaint_decided` (`:1116`),
  `toggle_list` (`:1456`).
- `checklist_block` (`:132-135`) → a **flat** `"\n".join(f"✅ {slot.label_ru}" …)`. No grouping.
- `verdict_tail` (`:144-168`) and `verdict_glyphs` (`:171-184`) — `verdict_tail` is
  `match` + `assert_never`, so a new `DoctorVerdictKind` member **fails mypy** until every
  branch is handled. That is the intended safety net, not an obstacle.
- `topic_title` (`:59-71`) defaults `glyphs="🔵"` — the waiting state of F2-68's glyph grammar.

**The date bug (F2-11).** Every caption call site computes `business_today()` **fresh**:
`_question_caption` (`board_service.py:206`), `_post_board_card` (`:552`), `_post_anchor`
(`:586`), `_repaint_decided` (`:1121`), `toggle_list` (`:1457`). A rebuild after a sweep
therefore re-dates the card to the sweep day. Nothing persists the true dispatch/ask date.

**The toggle bug (F2-60 §6).** `toggle_list` (`:1432-1496`) rebuilds the caption from
`board_caption(...)` + optional checklist and **never appends a verdict tail** — while
`_repaint_decided` (`:1103-1161`) does. So a 📋 press on a decided card silently drops
«🟢 Подходит». This is exactly the live 20:08 observation.

**Post seam.** `post_to_topic` (`:1163-1190`) → `_post_items` (`:1192-1224`) →
`_post_album` (`:1226-1252`) / `_post_single` (`:1294-1313`).
- `_post_album` already puts the caption on the **last item** of a chunk (fix-1 F2-55, `:1236-1240`).
- `_post_items` puts the caption on the **first chunk** (`:1214`, `chunk_caption = caption if first else ""`).
  F2-55-доп-2 wants the summary under the **last** batch → this line is a real defect.
- **No caption-length guard anywhere on this path.** See §2.5.

**Delivery composer.** `apps/doctor/services/delivery.py`:
- `compose_delivery` (`:176-216`) emits: main УЗИ pack → one message per finding бланк →
  clean-analysis packs (caption on the FIRST, `:158`) → one message per deviating analysis →
  анкета pack → optional supplement.
- F2-55-доп-2 **deletes** the per-bad-blank message shape (owner: «типо реплай зачем?») and
  merges everything into the batch summaries. So `_finding_uzi_message` (`:131-144`) and
  `_deviation_analysis_message` (`:163-173`) are folded away, not extended.
- `_main_uzi_message` (`:99-128`) orders `video_items + clean_blank_items` — **video first**,
  the exact inverse of F2-55-доп-2's "видео ФАЙЛОМ последним элементом".
- `DoctorDeliveryService._deliver_one` (`:248-298`) resolves non-documents to fresh uploads
  **only inside a mixed documents pack**; the `len(items) < 2 or not has_document` fast path
  (`:269`) posts everything else by raw `file_id` — so today **no file can be renamed**.
- `_resolve_photo` (`:300-330`) / `_resolve_video` (`:332-368`) are the degrade-on-failure
  precedent Task 11 mirrors: GCS miss → `logger.warning` + fall back, never block dispatch.

**Data model at the seam.** `libs/lab_link/__init__.py`:
`CollectedSlot` (`:174-187`) = `slot_id · label_ru · kind("analysis"|"ultrasound") ·
is_document · form_date · conclusion · recommendation · has_finding · parameters · files`.
`CollectedParameter` (`:153-161`) = `name · value · unit · reference · flag("normal"|"above"|"below")`.
`CollectedSet` (`:190-198`) = `send_id · program · passport_file_id · passport_name · slots`.
**This is the complete input to delivery composition and to every crosscheck.** Note what is
absent: no date of birth, no weight, no анкета parameters, no per-file extracted name.

**Panels.** `apps/lab/features/board/panels.py` — `PanelItem` (`:31-41`) is
`id · display · kind · label_ru · is_document`. **No category/group field.** Sizes measured
this session: surrogate **35**, surrogate_donor **37**, donor **12** items; the surrogate
panel holds **28** non-document analysis slots — exactly the owner's «28 позиций».

**Verdict vocabulary.** `DoctorVerdictKind` (`libs/doctor_link/__init__.py:28-33`) has three
members. It is consumed by: `mcp_tools.py` `_KINDS` (`:46`) → `_RESPONSE_SCHEMA` (`:54`) →
`_check_substance` (`:271`) → `_plan_refusal` (`:322`) → `_composed_summary` (`:348`);
`render.py` `verdict_tail`/`verdict_glyphs` (both `assert_never`);
`DoctorVerdictRecord.__post_init__` (`:195-211`); and the manager-side folds
`compute_doctor_1st.py:110` / `compute_doctor_2nd.py:84`, whose guard
`kind_val not in ("approved", "cure_first", "rejected")` fires
`doctor_1st_unknown_verdict_ignored` at ERROR and leaves the girl's blue wait open forever.
**A new member that misses that tuple pages the error topic on its first live use.**

**Composed summary (F2-59).** `composed_ru`/`composed_uz` are already written end to end —
`mcp_tools.py::_composed_summary` (`:348-373`) → `DoctorVerdictRecord` (`:192-193`) → the
`doctor_verdict` candidate event. Repo-wide grep confirms **no fold or render reads them**.
fix-4's F2-59 duty is therefore the READ half, plus removing the verdict pin.

**Pins.** Three sites pin the verdict record: `commit_verdict_surface` (`:917`),
`_repost_round_verdict` (`:785`), `_heal_verdict` (`:824`). F2-59 §1 and F2-68's СКВОЗНЫЕ
both say the verdict is never pinned. The **anchor** pin (`_post_anchor:594`) stays — that is
the girl's card, a different message.

**Twin cards (F2-62).** `_repaint_decided` (`:1103-1161`) edits both copies through
`card_ops.edit_card_caption` (`card_ops.py:74-94`), whose `_EDIT_ERRORS` catch (`:29`)
**swallows a lost message at WARNING and returns None** — the caller cannot tell success from
loss. That is precisely «молча пропустила». The lab twin has the same shape
(`apps/lab/services/lab_intake_service.py::_sync_cards`).

### 1.3 Skill audit trail (§2, MANDATORY) — honest record

Read **in full this session**: `error-handling-patterns`, `structured-logging`,
`python-testing-strategies`, `python-idioms` (§§1-4 in full, remainder skimmed for the
anti-pattern table). Read as project rules (auto-loaded, in context in full): `testing.md`,
`error-handling.md`, `logging.md`, `templates.md`, `database.md`, `architecture.md`,
`handlers.md`, `handlers-potential.md`, `dependency-injection.md`, `timezone.md`, `markdown-style.md`.

Applied, per skill:
- **`error-handling-patterns`** — the handler matrix + "log OR raise" govern every boundary
  named per task: a repaint DEGRADES (reusing `_DEGRADE_ERRORS`, `board_service.py:111-116`),
  an event/DB write PROPAGATES. §4 "try block scope — minimal" governs the new
  `edit_card_caption` bool return (Task 7): the `try` wraps only the edit call.
  No new bare `except Exception`; no new hand-rolled retry.
- **`structured-logging`** — every new path gets a snake_case event with `case_id` bound;
  new ERROR events reach the Telegram error topic through the existing
  `logger.error()` pipe. **Conflict noted and resolved:** the global skill says "no PII";
  the project's `logging.md` §2 deliberately overrides it (name/phone ARE logged in full).
  The project rule wins — girl names are logged unredacted.
- **`python-testing-strategies`** — mock at the service boundary (`AsyncMock`), factory
  builders, one concept per test, no sleeps. **Conflict noted and resolved:** the global skill
  documents `asyncio_mode = "strict"` and a Supabase stack; this project is `auto` mode on
  asyncpg (`testing.md` §1). The project rule wins — no `@pytest.mark.asyncio` decorator is
  needed on new async tests, and the existing doctor test modules' own conventions are copied.
  *(Both conflicts are stale-global-skill observations, surfaced to the owner, not blockers.)*
- **`python-idioms`** — guard clauses, `match`/`assert_never` exhaustiveness (already the
  house style in `render.py`), f-strings, `is not None` where `0`/`""` are valid, no mutable
  defaults. Every code snippet in this plan is ≤88 columns so a verbatim copy is lint-clean.
- **`telegram-features`** — consulted for the album/caption constraint set; the binding facts
  are pinned in §3's ledger with their live-verified source. Albums are 2–10 items; a caption
  is ≤1024 chars; `sendMediaGroup` has no `reply_markup`.
- **`python-design-patterns`** — the new crosscheck (Task 15) and the category map (Task 13)
  are **pure functions over frozen inputs**, matching `compose_delivery`'s own style. No new
  class, no Protocol (single consumer each) — the skill's own YAGNI line.
- **`python-layered-architecture`** — every new function stays in its neighbours' layer:
  `delivery.py` stays a pure composer, `board_service.py` stays the one post/render seam,
  no handler gains logic.
- **`test-quality`** — applied to Task 15's crosscheck (independent boolean checks over a
  typed input → each gets its own corpus-cited parametrized case). Skipped for the thin
  render/composer functions per the skill's own "when NOT" clause.
- **`postgres-patterns`** — read-checked, **N/A**: no task touches SQL (§1.2, every new field
  is additive jsonb).
- **`async-python-patterns`** — **N/A confirmed, not assumed**: no task adds a background task,
  fire-and-forget, or watchman. Delivery stays a sequential-await flow per `board_service.py`'s
  own docstring ("no fire-and-forget — a render failure must surface").
- **`redis-patterns`, `fastapi-patterns`, `docker-patterns`, `python-performance`** — N/A, no
  task touches Redis, HTTP routes, deployment, or a hot path.
- **`tighten-types` / `try-except`** — Execute-time audit skills, correctly skipped at Plan.
- **`dry`** — all 6 shards read; see §2.6.

---

## 2. Norms, safeguards, and the artefacts this plan authors

Rider R1 obliges the Plan to carry every test and every text **in full**, because Execute may
run on a weaker model. §§2.1-2.5 are those artefacts.

### 2.1 Conventions
- **Naming** (dry glossary): `compose_*` for surface builders, `resolve_*` for lookups,
  `ensure_*` for guards, `_*_line` for one rendered line — matching `board_service.py` /
  `delivery.py` vocabulary exactly.
- **Types**: every closed string set is a `StrEnum` or `Literal`, never a bare `str`; new data
  shapes are frozen dataclasses (`slots=True`) in-process; absence is `| None`, never a
  sentinel string. `mypy --strict` first time, no `Any`, no bare generics.
- **Errors**: repaints/renders DEGRADE via the existing `_DEGRADE_ERRORS` tuple; event and DB
  writes PROPAGATE. Every prod-reachable error path emits `logger.error` so
  `TelegramErrorHandler` forwards it.
- **Bilingual**: every new user-facing string is `_t(ru, uz)` on `DoctorBoardTemplates`, with a
  UZ-branch assertion appended to the existing
  `tests/apps/doctor/features/board/test_templates_uz.py`.
- **Never break**: `_file_nos_are_unique`; the `assert_never` exhaustiveness in
  `verdict_tail`; the one-`file_no`-assignment-site rule.

### 2.2 The doctor status line — NEW vocabulary (F2-60 §5)

Today no such line exists (§1.2). These five are the complete set; they are the **card**
status, distinct from the **topic-title glyphs** of §2.7. New `DoctorBoardTemplates` methods:

| State | RU | UZ | When |
|---|---|---|---|
| waiting | `🔵 Ждёт заключения` | `🔵 Xulosa kutilmoqda` | no committed verdict |
| approved | `🟢 Подходит` | `🟢 Mos keladi` | `APPROVED`, no treatment |
| approved + treatment | `🟢 Подходит 💊 назначено лечение` | `🟢 Mos keladi 💊 davolash tayinlandi` | `APPROVED` + treatment |
| cure first | `💊 Сначала лечение` | `💊 Avval davolash` | `CURE_FIRST` |
| preliminary | `🧪 Предварительно подходит` | `🧪 Oldindan mos keladi` | `PRELIMINARY_APPROVED` (Task 3) |
| rejected | `🔴 Не подходит` | `🔴 Mos kelmaydi` | `REJECTED` |

The owner's F2-60 §5 uses 💊 on the **card**; F2-68 §1 uses 🤒 in the **topic title**. Both are
his own words for different surfaces — this is not a contradiction and neither is "corrected".
Per F2-60 §1 the status line carries **no date** (the date lives in the header alone).

### 2.3 The analyses category map — NEW (F2-55-доп-2)

`PanelItem` has no category (§0.3), so this map is authored here and lives beside the panels
as a `dict[str, AnalysisCategory]`. Order is the owner's own order in his worked example.
Coverage is complete across all three programs (30 distinct analysis slot ids).

| # | Category (RU heading) | UZ | slot_ids |
|---|---|---|---|
| 1 | Кровь и моча | Qon va siydik | `cbc_esr`, `cbc`, `urinalysis` |
| 2 | Мазки | Surtmalar | `pap_smear`, `infection_smears` |
| 3 | TORCH | TORCH | `toxoplasma`, `rubella`, `cmv` |
| 4 | Гормоны | Gormonlar | `tsh`, `free_t4`, `free_t3`, `anti_tpo`, `prolactin`, `amh` |
| 5 | Свёртываемость | Ivish | `coagulogram` |
| 6 | Группа крови | Qon guruhi | `blood_group_rh` |
| 7 | Обмен | Modda almashinuvi | `fasting_glucose`, `hba1c`, `homa_ir` |
| 8 | Печень | Jigar | `total_bilirubin`, `alt`, `ast` |
| 9 | Инфекции | Infeksiyalar | `hiv`, `hep_b`, `hep_c`, `syphilis` |
| 10 | ПЦР | PZR | `pcr_gonococcus`, `pcr_ureaplasma`, `pcr_trichomonas`, `pcr_mycoplasma`, `pcr_chlamydia` |

An unmapped slot id falls into a final **Прочее / Boshqa** group and emits
`doctor_delivery_uncategorized_slot` at WARNING — a new panel item must never silently vanish
from the summary. A drift-lock test asserts every `PanelItem` of every program is mapped
(the WARNING group is allowed to be empty but the test names any unmapped id).

### 2.4 F2-58 — the eight checks, honestly triaged

| # | Owner's check | Verdict | Basis |
|---|---|---|---|
| 1 | ФИО on every blank = passport | **Covered at intake, nothing to add** | The per-file «чужое имя» verdict already rejects a foreign-name blank at intake, so a rejected file never reaches a slot; no per-file extracted name is stored (`Slot`/`FileTrail`, `apps/lab/models/snapshot.py:37-75`), so cross-doc re-checking has no input. Ledger itself: «частично есть» |
| 2 | Возраст/ДР: анкета = паспорт | **NOT DONE** | Анкета is a document slot with zero parsed `parameters` (§0.1); no DOB in `CollectedSet` |
| 3 | Рубец/кесарево/операции: УЗИ ↔ анкета | **NOT DONE** | The УЗИ half is available (`conclusion`), the анкета half is not — a *cross*-check needs both. A one-sided flag would silently redefine the owner's check; escalated instead |
| 4 | Вес: анкета ↔ фактический | **NOT DONE** | Neither side is captured: анкета unparsed, and no measured weight exists anywhere (`Contact.weight` is the girl's own self-report at potential intake, not the clinic's measurement) |
| 5 | Спираль на УЗИ → должна быть снята | **DO IT** | A text scan of the ultrasound `conclusion` for `спираль` / `ВМС` / `внутриматочн` — the data is there (`CollectedSlot.conclusion`) |
| 6 | Даты бланков: свежесть · не в будущем · сходятся | **DO the two new halves** | `CollectedSlot.form_date` exists. Freshness already lives at intake (`Slot.stale`); "not in the future" and "spread across ≤N days" are new and implementable here |
| 7 | Прошлое участие в программе | **NOT DONE** | Would need a new read across the potential seam plus an анкета field; no existing carrier |
| 8 | Полнота заключений: эндометрий · фолликулы | **DO — complete it** | `_has_endometrium` + `no_endometrium_warn` already ship (`delivery.py:93-96,125`); the **follicle** half is missing and is added |

**Net: 3 checks implemented (5, 6, 8-completion), 1 confirmed already covered (1), 4 NOT DONE
with proof.** The owner is told, in the session's findings table, that checks 2/3/4/7 need a
new data-capture path (parsing the анкета) — his call, not the plan's.

### 2.5 The caption-length rule — NEW (§0.4)

Telegram caps a media caption at **1024 characters**; the mock server enforces it
(`tests/mock_server/validators.py:113` → 400 → `TelegramBadRequest`). The delivery path has no
guard, and F2-55-доп-2's summaries are far longer than today's one-liners — the УЗИ-with-findings
variant, which carries verbatim conclusions plus «Рекомендовано» per zone, realistically exceeds it.

**Rule (the house pattern, from `dm_files.py:39` / `group_confirm.py:79,92` /
`brain_dialog.py:341`):** when a composed caption exceeds the budget, post the album with **no
caption** and send the text as its **own follow-up message** immediately after, in the same
thread. The album keeps its files; the doctor keeps the whole text; nothing is truncated —
truncating a medical summary is forbidden (`logging.md` §2's spirit, and clinically unsafe).

Budget constant `_CAPTION_BUDGET = 1024 - 50` mirrors the lab's existing
`intake_render.py:37` (the 50-char headroom absorbs HTML entity expansion, since the limit is
counted after entity parsing).

### 2.6 Reuse catalog (§3 gate)

All six shards read: `.claude/skills/dry/{SKILL,cards-lab,cards-libs,cards-libs-flows,cards-libs-llm,cards-libs-telegram}.md`.

| Concept | Nearest | Decision |
|---|---|---|
| Card layout | `libs.telegram.board_card` — `bold_card_header`/`compose_card_body` (`:91-104`) | **REUSE** — Task 2 wires it; its own docstring says "the doctor's dispatch-date wiring is fix-4" |
| **Three-block checklist** | **`apps/lab/features/board/intake_render.py::checklist_blocks` (`:146-155`) — fix-3 already shipped F2-60's exact grouping on the lab side** | **MIRROR, cannot import** — `apps/doctor` importing `apps/lab` is forbidden (architecture.md, drift-locked). The two take different inputs (`CollectedSet` vs `LabSnapshot`). Task 2 reproduces the lab's rule **exactly**, including "omit an empty block", so the surfaces cannot drift. 2nd instance → rule of three says do not extract yet; the extraction moment is a 3rd surface |
| **Whole card caption** | **`apps/lab/features/board/intake_render.py::card_caption` (`:158-…`)** | **PRECEDENT to follow** — it already renders bold header + status block + 3 blocks; Task 2's doctor version is its twin through the shared `board_card` core |
| Album build/partition | `libs.telegram.media_albums` | **NOT reused** — the doctor path has its own kind-aware `_album_media`/`_post_album` with per-item captions and `FSInputFile`; the card's own "NOT for" line warns against merging group and DM album rules |
| Caption overflow | `libs.telegram.dm_files` `caption_fits` (`:39`); lab `CAPTION_BUDGET` (`intake_render.py:37`) | **PATTERN, not import** — `dm_files`' card says do not merge DM and GROUP rules, and the lab constant is a lab-module private. Task 12 defines its own budget with the same 1024−50 value and implements the split locally. **See Task 12's note on why the doctor SPLITS where the lab SHORTENS** |
| Category grouping · crosscheck · twin-card recreate | none | **BUILD NEW** — confirmed by a fresh probe this session |

Probe re-run (MANDATORY — this plan introduces concepts the design's probe did not name):
`uv run python -m tooling.dry.probe.reuse_probe "caption overflow guard album text follow-up,
analysis category grouping medical panel summary, cross document validation warning lines,
twin card recreate lost copy"` → `SOURCES: symbols ok · registry ok · live_code ok · features
ok · glossary 4 rows`; 7 of 630 symbol matches shown (i18n + `libs/models/enums` only), 7 of 40
feature matches (spec twins only). **No component exists for any of the four.** Build-new is honest.

Rule-of-three watch: the probe lists 34 repo-wide duplicate families, all in
`apps/potential/.../handlers/` (confirm-flow and picker clones). **No task in this plan adds an
instance to any of them** — that extraction remains fix-5's preparatory refactor, per design §4.5.

### 2.7 Topic-title glyph grammar (F2-68 §1) — verification, not new code

`verdict_glyphs` (`render.py:171-184`) already composes `🟢`(approved) + `🤒`(treatment) +
`🧪`(analyses), and `topic_title`'s default `🔵` covers waiting. That yields 8 of the 9 states;
the 9th is `PRELIMINARY_APPROVED → 🧪`, added by Task 3. So this half of F2-68 is a
**parametrized verification test over the owner's own table**, not a rewrite:

`🔵` ждёт · `🟢` подходит · `🟢🤒` подходит+лечение · `🟢🧪` подходит+досдача · `🟢🤒🧪` всё
вместе · `🤒` сначала лечение · `🧪` предварительно подходит · `🤒🧪` лечение+досдача ·
`🔴` не подходит.

*(Noted, not "fixed": `verdict_tail` renders `cure_first` as the fixed pair «🤒🧪 Лечение и
анализы» while `verdict_glyphs` gives `🤒` alone when no analyses step exists. The tail is the
card status line, which Task 2 replaces with §2.2's vocabulary — after Task 2 the two no longer
disagree, because the tail stops being the status carrier.)*

---

## 3. External-API ledger (§3 gate — every named dep, proven)

| Dep | Constructor / config | Call | Errors | Retry | Limits | Verified this session |
|---|---|---|---|---|---|---|
| `aiogram` | — | — | — | — | — | `uv run python -c "import aiogram; print(aiogram.__version__)"` → **3.29.1** |
| `aiogram.types.FSInputFile` | `FSInputFile(path: str \| Path, filename: str \| None = None, chunk_size: int = 65536)` | passed as `media=` on `InputMedia*`, or `document=`/`photo=`/`video=` on `send_*` | none of its own — failures surface as the enclosing send's `TelegramBadRequest`, already handled by `_DEGRADE_ERRORS` / `is_thread_gone` | N/A | `filename` is **independent of the real path** — exactly Task 11's rename mechanism | `inspect.signature(FSInputFile.__init__)` → `(self, path: 'str \| Path', filename: 'str \| None' = None, chunk_size: 'int' = 65536)` |
| `sendMediaGroup` (via `GroupSender.send_media_group`) | — | 2–10 items per album; homogeneous (documents alone; photos+videos may mix) | `TelegramBadRequest` on a mixed document/video album, on a kind-mismatched `file_id`, and on an over-cap caption | GroupSender's queue absorbs `TelegramRetryAfter` | **caption ≤1024 chars** — enforced in prod and by `tests/mock_server/validators.py:113`; **no `reply_markup`** on an album | Limits pinned in the repo: `_CAPTION_MAX = 1024` (`libs/telegram/dm_files.py:31`, `libs/flows/group_confirm.py:40`, `libs/flows/brain_dialog.py:84`), `_MAX_CAPTION_CHARS = 1024` (`tests/mock_server/validators.py:23`), `_ALBUM_MAX = 10` (`board_service.py:100`). Owner's own live ПРОБЫ 1–7 (ledger F2-53, L1196-1228) are the behavioural proof |
| `libs.storage.blob.BlobStore` | Protocol, already injected (`delivery.py:230-232`) | `download(gs_uri: str, dest: Path) -> None` | `OSError` / `GoogleAPIError` / `GoogleAuthError` — already caught at `:317` and `:350`; Task 11 extends the same tuple to `_resolve_document` | the existing degrade-to-fallback (a download miss posts the original `file_id`, unrenamed) — no new retry, and none is stacked on the SDK's own | N/A | Re-read this session at `delivery.py:300-368` |

**No new external library enters the dependency graph** — every new concept (category map,
crosscheck, caption overflow, twin recreate, rename) is pure Python over the aiogram /
BlobStore / Pydantic surface already in these files. `context7` was therefore not invoked; the
§2/§3 trigger ("a task NAMES a library") is satisfied by the four rows above, each proven
against the installed package or a repo-pinned constant rather than recalled.

---

## 4. Clarify log — every ambiguity, self-resolved (Plan asks the owner nothing)

| # | Ambiguity | Resolution | Basis |
|---|---|---|---|
| 1 | The 4th verdict kind's string value | `preliminary_approved` | Every existing member is English snake_case (`cure_first`); brains-english-only-enums doctrine. The RU «предварительно подходит» is display text only |
| 2 | Does `preliminary_approved` need motivation + evidence? | **No** — voiced as-is, like `approved`/`cure_first`. Policy B stays "rejected only" | `mcp_tools.py:275-276` + `DoctorVerdictRecord.__post_init__:198-206`; F2-67/F2-68 ask only for a досдать list |
| 3 | Does it require ≥1 `analyses` plan step? | **Yes** — mirroring `cure_first`'s existing closing-step invariant | F2-68 §7: «"Предварительно подходит" СУЩЕСТВУЕТ ТОЛЬКО при неполной панели» — the state is *defined* by something left to bring. An empty-plan preliminary is indistinguishable from a bare approved |
| 4 | Is `composed_ru`/`composed_uz` mandatory for it? | **Yes, always** (vs `approved`, where it is required only when the plan is empty) | F2-68 case-2's accordion always shows an explicit «▎Предварительно подходит.» intro line that is not derivable from plan steps |
| 5 | Manager-card circle for it: 🟢 or 🔵? | **🟢 `CLOSED_SUCCESS`** | F2-68 СКВОЗНЫЕ: «Кружок у менеджера: 🔵 ждём → 🟢/🔴» — any non-reject closes it green. Case-2's own example shows «🟢 🥼 23 июл.» for exactly this state. The topic-title `🧪` is the richer, separate vocabulary |
| 6 | Filename source for the rename | `slot.label_ru` — already the checklist string | `header.checklist` is built as `[s.label_ru for s in cs.slots if s.files]` (`board_service.py:279`); the ledger demands "ONE naming source for checklist+files+summaries" and it is already one string |
| 7 | Extension by kind | `.pdf` document · `.jpg` photo · `.mp4` video | The ledger's own examples: «Общий анализ крови + СОЭ.pdf», «УЗИ видео.mp4», «Анкета — лист 1.jpg» |
| 8 | Multi-page анкета filenames | `Анкета — лист {n}.jpg`, 1-based in slotted order | Ledger's own example, verbatim |
| 9 | Two files in ONE slot (e.g. a УЗИ бланк + its video) | Suffix from the 2nd on: `{label}.pdf`, `{label} (2).pdf` | Filenames must stay unique inside an album; the video is separately named «УЗИ видео.mp4» by its own slot |
| 10 | Does F2-56's delivery gate need production code? | **No — a loud belt only.** A structured ERROR, never a raise | The intake gate shipped in fix-3 makes «собрано» impossible without the video, and `collected_set()` returns only filled slots. Crashing an unreachable-by-construction path would violate "fail fast where genuinely reachable"; the log is what would catch a regression of the intake gate |
| 11 | Does the crosscheck block on the format tasks? | **Yes — crosscheck depends on format** | Its ⚠️ lines are inserted at the TOP of the summaries the format tasks compose; building the summary shape first avoids rewriting its tests twice |
| 12 | Caption over budget — truncate or split? | **Split, never truncate** | A truncated medical summary can drop a deviation line. §2.5's follow-up-message rule is the house pattern |
| 13 | `_question_caption`'s shape under the F2-60 rewrite | **Excluded** — it keeps the one-line format, inlined at its own call site | The question-stage card has no checklist and no verdict status (f9 §4.3). Folding it into `compose_card_body` would append a trailing blank line and change its byte shape for no benefit |

Nothing is left open.

---

## 5. Task graph

```
T1 (dates) ──→ T2 (status line + layout + 3-block checklist + toggle bug)
T3 (preliminary_approved) ──┬─→ T4 (glyph grammar + verdict never pinned)
                            └─→ T5 (composed text on the manager accordion)
T11 (panel filenames) ──→ T12 (caption-overflow rule) ──→ T13 (analyses summary)
                                                      └──→ T14 (УЗИ album + анкета)
{T13, T14} ──→ T15 (crosscheck)
T6 [P] · T7 [P] · T8 [P] · T9 [P] · T10 [P] — independent of everything above
T16 (knowledge-sync) — last, depends on all
```

### 5.1 Spec-coverage map — no orphan item, no orphan task

| Ledger item | Task(s) |
|---|---|
| F2-08 plan hints by type | T6 |
| F2-11 dispatch/ask date persistence | T1 |
| F2-55-доп-2 delivery format | T11 (names) · T12 (caption cap) · T13 (analyses) · T14 (УЗИ + анкета) |
| F2-56 delivery-side video gate | T9 |
| F2-57 name style sweep | T8 |
| F2-58 auto-crosscheck | T15 |
| F2-59 verdict never pinned + composed text | T4 (pin) · T5 (render) |
| F2-60 card layout + toggle bug | T2 |
| F2-62 twin-card sync | T7 |
| F2-64 анкета as evidence + round-kind | T10 |
| F2-67 verdict vocabulary | T3 |
| F2-68 case-2 (glyphs · order · not pinned) | T4 (glyphs + pin) · T13/T14 (message order) |

T16 is the plan's own process obligation (knowledge-sync), not a ledger item.

---

## 6. Tasks

Every task: exact files · interfaces with signatures · TDD steps with the run command and the
expected outcome · Definition of Done · logging · risk/rollback. Commit each GREEN task
separately (the cycle's own commits are pre-authorized).

---

### Task 1 — Persist the dispatch date and the question ask date (F2-11)

**Files:** `apps/doctor/models/snapshot.py` · `apps/doctor/services/board_service.py` ·
`apps/doctor/adapters/doctor_link.py` · `tests/apps/doctor/models/test_snapshot.py` ·
`tests/apps/doctor/services/test_board_service.py`.

**Interfaces**
- `CaseRound` gains `dispatch_date: date | None = None` — additive, backward-read
  (database.md §19/§20). Requires a runtime `from datetime import date` in `snapshot.py`
  (Pydantic evaluates the annotation at class-body time; `from __future__ import annotations`
  is not enough).
- `DoctorCaseSnapshot` gains `question_ask_date: date | None = None`, parallel to the existing
  `question_glyph` / `question_board_mid` / `question_card_mid` trio.
- `record_round(...)` gains `dispatch_date: date | None = None` — **defaulted deliberately**:
  BLAST-GREP `grep -rn "\.record_round(" apps/ tests/` → **11 sites** (1 production,
  `adapters/doctor_link.py:171`; 10 across
  `tests/apps/doctor/services/test_board_service.py` + `test_board_service_idempotent.py`). A
  required parameter would break all ten. Resolved inside as
  `stamp = dispatch_date or business_today()`.
- Every caption call site reads `rnd.dispatch_date or business_today()` instead of calling
  `business_today()` directly. After this task the ONLY `business_today()` calls for this
  purpose are the two stamping sites (`record_round`, `open_question_surface`) plus the
  backward-read `or` fallbacks.

**TDD steps**

1. **RED** — append to `tests/apps/doctor/models/test_snapshot.py`:
   ```python
   def test_case_round_carries_an_optional_dispatch_date() -> None:
       rnd = CaseRound(
           no=1, kind=RoundKind.PRIMARY, send_id=5, dispatch_date=date(2026, 7, 10)
       )
       assert rnd.dispatch_date == date(2026, 7, 10)

   def test_case_round_dispatch_date_defaults_to_none() -> None:
       assert CaseRound(no=1, kind=RoundKind.PRIMARY, send_id=5).dispatch_date is None

   def test_question_ask_date_survives_the_json_round_trip() -> None:
       snap = DoctorCaseSnapshot(question_ask_date=date(2026, 7, 9))
       dumped = snap.model_dump(mode="json")
       assert DoctorCaseSnapshot.model_validate(dumped).question_ask_date == date(
           2026, 7, 9
       )
   ```
   Run `pytest tests/apps/doctor/models/test_snapshot.py -v`.
   Expect **FAIL** — `ValidationError`/unexpected keyword: neither field exists (verified by
   reading `snapshot.py:33-107` in full this session).
2. **GREEN** — add both fields + the runtime `date` import. Same command → PASS.
3. **RED** — append to `tests/apps/doctor/services/test_board_service.py` (reuse the module's
   own builders; read its top before writing):
   ```python
   async def test_record_round_stamps_the_dispatch_date(monkeypatch) -> None:
       monkeypatch.setattr(
           "apps.doctor.services.board_service.business_today",
           lambda: date(2026, 7, 10),
       )
       repo = _case_repo()
       service = _service(case_repo=repo, sender=AsyncMock())
       await service.record_round(
           11, send_id=5, round_no=1, board_mid=100, topic_mid=200, posted=[]
       )
       mutate = repo.apply_to_snapshot.call_args.args[1]
       assert mutate(_snapshot()).rounds[-1].dispatch_date == date(2026, 7, 10)

   async def test_rebuild_shows_the_stored_date_not_the_sweep_day(monkeypatch) -> None:
       monkeypatch.setattr(
           "apps.doctor.services.board_service.business_today",
           lambda: date(2026, 7, 21),  # the SWEEP day
       )
       snap = _snapshot_with_round(dispatch_date=date(2026, 7, 10))
       service = _service(
           case_repo=_case_repo(read_snapshot=AsyncMock(return_value=snap)),
           sender=(sender := AsyncMock()),
       )
       await service.ensure_topic(11, operator_id=0)
       caption = sender.send_photo.call_args.kwargs["caption"]
       assert "10 июля" in caption
       assert "21 июля" not in caption
   ```
   Run `pytest tests/apps/doctor/services/test_board_service.py -k dispatch_date -v`.
   Expect **FAIL** — every caption site calls `business_today()` unconditionally
   (`:206, :552, :586, :1121, :1457`).
4. **GREEN** — thread the stored date through `_post_board_card`, `_post_anchor`,
   `_repaint_decided`, `toggle_list`, `_rebuild_rounds`; stamp in `record_round`; pass
   `dispatch_date=business_today()` explicitly from `adapters/doctor_link.py:171`. Mirror the
   pattern for `question_ask_date` in `open_question_surface` / `_question_caption` /
   `repaint_question_stage`. Same command → PASS.
5. **Regression** — `pytest tests/apps/doctor/ -x`. Expect PASS: on a first post the stored
   date equals `business_today()`, so every existing post-then-assert test is unchanged; only
   a rebuild-after-time-passes differs, and nothing exercised that gap before.

**DoD:** both fields exist, additive, no migration; the rebuild shows the true dispatch/ask
day; `business_today()` survives only at the two stamping sites and the backward-read
fallbacks; `tests/libs/test_migrate_fresh_db.py` still asserts `applied == 48`.

**Logging:** none new — the shape of `doctor_topic_opened_completed` /
`doctor_board_card_posted` is unchanged.

**Risk / rollback:** additive field, zero migration. The `or business_today()` fallback means a
bad rollout degrades to today's behaviour, never a crash.

---

### Task 2 — Doctor card: status line, shared layout, three-block checklist, toggle bug (F2-60)

**Depends on Task 1** (the header needs the persisted date).

**Files:** `apps/doctor/features/board/render.py` · `apps/doctor/features/board/templates.py` ·
`apps/doctor/services/board_service.py` (`_post_board_card`, `_post_anchor`,
`_repaint_decided`, `toggle_list`, `_question_caption`) ·
`tests/apps/doctor/features/board/test_render.py` ·
`tests/apps/doctor/features/board/test_templates_uz.py` ·
`tests/apps/doctor/services/test_board_service.py`.

**BLAST-GREP** — `grep -rn "board_caption(" apps/doctor/` → 5 sites, all in `board_service.py`:
`:203` `_question_caption` · `:549` `_post_board_card` · `:583` `_post_anchor` · `:1117`
`_repaint_decided` · `:1456` `toggle_list`. Per clarify #13, `_question_caption` is **excluded**
and keeps the one-line shape by inlining today's expression at its own site:
```python
caption = (
    f"{program_emoji(header.program)} {html.escape(header.girl_name)}"
    f" · {format_day_month(ask_date)}"
)
```
`checklist_block` has 1 call site (`board_service.py:1461`); `verdict_tail` has 2
(`:947` and — after Task 1 — the repaint path).

**Interfaces**
- NEW `DoctorBoardTemplates` methods for §2.2's six states: `status_waiting()`,
  `status_approved()`, `status_approved_treatment()`, `status_cure_first()`,
  `status_preliminary()` (Task 3 fills its arm), `status_rejected()` — each `_t(ru, uz)`.
- NEW `doctor_status_line(kind: DoctorVerdictKind | None, *, has_treatment: bool) -> str` in
  `render.py` — `None` = no committed verdict = waiting. `match` + `assert_never` on the enum,
  so a future kind cannot silently fall through to «Подходит» (the exact trap
  `verdict_tail`'s docstring already documents).
- `board_caption` is REPLACED by
  ```python
  def board_caption(
      *,
      program: str,
      girl_name: str,
      passport_name: str | None,
      dispatch_date: date,
      status: str,
      blocks: tuple[str, ...] = (),
  ) -> str:
  ```
  returning `compose_card_body(header=bold_card_header(short_name(passport_name or girl_name),
  format_day_month(dispatch_date)), status=status, blocks=blocks)`.
  The program emoji rides the header (`f"{program_emoji(program)} {…}"`) so F2-60 §1's
  «🤰 **Sartbayeva U.A.** 22 июля» shape is exact.
- NEW `checklist_blocks(cs: CollectedSet | None, labels: list[str]) -> tuple[str, ...]` —
  F2-60 §3's three blocks in fixed order: **analyses** (`kind == "analysis" and not
  is_document`) · **УЗИ** (`kind == "ultrasound"`, which already includes the `uzi_video`
  slot) · **анкета** (`is_document`). An empty block is omitted entirely (never a blank
  heading). Falls back to `labels` (the persisted `header.checklist`) when `cs is None`,
  grouping by the same rule via the slot-id map of §2.3 — the `header.checklist` list holds
  labels only, so the fallback groups by label match and any unmatched label joins the
  analyses block.
  **This MIRRORS the lab's already-shipped `apps/lab/features/board/intake_render.py::checklist_blocks`
  (`:146-155`, fix-3) — same three kinds, same order, same omit-empty rule.** It is a parallel
  implementation, not a copy-paste and not an import: `apps/doctor` may never import
  `apps/lab` (architecture.md, drift-locked) and the two consume different types
  (`CollectedSet` vs `LabSnapshot`). Rule of three: this is the 2nd instance, so no
  extraction now — but Execute must read the lab function first and reproduce its behaviour
  exactly, so the two surfaces cannot drift apart. A drift-lock test asserting both produce
  the same block ORDER for equivalent input is cheap insurance and is included below.
- `toggle_list` and `_repaint_decided` both compose their caption through **one** private
  helper so no site can forget the status again:
  ```python
  async def _caption_for(
      self, case_id: int, header: CaseHeader, rnd: CaseRound | None, *, expanded: bool,
      cs: CollectedSet | None,
  ) -> str: ...
  ```
  It resolves the committed verdict once (`latest_verdict_committed`) and passes
  `doctor_status_line(...)` into `board_caption`. **This is the mechanical fix for F2-60 §6** —
  the bug was one call site composing a caption differently, so the plan removes the
  possibility rather than patching the symptom.

**TDD steps**

1. **RED** — `tests/apps/doctor/features/board/test_render.py`:
   ```python
   def test_board_caption_uses_the_bold_header_geometry() -> None:
       cap = board_caption(
           program="surrogate",
           girl_name="Каримова Камила Руслановна",
           passport_name=None,
           dispatch_date=date(2026, 7, 22),
           status="🔵 Ждёт заключения",
       )
       assert cap.startswith("<b>🤰 Каримова К.Р. 22 июля</b>")
       assert "\n\n🔵 Ждёт заключения" in cap

   def test_board_caption_puts_a_blank_line_before_each_block() -> None:
       cap = board_caption(
           program="surrogate", girl_name="X", passport_name=None,
           dispatch_date=date(2026, 7, 22), status="🟢 Подходит",
           blocks=("✅ Кровь", "✅ УЗИ"),
       )
       assert cap.endswith("🟢 Подходит\n\n✅ Кровь\n\n✅ УЗИ")

   def test_status_line_is_exhaustive_over_the_verdict_kinds() -> None:
       assert doctor_status_line(None, has_treatment=False) == "🔵 Ждёт заключения"
       assert doctor_status_line(
           DoctorVerdictKind.APPROVED, has_treatment=True
       ) == "🟢 Подходит 💊 назначено лечение"
       assert doctor_status_line(
           DoctorVerdictKind.REJECTED, has_treatment=False
       ) == "🔴 Не подходит"
   ```
   Run `pytest tests/apps/doctor/features/board/test_render.py -v`.
   Expect **FAIL** — `board_caption` today takes no `status`/`blocks`/`passport_name` and emits
   one unbolded line (`render.py:74-81`); `doctor_status_line` does not exist.
2. **GREEN** — add the templates, `doctor_status_line`, the new `board_caption`; update the 4
   layout call sites; inline the old expression into `_question_caption`. → PASS.
3. **RED** — the three-block checklist:
   ```python
   def test_checklist_blocks_groups_analyses_uzi_and_anketa() -> None:
       cs = _set(
           _analysis("cbc_esr", "Общий анализ крови + СОЭ", files=[_file("f1")]),
           _us("us_pelvis", "УЗИ малого таза", files=[_file("f2")]),
           _us("uzi_video", "Видео УЗИ", files=[_file("f3", kind="video")]),
           _anketa([_file("f4")]),
       )
       blocks = checklist_blocks(cs, [])
       assert blocks[0] == "✅ Общий анализ крови + СОЭ"
       assert blocks[1] == "✅ УЗИ малого таза\n✅ Видео УЗИ"
       assert blocks[2] == "✅ Анкета"

   def test_checklist_blocks_omits_an_empty_block() -> None:
       cs = _set(_analysis("cbc_esr", "ОАК", files=[_file("f1")]))
       assert len(checklist_blocks(cs, [])) == 1
   ```
   Run → **FAIL** (`checklist_block`, singular, returns one flat string, `render.py:132-135`).
4. **GREEN** — add `checklist_blocks`; delete the singular `checklist_block` — BLAST-GREP
   `grep -rn "checklist_block" apps/ tests/` shows exactly one production caller
   (`board_service.py:1461`) plus one test (`test_render.py:107,115`), both updated here.
   *(The same grep is what surfaced the lab twin at `intake_render.py:190` — read
   `apps/lab/features/board/intake_render.py:146-155` before writing this function.)* → PASS.
   Then add the anti-drift lock:
   ```python
   def test_doctor_and_lab_checklist_blocks_agree_on_order() -> None:
       # Two surfaces, two input types, ONE rule (F2-60 §3): analyses, УЗИ, анкета.
       from apps.lab.features.board import intake_render

       doctor = checklist_blocks(_set_with_all_three_kinds(), [])
       lab = intake_render.checklist_blocks(_lab_snapshot_with_all_three_kinds())
       assert len(doctor) == len(lab) == 3
       assert "Анкета" in doctor[2] and "Anketa" in lab[2]
   ```
   (A test may import both apps — the no-cross-import rule binds production code.)
5. **RED** — the toggle bug, `tests/apps/doctor/services/test_board_service.py`:
   ```python
   async def test_toggle_list_keeps_the_verdict_status_on_a_decided_card() -> None:
       repo = _case_repo(
           has_verdict_committed=AsyncMock(return_value=True),
           latest_verdict_committed=AsyncMock(return_value=_committed("approved")),
       )
       service = _service(case_repo=repo, sender=AsyncMock())
       caption, _kb = await service.toggle_list(11, show=True, cs=None, thread_id=None)
       assert "🟢 Подходит" in caption

   async def test_toggle_list_shows_waiting_before_any_verdict() -> None:
       repo = _case_repo(has_verdict_committed=AsyncMock(return_value=False))
       service = _service(case_repo=repo, sender=AsyncMock())
       caption, _kb = await service.toggle_list(11, show=False, cs=None, thread_id=None)
       assert "🔵 Ждёт заключения" in caption
   ```
   Run `pytest tests/apps/doctor/services/test_board_service.py -k toggle_list -v` →
   **FAIL**: `toggle_list` (`:1432-1496`) never reads a committed verdict on the board branch
   and never appends a status.
6. **GREEN** — route both `toggle_list` and `_repaint_decided` through `_caption_for`. → PASS.
7. **RED/GREEN** — append a UZ-branch assertion to `test_templates_uz.py` for all six new
   status strings, using the file's existing `_lang_var.set("uz")` pattern.
8. **Regression** — `pytest tests/apps/doctor/ -x`. Existing caption assertions **will** break
   (the shape changes by design, owner-approved). Update each to the new shape; do not weaken
   an assertion to make it pass.

**DoD:** every doctor card (board + topic, decided or not, expanded or not) is composed by
`compose_card_body` through the single `_caption_for` helper; the status line carries no date;
the checklist renders in three blocks; the toggle preserves the verdict; UZ branch tested;
the `libs.telegram.board_card` dry card is restamped in this commit (its docstring's "the
doctor's dispatch-date wiring is fix-4" note becomes true).

**Logging:** none new (pure render).

**Risk / rollback:** user-visible caption shape, exactly as the owner specified. `git revert`
restores the one-line caption; the caption is always derived, never stored, so no data risk.

---

### Task 3 — The fourth verdict kind `preliminary_approved` (F2-67)

**Files:** `libs/doctor_link/__init__.py` · `apps/doctor/mcp_tools.py` ·
`apps/doctor/features/board/render.py` · `apps/doctor/features/board/templates.py` ·
`apps/potential/services/track_state/compute_doctor_1st.py` · `compute_doctor_2nd.py` ·
`apps/potential/features/potential_pipeline/render/track_b_doctor_1st_line.py` ·
`track_b_doctor_2nd_line.py` · `tests/apps/doctor/test_mcp_tools.py` ·
`tests/apps/doctor/features/board/test_render_verdict.py` ·
`tests/apps/doctor/test_brain_contract.py` · the two `compute_doctor_*` test modules.

**BLAST-GREP — every consumer of the enum, enumerated so none is missed:**
```
grep -rn "cure_first" apps/ libs/ | grep -v tests
```
→ `libs/doctor_link/__init__.py:32` (member) · `mcp_tools.py` via `_KINDS` (`:46`, derived
from the enum — automatically widens) · `render.py:158` (`verdict_tail` match) ·
`render.py:179` (`verdict_glyphs`) · `templates.py:93` (`tail_cure`) ·
`compute_doctor_1st.py:110` + `compute_doctor_2nd.py:84` (guard tuples — **the dangerous
pair**) · `track_b_doctor_1st_line.py:32` + `track_b_doctor_2nd_line.py:25`
(`_CONVEYOR_SUCCESS` frozensets). **All eight are updated in this task's single commit** — a
partial add either fails mypy (`assert_never`) or, worse, passes mypy and pages the error topic
at runtime (the guard tuples are plain string comparisons, invisible to the type checker).
This asymmetry is why the guard tuples get their own explicit RED test in step 5.

**Interfaces**
- `DoctorVerdictKind.PRELIMINARY_APPROVED = "preliminary_approved"`.
- `_plan_refusal` gains, beside the cure-first arm:
  ```python
  if kind is DoctorVerdictKind.PRELIMINARY_APPROVED and not any(
      s.step == "analyses" for s in plan
  ):
      return _refuse(
          "no analyses step",
          "refused: a preliminary verdict needs at least one analysis to finish "
          "it — what should she still bring?",
          ctx,
      )
  ```
- `_composed_summary`'s required-condition becomes
  `kind is DoctorVerdictKind.PRELIMINARY_APPROVED or (kind is DoctorVerdictKind.APPROVED and not plan)`
  (clarify #4).
- `DoctorVerdictRecord.__post_init__` gains the same analyses-step invariant — the documented
  defence-in-depth the class's own docstring explains for `cure_first`.
- `verdict_glyphs`: `PRELIMINARY_APPROVED` contributes no circle, so the existing
  `parts = "🟢" if kind is APPROVED else ""` already yields `"🧪"` once `has_analyses` is True —
  **no edit needed**, only the new `verdict_tail` arm and `doctor_status_line` arm (Task 2's
  `status_preliminary()`).
- The two guard tuples gain `"preliminary_approved"`; both `_CONVEYOR_SUCCESS` frozensets gain it.

**TDD steps**

1. **RED** — `tests/apps/doctor/test_mcp_tools.py` (reuse the module's `_BASE_ARGS`/`_ctx()`
   helpers; add an `_analyses_step()` builder mirroring the existing treatment-step one):
   ```python
   async def test_preliminary_requires_an_analyses_step() -> None:
       result = await _run_record_response(
           {**_BASE_ARGS, "kind": "preliminary_approved", "plan": []}, _ctx()
       )
       assert result["is_error"]
       assert "at least one analysis" in result["content"][0]["text"]

   async def test_preliminary_requires_a_composed_summary() -> None:
       result = await _run_record_response(
           {**_BASE_ARGS, "kind": "preliminary_approved", "plan": [_analyses_step()]},
           _ctx(),
       )
       assert result["is_error"]

   async def test_preliminary_commits_with_a_step_and_a_summary() -> None:
       result = await _run_record_response(
           {
               **_BASE_ARGS,
               "kind": "preliminary_approved",
               "plan": [_analyses_step()],
               "composed_ru": "Предварительно подходит, нужны ещё анализы.",
               "composed_uz": "Oldindan mos keladi, yana tahlillar kerak.",
           },
           _ctx(),
       )
       assert not result.get("is_error")
   ```
   Run `pytest tests/apps/doctor/test_mcp_tools.py -k preliminary -v` → **FAIL**: `_KINDS` is
   derived from the 3-member enum, so `_check_substance` (`:271`) refuses with
   "kind must be one of approved, cure_first, rejected".
2. **GREEN** — add the member, the `_plan_refusal` arm, the `_composed_summary` condition, the
   `__post_init__` invariant. → PASS.
3. **RED** — `tests/apps/doctor/features/board/test_render_verdict.py`:
   ```python
   def test_verdict_tail_preliminary() -> None:
       assert (
           verdict_tail(DoctorVerdictKind.PRELIMINARY_APPROVED, has_plan=True)
           == "· 🧪 Предварительно подходит"
       )
   ```
   Run → **FAIL** with `AssertionError` from `assert_never` — the exhaustiveness net firing
   exactly as designed (`render.py:166-167`).
4. **GREEN** — add the `verdict_tail` arm + `DoctorBoardTemplates.tail_preliminary()`
   (`_t(ru="🧪 Предварительно подходит", uz="🧪 Oldindan mos keladi")`) and the UZ test. → PASS.
5. **RED — the dangerous pair.** In the `compute_doctor_1st` test module:
   ```python
   def test_preliminary_verdict_closes_success_not_unknown(caplog) -> None:
       state = compute_doctor_1st(
           [_doctor_verdict_event(kind="preliminary_approved")], now=date(2026, 7, 25)
       )
       assert state.kind is TrackBStageKind.CLOSED_SUCCESS
       assert "doctor_1st_unknown_verdict_ignored" not in caplog.text
   ```
   plus the mirror in the `compute_doctor_2nd` module.
   Run → **FAIL**: `compute_doctor_1st.py:110` / `compute_doctor_2nd.py:84` reject the value,
   log at ERROR and leave the girl's blue wait open — the exact live failure this task exists
   to prevent.
6. **GREEN** — before editing, confirm the two files still share the identical guard shape:
   `grep -n 'not in ("approved"' apps/potential/services/track_state/compute_doctor_*.py`
   (verified this session: `compute_doctor_1st.py:110`, `compute_doctor_2nd.py:84`). Extend
   **both** tuples and **both** `_CONVEYOR_SUCCESS` frozensets. → PASS.
7. **RED/GREEN** — `tests/apps/doctor/test_brain_contract.py`: replace the hardcoded
   three-kind test with an enum-derived one carrying a shrink-only pending set, mirroring the
   file's existing `DONOR_ANSWER` exemption:
   ```python
   _VERDICT_KIND_PENDING: frozenset[str] = frozenset({"preliminary_approved"})

   def test_every_verdict_kind_is_named_or_pending_at_the_polygon() -> None:
       text = _brain_text()
       for kind in DoctorVerdictKind:
           if kind.value in _VERDICT_KIND_PENDING:
               continue
           assert kind.value in text, f"the brain never names `{kind.value}`"
   ```
   This is GREEN by construction — the brain is taught the new kind at the Conveyor-5 polygon,
   not here (design §4.8). Stated plainly rather than dressed as a red/green pair.
8. **Regression** — `pytest tests/apps/doctor/ tests/apps/potential/services/track_state/ -x`.

**DoD:** `preliminary_approved` is wired through all eight consumers enumerated in the
BLAST-GREP; a preliminary verdict with an empty plan or no composed summary is refused at the
tool boundary; the manager fold closes it 🟢 and logs no unknown-verdict error; the topic title
shows 🧪; brain-contract exemption recorded, shrink-only.

**Logging:** no new event — the existing `kind` field's value set widens (free text at the DB layer).

**Risk / rollback:** the pending-set exemption means that until the polygon teaches the brain,
the tool simply never receives the kind — zero runtime risk. A revert removes the member and
`assert_never` fails loudly at compile time if anything already used it: normal, not special.

---

### Task 4 — Case-2 glyph grammar verified + the verdict is never pinned (F2-68 case-2, F2-59 §1)

**Depends on Task 3.**

**Files:** `apps/doctor/services/board_service.py` (`commit_verdict_surface`,
`_repost_round_verdict`, `_heal_verdict`) ·
`tests/apps/doctor/features/board/test_render_verdict.py` ·
`tests/apps/doctor/services/test_commit_verdict_surface.py`.

**Interfaces** — §2.7: the glyph half is a verification test, not new code. The pin half
removes **three** call sites (`:917`, `:785`, `:824`) plus their `_DEGRADE_ERRORS` wrappers and
the now-dead `doctor_verdict_pin_failed` log. The **anchor** pin (`_post_anchor:594`) stays.
`commit_verdict_surface`'s `pinned_message_ids` append (`:985`) also drops the verdict id —
that list is the pin bookkeeping, and keeping a never-pinned id in it would mislead any future
reader.

**TDD steps**

1. **RED** — the owner's own table, `test_render_verdict.py`:
   ```python
   @pytest.mark.parametrize(
       ("kind", "treatment", "analyses", "expected"),
       [
           (DoctorVerdictKind.APPROVED, False, False, "🟢"),
           (DoctorVerdictKind.APPROVED, True, False, "🟢🤒"),
           (DoctorVerdictKind.APPROVED, False, True, "🟢🧪"),
           (DoctorVerdictKind.APPROVED, True, True, "🟢🤒🧪"),
           (DoctorVerdictKind.CURE_FIRST, True, False, "🤒"),
           (DoctorVerdictKind.CURE_FIRST, True, True, "🤒🧪"),
           (DoctorVerdictKind.PRELIMINARY_APPROVED, False, True, "🧪"),
           (DoctorVerdictKind.REJECTED, False, False, "🔴"),
       ],
   )
   def test_case_2_glyph_grammar(kind, treatment, analyses, expected) -> None:
       assert (
           verdict_glyphs(kind, has_treatment=treatment, has_analyses=analyses)
           == expected
       )

   def test_waiting_state_is_the_topic_title_default() -> None:
       assert topic_title(
           passport_name=None, girl_name="Каримова Камила", manager=None
       ).startswith("🔵")
   ```
   Run: the 7 pre-Task-3 rows PASS (verified by reading `verdict_glyphs`), the
   `PRELIMINARY_APPROVED` row PASSES only because Task 3 landed — which is the point: it pins
   the dependency mechanically.
2. **RED** — `test_commit_verdict_surface.py`:
   ```python
   async def test_commit_verdict_surface_never_pins_the_record() -> None:
       sender = AsyncMock()
       service = _service(case_repo=_case_repo(), sender=sender)
       await service.commit_verdict_surface(
           case_id=_CASE_ID,
           thread_id=_THREAD,
           verdict=RecordedVerdict(
               text="x",
               kind=DoctorVerdictKind.APPROVED,
               has_treatment=False,
               has_analyses=False,
           ),
           actor_id=1,
       )
       sender.pin_chat_message.assert_not_called()
   ```
   Run `pytest tests/apps/doctor/services/test_commit_verdict_surface.py -k never_pins -v` →
   **FAIL** (`board_service.py:917` pins today).
3. **GREEN** — delete all three verdict-record pin sites, their degrade wrappers, the dead log
   site, and the `pinned_message_ids` append of the verdict id. Before deleting, run
   `grep -rn "pin_chat_message" tests/apps/doctor/` and update any test asserting the old
   pin-happens contract — that assertion is now wrong, so it is rewritten, not deleted silently.
4. **Regression** — `pytest tests/apps/doctor/ -x`.

**DoD:** the verdict record is posted and never pinned on the live, rebuild and heal paths;
the anchor pin is untouched; the nine case-2 title states are test-pinned against the owner's
table; no dead pin-failure code remains.

**Logging:** `doctor_verdict_pin_failed` retires for the verdict sites (Task 16 updates
`logging-events.md`). The anchor's own pin logging is untouched.

**Risk / rollback:** purely subtractive; the message id stays recorded either way, so the
rebuild's already-posted check is unaffected.

---

### Task 5 — The brain's composed summary on the manager accordion (F2-59 §2/§3)

**Depends on Task 3.**

**Files:** `apps/potential/models/doctor_1st_state.py` · `doctor_2nd_state.py` ·
`apps/potential/services/track_state/compute_doctor_1st.py` · `compute_doctor_2nd.py` ·
`apps/potential/features/potential_pipeline/render/track_b_doctor_1st_line.py` ·
`track_b_doctor_2nd_line.py` · their test modules.

**Interfaces**
- `Doctor1stState` / `Doctor2ndState` gain `composed_ru: str = ""` and `composed_uz: str = ""`
  (empty-string default, matching the existing `full_ru`/`full_uz` convention in the same
  dataclasses — not `| None`).
- `_apply_doctor_verdict` reads `p.get("composed_ru", "")` / `p.get("composed_uz", "")` off the
  event payload (already written — `apps/potential/adapters/doctor_sink.py`, verified) and
  carries them onto the state.
- The line builders PREPEND the composed text to the accordion body, before the plan hints,
  separated by a blank line — F2-68 case-2's «▎Подходит.» / «▎Предварительно подходит.» intro
  paragraph. When both are empty the output is **byte-identical to today** (the read-both rule
  for legacy events).

**TDD steps**

1. **RED** — the fold carries it:
   ```python
   def test_doctor_1st_carries_the_composed_summary() -> None:
       state = compute_doctor_1st(
           [
               _doctor_verdict_event(
                   kind="approved",
                   composed_ru="Подходит, замечаний нет.",
                   composed_uz="Mos keladi, e'tirozlar yo'q.",
               )
           ],
           now=date(2026, 7, 25),
       )
       assert state.composed_ru == "Подходит, замечаний нет."
   ```
   Run → **FAIL** (no such field).
2. **GREEN** — add the fields + the payload read in both fold modules. → PASS.
3. **RED** — the render:
   ```python
   def test_bare_approved_renders_the_composed_summary() -> None:
       state = Doctor1stState(
           kind=TrackBStageKind.CLOSED_SUCCESS,
           closed_at=date(2026, 7, 25),
           verdict="approved",
           composed_ru="Подходит, замечаний нет.",
           composed_uz="Mos keladi.",
       )
       lines = build_doctor_1st_lines(state, TreatmentState(), date(2026, 7, 25))
       assert "Подходит, замечаний нет." in lines[0].full_ru

   def test_a_legacy_verdict_without_a_summary_is_unchanged() -> None:
       state = Doctor1stState(
           kind=TrackBStageKind.CLOSED_SUCCESS,
           closed_at=date(2026, 7, 25),
           verdict="approved",
       )
       lines = build_doctor_1st_lines(state, TreatmentState(), date(2026, 7, 25))
       assert lines[0].full_ru == ""
   ```
   Run → **FAIL** on the first (nothing reads `composed_ru` today).
4. **GREEN** — prepend when non-empty, in both line builders. → PASS.
5. **Regression** — `pytest tests/apps/potential/ -x -k doctor`.

**DoD:** every conveyor verdict close renders the brain's live human summary on the card AND
the list (accordion parity is F2-41's rule, fix-5's task — this task simply feeds both from
one state field, so parity is preserved rather than newly broken); legacy events render
byte-identically.

**Logging:** none new.

**Risk / rollback:** additive field + prepend-if-present; a revert loses only the new line.

---

### Task 6 — Plan hints grouped by TYPE, attribution dropped (F2-08) `[P]`

**Files:** `apps/potential/features/potential_pipeline/render/verdict_plan_hint.py` ·
`track_b_doctor_1st_line.py` · `track_b_doctor_2nd_line.py` · `formatting.py` ·
`tests/apps/potential/features/potential_pipeline/render/test_verdict_plan_hint.py` +
the `formatting` test module.

**BLAST-GREP** — `grep -rn "plan_hint_texts(" apps/potential/` → **3** call sites (not 2):
`track_b_doctor_1st_line.py:90` · `track_b_doctor_2nd_line.py:74` · `formatting.py:122`
(`plan_hint_for_row`, the LIST row). All three drop the kwarg; `plan_hint_for_row`'s docstring
("attributed when BOTH doctors still have remaining steps") goes stale the moment attribution
dies and is rewritten in the same commit.

**Interfaces** — `plan_hint_texts(steps: tuple[PlanStep, ...]) -> tuple[str, str]`: the
`attributed` parameter and the `_LABEL_RU`/`_LABEL_UZ` dicts are **deleted** (owner: «атрибуция
уходит совсем»). Steps are sorted by type before the existing consecutive-same-type icon loop:
`_STEP_ORDER = {"treatment": 0, "analyses": 1}`, `sorted(steps, key=lambda s: _STEP_ORDER[s.step])`
— stable, so the original order survives inside each type group. Treatment first, then
analyses, matching the design's own §4.4-2 example.

**TDD steps**

1. **RED**:
   ```python
   def test_plan_hint_groups_by_type_across_doctors() -> None:
       steps = (
           _step(order=1, step="treatment", text_ru="Антибиотик", doctor="doctor_1st"),
           _step(order=1, step="analyses", text_ru="АМГ", doctor="doctor_2nd"),
           _step(order=2, step="treatment", text_ru="Капельница", doctor="doctor_2nd"),
       )
       full_ru, _ = plan_hint_texts(steps)
       lines = full_ru.split("\n")
       assert lines[0] == "🤒 Антибиотик"
       assert lines[1] == "Капельница"
       assert lines[2] == "🧪 АМГ"
       assert "врач" not in full_ru
   ```
   Run `pytest .../test_verdict_plan_hint.py -k groups_by_type -v` → **FAIL**: missing required
   keyword `attributed`, and `_render` (`verdict_plan_hint.py:44-59`) walks the original
   doctor-first order, so the icon grouping can never span doctors.
2. **GREEN** — drop the parameter and the label dicts, sort before the loop (the loop itself is
   unchanged — it already omits the icon on a consecutive same-type run). → PASS.
3. Update the 3 call sites + the stale docstring; confirm with
   `grep -rn "attributed" apps/potential/features/potential_pipeline/render/` → zero hits.
4. **RED/GREEN** — the list row:
   ```python
   def test_plan_hint_for_row_has_no_doctor_attribution() -> None:
       hint_ru, _ = plan_hint_for_row(_row_with_both_doctors_remaining())
       assert "1-й врач" not in hint_ru
   ```
   FAIL before step 3 (the `both=True` path renders labels), PASS after.
5. **Regression** — `pytest tests/apps/potential/ -x -k "plan_hint or doctor or formatting"`.

**DoD:** no `attributed` parameter, no label dead code; hints group by type across both
doctors; all three call sites updated. No case-bank duty (the brain never sees this text — it
supplies only the raw plan steps).

**Logging:** none. **Risk:** pure render; the underlying steps are untouched.

---

### Task 7 — Twin cards: detect a lost copy and recreate it (F2-62) `[P]`

**Files:** `apps/doctor/features/board/card_ops.py` · `apps/doctor/services/board_service.py`
(`_repaint_decided`) · `apps/lab/features/board/card_ops.py` ·
`apps/lab/services/lab_intake_service.py` (`_sync_cards`) ·
NEW `tests/apps/doctor/features/board/test_card_ops.py` ·
`tests/apps/doctor/services/test_board_service.py` · the lab intake test module.

**Interfaces**
- `card_ops.edit_card_caption` returns `bool` — `True` on success, `False` on `_EDIT_ERRORS`.
  Backward-compatible by construction: `grep -rn "edit_card_caption(" apps/` shows every
  existing call is a bare `await` statement discarding the result. The `try` still wraps only
  the edit call (error-handling-patterns §4).
- `_repaint_decided` recreates on a `False`: the topic copy via the existing `_post_anchor`
  (+ re-pin), the board copy via the existing `_post_board_card`; the fresh id is persisted
  through `apply_to_snapshot`. **No new posting logic** — only the wiring that calls the
  existing helpers on a detected loss, plus one ERROR log.
- Lab mirror: `apps/lab/features/board/card_ops.py` is a **separate module** from the doctor's
  (dry cards list both) — the `bool` return lands in both. The lab recreate reuses
  `apps/lab/services/board_service.py::post_topic_anchor` for the topic copy; **Execute's first
  step for the lab half is to read `_sync_cards` and confirm which helper posts the board copy
  on a fresh send** (this is the one target this plan could not pin without reading a file
  outside the doctor scope, and it is called out rather than guessed).

**TDD steps**

1. **RED** — new file `tests/apps/doctor/features/board/test_card_ops.py`
   (`find tests/apps/doctor -iname "*card_ops*"` → empty, so this file is created here):
   ```python
   async def test_edit_card_caption_returns_false_on_a_lost_message() -> None:
       sender = AsyncMock()
       sender.edit_message_caption.side_effect = TelegramNotFound(
           method=Mock(), message="message to edit not found"
       )
       ok = await edit_card_caption(
           sender, -100, 999, "x", InlineKeyboardMarkup(inline_keyboard=[])
       )
       assert ok is False

   async def test_edit_card_caption_returns_true_on_success() -> None:
       ok = await edit_card_caption(
           AsyncMock(), -100, 999, "x", InlineKeyboardMarkup(inline_keyboard=[])
       )
       assert ok is True
   ```
   Run → **FAIL** (returns `None` implicitly, `card_ops.py:74-94`).
2. **GREEN** — add the `bool` return in both modules. → PASS.
3. **RED** — the recreate:
   ```python
   async def test_repaint_recreates_a_lost_topic_copy() -> None:
       sender = AsyncMock()
       sender.edit_message_caption.side_effect = [
           TelegramNotFound(method=Mock(), message="message to edit not found"),
           None,
       ]
       repo = _case_repo()
       service = _service(case_repo=repo, sender=sender)
       await service._repaint_decided(
           case_id=_CASE_ID, cfg=_cfg(), thread_id=_THREAD, header=_header(),
           rnd=_round(), tail="· 🟢 Подходит", glyphs="🟢",
       )
       sender.send_photo.assert_called()
       sender.pin_chat_message.assert_called()
       repo.apply_to_snapshot.assert_called()
   ```
   Run → **FAIL** (today the loss is swallowed at WARNING inside `card_ops` and
   `_repaint_decided` moves on).
4. **GREEN** — implement detect-and-recreate. → PASS.
5. **RED/GREEN** — the same pair for the lab `_sync_cards` benign branch.
6. **Regression** — `pytest tests/apps/doctor/ tests/apps/lab/ -x`.

**DoD:** a lost board or topic copy on either surface is detected, paged once to the error
topic, and recreated from the existing post helpers — no manual UPDATE ever needed again.

**Logging:** NEW `doctor_card_copy_lost` and `lab_card_copy_lost`, both ERROR, keys `case_id` /
`send_id` + `copy` (`"topic"` | `"board"`).

**Risk / rollback:** the recreate reuses already-tested helpers. The only new risk is a double
recreate under two concurrent repaints — no worse than today's envelope, since the process is
single-worker by architecture lock (`main.md` "Single process, single worker"). A revert
restores today's silent swallow.

---

### Task 8 — Name-style sweep in doctor + lab texts (F2-57) `[P]`

**Files:** discovered by the sweep; the drift-lock lands in
`tests/apps/doctor/features/board/test_render.py`.

**Baseline measured this session:** `grep -rn "\.upper()" apps/doctor/ apps/lab/ | grep -v test_`
→ **no girl-name caps call exists** in current code. `board_caption` and `topic_title` already
route through `short_name` (`render.py:71,79`). So the sweep is expected to be near-empty, and
its deliverable is the guard.

**TDD steps**

1. Run the sweep and record the output in the commit message:
   ```
   grep -rn "girl_name\|passport_name" apps/doctor/ apps/lab/ --include=*.py | grep -v test_
   ```
   For every hit, classify: HUMAN-facing (a group message, a caption, a title) vs
   BRAIN-prompt-facing (a STATE block — brains get the full name by design).
2. For every HUMAN-facing hit that does not route through
   `libs.telegram.board_card.short_name`, write a RED test pinning today's wrong output, fix
   the call site, watch it go GREEN.
3. Land the drift-lock regardless of hit count:
   ```python
   def test_no_caps_girl_name_render_in_doctor_or_lab() -> None:
       hits = subprocess.run(
           ["grep", "-rn", r"girl_name\.upper\|passport_name\.upper",
            "apps/doctor/", "apps/lab/"],
           capture_output=True, text=True, check=False,
       )
       assert hits.stdout == "", f"caps-name render found:\n{hits.stdout}"
   ```
   (Same shape as the repo's existing grep drift-locks in `tests/test_rule_guards_drift.py`.)

**DoD:** the sweep output is recorded; every human-facing name render goes through
`short_name`; the drift-lock is green. **Logging:** none. **Risk:** text-only, revertable per hit.

---

### Task 9 — Delivery-side video belt (F2-56 delivery half) `[P]`

**Files:** `apps/doctor/services/delivery.py::_main_uzi_message` ·
`tests/apps/doctor/services/test_delivery_composer.py`.

Per clarify #10 this is a **belt, not a gate**: fix-3's intake gate makes «собрано» impossible
without the video, and `collected_set()` returns only filled slots, so an ultrasound pack with
no video is unreachable by construction. The belt is what would catch a regression **of that
gate** instead of silently shipping an incomplete УЗИ pack to a doctor.

**TDD steps**

1. **RED**:
   ```python
   def test_ultrasound_without_a_video_pages_loud(caplog) -> None:
       cs = _set(_us("us_pelvis", "УЗИ малого таза", files=[_file("f1")]))
       compose_delivery(cs)
       assert "doctor_delivery_missing_video" in caplog.text
   ```
   Run `pytest tests/apps/doctor/services/test_delivery_composer.py -k missing_video -v` →
   **FAIL** (no such log exists).
2. **GREEN** — in `_main_uzi_message`, when ultrasound slots exist and no video item does:
   `logger.error("doctor_delivery_missing_video", slot_ids=[s.slot_id for s in ultrasound_slots])`.
   Delivery still proceeds (never a raise — an unreachable state must not crash a dispatch).
3. **Regression** — `pytest tests/apps/doctor/services/test_delivery_composer.py -x`. Grep the
   module first for video-less fixtures so an existing test does not trip the new log and turn
   the baseline noisy.

**DoD:** an ultrasound pack assembled without a video pages the error topic instead of shipping
silently. **Logging:** NEW `doctor_delivery_missing_video` (ERROR).
**Risk:** log-only, zero behavioural change.

---

### Task 10 — Анкета as evidence + the round-kind mislabel (F2-64) `[P]`

**Files:** `apps/potential/services/doctor_dispatch.py::_round_kind_for_send` (only if a real
gap appears) · `tests/apps/potential/services/test_doctor_dispatch.py` ·
`tests/apps/doctor/services/test_delivery_composer.py`.

**Analysis (read-only, this session).** Анкета items already flow through the same
`PostedFile` → `record_round` path as every other file and therefore already receive a
`file_no` on a genuine primary round. The ledger's live failure was upstream: the guard
`if anketa_items and round_kind != "secondary"` (`delivery.py:206`) skipped them because
round 1 was mislabelled `"secondary"`, and fix-1's idempotency layer (F2-27) closed the
duplicate-post mechanism that mislabel rode on. So this task's honest deliverable is a
**permanent regression guard**, not speculative new code.

**This is stated plainly rather than dressed as TDD:** both tests below are expected GREEN on
the first run. If Execute's real run disagrees, that is a live gap fix-1 did not close, and the
Definition of Done becomes "fixed in this same commit" — the plan does not pre-judge a result
Execute can measure against a real Postgres.

**Steps**

1. Round-kind guards (`test_doctor_dispatch.py`, real-pool fixtures per `testing.md` §1):
   ```python
   async def test_round_kind_is_primary_for_a_normal_first_send(pool) -> None:
       contact_id, send_id = await _seed_normal_send(pool)
       assert await _round_kind_for_send(pool, contact_id, send_id) == "primary"

   async def test_round_kind_is_stable_across_repeated_reads(pool) -> None:
       contact_id, send_id = await _seed_normal_send(pool)
       first = await _round_kind_for_send(pool, contact_id, send_id)
       second = await _round_kind_for_send(pool, contact_id, send_id)
       assert first == second == "primary"
   ```
2. Анкета numbering (`test_delivery_composer.py`):
   ```python
   def test_anketa_rides_a_primary_round_as_numbered_files() -> None:
       messages = compose_delivery(_set(_anketa([_file("a1"), _file("a2")])),
                                   round_kind="primary")
       assert any(len(m.items) == 2 for m in messages)

   def test_anketa_is_skipped_only_on_a_genuine_secondary_round() -> None:
       messages = compose_delivery(_set(_anketa([_file("a1")])), round_kind="secondary")
       assert all(not m.items for m in messages)
   ```
3. **Regression** — `pytest tests/apps/doctor/services/test_delivery_composer.py tests/apps/potential/services/test_doctor_dispatch.py -x`.

**DoD:** both behaviours are permanently guarded; a reject-by-анкета is possible because the
анкета carries a `file_no` on every primary round. **Logging:** none.
**Risk:** test-only unless a genuine red appears, in which case the fix is scoped to one SQL read.

---

### Task 11 — Panel-position filenames on every delivered file (F2-55-доп-2 naming)

**Files:** `apps/doctor/services/delivery.py` · `apps/doctor/services/board_service.py`
(`_album_media`, `_send_by_kind`, `_post_single`) ·
`tests/apps/doctor/services/test_delivery_composer.py` · `test_delivery_sender.py`.

**Interfaces**
- NEW pure `panel_filename(label_ru: str, kind: FileKindLiteral, *, index: int = 1) -> str` —
  the ONE naming source. Strips the filesystem-unsafe set `/\:*?"<>|`, collapses whitespace,
  appends `.pdf`/`.jpg`/`.mp4` by kind (clarify #7), and suffixes ` (n)` from the second file
  of one slot (clarify #9). The анкета uses the `Анкета — лист {n}.jpg` form (clarify #8).
- `DeliveryItem` gains `label_ru: str = ""` and `display_filename: str | None = None` (both
  additive). `label_ru` is threaded in `_items(slot)` (`delivery.py:62-71`), which already has
  `slot.label_ru` in scope.
- NEW `_resolve_document` mirroring `_resolve_photo`'s shape — a document stays a document;
  only the byte source changes from `file_id` reuse to a fresh GCS download so a filename can
  be set. Same catch tuple (`OSError`, `GoogleAPIError`, `GoogleAuthError`), same
  degrade-to-fallback.
- `_deliver_one`'s fast path (`:269`, `len(items) < 2 or not has_document`) is removed:
  **every** item now resolves before posting, because today no single-file or all-visual pack
  can be renamed at all.
- `_album_media` / `_send_by_kind` build `FSInputFile(it.upload_path, filename=it.display_filename)`
  when `upload_path` is set, keeping the raw `file_id` path as the degrade branch.

**Cost, stated honestly.** This converts delivery from `file_id` reuse to download+re-upload
for every file: a full surrogate panel is up to 35 files per dispatch. That is the price of the
owner's explicit «обязательно переименуем — врач быстрее найдёт», and it is bounded — dispatch
is once per girl per round, sequential, already inside a `TemporaryDirectory`, and each file is
capped at 50 MB (`_CLOUD_UPLOAD_CAP_BYTES`). The degrade path means a GCS outage costs
filenames, never a dispatch.

**TDD steps**

1. **RED** — `test_delivery_composer.py`:
   ```python
   def test_panel_filename_uses_the_checklist_label() -> None:
       assert (
           panel_filename("Общий анализ крови + СОЭ", "document")
           == "Общий анализ крови + СОЭ.pdf"
       )

   def test_panel_filename_sanitizes_unsafe_characters() -> None:
       assert panel_filename("УЗИ: малого таза?", "photo") == "УЗИ малого таза.jpg"

   def test_panel_filename_suffixes_the_second_file_of_one_slot() -> None:
       assert panel_filename("Анкета", "photo", index=2) == "Анкета (2).jpg"

   def test_delivery_items_carry_their_slot_label() -> None:
       cs = _set(_analysis("cbc_esr", "Общий анализ крови + СОЭ", files=[_file("f1")]))
       assert compose_delivery(cs)[0].items[0].label_ru == "Общий анализ крови + СОЭ"
   ```
   Run → **FAIL** (`panel_filename` does not exist; `DeliveryItem` has no `label_ru`,
   `delivery.py:38-51`).
2. **GREEN** — add both. → PASS.
3. **RED** — `test_delivery_sender.py`:
   ```python
   async def test_a_single_document_is_reuploaded_with_its_panel_filename() -> None:
       board = AsyncMock()
       service = DoctorDeliveryService(board=board, blob=AsyncMock())
       item = DeliveryItem(
           file_id="f1", kind="document", size_bytes=100,
           gs_uri="gs://x/f1", label_ru="Группа крови + резус-фактор",
       )
       await service._deliver_one(
           _cfg(), 1, 2, DeliveryMessage(items=(item,), caption="")
       )
       posted = board.post_to_topic.call_args.kwargs["items"]
       assert posted[0].display_filename == "Группа крови + резус-фактор.pdf"
   ```
   Run → **FAIL** (the fast path posts the raw item, `delivery.py:269-271`).
4. **GREEN** — remove the fast path, add `_resolve_document`, thread `display_filename` into
   `FSInputFile`. → PASS.
5. **Regression** — `pytest tests/apps/doctor/ -x`. **Read this first:** run
   `grep -rn "upload_path is None" tests/apps/doctor/` to find every test relying on today's
   `file_id`-reuse shortcut, and update each to the download+rename path. This is the plan's
   highest-blast-radius change.

**DoD:** every delivered file carries its panel-position filename; `panel_filename` is the ONE
naming source and it consumes the same `label_ru` the checklist shows; a GCS miss degrades to
the unrenamed `file_id` with a WARNING and never blocks dispatch.

**Logging:** NEW `doctor_delivery_document_fallback` (WARNING), matching the existing
photo/video fallback shape.

**Risk / rollback:** the largest in this plan. Mitigated by reusing the exact existing
degrade pattern; a revert restores `file_id` reuse wholesale, and no GCS data is touched.

---

### Task 12 — The 1024-character caption rule (NEW — §2.5)

**Depends on Task 11.** **Blocks Tasks 13 and 14** — both compose captions that can exceed the cap.

**Files:** `apps/doctor/services/board_service.py` (`_post_items`, `_post_album`, `_post_single`) ·
`tests/apps/doctor/services/test_board_service.py`.

**Why the doctor SPLITS where the lab SHORTENS.** The lab already solved caption budgeting:
`intake_render.py::card_caption` degrades an over-budget caption to "header + «✅ Yig'ildi N» +
the missing-⬜ lines only" (design §4.11C). That is right **for a card** — a card is one
message carrying buttons and cannot be split, so dropping detail is the only option and the
dropped detail is recoverable by expanding the list. It is **wrong for a delivery summary**:
an album caption carries no buttons, so it CAN be split, and the dropped detail would be a
deviation line a doctor needs. Hence two different rules for two different objects, each
deliberate. Task 2's doctor CARD keeps the lab's shortening philosophy; this task's DELIVERY
summary splits. Execute must not "unify" them.

**Interfaces**
- `_CAPTION_BUDGET = 1024 - 50` module constant, the same value as the lab's
  `apps/lab/features/board/intake_render.py:37` (the headroom absorbs post-entity-parse
  expansion) but declared locally — the lab constant is a lab-module private and
  `apps/doctor` may not import `apps/lab`.
- `_post_items` changes twice:
  1. the caption rides the **LAST** chunk, not the first — `chunk_caption = caption if is_last
     else ""` (today `:1214` is `caption if first else ""`). This is F2-55-доп-2's "summary
     under the LAST batch".
  2. when `len(caption) > _CAPTION_BUDGET`, every chunk posts caption-less and the text is sent
     as its **own** follow-up message in the same thread, immediately after the last album,
     with `parse_mode="HTML"`. It is never truncated (clarify #12).
- The follow-up message is a plain send, so it needs no `PostedFile` entry (it carries no
  file); `record_round`'s per-file bookkeeping is unaffected.

**TDD steps**

1. **RED**:
   ```python
   async def test_caption_rides_the_last_chunk() -> None:
       sender = AsyncMock()
       service = _service(case_repo=_case_repo(), sender=sender)
       items = tuple(_item(f"f{i}") for i in range(12))  # 10 + 2 → two albums
       await service.post_to_topic(
           cfg=_cfg(), case_id=1, thread_id=2, items=items, caption="СВОДКА"
       )
       first_album, second_album = sender.send_media_group.call_args_list
       assert all(m.caption is None for m in first_album.args[1])
       assert second_album.args[1][-1].caption == "СВОДКА"

   async def test_an_over_budget_caption_becomes_a_follow_up_message() -> None:
       sender = AsyncMock()
       service = _service(case_repo=_case_repo(), sender=sender)
       long_caption = "и" * 1100
       await service.post_to_topic(
           cfg=_cfg(), case_id=1, thread_id=2,
           items=(_item("f1"), _item("f2")), caption=long_caption,
       )
       album = sender.send_media_group.call_args.args[1]
       assert all(m.caption is None for m in album)
       assert sender.send_message.call_args.kwargs["text"] == long_caption
   ```
   Run `pytest tests/apps/doctor/services/test_board_service.py -k caption -v` → **FAIL** on
   both: `_post_items:1214` puts the caption on the first chunk, and no length check exists
   anywhere on this path.
2. **GREEN** — implement both. → PASS.
3. **RED/GREEN** — the single-file mirror: one file with an over-budget caption posts the file
   bare + the text as a follow-up (`_post_single`'s caption argument goes `None`).
4. **Regression** — `pytest tests/apps/doctor/ -x`; then
   `pytest tests/apps/doctor/scenarios/ -x` specifically, because the mock server's own
   validator (`tests/mock_server/validators.py:113`) is what would have caught this in E2E.

**DoD:** no doctor delivery can send an over-cap caption; a long summary arrives complete as a
follow-up message; the summary rides the last batch.

**Logging:** NEW `doctor_delivery_caption_overflow` (INFO, keys `case_id`, `chars`) — not an
error (the split is correct behaviour), but visible so the owner can see how often the new
summaries exceed the cap.

**Risk / rollback:** changes message shape for long summaries only; short captions behave
exactly as before. Revertable independently of Tasks 13/14.

---

### Task 13 — The analyses summary: categories and both variants (F2-55-доп-2)

**Depends on Task 12.**

**Files:** NEW `apps/doctor/services/analysis_categories.py` ·
`apps/doctor/services/delivery.py` (`_clean_analyses_messages`,
`_deviation_analysis_message` folded away) · `apps/doctor/features/board/templates.py` ·
`tests/apps/doctor/services/test_delivery_composer.py` ·
NEW `tests/apps/doctor/services/test_analysis_categories.py`.

**Interfaces**
- NEW `AnalysisCategory(StrEnum)` with the ten members of §2.3 plus `OTHER`, and
  `CATEGORY_BY_SLOT: dict[str, AnalysisCategory]` — the full map of §2.3, authored verbatim.
- NEW `category_of(slot_id: str) -> AnalysisCategory` — falls back to `OTHER` and logs
  `doctor_delivery_uncategorized_slot` (WARNING) once per unknown id.
- `compose_delivery` emits **one** analyses summary covering normal AND deviating slots
  together (the owner's explicit merge — «отклонившийся анализ в группе нормы НЕ повторяется»),
  replacing today's caption-on-first-pack plus per-deviation separate messages.
- Caption shape, both variants, space-separated with no `·` (the ledger's own «Оформление
  всех шапок»):
  ```
  🩸 <b>Анализы</b> — 28 позиций ✅ все в норме
  <b>Кровь и моча:</b> ОАК+СОЭ, общий анализ мочи
  <b>Гормоны:</b> ТТГ, Т4 св., …
  ```
  ```
  🩸 <b>Анализы</b> — 28 позиций ⚠️ 2 отклонения
  ⚠️ <b>Глюкоза: 14.9 ммоль/л</b> — норма 3.9–5.6
  ⚠️ <b>ТТГ: 8.2 мкМЕ/мл</b> — норма 0.4–4.0
  <b>Кровь и моча:</b> …
  ```
  The position count is `len([s for s in cs.slots if s.kind == "analysis" and not s.is_document])`
  — the panel's own non-document analysis count (28 for surrogate, §0.7). The deviation line
  reads value + unit + `— норма {reference}` from `CollectedParameter`; a deviating slot is
  omitted from its category's norm list.
- Plural agreement («2 отклонения» / «1 отклонение» / «5 отклонений») uses the existing
  `_plural_ru` helper in `libs/core/i18n.py` — not a hand-rolled branch.

**TDD steps**

1. **RED** — `test_analysis_categories.py`:
   ```python
   def test_every_panel_item_of_every_program_is_categorized() -> None:
       unmapped = [
           item.id
           for items in PANEL_ITEMS.values()
           for item in items
           if item.kind == "analysis"
           and not item.is_document
           and category_of(item.id) is AnalysisCategory.OTHER
       ]
       assert unmapped == [], f"uncategorized panel slots: {unmapped}"
   ```
   Run → **FAIL** (the module does not exist). This is the drift-lock of §2.3: a future panel
   item that nobody categorizes fails here instead of vanishing from a doctor's summary.
2. **GREEN** — author the enum + map + `category_of`. → PASS.
3. **RED** — the normal variant:
   ```python
   def test_all_normal_summary_lists_categories() -> None:
       cs = _set(
           _analysis("cbc_esr", "ОАК+СОЭ", files=[_file("f1")],
                     parameters=(_norm("Гемоглобин"),)),
           _analysis("tsh", "ТТГ", files=[_file("f2")], parameters=(_norm("ТТГ"),)),
       )
       caption = _analyses_caption(compose_delivery(cs))
       lines = caption.split("\n")
       assert lines[0].endswith("✅ все в норме")
       assert "<b>Кровь и моча:</b> ОАК+СОЭ" in caption
       assert "<b>Гормоны:</b> ТТГ" in caption
   ```
   Run → **FAIL**: today's caption is one flat `"{header} {labels} — всё в норме."` line
   (`delivery.py:152-153`), with no categories.
4. **RED** — the deviation variant:
   ```python
   def test_deviations_come_first_and_are_not_repeated() -> None:
       cs = _set(
           _analysis("cbc_esr", "ОАК+СОЭ", files=[_file("f1")],
                     parameters=(_norm("Гемоглобин"),)),
           _analysis("fasting_glucose", "Глюкоза натощак", files=[_file("f2")],
                     parameters=(CollectedParameter(
                         name="Глюкоза", value="14.9", unit="ммоль/л",
                         reference="3.9–5.6", flag="above"),)),
       )
       caption = _analyses_caption(compose_delivery(cs))
       lines = caption.split("\n")
       assert lines[0].endswith("⚠️ 1 отклонение")
       assert lines[1] == "⚠️ <b>Глюкоза: 14.9 ммоль/л</b> — норма 3.9–5.6"
       assert "Глюкоза" not in "\n".join(lines[2:])
   ```
   Run → **FAIL**: no deviation variant exists; deviations ride as separate messages
   (`delivery.py:163-173`).
5. **GREEN** — rewrite the analyses half of `compose_delivery`; delete
   `_deviation_analysis_message` after `grep -rn "_deviation_analysis_message" apps/ tests/`
   confirms `compose_delivery` is its only caller.
6. **Regression** — `pytest tests/apps/doctor/services/test_delivery_composer.py -x`; existing
   assertions on the old flat caption are rewritten to the new shape, never weakened.

**DoD:** one analyses summary per round, category-grouped, both variants exact to the ledger,
space-separated, deviations first and never double-listed, riding the last batch (Task 12);
every panel slot of every program is categorized, drift-locked.

**Logging:** NEW `doctor_delivery_uncategorized_slot` (WARNING, key `slot_id`).

**Risk / rollback:** caption text only — Task 11 owns transport, Task 12 owns length. Revertable.

---

### Task 14 — УЗИ as one album, video last · анкета album (F2-55-доп-2)

**Depends on Tasks 11, 12.**

**Files:** `apps/doctor/services/delivery.py` (`_main_uzi_message`, `_finding_uzi_message`
folded away, анкета message) · `apps/doctor/features/board/templates.py` ·
`tests/apps/doctor/services/test_delivery_composer.py`.

**Interfaces**
- `_main_uzi_message` becomes the ONE УЗИ message: it accepts **all** ultrasound slots (not
  only clean ones), orders `clean_blank_items + finding_blank_items + video_items` so the
  **video is last** (today `:109` is `video_items + clean_blank_items` — the exact inverse),
  and composes one caption carrying the whole УЗИ text:
  ```
  <b>УЗИ</b> — видео + 5 заключений ✅ все зоны без эхопатологии
  <b>Малый таз:</b> эндометрий 8 мм, антральные фолликулы 5-8, доминантный 14 мм
  <b>Брюшная, почки, щитовидка, молочные</b> — без эхопатологии
  ```
  deviations variant, findings **verbatim** with «Рекомендовано» (the owner's creativity
  boundary — the sonographer's words are never paraphrased):
  ```
  <b>УЗИ</b> — видео + 5 заключений ⚠️ 2 с находками
  ⚠️ <b>Почки:</b> признаки хронического пиелонефрита левой почки, единичные соли.
  Рекомендовано: консультация нефролога
  <b>Малый таз, щитовидка, молочные</b> — без эхопатологии
  ⚠️ Эндометрий в заключении не указан
  ⚠️ Фолликулы не указаны
  ```
- `_finding_uzi_message` is DELETED — its content folds into the one caption. Guarded by
  `grep -rn "_finding_uzi_message" apps/ tests/` (verified this session: `compose_delivery` is
  its only caller).
- NEW `no_follicles_warn()` template — `_t(ru="⚠️ Фолликулы не указаны",
  uz="⚠️ Follikulalar ko'rsatilmagan")`, the missing half of check 8 (§2.4). It fires only when
  a pelvic slot is present, mirroring `_has_endometrium`'s existing `expects_endo` guard
  (`delivery.py:123`).
- The video rides the documents album as a fresh upload — already the shipped D6 path
  (`_resolve_video`, `:332-368`), now also carrying `display_filename="УЗИ видео.mp4"`
  from Task 11.
- Анкета: an album of its pages, filenames `Анкета — лист {n}.jpg`, caption
  `<b>Анкета</b> — {n} листов` **only**. The hard-facts digest is **NOT DONE** (§0.2/§2.4) —
  no анкета field is parsed anywhere, and inventing one would violate "Evidence or it didn't
  happen". The task ships the album and the page count, and the hand-off records the gap.

**TDD steps**

1. **RED**:
   ```python
   def test_uzi_album_puts_the_video_last() -> None:
       slot = _us("us_pelvis", "УЗИ малого таза",
                  files=[_file("blank1", kind="document"), _file("vid1", kind="video")])
       msg = _main_uzi_message([slot])
       assert msg.items[-1].kind == "video"

   def test_uzi_caption_folds_findings_in_verbatim() -> None:
       clean = _us("us_pelvis", "Малый таз", files=[_file("vid1", kind="video")])
       finding = _us("us_kidneys_bladder", "Почки", files=[_file("f2")],
                     has_finding=True,
                     conclusion="признаки хронического пиелонефрита левой почки",
                     recommendation="консультация нефролога")
       msg = _main_uzi_message([clean, finding])
       assert "⚠️ 1 с находками" in msg.caption
       assert "признаки хронического пиелонефрита левой почки" in msg.caption
       assert "Рекомендовано: консультация нефролога" in msg.caption

   def test_missing_follicles_are_flagged_on_a_pelvic_scan() -> None:
       slot = _us("us_pelvis", "Малый таз", files=[_file("f1")],
                  parameters=(_param("Эндометрий", "8", "мм"),))
       assert "⚠️ Фолликулы не указаны" in _main_uzi_message([slot]).caption
   ```
   Run `pytest tests/apps/doctor/services/test_delivery_composer.py -k uzi -v` → **FAIL** on
   all three: video is first (`:109`), findings ride separate messages (`:194`), and no
   follicle warning exists.
2. **GREEN** — rewrite `_main_uzi_message`, delete `_finding_uzi_message` and its
   `compose_delivery` line, add the template. → PASS.
3. **RED/GREEN** — the анкета album:
   ```python
   def test_anketa_album_names_its_pages_and_counts_them() -> None:
       msg = _anketa_message(_anketa([_file("a1"), _file("a2"), _file("a3")]))
       assert msg.caption == "<b>Анкета</b> — 3 листа"
       assert msg.items[0].display_filename == "Анкета — лист 1.jpg"
   ```
   («лист / листа / листов» via `_plural_ru`.)
4. **Regression** — `pytest tests/apps/doctor/services/test_delivery_composer.py -x`; rewrite
   any existing assertion on the separate-finding-message shape.

**DoD:** exactly one УЗИ album per round with the video last and the whole УЗИ text in its
caption (split by Task 12 if over budget); findings verbatim; the follicle gap flagged; the
анкета album named and counted. **The анкета digest is NOT DONE and recorded as such.**

**Logging:** none new. **Risk:** removes a message-count guarantee; grep-confirmed no other
consumer.

---

### Task 15 — Auto-crosscheck at package assembly (F2-58, the implementable subset)

**Depends on Tasks 13, 14** (its ⚠️ lines are prepended to their summaries).

**Files:** NEW `apps/doctor/services/crosscheck.py` · `apps/doctor/services/delivery.py`
(prepend the lines) · `apps/doctor/features/board/templates.py` ·
NEW `tests/apps/doctor/services/test_crosscheck.py`.

**Scope — §2.4, three checks implemented.** Checks 2, 3, 4 and 7 are NOT DONE with proof, and
check 1 is already covered at intake. **Execute must not stub the missing four** — no
placeholder, no fabricated field.

**Interfaces**
```python
type CrosscheckKind = Literal[
    "iud_present", "form_date_future", "form_date_spread", "follicles_missing"
]


@dataclass(frozen=True, slots=True)
class CrosscheckWarning:
    check: CrosscheckKind
    text_ru: str

def crosscheck(cs: CollectedSet, *, today: date) -> tuple[CrosscheckWarning, ...]: ...
```
Pure function over the `CollectedSet` alone — no new seam, no cross-app import, nothing the
доctor side cannot already see. `today` is injected (never `business_today()` inside) so
`frozen_now` can drive it (`testing.md` §16).

- **Check 5 — спираль (`iud_present`)**: any ultrasound `conclusion` matching, case-insensitively,
  `спирал` | `ВМС` | `внутриматочн` → «⚠️ **УЗИ:** спираль не снята — снимите до УЗИ».
  Word-boundary-aware so «спиральная» in an unrelated phrase does not fire; the substring set
  is a module constant with its corpus citation (ledger 730088, 751528) in the docstring.
- **Check 6 — dates**: `form_date > today` on any slot → «⚠️ **{label}:** дата бланка в
  будущем — {date}»; and `max(form_date) - min(form_date) > 60 days` → «⚠️ Бланки собраны за
  {n} дней — даты не сходятся». Freshness itself already lives at intake (`Slot.stale`) and is
  **not** re-implemented here.
- **Check 8 — follicles**: delegated to Task 14's `no_follicles_warn` (it belongs in the УЗИ
  caption, where its sibling endometrium warning already lives) — listed here for coverage
  traceability, implemented there.

Output ordering: warnings are prepended, in check order, ABOVE the deviation lines of the
summary they belong to — the IUD and follicle warnings to the УЗИ caption, the date warnings
to the analyses caption. This matches «⚠️-строки ПЕРВЫМИ в соответствующих сводках».

**TDD steps**

1. **RED**:
   ```python
   def test_iud_in_an_ultrasound_conclusion_is_flagged() -> None:
       cs = _set(_us("us_pelvis", "УЗИ малого таза", files=[_file("f1")],
                     conclusion="В полости матки визуализируется ВМС."))
       warnings = crosscheck(cs, today=date(2026, 7, 25))
       assert [w.check for w in warnings] == ["iud_present"]

   def test_a_clean_conclusion_raises_nothing() -> None:
       cs = _set(_us("us_pelvis", "УЗИ малого таза", files=[_file("f1")],
                     conclusion="Без эхопатологии."))
       assert crosscheck(cs, today=date(2026, 7, 25)) == ()

   def test_a_future_form_date_is_flagged() -> None:
       cs = _set(_analysis("cbc_esr", "ОАК+СОЭ", files=[_file("f1")],
                           form_date=date(2026, 8, 1)))
       warnings = crosscheck(cs, today=date(2026, 7, 25))
       assert [w.check for w in warnings] == ["form_date_future"]

   def test_dates_spread_over_two_months_are_flagged() -> None:
       cs = _set(
           _analysis("cbc_esr", "ОАК+СОЭ", files=[_file("f1")],
                     form_date=date(2026, 5, 1)),
           _analysis("tsh", "ТТГ", files=[_file("f2")], form_date=date(2026, 7, 20)),
       )
       assert any(w.check == "form_date_spread"
                  for w in crosscheck(cs, today=date(2026, 7, 25)))
   ```
   Run `pytest tests/apps/doctor/services/test_crosscheck.py -v` → **FAIL** (module absent).
2. **GREEN** — author the module. → PASS.
3. **RED/GREEN** — the wiring: the warnings appear at the TOP of the right caption.
   ```python
   def test_iud_warning_leads_the_uzi_caption() -> None:
       cs = _set(_us("us_pelvis", "Малый таз", files=[_file("f1", kind="video")],
                     conclusion="В полости матки ВМС."))
       caption = _uzi_caption(compose_delivery(cs, today=date(2026, 7, 25)))
       assert caption.split("\n")[1].startswith("⚠️")
   ```
4. **Regression** — `pytest tests/apps/doctor/services/ -x`.

**DoD:** three checks ship with corpus-cited tests; the four unreachable checks are recorded as
NOT DONE in the hand-off with the evidence of §2.4 and escalated to the owner; nothing is
stubbed.

**Logging:** NEW `doctor_crosscheck_warning` (INFO, keys `case_id`, `check`) — one line per
fired check, so the owner can see how often each really fires before deciding on the missing four.

**Risk / rollback:** a pure function whose only output is text; trivially revertable.

---

### Task 16 — Knowledge-sync (docs + dry cards + case bank)

**Depends on:** every task above.

**Files:** `docs/system/apps/doctor/core.md` · `verdict.md` · `logging-events.md` ·
`docs/system/apps/lab/general-board.md` (Task 7's lab half) ·
`.claude/skills/dry/cards-libs-telegram.md` · `docs/development/conveyor-5-brain-case-bank.md`.

**Steps** — read the matching harden-skill template in full first (`spec-template.md` for the
system specs), then run its self-review gate:
1. `core.md` — add the persisted dispatch/ask date (T1); the caption-on-last-batch and the new
   1024 rule (T12); rename-on-delivery (T11); the analyses category map + both summary variants
   (T13); the one-УЗИ-album order and the анкета album (T14); a "Twin-card recreate" section (T7).
2. `verdict.md` — remove the pin from the commit chain (T4); add `preliminary_approved` to every
   table naming the three kinds (T3); record that `composed_ru` is now RENDERED (T5), closing
   the gap that section already flags as fix-4's job; add the doctor status-line vocabulary (T2).
3. `logging-events.md` — add `doctor_card_copy_lost`, `lab_card_copy_lost`,
   `doctor_delivery_missing_video`, `doctor_delivery_document_fallback`,
   `doctor_delivery_caption_overflow`, `doctor_delivery_uncategorized_slot`,
   `doctor_crosscheck_warning`; retire `doctor_verdict_pin_failed` for the verdict sites.
   Every one must have its `*_started`/`*_completed` pairing checked against
   `tests/test_rule_guards_drift.py::test_flow_log_events_are_paired_started_completed`
   (these are all single-event names, not flow pairs — confirm the guard's shape before adding).
4. `general-board.md` — the lab twin-recreate rule (T7).
5. dry cards — restamp `libs.telegram.board_card` (T2 made its "doctor wires it fix-4" note
   true); add a card for the new `apps.doctor.services.crosscheck` and
   `apps.doctor.services.analysis_categories` modules; regenerate
   `docs/system/dry-symbols/` per `tooling/dry/README.md`.
6. Case bank (§7 below) — confirm-only; edit only if Execute's implementation diverged from
   this plan's brain-facing assumptions.

**DoD:** every doc matches the shipped code; dry shards regenerated; the knowledge-sync gate of
`process.md` is satisfied before the hand-off is written.

---

## 7. Case-bank duties (rider R1 — the polygon's input, recorded now)

Design §4.4 names two: the delivery-summary voice, and the verdict-vocabulary pin.

- **Delivery summary voice** — the entry EXISTS in `conveyor-5-brain-case-bank.md` (the
  doctor-delivery formats decision, recorded 2026-07-22). Re-read this session against Tasks
  11–14: it remains accurate. **No edit owed.** The one thing this phase ADDS to the polygon's
  input is the creativity boundary Task 14 enforces mechanically — the sonographer's
  conclusions and «Рекомендовано» ride **verbatim**, never paraphrased. That is already the
  bank's own F2-59 §3 line ("ГРАНИЦА ТВОРЧЕСТВА"), so it is confirmed, not duplicated.
- **Verdict vocabulary pin** — the entry EXISTS (the «предварительно подходит» anchor from
  F2-67/F2-68). **No edit owed.** Its engine-side half is Task 3's `_VERDICT_KIND_PENDING`
  exemption in `test_brain_contract.py`, which is what makes the FACTS drift-lock start
  guarding the kind the moment the polygon teaches it. That exemption is shrink-only: when the
  polygon lands the wording, the set empties and the guard binds automatically.

No NEW case-bank prose is owed by fix-4. This section is the R1 evidence trail so a later
reviewer need not re-derive it.

---

## Self-verify (gate — Plan)

- [x] **CONSISTENCY: PASS** — every design §4.4 item and every ledger id maps to a task (§5.1);
  terminology (`DoctorVerdictKind`, `CaseRound`, `board_caption`, `plan_hint_texts`,
  `CollectedSlot`, `PanelItem`) is read from source, none invented.
- [x] **COMPLETENESS: PASS** — §5.1 has no orphan item and no orphan task; the NOT-DONE set
  (F2-58 checks 2/3/4/7, the анкета digest) is explicit, proven in §2.4, and escalated rather
  than dropped. The design's grill items that touch fix-4 (idempotency as point-fixes; case
  bank half-contracts) are closed by fix-1's shipped layer and §7 respectively.
- [x] **GRANULARITY: PASS** — 16 independently testable tasks, each with RED/GREEN steps, a
  Definition of Done and a rollback. The only task bundling two ledger items is T4 (F2-59's pin
  + F2-68's glyphs) — same code site, same commit, justified in place.
- [x] **DEPENDENCY: PASS** — §5's graph matches every task's own "Depends on" line; the five
  `[P]` tasks (6, 7, 8, 9, 10) were checked file-by-file against Tasks 1–5 and 11–15 and share
  no file. T12 is correctly placed BEFORE T13/T14 because both compose captions it must guard.
- [x] **TESTABILITY: PASS** — every task names the test file, the exact `pytest -k` command and
  the expected outcome. T10's two guards are stated openly as expected-green regression proofs,
  not disguised as red/green pairs.
- [x] **FRESH-EXECUTOR: PASS** — every interface carries its full signature with defaults;
  every BLAST-GREP note carries the command AND its verified output, so a zero-context executor
  reproduces the starting point instead of guessing. Every RU/UZ string this phase owes is
  written out verbatim (§2.2, §2.3, T13, T14) per rider R1.
- [x] **SAFETY: PASS** — each task has a rollback; the two highest-risk (T11 rename, T2 caption
  shape) carry explicit degrade analyses. No irreversible action; no migration.
- [x] **RELOCATIONS: N/A** — no task moves or renames a file. Two files are CREATED
  (`crosscheck.py`, `analysis_categories.py`) and two functions DELETED
  (`_finding_uzi_message`, `_deviation_analysis_message`), each grep-confirmed single-caller.
- [x] **OBSERVABILITY: PASS** — seven new events named with level and keys (T7 ×2, T9, T11,
  T12, T13, T15); T16 folds every one into `logging-events.md`. Tasks with no new event
  (1, 2, 3, 4, 5, 6, 8, 10, 14) are pure render/data/test changes with no new I/O path — stated
  per task, not skipped silently.
- [x] **ERROR-SURFACING: PASS** — every new ERROR event (`doctor_card_copy_lost`,
  `lab_card_copy_lost`, `doctor_delivery_missing_video`) reaches the Telegram error topic
  through the existing `logger.error()` pipe. No new user-facing silent-failure path: the
  caption-overflow split (T12) delivers the full text rather than dropping it, and every
  degrade path (T11 GCS miss, T7 recreate) logs before degrading.
- [x] **GROUND-TRUTH: PASS** — §3's ledger covers all four external facts (aiogram version,
  `FSInputFile` signature, the album/caption limits, `BlobStore`), each proven against the
  installed package or a repo-pinned constant this session, with the command shown. Every
  internal fact a task depends on carries its file:line, read this session. **Seven claims of
  the prior draft were re-derived and four were corrected — §0.**
- [x] **CROSS-REFS: PASS** — after final numbering, every `Task N` / `§N` / clarify-id pointer
  was re-read against its target: T2→T1, T4→T3, T5→T3, T12→T11, T13→T12, T14→T11/T12,
  T15→T13/T14, T16→all; clarify #4 ↔ T3's `_composed_summary`; clarify #7/#8/#9 ↔ T11's
  `panel_filename`; clarify #10 ↔ T9; clarify #12 ↔ T12; clarify #13 ↔ T2's BLAST-GREP;
  §2.2 ↔ T2; §2.3 ↔ T13; §2.4 ↔ T15; §2.5 ↔ T12; §2.7 ↔ T4.
- [x] **RED-FIXTURES: PASS** — every fixture claimed RED was checked against the source read
  this session: T1 (no such field, `snapshot.py:33-107`), T2 (`board_caption` is one line,
  `render.py:74-81`; `toggle_list` never reads a verdict, `:1432-1496`), T3 (`_KINDS` is
  enum-derived; `assert_never` at `render.py:166`), T4 (pin at `:917`), T5 (nothing reads
  `composed_ru` — repo-wide grep), T6 (`attributed` is required; `_render` walks original
  order), T7 (`edit_card_caption` returns None, `card_ops.py:74-94`), T9 (no such log),
  T11 (fast path at `delivery.py:269`), T12 (caption on first chunk at `:1214`; no length
  check anywhere), T13 (flat caption at `:152-153`; no deviation variant), T14 (video first at
  `:109`; findings separate at `:194`), T15 (module absent). T10's two are the declared
  exception. New-module ImportError cases (T13's categories, T15's crosscheck) are trivially
  red and exempt.
- [x] **PATH-PIN: PASS** — every cited path verified to exist this session via Read/grep/find.
  Three paths are marked "created by this task":
  `tests/apps/doctor/features/board/test_card_ops.py` (T7 — `find` returned empty),
  `apps/doctor/services/analysis_categories.py` + its test (T13),
  `apps/doctor/services/crosscheck.py` + its test (T15). Corrected from the prior draft:
  the panel size is 35/37/12, not 34.
- [x] **BLAST-GREP: PASS** — enumerated and pinned: `board_caption` **5** sites ·
  `plan_hint_texts` **3** · `record_round` **11** (1 prod + 10 test) · `edit_card_caption`
  every site discards its return · `cure_first` **8** consumers incl. the two invisible-to-mypy
  guard tuples · `_finding_uzi_message` / `_deviation_analysis_message` single-caller each.
  Ratchets checked: no task adds a `# noqa` of a ratcheted family, and no task adds a
  `container.get` (no DI/container change exists in this plan — no provider is added, so the
  `make_async_container` construction sites are untouched). Hardcoded-count guard checked:
  `tests/libs/test_migrate_fresh_db.py:77` `applied == 48` is unaffected — **no task touches
  SQL**. Boundary guards checked: `tests/libs/doctor_link/test_port_boundary.py` stays green
  because T3 adds only an enum member (no new import), and `libs/doctor_link`'s stdlib-only
  rule is preserved; T15's crosscheck deliberately takes `CollectedSet` alone so no new seam
  method crosses the port.
- [x] **REUSE-CATALOG: PASS — one real omission found and fixed by this gate.** The first
  draft of THIS plan proposed a doctor `checklist_blocks` without noticing that fix-3 already
  shipped the identical three-block rule on the lab side
  (`apps/lab/features/board/intake_render.py:146-155`), and that `card_caption` (`:158`) already
  solves caption budgeting. Both are now cited in §2.6 and Task 2/Task 12: the checklist is a
  deliberate MIRROR (cross-app import forbidden, different input types, 2nd instance so no
  extraction yet) with an anti-drift test, and Task 12 explicitly justifies why the delivery
  summary SPLITS where the lab card SHORTENS. Otherwise: §2.6 names all six shards read, the
  nearest component per concept and the fresh probe output; `board_card` is REUSED (T2);
  `media_albums`/`dm_files` are deliberately not merged, citing their own cards' "NOT for"
  lines; build-new is honest for categories, crosscheck and twin-recreate. Rule of three: no
  task adds an instance to any of the 34 live duplicate families (all in
  `apps/potential/handlers/`, fix-5's scope).
