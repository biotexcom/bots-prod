# obzvon-add-dedup — design

Phase seed: backlog row `obzvon-add-dedup` + `docs/development/handoff/obzvon-add-dedup.md`
(the owner's LOCKED rulings of 2026-07-30 — this design implements them, it does not re-open them).
Delivery constraint: this phase ships to PRODUCTION ahead of the big-bang merge — see §7 and the
hand-off `## PORT TO main` (the protocol is NOT paraphrased here; that file is the source).

## 1. Problem

**Context.** The обзвон manual-add flow dead-ends or lies on any number already in the base, and the
save endpoints never check phones at all, so a manager who meets a girl in person either cannot add
her or creates a TWIN card. Proven live 2026-07-30: 12 duplicate groups / 25 cards hand-cleaned;
Zaynab called her own hot girl's twin; two twins were dealt into Aynura's batch; a girl was
IN_PROGRAM while her twin queued. Three defects compose the hole:
1. The pre-form check `find_owner_by_phone` INNER-JOINs `managers`, so every OWNERLESS card
   (2850 of 7339 on 2026-07-30) answers «Номер свободен»; it also compares exact strings while
   storage is mixed-format (`+998…` and `998…`).
2. THREE writers of `contact_phones` exist and none checks ownership: `create_contact`
   (`POST /api/webapp/contact`), `update_form` (`PUT /api/webapp/form/{id}`), and
   `libs/ad_intake/repo.py` (whose own dedup lookup is exact-string too, same weakness).
3. The screen branches on the stale `assigned_to` stamp, not the girl's live state (contact 27283:
   called once at 11:53, still «Закреплён за Нигорой» 4 hours later when the girl herself came to
   another manager). Georgia (+995) is refused entirely, while the WhatsApp import freely creates
   GE cards. Four «one decision per life» unique indexes block a girl's legitimate second lap
   through Потенциальные (Zamira, contact 3446, is the first to hit the wall).

**Decision drivers.** (a) The owner's LOCKED rulings §1–§22 are fixed input. (b) The phase ships
to production via ONE port commit on `main` — every prod-bound change must live in
`apps/call_bot/**`, `libs/**`, `webapp/**`, or `db/**` (never `apps/potential` code). (c) Reuse
before new — mig 014's digit key `regexp_replace(phone,'\D','','g')` is the canonical phone
identity; existing lookups/renderers are extended, not duplicated. (d) The guard must close ALL
three writer mouths or the invariant test cannot go green. (e) No data loss: adoption merges,
never replaces; refusal instead of auto-merging two people.

**Success criteria.**
- Guard test green: no phone (by digits) lives on more than one live contact after any flow
  (manual add, form edit, ad intake), including concurrent saves.
- Every branch of the LOCKED §2 screen renders its ruled text, bilingually, from the girl's LIVE
  state; the history block matches the owner-approved mockups (RU and UZ) byte-for-byte in shape.
- A taken girl leaves the previous holder's list silently, with a replacement dealt when the batch
  has one; his open card of her closes to the list.
- `+995 571 07 85 22` (Aynura's live case) passes the manual flow end-to-end.
- Zamira's second return-to-queue INSERT succeeds after the lock drop; a stale-button double-tap
  is still refused by the domain check.
- `main` port: `git apply --check` clean, old suite green at its measured baseline, port diff
  contains only intended files.

**Out of scope** (owner-ruled, hand-off `## OUT of scope`): transfer out of another manager's
Потенциальные; the GLOBAL unique phone index (separate later change); making GE numbers dialable;
amending `process.md` (queued for Saturday selfheal); everything conveyor (`apps/potential`
conveyor code, `apps/lab`, `apps/doctor`, `ai/**`) in the port diff.

## 2. Decision

The owner locked the WHAT (adoption, six screen branches, merge semantics, lock drop, GE, cap 10).
The open design calls were the HOW; options weighed per call, chosen with reasons (2-option calls
— no matrix, per dev-design §7):

**2.1 Save-guard serialization** (no global unique index exists yet, deliberately):
- (a) per-digit `pg_advisory_xact_lock(hashtext(digit_key))`, sorted, taken at the top of the save
  transaction — CHOSEN. Serializes exactly the numbers being written, cheap at this volume,
  reuses the transaction-scoped advisory-lock pattern already proven in
  `libs/ad_intake/repo.py::lock_ad_assignment_on_conn`; makes the concurrent INSERT/INSERT twin
  race impossible without the deferred global index.
- (b) one global advisory lock (ad-intake style) — simpler but serializes ALL saves including
  webapp form edits; rejected as needless contention.
- (c) rely on the future global unique index — rejected: the owner deferred it to a separate
  revertible change; the guard must hold NOW.

**2.2 Digit-keyed lookup placement:**
- (a) Reshape the DEAD `ContactPhoneRepository.get_existing_phones` (declared in
  `protocols.py:96`, zero production callers) into the digit-keyed live-card batch reader the
  save guard and the screen both use — CHOSEN (the hand-off names it the natural home; no fourth
  phone reader is born). `libs/ad_intake/repo.py::find_live_contact_by_phone_on_conn` /
  `find_trashed_contact_by_phone_on_conn` get the SAME digit-key predicate (they are writer mouth
  №3 and today miss `+`-format rows), backed by new expression indexes (migration 025).
- (b) A new shared `libs/` phone-lookup module — rejected: `libs.ad_intake.repo` already owns the
  intake half; call_bot's repo owns its half; one SQL predicate (the mig-014 digit key) shared by
  citation is enough, a new module would be speculative abstraction.

**2.3 Screen state machine placement:** a new call_bot service returning a frozen decision object
the handler renders — CHOSEN (`handlers.md` §1 thin-handler rule: the evaluation reads DB + Redis
call-state + history; 5+ orchestration steps). Alternative (grow the handler) rejected by rule.

**2.4 Domain check replacing the four indexes:** ONE shared helper in `apps/potential/services`
(«has this terminal event already happened AFTER the girl's LAST `added_to_pipeline`?») used by
ReturnToQueueService + ArchiveService + FinaleService — CHOSEN; per-service copies rejected
(three copies one edit away from disagreeing — the exact drift class the dry radar flags).

**2.5 Dates:** extend `libs/core/date_format.py` (`format_day_month`) with an always-year variant
— CHOSEN over the hand-off's `calendar.py::_MONTHS` pointer: `date_format` is the existing
RENDERER of bilingual dates (same month names, already shared by potential + lab); the calendar
dictionary stays the calendar's. No second month table is authored either way.

**2.6 History renderer:** a call_bot template module calling `md_to_telegram_html` per entry
inside ONE `<blockquote expandable>` — the hand-off's own recommendation;
`format_full_text_block` is potential-side (not portable) and wraps one text per block, so it is
cited as the pattern, not imported.

Reuse verdict: extend `libs.ad_intake.repo` (digit-key predicate on its two lookups) + reshape the dead `get_existing_phones` in `apps/call_bot/repositories/contact_phone_repo.py` into the digit-keyed reader + extend `libs/core/date_format.py` and compose `libs/telegram/markdown_html.py::md_to_telegram_html` for the history block; build new only for the screen decision service, the history query/renderer, and the take-and-replace task (no catalog neighbour — the probe found no adopt/take-replace precedent).

## New components/concepts

Probe run (2026-07-31, full report `others/`-class scratch, summarized verbatim below):

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [symbols] `current_lang` — The current UI language, narrowed to {ru, uz}. · libs/core/i18n.py:28
  [symbols] `detect_lang` — Resolve a Telegram language_code to a supported UI language. · libs/core/i18n.py:14
  [registry] `libs.core.i18n` — Bilingual i18n helpers with per-request language via ContextVar. · libs/core/i18n.py
  [symbols] `BloodType` / `City` / `ContactStatus` / `Disposition` · libs/models/enums.py
  showing 7 of 1715 raw matches
== similar FEATURES ==
  [features] `Contact Phones` · docs/system/apps/call/contact-phones.md
  [features] `Redis keys (call_bot)` · docs/system/apps/call/redis-keys.md
  [features] `Enum Display Values` · docs/system/apps/call/i18n-mapping.md
  showing 7 of 39 raw matches
== duplicate families in your area ==
repo-wide duplicate families: 24
```

Reading of the report: no existing symbol covers adopt-vs-insert, take-and-replace, or a
phone-keyed history fold — those are genuinely new (verdict hatch above). The lookup, date, i18n
and phone-block needs all have existing homes (cited in §2). Families touching this phase's area:
`webapp/schemas.py:98-105` vs `122-129` (the two request models share the phone-list shape — the
cap change edits BOTH, kept as the same two-model pattern, no extraction: family of 2, floor not
crossed); the `archive_flow.py` ↔ `return_flow.py` twin blocks (8 pre-existing pairs, known
OLD debt per the dry backlog) — change 12 ALIGNS the two failure branches and may reuse one
helper if Plan finds the diff small, but extraction of the whole family stays out of scope.

## 3. Changes — overview

| № | What changes | Files (master paths) |
|---|---|---|
| 1 | Georgia (+995) supported in the manual flow: whitelist + flag run; webapp country entry, length 9, mask [3,3,3]; NEW circle-masked 512×512 flag asset | `libs/core/phone.py` · `webapp/src/i18n.js` · `webapp/src/phone-validation.js` · `webapp/src/utils/phone.js` · `webapp/assets/flags/ge.svg` (new) |
| 2 | Phone cap 5 → 10, nothing fails at the ceiling (adopt-merge silently drops the surplus) | `db/migrations/call_bot/024_phone_limit_10.sql` (new) · `apps/call_bot/services/contact_form_service.py::normalize_phones` · `apps/call_bot/api/routes/webapp/schemas.py` (both request models) · `webapp/src/phone-manager.js` |
| 3 | Digit-key lookup infrastructure: dead `get_existing_phones` reshaped into the digit-keyed live-card reader; ad-intake's two lookups switch to the digit-key predicate; global (non-unique) digit expression indexes on live + trash phones | `apps/call_bot/repositories/contact_phone_repo.py` · `apps/call_bot/repositories/protocols.py` · `libs/ad_intake/repo.py` · `db/migrations/call_bot/025_phone_digit_lookup.sql` (new) |
| 4 | Post-phone screen decides by LIVE state — the six ordered branches of LOCKED §2 plus the `in_program` refusal (owner 2026-07-31: «✅ Она уже в программе» / «✅ U allaqachon dasturda»), computed by a new decision service; `find_owner_by_phone` dies | `apps/call_bot/services/add_contact_screen.py` (new) + provider `apps/call_bot/providers/add_contact_screen.py` (new) · `apps/call_bot/features/trainee/handlers/add_contact.py` · `apps/call_bot/features/trainee/templates/batch_list.py` (call-in-progress + in-program strings) |
| 5 | History block: phone-keyed history query (trash rows + their `contact_archived` events + 👎/👨 dispositions, oldest first) + the ONE-accordion renderer per the owner mockups, fully bilingual | `apps/call_bot/repositories/contact_phone_repo.py` (query) · `apps/call_bot/features/trainee/templates/history.py` (new) · uses `libs/telegram/markdown_html.py` (default signature — `main`-compatible) |
| 6 | `format_day_month` gains the always-year form («28 июля 2026» / «28 iyul 2026») | `libs/core/date_format.py` |
| 7 | The save becomes the guard — adopt-vs-insert in ONE transaction: sorted per-digit advisory locks → digit lookup → refuse two-cards (§8) / adopt live card (fields keep-when-form-empty, phones MERGED, one ⭐ + UZ invariant, `has_uz_phone` from the KEPT merged set, hot + `manually_added` + `assigned_to` + pipeline event) / new card beside a TRASHED row (`manual_add_trash_resurfaced`) / plain INSERT; save re-evaluates EVERY refusal branch (race-proof) | `apps/call_bot/services/contact_form_service.py` · `apps/call_bot/repositories/contact_repo.py` (adopt update on conn) · `apps/call_bot/api/routes/webapp/contact.py` · `apps/call_bot/errors.py` (`ManualAddRefused`) · `libs/repositories/phone_guard.py` (new) · `libs/core/constants.py` (lock namespace) · `webapp/src/i18n.js` (refusal texts) |
| 8 | Edit path guarded: `update_form` refuses a number living on ANOTHER live card (same §8 message + `logger.error` → topic); REPLACE semantics kept; field+phone writes join ONE transaction; ad intake takes the same digit locks | `apps/call_bot/services/contact_form_service.py` · `apps/call_bot/api/routes/webapp/form.py` (error mapping) · `libs/ad_intake/service.py` (lock call) |
| 9 | Take-and-replace, silent: post-commit background task strips the girl from the previous holder's Redis batch, clears his `current_contact_id` (card → list), tops up ONE card via the ordinary batch machinery (exhausted → shorter list), re-renders his main message in HIS language behind repaint guards; failure pages the error topic (§18) | `apps/call_bot/services/take_replace_service.py` (new) + provider `apps/call_bot/providers/take_replace.py` (new) · `apps/potential/services/batch_cleanup.py` → promoted to `libs/repositories/batch_cleanup.py` (2nd project consumer, PLACE rule 2) |
| 10 | Session language: `lang` field on `call:session:{tid}` written at /start, read by cross-manager renders; doc sync | `apps/call_bot/repositories/redis_session.py` · `apps/call_bot/features/trainee/handlers/start.py` · `docs/system/apps/call/redis-keys.md` |
| 11 | The four one-per-life unique indexes DROPPED; the shared domain check («terminal event already after the LAST `added_to_pipeline`») lands in return/archive/finale services — stale-button double-tap still refused, second lap allowed | `db/migrations/potential/006_drop_one_per_life_locks.sql` (new; ports — it is `db/**`) · `apps/potential/services/finalization_guard.py` (new, master-only) · `callback_service.py` · `archive_service.py` · `finale_service.py` |
| 12 | Return-flow failure parity with archive (§16–§18): failure keeps the card + re-renders + pages the topic; BOTH failure toasts `show_alert=False`; post-commit Redis/list failures page the topic. Master-only (big-bang) | `apps/potential/features/potential_pipeline/handlers/callback/return_flow.py` · `archive/archive_flow.py` |
| 13 | Production data jobs A (12 twins: re-point 17 events, delete trash rows) and B (3 girls back from archive) — owner-supervised psql, strictly AFTER the port deploys change 11's migration; order pinned: mig 006 → Job A → Job B | hand-off `## PRODUCTION DATA OPERATIONS` (already written; no repo code) |
| 14 | Trash-reason enums per LOCKED §21: `TrashReason` untouched; `PipelineTrashReason.ARCHIVED_BY_MANAGER` born in a NEW small `libs/models/trash_reasons.py` (a new file ports cleanly — `libs/models/enums.py` has diverged too far for a context hunk); the union lives where a check needs both (`HISTORY_TRASH_REASONS` in the history module); `duplicate` not declared (Job A erases its rows) | `libs/models/trash_reasons.py` (new) · `apps/potential/services/archive_service.py` (literal → enum, master-only) |
| 15 | Tests: the digit-guard invariant test (all three writers), screen-branch matrix, history-block RU/UZ renders (incl. UZ-branch template test), adopt/merge/⭐/cap property cases, take-and-replace, domain-check; enumeration of which touched tests already exist in `main`'s old layout (they do: `tests/call_bot/…/test_add_contact_phone_validation.py`, `test_schemas.py`, `test_contact_phone_repo.py`, `test_contact_form_service.py`, `test_phone_write_path_drift.py`) so the port keeps `main` green | `tests/apps/call_bot/**` + port-rewritten twins |
| 16 | Docs + skills sync (knowledge-sync gate): `add-contact.md`, `contact-phones.md`, `redis-keys.md`, the manager skill `ai/surfaces/qa-assistant/call/skills/call-add-contact/SKILL.md` (master-side; `ai/**` never ports) | `docs/system/apps/call/*` · the QA skill |
| 17 | Delivery: exactly per hand-off `## PORT TO main`; port ADDITIONS found at Design: `libs/core/date_format.py` is NEW on `main` → lands as `libs/common/date_format.py` with rewrites `libs.core.date_format→libs.common.date_format`, `libs.core.timezone→libs.common.timezone`, `libs.core.i18n→libs.i18n`, `libs.core.constants→libs.common.constants`; the history renderer calls `md_to_telegram_html(text)` with the DEFAULT signature so `main`'s older module serves as-is; changes 11-migration + 24/25 migrations are `db/**` (same path, byte-identical); changes 12 and 16(`ai/`) do NOT port | hand-off `## PORT TO main` (pointer only, per its own rule) |

## 4. Detail

### 4.1 Georgia (+995)
- `libs/core/phone.py`: `SUPPORTED_COUNTRIES` gains `"GE"`; `SUPPORTED_COUNTRY_FLAGS` gains ` 🇬🇪`
  (appended — order matches webapp `COUNTRY_CODES`). `ParsedPhone.__post_init__` covers the new
  member automatically.
- Spike evidence (2026-07-31, project venv `phonenumbers`): today
  `parse_phone_for_form('+995 571 07 85 22')` → `UNSUPPORTED_COUNTRY` (RED, the exact live
  failure); with GE whitelisted → `ParsedPhone(iso='GE', national='571078522',
  e164='+995571078522')` (GREEN). GE mobile AND fixed lines are both 9 national digits per the
  same metadata, so `PHONE_LENGTHS.GE = 9` is correct for both.
- Webapp: `COUNTRY_CODES` row `{ code: "GE", dial: "+995", flag: "🇬🇪", name: { ru: "Грузия",
  uz: "Gruziya" } }`; `PHONE_LENGTHS.GE = 9`; `FORMAT_MASKS.GE = [3, 3, 3]` → `+995 555 123-456`;
  NEW `webapp/assets/flags/ge.svg`, 512×512 with the circular mask like the seven existing
  (authored at Execute: white field, red St George cross + four Bolnur crosses).
- Dialability unchanged: a GE-only card has `has_uz_phone=false` and never enters обзвон rotation
  (existing rule, deliberately kept — hand-off gotcha).

### 4.2 Phone cap 5 → 10
- `db/migrations/call_bot/024_phone_limit_10.sql` (new): `CREATE OR REPLACE FUNCTION
  call_bot.check_phone_limit` with `>= 10`; never edits applied 001; byte-identical on both
  branches (hand-off `## PORT TO main` → migration rules).
- `normalize_phones`: cap constant `MAX_PHONES: Final = 10` (module-level), message code
  `too_many_phones` unchanged.
- `schemas.py`: `max_length=10` on BOTH request models (`ContactCreateRequest` +
  `FormUpdateRequest` — the probe's schema family; both edited, no extraction: family of 2).
- `webapp/src/phone-manager.js`: `canAdd()` `< 10`, `add()` guard `>= 10`.
- The adopt-merge ceiling rule (LOCKED §20) is §4.7's trim step — no refusal at 10, surplus
  entered numbers silently dropped, count logged.

### 4.3 Digit-key lookup infrastructure
- `ContactPhoneRepository`: dead `get_existing_phones` is REPLACED by the digit-keyed live-card
  reader, two forms: `find_live_cards_by_digits(digits)` (pool — the screen) and
  `find_live_cards_by_digits_on_conn(conn, digits)` (the save guard, runs under the advisory
  locks on the SAME connection). Returns frozen rows `LiveCardByDigits(digits_key, contact_id,
  status, assigned_to, pseudonym)` — `LEFT JOIN managers` (NOT inner — the exact bug being
  cured), predicate `regexp_replace(cp.phone, '\D', '', 'g') = ANY($1::text[])`, newest card
  first (`ORDER BY c.id DESC`).
- `libs/ad_intake/repo.py`: `find_live_contact_by_phone_on_conn` +
  `find_trashed_contact_by_phone_on_conn` switch their predicates to the same digit key (they
  compare exact strings today and miss `+`-format rows — writer mouth №3's own hole; callers
  already pass digit-only input, so signatures are unchanged).
- `db/migrations/call_bot/025_phone_digit_lookup.sql` (new): non-unique expression indexes
  `idx_contact_phones_digits ON contact_phones ((regexp_replace(phone,'\D','','g')))` and
  `idx_contact_phones_trash_digits ON contact_phones_trash ((...))` — the lookups' backing; the
  GLOBAL unique index stays deferred (owner).
- Deletion completeness (`dev-design` §9): `find_owner_by_phone` reference sites —
  `apps/call_bot/features/trainee/handlers/add_contact.py:187` (dies with change 4) ·
  `apps/call_bot/repositories/contact_phone_repo.py:128-146` (deleted) ·
  `tests/apps/call_bot/repositories/test_contact_phone_repo.py` (repointed: the
  ownerless-invisibility and mixed-format cases become regression tests of the NEW reader) ·
  `docs/system/apps/call/add-contact.md:13` + its «Ownership» section (rewritten, change 16). It
  appears in NO Protocol (verified — `protocols.py` carries only `get_existing_phones`, line 96,
  whose Protocol member is replaced by the new reader's).

### 4.4 The post-phone screen
- New `AddContactScreenService` (`apps/call_bot/services/add_contact_screen.py`, REQUEST scope,
  own provider file per DI §6 — zero edits elsewhere). `decide(adder_tid, parsed: ParsedPhone)
  -> AddScreenDecision` — frozen dataclass `(kind: AddScreenKind, text: str, allow_create:
  bool)`; `AddScreenKind` is a StrEnum (`call_in_progress · own_potential · other_potential ·
  in_program · history · free`) used for logging + tests.
- Evaluation, first match wins (LOCKED §2 order + the owner's 2026-07-31 ruling):
  1. newest live card by digit key; if none → skip to 6.
  2. `call_in_progress`: card has `assigned_to` AND `RedisCallState.get_state(assigned_to,
     contact_id)` shows `started_at` set, `result is None`, `before_call_error is None` → refuse:
     «📞 Ей сейчас звонит {имя} — попробуй через пару минут» / «📞 Unga hozir {имя} qo'ng'iroq
     qilyapti — bir necha daqiqadan keyin urinib ko'ring», `[◀ Отмена]` only. (The per-CONTACT
     blob is the source — never `call:calling:{tid}`, hand-off gotcha.)
  3. potential-active (`status IN ('hot','warm') AND pipeline_added_at IS NOT NULL AND
     assigned_to IS NOT NULL` — mirrors `contact_potential_repo`'s list predicate): owner ==
     adder → existing `phone_own()`; owner != adder → existing `phone_taken(pseudonym)`; both
     `[◀ Отмена]` only.
  4. `status = 'in_program'` → refuse: NEW pair «✅ Она уже в программе» / «✅ U allaqachon
     dasturda» (owner-ruled 2026-07-31), `[◀ Отмена]` only. Without this branch the save would
     adopt her back to `hot` and silently pull her OUT of the program (the 24241 live case).
  5. history (§4.5) non-empty → the history screen, `[◀ Отмена] [➕ Создать анкету]`.
  6. otherwise (in somebody's обзвон list, in the ownerless queue, auto-archived live row, or
     nothing at all) → existing `phone_free()` («✅ Номер свободен») + both buttons. The screen
     deliberately says NOTHING about the other manager (owner verbatim in the hand-off).
- Handler `on_phone_input` slims to parse → `decide` → render (create-button URL unchanged:
  `?phone={national}&country={iso}`); logs `add_contact_screen_decided` (INFO: kind, contact_id,
  telegram_id).
- New template pairs live in `batch_list.py` beside the existing screen strings.

### 4.5 The history block
- Repo query `get_phone_history(digits) -> list[HistoryEntry]` on `ContactPhoneRepository`
  (modeled on `get_archive_history_by_contact`'s trash-join + LATERAL shape): trash rows whose
  phones match the digit keys AND `trash_reason IN HISTORY_TRASH_REASONS` (`rejected` ·
  `wrong_gender` · `archived_by_manager` — the LOCKED §11 in-list, nothing else; returns-to-queue
  and all not-reached dispositions never enter the query), each with its newest `contact_archived`
  event via LATERAL on the preserved contact number; `ORDER BY trashed_at ASC, trash_id ASC`
  (oldest first). `HistoryEntry` (frozen): `happened_at: datetime` (the trash row's
  `trashed_at`), `kind` (`disposition | archive_criteria | archive_text | archive_bare`),
  `disposition`, `criteria: tuple[str, ...]`, `full_ru`, `full_uz`.
- Renderer `apps/call_bot/features/trainee/templates/history.py` — the ONE-accordion shape,
  owner mockups are the acceptance shape (RU and UZ both):
  - header on its own line OUTSIDE the block: «♻️ История» / «♻️ Tarix» — no count;
  - ONE `<blockquote expandable>` holds every entry; blank line between entries; no nesting;
  - entry = `<b>{date}</b> — {rest}`: dates bold, via `format_day_month_year` (change 6),
    Tashkent day (`timezone.md`), month follows the reader's language;
  - `disposition` → reuse `DispositionTemplates.selected_text()` («👎 Не интересно» /
    «👎 Qiziq emas», «👨 Мужчина» / «👨 Erkak») — never retyped;
  - `archive_criteria` → one line per matched code: `age` → «🗑 Архив: возраст» / «🗑 Arxiv:
    yosh», `cesarean` → «🗑 Архив: кесаревы» / «🗑 Arxiv: kesarcha», `no_children` → «🗑 Архив:
    нет детей» / «🗑 Arxiv: bolalar yo'q» (UZ words match the existing archive-flow labels
    `Yosh`/`Kesarcha`/`Bolalar yo'q` — same vocabulary, finalized);
  - `archive_text` → «🗑 Архив: {text}» / «🗑 Arxiv: {text}», text = `full_ru`/`full_uz` picked
    by `_lang_var` with cross-language fallback (the `format_full_text_block` pick logic,
    re-stated locally in 3 lines — that module is potential-side and not importable from
    call_bot), converted by `md_to_telegram_html(text)` — DEFAULT signature only (no `quote`
    kwarg), which `main`'s older module also serves; production reasons carry `**bold**` medical
    terms, so the converter is mandatory (LOCKED §11 — no hand-built HTML, no hand-escaping);
  - `archive_bare` (defensive: archive trash row with no event) → «🗑 Архив» / «🗑 Arxiv» alone.
- Message budget: if the assembled HTML exceeds 4000 chars (headroom under Telegram's 4096),
  drop OLDEST entries until it fits and prepend a literal `…` line inside the block. Production
  today is far below (9 archive events total), but a silent `MESSAGE_TOO_LONG` edit failure would
  strand the screen — grill G5.
- UZ-branch template test is mandatory (`templates.md` §11 — the repo-wide drift guard would
  flag the module anyway).

### 4.6 Dates
- `libs/core/date_format.py` gains `format_day_month_year(d: date) -> str` — same `_MONTH_RU` /
  `_MONTH_UZ` tables, year ALWAYS (`28 июля 2026` / `28 iyul 2026`, no «г.», no dot — LOCKED
  §12). `format_day_month`'s conditional-year contract is untouched (it has consumers).

### 4.7 The save transaction — adopt-vs-insert
`ContactFormService.create_contact` keeps its signature toward the endpoint but returns
`CreateOutcome(contact_id, adopted: bool, previous_holder: int | None)`:
1. `normalize_phones` (cap 10) — fail-fast BEFORE the transaction, unchanged shape.
2. One transaction:
   a. `lock_phone_digits(conn, digit_keys)` — NEW `libs/repositories/phone_guard.py`: for each
      digit key in SORTED order, `SELECT pg_advisory_xact_lock($1, hashtext($2))` with the
      two-int form; `$1` = `PHONE_GUARD_LOCK_NS`, a new constant in `libs/core/constants.py`
      beside `AD_ASSIGN_ADVISORY_LOCK_KEY`. Sorted acquisition = deadlock-free; the module
      docstring pins the GLOBAL lock-order rule: a site combining locks takes the ad-assignment
      lock FIRST, then digit locks sorted (ad intake conforms, §4.8).
   b. `find_live_cards_by_digits_on_conn` over ALL entered digit keys → distinct contact ids.
   c. ≥2 distinct ids → raise `ManualAddRefused('two_cards', ids)`; the endpoint logs
      `logger.error("manual_add_phone_conflict", contact_ids=…)` (→ error topic, LOCKED §8) and
      answers 409 `detail="phone_conflict_two_cards"`; the webapp maps the code to the owner's
      §8 bilingual text. Automatic merging of two people is forbidden.
   d. Exactly 1 id → `SELECT … FOR UPDATE` on the contact row, then RE-EVALUATE the refusal
      branches in-transaction (the screen is UX; the save is the guard — race-proof by
      re-checking): call-in-progress → `ManualAddRefused('call_in_progress')`; `in_program` →
      `ManualAddRefused('in_program')`; potential-active with another owner →
      `ManualAddRefused('taken', pseudonym)`; potential-active with the ADDER as owner → plain
      field update + phone merge, NO pipeline event, no status flip (this also makes a webapp
      double-submit idempotent); otherwise ADOPT:
      - `previous_holder` := the row's `assigned_to` (may equal the adder — self-adopt strips
        his own list too);
      - fields: `name` from the form (required); every optional field takes the form value when
        it is not None, else KEEPS the existing value (data-preserving reading of LOCKED §5's
        «form data» — a manager who did not ask about blood type must not NULL a doctor-known
        value); `status='hot'`, `assigned_to=adder`, `assigned_at=now()`,
        `disposition='manually_added'`, `disposition_at=now()`, `disposition_by=adder`,
        `noanswer_streak=0`, `last_call_status=NULL`, `available_from=NULL` — via a new
        `ContactRepository.adopt_on_conn` (modeled on `create_contact_on_conn` +
        `_apply_pipeline_disposition`'s status write);
      - phone MERGE (LOCKED §6 + §20): existing rows kept with their flags, entered numbers not
        already present (by digit key) appended in form order, trimmed to 10 — existing first,
        surplus entered dropped silently (`logger.info` with the dropped count); PRIMARY:
        exactly one ⭐ — the manager's post-normalize ⭐ if its number survived the trim, else
        the first Uzbek number, else the first existing primary; then the ⭐-on-Uzbek invariant
        over the MERGED set (identical semantics to `normalize_phones`); written via
        `replace_phones_on_conn` (the mig-014 RPC digit-dedups again as a belt);
      - `has_uz_phone` recomputed from the KEPT merged set (after the trim — hand-off gotcha);
      - pipeline event + marker via `PipelineRecorder.record_on_conn(disposition=
        'manually_added', source="webapp")` — the same pair as the create path.
   e. 0 ids → `find_trashed_contact_by_phone_on_conn` (newest across the entered digits) → hit:
      `logger.info("manual_add_trash_resurfaced", trashed_contact_id=…)` and fall through to the
      EXISTING plain-INSERT path (a trashed number gets a NEW card, the trash row is never
      restored — LOCKED §10, the `ad_lead_trash_resurfaced` precedent); no hit: plain INSERT.
3. Post-commit: `fire_and_forget_recompute` (existing, unchanged — the adopt path enters the
   roster and must re-lock the gate exactly like the create path); the endpoint's
   `_close_add_contact_block` (existing); NEW: `previous_holder is not None` → take-and-replace
   (§4.9). When `previous_holder == adder`, the Redis batch strip runs SYNCHRONOUSLY before
   `_close_add_contact_block` (his own list re-render must not race the strip); the top-up stays
   background.
- Error taxonomy: ONE exception `ManualAddRefused(code, manager_name=None)` in
  `apps/call_bot/errors.py` (UserError family), codes `two_cards · taken · call_in_progress ·
  in_program`; the endpoint maps 1:1 to 409 detail codes; `two_cards` additionally
  `logger.error` (topic). Webapp `TEXTS` gains the four bilingual entries (the owner's ruled
  wordings; `taken`/`in_program`/`call_in_progress` reuse the bot-screen texts verbatim).

### 4.8 The edit path + ad intake
- `update_form`: after the access check + `normalize_phones`, the field update AND
  `replace_phones` move into ONE transaction (today they are two separate pool calls — a latent
  atomicity gap this change closes) that first takes `lock_phone_digits` (sorted) and runs
  `find_live_cards_by_digits_on_conn` EXCLUDING this contact_id; any hit → `ManualAddRefused
  ('two_cards')` with `logger.error("form_edit_phone_conflict", contact_ids=[this, other])` →
  409 → the SAME §8 message (hand-off's sketched rule). REPLACE semantics kept — the form is
  prefilled and deletion must stay possible (hand-off gotcha: do NOT unify with adopt-merge).
- `libs/ad_intake/service.py`: `submit` adds `lock_phone_digits(conn, [phone])` immediately
  after `lock_ad_assignment_on_conn` (the pinned lock order) — its check-then-act dedup becomes
  race-safe against a concurrent manual add of the same number.

### 4.9 Take-and-replace
- New `TakeReplaceService` (`apps/call_bot/services/take_replace_service.py`, REQUEST scope,
  own provider file). `fire_and_forget(previous_holder, contact_id)` spawns a supervised task
  (strong-ref set + done-callback that `logger.error`s — §18: ANY failure after the committed
  adopt pages the error topic; the girl's DB state is already correct and the holder's screen
  self-heals on his next tap).
- Task body, in order:
  1. `remove_contact_from_all_batches(redis, contact_id)` — the helper PROMOTED from
     `apps/potential/services/batch_cleanup.py` to `libs/repositories/batch_cleanup.py`
     (2nd-project consumer → PLACE rule 2; pure move + import repoints; known reference sites:
     `return_flow.py` + its tests — Plan runs the full path-grep). ALL sessions are swept, not
     only the known holder — stale copies of her id die too.
  2. Holder session: `get_current_contact_id == contact_id` → `save_current_contact_id(None)`
     (hand-off gotcha — otherwise behaviour capture keeps stamping her id onto his events).
  3. Top-up: holder's batch shorter than `BATCH_SIZE` → `assign_batch(holder, 1,
     after_id=holder_cursor)` with the wrap-to-0 retry (the `resume_batch` pattern); a picked
     card is appended + `save_batch` with the advanced cursor (`assign_batch` never returns
     fresh ad leads — gate b — so `batch_ad_fresh` is untouched). Nothing picked → the list
     stays one shorter; never an error toward the ADOPTING manager (LOCKED §4).
  4. Repaint, guarded: ONLY when holder's `active_tab == 'obzvon'` AND his `adding_contact`
     flag is NOT set AND (after step 2) `current_contact_id is None` — otherwise the Redis fix
     alone is correct and his next interaction repaints (repainting mid-flow would destroy his
     prompt — grill G6). The render sets `_lang_var` from the holder's session `lang`
     (change 10, default `ru`) — the `webhook_card_renderer.py:115` precedent for rendering on
     behalf of ANOTHER manager; this new site joins that precedent's allowlist commentary.
  5. `take_replace_started` / `take_replace_completed` INFO pair (logging.md §13) with
     `manager_id`, `contact_id`, replaced/exhausted counts.
- The previous holder is TOLD NOTHING — no toast, no message (LOCKED §3).
- Test-infra duty: the new fire-and-forget module is added to the mock client's
  `_drain_all_renders` (testing.md §21 — no auto-discovery).

### 4.10 Session language
- `RedisTraineeSession` gains `save_lang` / `get_lang` (field `lang`, values `ru|uz`); `/start`
  writes `current_lang()` (already set by `LangMiddleware` from the update) during session
  setup in `handlers/start.py`. Reader: §4.9's repaint. Absent field → `ru` (a holder who never
  /start-ed since deploy gets one RU-rendered list; self-heals — accepted, grill G11).
- `docs/system/apps/call/redis-keys.md` session-hash table gains the row (change 16).

### 4.11 Lock drop + the domain check
- `db/migrations/potential/006_drop_one_per_life_locks.sql` (new): `DROP INDEX IF EXISTS` × 4
  (`idx_unique_contact_joined_program`, `_contact_archived`, `_contact_not_joined_program`,
  `_contact_returned_to_queue`). Byte-identical on both branches; on production it applies
  directly after `002` (the 003–005 numbering gap is master-only and harmless — the runner keys
  on (namespace, filename) over the files PRESENT in the tree).
- NEW `apps/potential/services/finalization_guard.py` (master-only):
  `ensure_no_terminal_since_last_entry(events, *, event_type, contact_id)` — pure: find the
  LAST `added_to_pipeline`'s `created_at` (None ⇒ any prior `event_type` row counts) and raise
  `FinalizationRepeatError` when an `event_type` row exists AFTER it. That distinguishes a
  stale-button double-tap (refused) from a legitimate second lap (allowed) — the owner's §15
  rule, verbatim.
- Consumers (all three index-dependents — dropping the locks without re-guarding ALL of them
  would let a finale double-tap double-write, not only returns):
  - `ReturnToQueueService.return_to_queue`: the event fetch MOVES INSIDE the transaction after
    a `SELECT … FOR UPDATE` on the contact row (closes the check-then-act window the index used
    to close — grill G4); guard failure maps to the existing `CallbackAlreadyReturned`.
  - `ArchiveService.archive_contact`: gains an `EventReader` fetch inside its txn (its
    `move_to_trash` already row-locks); maps to `ArchiveWriteError("contact already archived")`.
  - `FinaleService`: same check for BOTH `contact_joined_program` and
    `contact_not_joined_program`; maps to its existing precondition error.
- The three `UniqueViolationError` catches STAY (belt for OTHER unique indexes; unreachable for
  the four dropped ones). `candidate_events_repo.add_to_pipeline_on_conn`'s docstring claim
  («at most ONE return per contact») is corrected in the same change (decision-reversal sweep).
- Production window, accepted consciously: prod's OLD potential code loses the index protection
  at the 006 deploy and has NO domain check until the big-bang; the residual race is a
  same-manager double-tap, absorbed by prod's `ThrottleMiddleware` + `events_isolation`. The
  alternative (porting potential service code) breaks the delivery constraint — rejected.

### 4.12 Return-flow failure parity (§16–§18, master-only)
- `_return_and_render` (`return_flow.py`): the `CallbackAlreadyReturned` branch STOPS falling
  through to the success path — it answers a refusal toast (`show_alert=False`), keeps every
  screen, re-renders the card (the archive failure arm's shape) and returns. Wording: the
  existing callback-flow "already" popup if one exists — Plan verifies the templates FIRST;
  only if none exists, a new pair «⚠️ Уже вернулась в обзвон» / «⚠️ Allaqachon qo'ng'iroqqa
  qaytgan» is authored.
- The `CallbackQueueWriteError` branch gains archive-parity: toast + card re-fetch +
  `fire_and_forget_card_render` (today it returns without repainting).
- `_archive_and_render`: `popup_save_failed_retry` switches `show_alert=True → False` — and the
  same on the return branch (§17; also what `middleware.md` §5 already mandates).
- §18: the post-commit tail of BOTH helpers (delete_messages → batch cleanup → list re-fetch →
  `repost_list_fresh` → anchor) is wrapped in try/except →
  `logger.exception("return_post_commit_failed" / "archive_post_commit_failed")` → error topic.
  The DB write is committed; the manager sees a ghost only until his next list open.
- The probe's archive↔return twin-block family: this change ALIGNS the two failure arms; if the
  aligned code comes out near-identical, Plan MAY extract one shared helper (the family is
  already-flagged OLD debt) — allowed, not required; no new divergence is introduced.

### 4.13 Production data jobs
- Order pinned: port deploy (with migrations 006 + 024 + 025) → Job A → Job B. Every command is
  shown to the owner before it runs (his standing rule); the step lists + evidence live in the
  hand-off `## PRODUCTION DATA OPERATIONS` and are NOT copied here.
- Design addenda the hand-off left open: Job B re-inserts with `INSERT … OVERRIDING SYSTEM
  VALUE` to preserve the contact id (the identity sequence is already past those ids — they were
  minted by this table); restored rows get `status='hot'`, `assigned_to=NULL`,
  `assigned_at=NULL`, `available_from=NULL`, `noanswer_streak=0` → immediately
  `assign_batch`-eligible; the written return event carries the archive's own reason text as
  `full_ru`/`full_uz` (owner: «текст причины уже в архиве») with the return flow's own
  custom-reason `reason_code` (Plan reads the exact value from `callback_flow.py` — no new
  persisted vocabulary is invented for a data op).

### 4.14 Trash-reason enums (LOCKED §21)
- NEW `libs/models/trash_reasons.py`: `PipelineTrashReason(StrEnum)` with
  `ARCHIVED_BY_MANAGER = "archived_by_manager"` (9 production rows; written by
  `archive_service.py:120`, declared nowhere until now). A NEW FILE, deliberately not an
  insertion into `libs/models/enums.py` — that file diverged massively between branches and a
  context hunk would not apply on `main`; a new file always applies (grill G7).
- `apps/potential/services/archive_service.py` switches the literal to the enum value
  (master-only; the persisted string is unchanged).
- `TrashReason` (call_bot) UNCHANGED — five values, `dead_number` stays (renderer still maps
  it, guarded by `test_render_card_trash.py`); `duplicate` is NOT declared (Job A erases all 12
  rows; no future writer).
- The union lives where a check needs both: `HISTORY_TRASH_REASONS` (§4.5) in the call_bot
  history module. No cross-project import in either direction.

### 4.15 Tests
New (mirroring source; full-suite `pytest tests/` for every green claim):
- `tests/apps/call_bot/services/test_phone_guard_invariant.py` — THE guard test: drives all
  three writers (form create incl. adopt, form edit, ad-intake submit) through a scenario
  matrix, asserts no digit key ever lives on two live contacts; includes a concurrency case
  (two parallel saves of one number → one card; the loser adopts/refuses, never twins).
- Screen: branch matrix incl. `in_program`, call-in-progress, the ownerless case (the 2850-card
  class), mixed-format storage (`+995…` vs `995…`), history-vs-free ordering.
- History: entry mapping (rejected / wrong_gender / criteria / text / bare), oldest-first order,
  blank-line + single-accordion shape, RU and UZ mockup-shape assertions, the 4000-char trim,
  the UZ-branch template test.
- Adopt: field keep-when-empty, phone-merge order, ⭐ precedence (manager's → trim fallback →
  UZ invariant), cap-trim silence + logged count, `has_uz_phone` from the KEPT set, pipeline
  event + marker pair, trash-resurface (new id, old row untouched, log line), two-cards refusal
  (+ error-topic log), self-idempotent double-submit (no second event), every in-txn
  re-evaluation branch.
- Edit guard: refusal + REPLACE kept + the new single-transaction atomicity.
- Take-replace: strip, top-up, wrap-around, exhausted, all three repaint guards, holder-lang
  render, self-adopt synchronous strip, drain-hook registration.
- Finalization guard: Zamira's second lap ALLOWED, stale double-tap REFUSED, all three services'
  error mapping; migration 006 leaves the indexes absent.
- Migrations: 10th phone passes / 11th fails; the two digit indexes exist.
- E2E (mock server): add→free→create happy path; adopt-from-holder with the holder's list
  re-rendered; a GE number end-to-end; return-flow failure parity.
Updated existing: `test_add_contact_phone_validation` (GE accepted) ·
`test_schemas` (max 10) · `test_contact_phone_repo` (reader reshape + regression cases) ·
`test_contact_form_service` · `test_phone_write_path_drift` (the three-writer registry gains
the guard) · webapp JS tests for `phone-validation`/`utils/phone` (GE rows).
Old-layout (`main`) twins the port must keep green — verified present on `origin/main`:
`tests/call_bot/api/webapp/test_schemas.py` ·
`features/trainee/handlers/test_add_contact_phone_validation.py` · `test_add_contact_block.py` ·
`repositories/test_contact_phone_repo.py` · `services/test_contact_form_service.py` ·
`repositories/test_phone_write_path_drift.py` · `test_create_contact_has_uz_phone.py`. The port
rewrites the new/changed tests into that layout; baseline = the hand-off's measured
`5058 passed, 1 xfailed, 3 failed(pre-existing)` plus this phase's additions.

### 4.16 Docs + skills sync (knowledge-sync gate)
- `docs/system/apps/call/add-contact.md` — «Ownership» section rewritten to the six branches +
  the save guard + the history block; `contact-phones.md` — cap 10, digit indexes, adopt-merge,
  GE row; `redis-keys.md` — the `lang` field. Drafted alongside Plan, finalized at Execute (the
  harden-skill spec template governs the shape).
- Manager skill `ai/surfaces/qa-assistant/call/skills/call-add-contact/SKILL.md` — synced on
  master (user-template). `ai/**` never ports (OUT of scope), so production's QA assistant
  describes the OLD add flow between this deploy and the big-bang — accepted residual, grill
  G9; surfaced to the owner in the session report.

### 4.17 Delivery
The protocol is the hand-off's `## PORT TO main` — read it there, every stage (it is
deliberately not paraphrased). Design-time additions to its rewrite map, all verified against
`origin/main` on 2026-07-31:
- `libs/core/date_format.py` is NEW on `main` → lands as `libs/common/date_format.py`; module
  rewrites `libs.core.date_format → libs.common.date_format` · `libs.core.timezone →
  libs.common.timezone` · `libs.core.i18n → libs.i18n` · `libs.core.constants →
  libs.common.constants` · `apps.potential.* → potential.*` (import LINES inside ported
  call_bot files — `form.py` carries three).
- NEW libs files port as-is (paths exist on `main`, no rewrite): `libs/repositories/
  phone_guard.py` · `libs/repositories/batch_cleanup.py` · `libs/models/trash_reasons.py`.
- Measured drift of every touched call_bot file vs `main`: import-rename lines only (+1 `noqa`
  in `form.py`); `redis_session.py` and `models/enums.py` byte-identical — the sed rewrite
  covers them; `main`'s `md_to_telegram_html` lacks only the link/`quote` extensions, which the
  history renderer deliberately does not use.
- Ported: all `apps/call_bot`, `libs`, `webapp` changes + `db/migrations` 006/024/025
  (byte-identical files) + the rewritten tests. NOT ported: changes 11 (service half) and 12
  (`apps/potential`), `ai/**`, `docs/**`.
- Gates unchanged: `git apply --check` clean · the four proofs pasted verbatim · the owner's
  explicit word before any push.

## 5. Grill results

Pre-mortem catalogue over THIS design (design-grill mode; ≥5 «3 months later it failed»
causes), each with a fate — mitigate now / accept / defer:
- **G1 · Screen-vs-save disagreement surfaces as a dumb toast (stringly-typed contract).** A
  race (or a future second entry point) hits a save-side refusal the webapp cannot name → the
  manager sees a generic save error and retries forever. MITIGATED: 1:1 refusal codes
  (`ManualAddRefused`) mapped in webapp `TEXTS` + endpoint tests for all four codes (§4.7).
- **G2 · Advisory-lock collision/deadlock (implicit ordering).** A future feature grabs
  overlapping advisory keys, or two sites take digit locks in different order → rare deadlocks
  under load. MITIGATED: dedicated namespace constant, two-int form, SORTED acquisition, the
  lock-order rule pinned in `phone_guard.py`'s docstring, ad intake conforming (§4.7a, §4.8).
  `hashtext` collisions cause only false serialization — harmless, accepted.
- **G3 · Default-adopt swallows a future status (coincidental correctness).** Someone adds a
  new `contacts.status` value; the adopt else-branch happily adopts it. MITIGATED: the refusal
  branches are checked FIRST and `in_program` refuses explicitly; inversion applied — the
  design's rule is «refuse everything potential-side and in-program; adopt only обзвон-family
  states»; the branch test matrix enumerates every current status so a NEW status fails the
  drift test rather than silently adopting.
- **G4 · Check-then-act on the domain check (non-atomic compound op).** Two concurrent
  finalizations both pass the events check after the index is gone. MITIGATED on master: the
  events fetch moves INSIDE the txn behind `SELECT … FOR UPDATE` (§4.11). ACCEPTED on prod
  until the big-bang: old code + no index, residual same-manager double-tap absorbed by prod's
  throttle + events-isolation; consciously recorded (§4.11, owner-visible).
- **G5 · History block silently exceeds 4096 (data-shape assumption).** A girl with many long
  archive texts → `MESSAGE_TOO_LONG` → the edit fails and the screen strands on the prompt.
  MITIGATED: 4000-char trim dropping oldest + `…` marker + a synthetic-long test (§4.5).
- **G6 · Take-and-replace repaints over the holder's live flow (shared mutable state).** The
  holder is mid add-contact (or on another tab / another card) when his main message is
  repainted to the batch list → his prompt is destroyed. MITIGATED: the three repaint guards
  (`active_tab` / `adding_contact` / `current_contact_id`) — Redis is always fixed, the repaint
  is conditional (§4.9).
- **G7 · The port hunk that cannot apply (version-coupled assumption).** An insertion into a
  branch-diverged shared file (`libs/models/enums.py`) fails `git apply --check` at port time,
  after Execute is «done». MITIGATED at design time: the new enum lives in a NEW file; every
  other touched file's drift was MEASURED to be import-renames only; the remaining risk is
  caught by the protocol's step-4 gate before anything lands.
- **G8 · Prod loses the four indexes before it gains any replacement (deployment-order).**
  Mig 006 is in the port by necessity (Jobs A/B and Zamira's wall need it). ACCEPTED with
  evidence: prod's write paths for those events are throttled + FSM-isolated; the exposure is
  double-tap-shaped only; the big-bang delivers the domain check.
- **G9 · Prod's QA assistant describes the OLD add flow (invisible invariant across trees).**
  `ai/**` never ports, so between this deploy and the big-bang the assistant's add-contact
  answers are stale. ACCEPTED + surfaced to the owner (session report); the alternative
  (porting `ai/`) violates the delivery constraint.
- **G10 · A call starts between screen and save (TOCTOU).** The holder dials her while the
  adopting manager fills the form; adopt commits mid-ring → the webhook writes a result for a
  card he no longer owns. MITIGATED: the save re-evaluates call-in-progress in-txn and refuses
  (§4.7d); the webhook's own render path already no-ops when `current_contact_id` was cleared.
- **G11 · Holder-language fallback (load-bearing default).** Until a holder /starts once after
  deploy, his repaint renders RU. ACCEPTED: one cosmetic render, self-heals; recorded in §4.10.
- **Inversion check.** What would guarantee failure? Guarding one mouth of three (the exact
  prior failure — the invariant test drives ALL three); porting potential code (leak gate +
  this design's explicit not-ported list); editing an applied migration (new files only);
  trusting `assigned_to` as «who works her now» (every branch reads live state);
  hand-building the history HTML (mandatory converter, LOCKED §11).
- **Prerequisite feasibility.** No owner-side setup is required: no new cloud resources, no new
  secrets; `ge.svg` is authorable in-repo; migrations are additive files; the port rehearsal
  mechanism was proven 2026-07-30. Nothing here can force a re-design after approval.

## 6. Self-review

Author self-review (dev-design §10) — checked and fixed inline:
- Duplication: the §4.5 cross-language pick re-states 3 lines of `format_full_text_block`
  rather than importing across projects — recorded intentionally with the reason; no other
  duplicated mechanism found (probe families in-area are pre-existing OLD debt, §2/§4.12).
- Bottlenecks: the digit lookups ride new expression indexes (025); advisory locks serialize
  per-number only; the history query mirrors an existing indexed shape (mig 011) + gains the
  trash digit index; take-replace is background and never blocks the adopting manager.
- Contradictions: §2.2 naming vs §4.3 unified on `find_live_cards_by_digits(_on_conn)`; §3
  rows 4/7/8/9/14 amended to match §4 detail (service/provider names, new libs files, webapp
  TEXTS); the §12 change is explicitly master-only in BOTH §3 and §4.17.
- Scope: large but one-phase-coherent — every change serves the single invariant («one live
  card per number, and the screen tells the truth») or its owner-ruled delivery; the only
  separable piece (12, return parity) is small and was owner-ruled INTO this phase.
- Edge cases: every LOCKED item maps to a §4 change; the six branches + `in_program` cover
  every `contacts.status` value that exists today (`new/assigned/called/warm/hot/blocked/
  archived/in_program` — enumerated against the 001 CHECK constraint); double-submit, cap
  overflow, trash resurface, batch exhausted, tab/flow repaint guards, 4096 overflow all have
  named behaviour + tests.
- Unproven assumptions: none load-bearing left — GE spike run (RED+GREEN), drift measured
  file-by-file, `main`'s converter subset verified, index/migration numbering verified against
  both trees, prod potential state verified via the hand-off's 2026-07-30 evidence.

## 7. Out of scope

See §1 «Out of scope» — plus, explicitly: no global unique phone index; no re-render of the
previous holder's card CONTENT beyond closing it to the list; no prefill of the create form with
the existing card's data (the screen deliberately says nothing about the base's knowledge of the
girl — owner ruling, LOCKED §2 branch 5).
