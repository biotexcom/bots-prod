# Development Plan
All content in this file MUST be in English.
## 1. Rules
### 1.1 Spec files = business logic (MANDATORY)
Files in `docs/call/`, `docs/potential/`, `docs/visa/` describe **business logic**, not code. Single source of truth for business rules (button texts, colors, statuses, timers, streak thresholds, disposition effects, events payloads, card modes).
- **After every phase:** update specs to match implementation. Delete outdated, add new behavior
- **In every phase plan:** last task MUST list which `docs/*/` files to create, update, merge, or delete
- A phase is NOT complete until specs match the code
- **Specs must cover 100% of business logic** — every button, text, state, event payload, transition. If a behavior is in code but not in specs — spec is wrong, fix it. If a spec describes a behavior that's not in code — code is wrong, fix it.
- **Spec consolidation is valid:** if implementation proves two spec files overlap — merge. If a file grew too big — split. Goal is clarity, not preserving original file set.
### 1.2 Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes.
### 1.3 Language (MANDATORY)
All rules, plans, phase descriptions, and comments in this file — English only.
## 2. Plan writing
### 2.1 Skill checklist BEFORE writing plan
Read each global skill **in full** (SKILL.md + all references/), ONE BY ONE, **in the main context** using Read tool. After reading each — check the plan idea against it. Then move to next skill. 1M context fits everything. Skipping is **not allowed**. **Never delegate skill reading to subagents** — subagents summarize and lose details. You must read every file yourself.
Skills to read before writing:
1. `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes
2. `~/.claude/skills/python-performance/SKILL.md` — data structures, no O(n²), caching
3. `~/.claude/skills/postgres-patterns/SKILL.md` — asyncpg CRUD, Pool DI, indexes, data types, N+1, batch inserts, Docker Postgres, testing
4. `~/.claude/skills/python-layered-architecture/SKILL.md` — layers, imports direction, placement
5. `~/.claude/skills/python-idioms/SKILL.md` — anti-patterns, modern syntax
6. `~/.claude/skills/async-python-patterns/SKILL.md` — fire-and-forget, blocking, cancellation
7. `~/.claude/skills/error-handling-patterns/SKILL.md` — bare except, swallowed errors
8. `~/.claude/skills/fastapi-patterns/SKILL.md` — DishkaRoute, FromDishka, response_model+from_attributes, auth via dishka_container, error codes
9. `~/.claude/skills/docker-patterns/SKILL.md` — Dockerfile, compose, volumes, lifecycle, logging, security hardening, multi-stage builds
10. `~/.claude/skills/docker-networking-images/SKILL.md` — bridge/host networks, DNS, healthchecks, ready-to-use compose snippets (postgres, redis, caddy)
11. `~/.claude/skills/redis-patterns/SKILL.md` — redis-py async, data structures, caching, error handling, Docker Redis, testing
12. `~/.claude/skills/telegram-features/SKILL.md` — Bot API 7.0–9.6 + aiogram 3.x: handlers, middleware vs filter order, FSM strategies, keyboards (colored buttons 9.4), forum topics (private chats 9.3/9.4), callback_data 64-byte limit, `sendMessageDraft` streaming (9.5), error matrix (`TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError`/`TelegramRetryAfter`), webhook setup (secret_token, allowed_updates opt-in), Mini App initData HMAC, rate limits, version gates, alt libs (Hydrogram for file >20MB). Also 22 references/ for deep dives (forum-topics, text-streaming, mini-apps, error-handling, webhooks, etc.)
### 2.2 Plan review AFTER writing, BEFORE implementation
Read remaining skills one by one **in the main context** (no subagents). After each — re-check the plan, report issues, fix:
1. `~/.claude/skills/structured-logging/SKILL.md` — log levels, PII, event names
2. `~/.claude/skills/tighten-types/SKILL.md` — loose types, missing annotations
3. `~/.claude/skills/try-except/SKILL.md` — broad except, by-catch risk
4. `~/.claude/skills/pre-mortem/SKILL.md` — fragile spots, implicit assumptions
5. `~/.claude/skills/python-testing-strategies/SKILL.md` — missing test cases
6. `~/.claude/skills/test-quality/SKILL.md` — untested edge cases, mutation gaps
## 3. Workflow
### 3.1 Development cycle (MANDATORY)
1. **Brainstorm** — `superpowers:brainstorming` when task is unclear or involves architecture
2. **Plan** — `superpowers:writing-plans` for implementation plan with TDD steps
3. **Review plan** — read skills per 2.1 and 2.2 above
4. **Execute** — implement tasks from plan directly in main context. No subagents for plan writing or execution — they lose context and skip details. Read the plan, execute step by step, run tests after each task
5. **Post-work** — mandatory sequence below
6. **/clear** between phases — previous phase context is noise
### 3.1a Git workflow (MANDATORY)
- **`master`** — development branch. All work happens here
- **`main`** — production branch. Deploy via `git merge master` into `main` then push
- Never commit directly to `main`. Always develop on `master`, merge to `main` when ready to deploy
### 3.1b Test scope (MANDATORY)
- **Default:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s)
- **Full suite:** `pytest tests/` (identical after S4c single-bot collapse)
### 3.2 Post-work sequence — STRICTLY SEQUENTIAL (MANDATORY — never skip, never reorder, never parallel)
Execute each command in the exact numbered order. Wait for the previous command to finish + fix its findings before starting the next. No parallel execution of the numbered steps themselves.

**Subagent rule:** steps 1, 2, 3, 5, 6 MUST run in the main context — NO subagent delegation (main context knows project conventions; subagents summarize and lose details). Step 4 is the ONLY exception — subagents are REQUIRED there because review requires independent evaluation, and the main context cannot give a fresh look at code it just wrote (confirmation bias).

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues — main context only — THEN proceed
2. `/test-quality` — hypothesis + manual mutation analysis — main context only — THEN proceed
3. `/audit` — complexity, dead code, security, typing, error handling — main context only — THEN proceed
4. `/pr-review-toolkit:review-pr` — **subagents REQUIRED** (the only step where they're allowed). Review needs independent evaluation — fresh context catches the confirmation bias that the author cannot. Each agent does ONE pass (code-review / simplifier / silent-failure / type-design / comment / test-coverage) on the full `main..HEAD` diff. Parallel OK — they don't share state. If the tool is unavailable, fall back to manual 6-pass review in main context. Fix every finding — THEN proceed.
5. `/commit` — commit the result — main context only — THEN proceed
6. `/progress` — update PROGRESS.md — main context only
### 3.3 Context-budget rule for multi-phase plans (MANDATORY)
After every completed phase of a multi-phase plan (e.g. `docs/plans/YYYY-MM-DD-<feature>.md`), the executing session MUST self-assess context usage. If the estimate is **≥ 50%**, do NOT start the next phase in the same session — output a **handoff prompt** for a clean session and stop.

**Why 50% (not 60% or 70%):** the harness loads ~10–15% just for setup (CLAUDE.md + `.claude/rules/*.md` + plan-doc + chosen skill files). At 50% used, ~35% productive work remains for the next session — enough for 2–3 atomic tasks. At 60–70% used the next session is already in the compaction zone where old messages get summarized and context fidelity drops.

**Self-assessment is heuristic** (Claude has no introspection on tokens). Use these signals:
- ≥3 large files read into context this session
- ≥2 long pytest stack-traces or full-file `cat`-style outputs
- ≥10 separate tool results returned in this session
- Any single message that triggered "Output too large" persistence
Hit any two → assume ≥50%.

**Handoff prompt format** (paste verbatim into the new session after `/clear`):
```
Phase <feature> — продолжить с Phase <next>. Прочитай:
- .claude/rules/development-plan.md §3.1 + §3.2 (workflow)
- docs/plans/YYYY-MM-DD-<feature>.md (чекбоксы обновлены до Phase <last_done>)
- <any rule files this phase will modify, e.g. .claude/rules/handlers.md §X>

Готово (на master): Phase <list of done phases>.
Next: Phase <next_phase>, Task <next_task>.
Особое: <any in-flight gotchas or known consumer breakage to fix first>
```

**Exception:** if the next task is the LAST one in the phase AND it's a one-line fix / commit-only step — finish it inline, then issue the handoff before the next phase.

This rule supersedes any "complete the whole plan in one session" instruction in the kickoff prompt — phases are atomic; sessions are not.
## 4. Pending phases
### call_bot
Completed phases: see `docs/plans/` + `PROGRESS.md` + `git log --oneline`.
#### Phase 83: Add new SIP cause codes + retry card for FAIL/18, FAIL/31, FAIL/41 + auto-trash for FAIL/65
**Context:** current code treats `(FAIL, 41)` as "💔 Звонок оборвался" in `_NO_CALL_COMBOS` — no retry button. In reality the Uzbek carrier's auto-response is "номер временно не может быть вызван" (temporary, may come back). Manager Sevinch (telegram_id=8494534813) repeatedly hit this on phone +998771032392 and asked for a retry. Code needs alignment with actual carrier semantics.

**FAIL/18 evidence (added 2026-05-05):** the same trainee (telegram_id=8542208463) hit `unknown_call_combo state=FAIL cause=18` three times within ~90 seconds and dispositioned all three as `no_answer`:
- contact_id=8142, phone=+998505706055, 09:56:25Z, unitalk_id=1064293270
- contact_id=8144, phone=+998905293929, 09:57:11Z, unitalk_id=1064317546
- contact_id=8145, phone=+998770391732, 09:57:52Z, unitalk_id=1064465507

Q.850 cause 18 = "No user responding" — the carrier returned FAIL because the called party did not respond within the alerting window. Same retry semantics as FAIL/41 (temporary, retryable) but distinct surface — the call DID get through to the carrier; the subscriber simply didn't pick up. Trainee disposition (`no_answer`) confirms the user-facing intent.

**Production evidence — full incident table (extracted 2026-05-05 from `docker logs bots-prod-api-1` + `call_bot.contacts*` DB):**

| timestamp (UTC)        | state | cause | contact_id | phone           | manager (tg_id)        | disposition (enum)   | what manager saw on button |
|------------------------|-------|-------|-----------:|-----------------|------------------------|----------------------|----------------------------|
| 2026-04-16T09:58:34Z   | FAIL  | 31    | 102        | +998906731333   | Sabina (8542208463)*   | _(rotated)_          | _(rotated)_                |
| 2026-04-17T08:49:52Z   | FAIL  | 31    | 1778       | +998881486566   | _(rotated)_            | _(rotated)_          | _(rotated)_                |
| 2026-04-17T11:13:55Z   | FAIL  | 31    | 2656       | +998914827001   | Onora (8654437024)     | `no_answer`          | 🔔 Гудки, не берёт         |
| 2026-04-17T11:16:16Z   | FAIL  | 31    | 2692       | +998919626373   | Nigora (8600100901)    | `wrong_number`       | ❌ Неправильно набранный номер |
| 2026-04-20T08:50:18Z   | FAIL  | **65**| 4336       | +998909157788   | Nigora (8600100901)    | `wrong_number`       | ❌ Неправильно набранный номер |
| 2026-04-21T12:24:06Z   | FAIL  | 31    | 5657       | +998974800511   | Nigora (8600100901)    | `wrong_number`       | ❌ Неправильно набранный номер |
| 2026-04-21T12:51:52Z   | FAIL  | **65**| 5827       | +998971234521   | Nigora (8600100901)    | `wrong_number`       | ❌ Неправильно набранный номер |
| 2026-04-27T10:03:25Z   | FAIL  | 31    | 5469       | +998909809030   | Zaynab (8777684640)    | `phone_off`          | 📴 Абонент выключен         |
| 2026-04-28T07:31:05Z   | FAIL  | 31    | 5705       | +998918281969   | Zaynab (8777684640)    | `busy`               | ☎️ Занято                   |
| 2026-05-01T08:33:37Z   | FAIL  | 31    | 2529       | +998911321333   | Sabina (8542208463)    | `busy`               | ☎️ Занято                   |
| 2026-05-05T09:56:25Z   | FAIL  | **18**| 8142       | +998505706055   | Sabina (8542208463)    | `no_answer`          | 🔔 Гудки, не берёт         |
| 2026-05-05T09:57:11Z   | FAIL  | **18**| 8144       | +998905293929   | Sabina (8542208463)    | `no_answer`          | 🔔 Гудки, не берёт         |
| 2026-05-05T09:57:52Z   | FAIL  | **18**| 8145       | +998770391732   | Sabina (8542208463)    | `no_answer`          | 🔔 Гудки, не берёт         |

*contact_id=102 / 1778 had their `webhook_call_end` rotated out of the active container log; phones recovered from `contact_phones_trash`.

**What the table tells us:**
- **FAIL/31** dominates (8 of 13 incidents) — managers split between `no_answer`/`wrong_number`/`busy`/`phone_off`, no consensus → confirms the right surface is a generic «⚠️ Ошибка сети, попробуйте позже» retry card, not auto-trash.
- **FAIL/65** (2 of 13) — both dispositioned as `wrong_number`, both phones (4336, 5827) ended up in trash. Confirms auto-trash decision: carrier permanently rejects routing, no point asking the manager.
- **FAIL/18** (3 of 13, all 2026-05-05 same trainee/batch) — all dispositioned as `no_answer`. Trainee semantic = "didn't pick up", which matches Q.850-18 «No user responding». Confirms retry card with the «📵 Абонент не отвечает» text.
- 5 distinct managers across 12 unique phones (one phone repeats across days because contacts can resurface). Spread across 3 weeks of normal operation → these aren't a one-off batch glitch, they're steady-state carrier behaviour.

1. **Add new SIP cause codes to `_KNOWN_COMBOS`** in `call_bot/api/routes/call_end.py` — add `("FAIL", 18)` (`no_user_responding`), `("FAIL", 31)` (`normal_unspecified`) and `("FAIL", 65)` (`reject_unimplemented`) seen in production. Currently trigger `unknown_call_combo` error log. Add to known combos to stop error spam.
2. **FAIL/65 → auto-trash without disposition** — carrier rejected, unreachable via Unitalk. Card text: "🚫 Номер заблокирован оператором" / "🚫 Raqam bloklangan". Auto `move_to_trash(contact_id, trash_reason="blocked_by_carrier")` in webhook handler (same pattern as WRONG_PHONE in `call_service.py`). No disposition buttons shown.
3. **FAIL/18, FAIL/31, FAIL/41 → show retry card** — temporary errors, number may come back. **Remove `("FAIL", 41)` from `_NO_CALL_COMBOS` in `render_card.py`** (currently hides the 📞 button). In `_RESULT_BY_COMBO` (`contact_card.py`) add separate entries with different texts:
   - **`("FAIL", 41)`** → exact carrier voice text: "📵 Номер временно не может быть вызван" / "📵 Raqam vaqtincha chaqirib bo'lmaydi" (new template `call_result_temporarily_unreachable`). Matches what the Uzbek mobile operator tells the caller.
   - **`("FAIL", 31)`** → generic temporary error text: "⚠️ Ошибка сети, попробуйте позже" / "⚠️ Tarmoq xatosi, keyinroq qayta urining" (new template `call_result_network_error`). Normal-unspecified cause, no specific operator message.
   - **`("FAIL", 18)`** → "📵 Абонент не отвечает" / "📵 Abonent javob bermayapti" (new template `call_result_no_user_responding`). Q.850 "no user responding" — call reached the carrier but the subscriber didn't pick up within the alerting window. Distinct from FAIL/41 (carrier-level "temporarily unreachable"); here the carrier got through, the user just didn't answer.
   
   All three show 📞 Call button to retry. No auto-trash. Replace the existing `call_result_dropped` usage for `(FAIL, 41)` (current text "💔 Звонок оборвался" is misleading — the call didn't drop, the carrier refused routing because the subscriber is temporarily unreachable).
4. **Update `dead_number_detected` warning log** in `call_end.py:68` — narrow to `(FAIL, 1)` only. Remove `(FAIL, 41)` from the set since it's no longer "dead number"-class. FAIL/18 was never on this list.
5. **FAIL/1 → already handled** — `call_service.py` moves to trash as `dead_number` on WRONG_PHONE error.
6. **Tests (MANDATORY)** — add test cases in `tests/call_bot/api/routes/test_call_end.py` covering all five combos: FAIL/18 renders retry card + 📞 with "не отвечает" text, FAIL/31 renders retry card + 📞, FAIL/41 renders retry card + 📞 with new text, FAIL/65 auto-trashes the contact, unknown cause still logs `unknown_call_combo`. Add render tests in `tests/call_bot/features/trainee/test_render.py` verifying `_NO_CALL_COMBOS` and `_RESULT_BY_COMBO` entries.
7. **Update specs and rules (MANDATORY — part of phase completion per rule 1.1)**
   - `docs/call/trainee/call.md` — update the call-result-state table: (FAIL, 41) text changes from "💔 Звонок оборвался" to "📵 Номер временно не может быть вызван" + note that 📞 retry button is now shown. Add (FAIL, 18) with "📵 Абонент не отвечает" + retry. Add (FAIL, 31) with same behavior. Add (FAIL, 65) with auto-trash "🚫 Номер заблокирован оператором".
   - `docs/call/rules.md` — update error-handling section if it enumerates cause codes.
   - `.claude/rules/unitalk-api.md` — update the "Call states in `api/history/get`" table with the new FAIL/18, FAIL/31, FAIL/65 rows. Revise the note on "Cause code reliability" since FAIL/41 is NOT a dead number — document correct carrier semantics (temporary unroutable vs no-answer-by-subscriber vs permanent rejection).
   - `.claude/rules/handlers.md` §15 — add a note about `_NO_CALL_COMBOS` change (FAIL/41 now permits retry; FAIL/18 was never on this list and stays off).
### potential
Completed phases (S1a–S13): see `CLAUDE.md` per-phase done bullets, `PROGRESS.md` per-phase outcomes, and `docs/plans/` for implementation plans + `git log --oneline`. New pipeline package `potential/` alongside `call_bot/`. Full architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`.

#### Phase S18 (PENDING — scoped 2026-05-04): List view overhaul (post-S14/S15/S16/S17 alignment)

**Design spec:** `docs/plans/2026-05-04-phase-s18-design.md`.

**Motivation:** `docs/potential/potential-list-ui.md` (S11, 2026-04-28) устарел после S14/S15/S16/S17:
- группы `🔴 НЕ ПОДХОДИТ` / `🏁❌ НЕ ПОПАЛА` (Mode 3+5 удалены в S14)
- фильтр `🔴 Отказы` (нет таких mode'ов больше)
- Track C иконка `💭` (на карточке `🔖` per S14 §7.5)
- нет list-lines для `WAITING_DONOR_VERDICT` (S15) и Track D ДИФ/Финал (S16)
- relative dates (`через 5 дней`, `задержка 14 дней`) — пользователь хочет только абсолютную дату как на карточке
- старый layout `{N}. {Имя Ф.} · {state}` с сокращёнными именами

**Decided in session 2026-05-04 (DECIDED scope):**
1. **5 контактов на страницу** (было 10) — две строки на каждый контакт средне, помещается в экран iPhone SE 1
2. **Two-line layout с `↳` маркерами** — `{N}. {Полное Имя}` сверху + `   ↳ {icon} {track name} {date}` для каждого active трека
3. **Полные имена** — без сокращения `Имя Ф.` (как было в S11 §1.3)
4. **Только абсолютная дата** `DD месяц` — никаких «через N дней» / «задержка N дней» / «N дней назад» / «сегодня» / «завтра»
5. **«short» на отдельной строке БЕЗ `↳`** — индентируется к тексту `↳`-строки (5 пробелов)
6. **Иконки треков как на карточке (S14 §7.5)** — Track C `🔖` (не `💭`), B donor verdict label `2-й врач`
7. **Track exclusivity в списке (упрощение vs карточки):**
   - C активен → показываем ТОЛЬКО C (на карточке параллельно с A/B/D)
   - D активен → ТОЛЬКО D (исключение: D ДИФ + A коки — можно параллельно)
   - иначе A + B параллельно через ↳
8. **Без `·` separator** между именем и `🆕` — просто пробел: `1. Дилнора Ахмедова 🆕`
9. **Удалены группы REJECTED + NOT_JOINED + фильтр `🔴 Отказы`** — Mode 3+5 deleted в S14, контакты теперь либо в обычном списке (rejected), либо выпадают (not_joined → status='not_joined' filtered)

**Decided session 2026-05-04 part 2 (group hierarchy — §3.5/§3.6/§3.7):**

10. **Глобальная иерархия групп (top → bottom):** `FINAL > DIF > NEW > WAITING_DONOR_VERDICT > ANALYSES > TREATMENT > WAITING_PERIOD > COKE > OTHER > IDLE`. Принцип — «cost of missing today»: 🎉 Финал страшнее пропустить (провалена операция), 💤 Простаивают можно review раз в неделю.
11. **Group assignment для двухтрековых:** контакт попадает в **самую высокую группу** среди своих visible треков. Камила (Коки A + Лечение B) → группа Лечение (B #6 выше A #8). Внутри группы сортировка по дате того трека что определил группу.
12. **Within-contact ↳ ordering:** фиксированный порядок A → B → C → D (не по дате, не по приоритету). Предсказуемо для глаза.
13. **Заголовков групп НЕТ** (S11 §1.7 правило сохраняется) — категория узнаётся по иконке.

**Decided session 2026-05-04 part 3 (Variant Z labels + idle format + no «short» in list):**

14. **Variant Z labels (S18 §2.2):** `↳ {icon} [<label> ]{date}`. Label ONLY для 🥼 («1-й врач») и 🥼🥼 («2-й врач») — халаты неоднозначны. Остальные иконки (🌙/💊/🤒/🔖/💉/🎉) самодостаточны → без label.
15. **No «short» в списке (S18 §2.3):** «short» текст НИКОГДА не рендерится в списке (ни для active, ни для idle). Manager открывает карточку для контекста. Trade-off: Track C `↳ 🔖 15 мая` без подписи — manager тапает для деталей.
16. **💤 Idle формат (S18 §8.1 RESOLVED):** `↳ 💤 {status} {domain_icon} {date}`. Status = `❌`/`✅`. Domain icon — где случилось последнее закрытие. Без label даже для халатов (`💤 ❌ 🥼 8 апреля`). Без «short». Last-closed = самое свежее event по дате.

**Decided session 2026-05-04 part 4 (filter UI + refresh + pagination format):**

17. **6 иконочных фильтров без текста (S18 §4.6):** `[🆕]` / `[🌙💊]` / `[🥼🤒🧪]` / `[🔖]` / `[💉🎉]` / `[💤]`. Дроппнули `📌 На сегодня` (default = no filter) и `🔴 Отказы` (отказники в `💤`).
18. **Filter UI overlay-style (S18 §4.7):** при открытии меню фильтров текст списка НЕ меняется — только клавиатура. Список перерисовывается ТОЛЬКО при тапе фильтра / сбросе. `[◀ Назад]` возвращает основную клавиатуру; если фильтр выбран — кнопка фильтра показывает иконку выбранного фильтра (`[🎯 🌙💊]` 🟢).
19. **Pagination format (S18 §4.3):** `[⏮][◀] 1/3 [▶][⏭]` — без слова «стр.».
20. **Refresh button behavior (S18 §4.5):** `[🔄 Обновить]` сбрасывает фильтр + возврат на стр.1 + перерисовка с актуальными данными + toast popup `✅ Обновлено · HH:MM` (Asia/Tashkent).
21. **Filter button label (S18 §4.4):** `[🎯 Фильтр]` 🔵 без фильтра / `[🎯 {icon}]` 🟢 при активном фильтре (например `[🎯 🌙💊]` — слово «Фильтр» заменяется иконкой выбранного).

**Open items (TBD next session):**
- Точные list-line labels для S15 + S16 новых states (уточнить donor verdict, ДИФ rescheduled, Финал rescheduled тексты)
- `list_visible_tracks(card)` priority function — формализовать §3 exclusivity правила (C поглощает всё; D + A коки параллель)
- ~~**NEW:** Поиск~~ → RESOLVED session 2026-05-04 part 6 (см. правило 22 в §7.7 ниже)

**Decided session 2026-05-04 part 6 (search functionality):**

22. **Поиск по имени (S18 §4.9 NEW):** кнопка `[🔍 Поиск]` отдельной строкой под фильтром+обновить. Submenu: `[🔍 «query»]` 🟢/🔵 (во всю ширину) + `[◀ Назад] [🗑 Сбросить]`. Manager пишет слово в чат → `name ILIKE '%query%'` (case-insensitive substring по `contact.name`) → бот удаляет её сообщение + перерисовывает список. Query до 20 chars (validation). Замена слова: старый query заменяется новым. `[◀ Назад]` — query остаётся активным; `[🗑 Сбросить]` — удаляет query (popup `✅ Поиск сброшен`). `[🔄 Обновить]` сбрасывает и фильтр и поиск. Persistence в `RedisPotentialSession.PotentialUIState.search_query`. Поиск + Фильтр **взаимоисключающие** — один режим за раз.

**Sequencing:** S18 LAST в кластере card/list overhaul. Зависит от S14 (icon table, формат) + S15 (`WAITING_DONOR_VERDICT`) + S16 (Track D states). Recommended order: **S14 → S15 → S16 → S17 → S18**.

**Workflow:**
1. After this entry commits + design-doc commits, продолжить session 2 для решения §8 open items.
2. Once all §8 items decided → `/clear` + write implementation plan via `superpowers:writing-plans`.
3. Implementation plan → `docs/plans/2026-05-04-phase-s18.md`.
4. Implement in main context (no subagents per §3.1).
5. Post-work cycle per §3.2.

**Spec updates after implementation (per rule 1.1):**
- `docs/potential/potential-list-ui.md` — переписать end-to-end (drop S11 §1.4 rejected/not_joined groups, §1.5 Track C exclusivity claim, обновить иконки + формат строк + page-size 10→5)
- `CLAUDE.md` — append S18 DONE bullet

#### Phase S17 (PENDING — scoped 2026-05-03): Унификация preconfirm UX для В архив + В обзвон

**Design spec:** `docs/plans/2026-05-03-phase-s17-design.md`.

**Motivation:** S6 Phase 8/9 завезли `[🗑 В архив]` (с auto-criteria suggestions: возраст / кесарево / нет детей / последний отказ врача) и `[↩️ В обзвон]` (только LLM input, без suggestions). UX inconsistent. Нужна единая модель preconfirm: всегда показываем suggestion-кнопки + LLM кнопку + назад → confirmation Yes/No.

**Scope:**

1. **Main-card buttons `[↩️ В обзвон]` / `[🗑 В архив]`** — теперь conditionally:
   - 🔵 если все track'и закрыты/empty
   - 🔴 если активен любой track (A/B/C/D) → popup `⚠️ Завершите активные действия`

2. **Preconfirm Архив — 6 кнопок (3×2 layout, короткие labels):**
   ```
   [📋 Готовая]    [✏️ Своя]
   [👴 Возраст]    [✂️ Кесарево]
   [👶 Без детей]  [◀ Назад]
   ```
   Все кнопки ВСЕГДА показываются. Цвет = condition met → 🔵 / иначе 🔴 + popup.

3. **Preconfirm Обзвон — 3 кнопки (2 ряда, короткие labels):**
   ```
   [📋 Готовая]    [✏️ Своя]
   [◀ Назад]
   ```
   `[📋 Готовая]` — 🔴 если в истории нет негативного события.

4. **Confirmation для обоих (1×2 layout):**
   ```
   🗑 Архивировать? (или ↩️ Вернуть в обзвон?)

   {full text причины}

   [✅ Да]    [❌ Нет]
   ```
   `[❌ Нет]` → возврат на preconfirm (по правилу back-stack из S14 §2.8).
   `[✅ Да]` → write event → close to list.

5. **Suggestion buttons logic:**
   - `[📋 Готовая]` — pulls «short»/«full» от LATEST негативного события: `analysis_result(verdict='rejected')` / `analysis_donor_result(verdict='rejected')` / `closed_treatment_failed` / `dif_skipped` / `not_flown`. 🔴 если нет таких событий.
   - `[✏️ Своя]` — всегда 🔵, открывает LLM text input (`«Введите текст…»` per S13 §E).
   - `[👴 Возраст]` — 🔵 если age < 18 OR age > 38. Текст confirmation: «Возраст».
   - `[✂️ Кесарево]` — 🔵 если cesarean_count ≥ 2. Текст: «Кесарево».
   - `[👶 Без детей]` — 🔵 если children_count = 0. Текст: «Без детей».

6. **Popup-тексты для 🔴 кнопок:**

   | Кнопка | Popup |
   |--------|-------|
   | `[📋 Готовая]` | `⚠️ Нет готовой причины в истории` |
   | `[👴 Возраст]` | `⚠️ Возраст в норме` |
   | `[✂️ Кесарево]` | `⚠️ Меньше 2 кесаревых` |
   | `[👶 Без детей]` | `⚠️ Есть дети` |
   | `[↩️ В обзвон]` / `[🗑 В архив]` (main card) | `⚠️ Завершите активные действия` |

7. **Confirmation text source:**
   - `[📋 Готовая]` → full text от source event
   - `[👴 Возраст]` / `[✂️ Кесарево]` / `[👶 Без детей]` → hardcoded (просто `Возраст` / `Кесарево` / `Без детей`)
   - `[✏️ Своя]` → full text (LLM-generated) — БЕЗ short

8. **Дата** — auto `now()`, никаких datepicker'ов.

**Affected files:**
- `potential/features/potential_pipeline/handlers/archive/archive_flow.py` — preconfirm 6-button layout, button color logic, confirmation card
- `potential/features/potential_pipeline/handlers/callback/return_flow.py` — preconfirm 3-button layout, добавить `[📋 Готовая]` (сейчас только LLM)
- `potential/features/potential_pipeline/handlers/archive/auto_criteria.py` — упростить тексты (`Возраст` без числа, `Кесарево` без count, `Без детей`)
- `potential/services/history_suggestion.py` — расширить «готовая причина» чтобы тянуть из любого негативного события (analysis_result rejected / donor rejected / treatment failed / dif_skipped / not_flown)
- `potential/features/potential_pipeline/templates/archive_flow.py` + `callback_flow.py` — новые popup-тексты, button labels, confirmation text builders
- `potential/features/potential_pipeline/render/main_card.py::build_main_card_keyboard` — color logic для `[↩️ В обзвон]` / `[🗑 В архив]` (red если active actions)

**Sequencing:** S17 зависит от S14 (button color states), S15 (donor verdict events), S16 (dif_skipped + not_flown events для готовой причины). Recommended order: **S14 → S15 → S16 → S17**.

**Workflow:**
1. After this entry commits + design-doc — независимый scope, можно начинать в любое время.
2. Implementation в main context (no subagents per §3.1).
3. Post-work cycle per §3.2.

**Spec updates after implementation (per rule 1.1):**
- `docs/potential/archive-flow.md` — обновить preconfirm UX
- `docs/potential/callback-flow.md` — обновить preconfirm UX
- `docs/potential/main-card.md` — color rules для main-card buttons
- `CLAUDE.md` — append S18 DONE bullet

#### Phase S16 (PENDING — scoped 2026-05-03, design mostly complete): Финализация — ДИФ + Улетела + 4-category model

**Design spec (initial draft):** `docs/plans/2026-05-03-phase-s16-design.md`. Card layouts / texts / colors / button copy still TBD — needs follow-up session.

**Motivation:** business workflow has two-step finalization that the current Mode 4 (`💉 В программе`) + Mode 5 (`🏁 Не пошла в программу`) doesn't model. Manager needs to track: (1) when surrogate gets the Дифферелин injection (only for сурмама-only path), and (2) when the girl flies to Kyiv for IVF procedure. Current «Попала в программу» / «Не пошла в программу» buttons are too coarse — they collapse two real-world events into one decision.

**Triggers:**

| Path | Button | Becomes 🔵 when |
|------|--------|-----------------|
| Сурмама only | `[💉 ДИФ]` | 1-й врач ✅ AND ≥17 coke tablets drunk |
| Сурмама + донор | `[🎉 Финал]` | 1-й врач ✅ AND 2-й врач ✅ AND ≥17 coke tablets drunk |

**State machine:**

Сурмама only:
```
Аналыsis ✅ + coke active in parallel
  ↓ (when coke_day ≥ 17)
[💉 ДИФ] becomes 🔵
  ↓ tap
sub_dif (NEW): [✅ Уколола] / [📅 Перенести] / [❌ Не уколола] / [◀ Назад]
  ↓ Уколола → event `dif_injected`
[💉 ДИФ] disappears, [🎉 Финал] appears 🔵
  ↓ tap
sub_final (NEW): [✅ Улетела] / [📅 Перенести] / [❌ Не улетела] / [◀ Назад]
  ↓ Улетела → event `flown` → status='in_program'
  ↓ Не улетела → LLM text input → event `not_flown` → status='not_joined'
```

Сурмама + донор (no ДИФ step — donor doctor handles the DIF-equivalent):
```
Analysis ✅ + 1st doctor ✅ + 2nd doctor (donor) ✅ + coke active in parallel
  ↓ (when coke_day ≥ 17)
[🎉 Финал] becomes 🔵
  ↓ tap
sub_final (same as above): [✅ Улетела] / [📅 Перенести] / [❌ Не улетела] / [◀ Назад]
```

**New events** (extend `EventType` enum):
- `dif_injected` (payload: date, optional notes; only сурмама only path)
- `dif_skipped` (payload: short_*/full_* from LLM; only сурмама only path)
- `dif_rescheduled` (payload: new_date, optional short_*/full_*)
- `flown` (payload: date) — REPLACES `joined_program`; sets `status='in_program'`
- `not_flown` (payload: short_*/full_* from LLM) — REPLACES `not_joined_program`; sets `status='not_joined'`
- `flight_rescheduled` (payload: new_date, optional short_*/full_*)

**Migration of legacy events:** `joined_program` and `not_joined_program` events stay in DB as-is (immutable history); fold logic treats `flown`==`joined_program` and `not_flown`==`not_joined_program` semantically. New writes use `flown` / `not_flown` only.

**Перенести 2-button choice** — reuse exact `treatment_prolong_choice` pattern from S13 (`[📅 Только дата]` / `[📝 Уточнить]`). Identical button labels.

**Popup for 🔴 buttons:** `⚠️ Жди до 17-го дня коков` (static, both ДИФ + Финал when not yet 17 tablets).

**Mode 4 + Mode 5 retired entirely:**
- Old `[💉 Попала в программу]` button → DELETED, replaced by ДИФ→Финал flow.
- Old `[🏁 Не пошла в программу]` button → DELETED, replaced by `[❌ Не улетела]` inside sub_final.
- This supersedes S14's "Mode 4 IN_PROGRAM banner deleted" decision and extends it: Mode 5 also deleted from main-card surface (banner + button).

**Sequencing:** S16 depends on **S15** (program_type field + 2nd doctor verdict events) AND on **S14** (3-line layout, button color states, Variant C dates). Recommended order: **S14 → S15 → S16 → S17**.

**Files affected (preview):**
- `db/migrations/potential/00X_dif_flown_events.sql` — extend `EventType` enum
- `potential/models/enums.py` — add 6 new event types + new TrackStateKind values
- `potential/services/track_state/finality.py` — extend with ДИФ + Улетела state branches
- `potential/services/dif_service.py` — NEW (record_dif_injected / record_dif_skipped / reschedule_dif)
- `potential/services/flown_service.py` — NEW (record_flown / record_not_flown / reschedule_flight)
- `potential/features/potential_pipeline/handlers/finale/dif_*.py` — NEW handlers
- `potential/features/potential_pipeline/handlers/finale/flown_*.py` — NEW handlers
- `potential/features/potential_pipeline/render/sub_dif.py` — NEW
- `potential/features/potential_pipeline/render/sub_final.py` — NEW
- `potential/features/potential_pipeline/render/main_card.py` — replace Финал button logic per path
- `potential/features/potential_pipeline/templates/main_card.py` — new button labels (`[💉 ДИФ]`, `[🎉 Финал]` already exists)
- `potential/features/potential_pipeline/templates/finale_*.py` — NEW template files for ДИФ + Улетела sub-cards

**Open items (need follow-up session BEFORE implementation):**
- Card layout (sub_dif / sub_final headers — track-state on top, like other sub-cards)
- Button color matrix for ДИФ + Финал (when each is 🔵 / 🔴 / 🟢)
- Card display: how to show ДИФ-injected state (similar to existing tracks?)
- Track-line on main card for «ждёт ДИФ» / «ждёт улёта» states (similar to S15 WAITING_DONOR_VERDICT)
- Бизнес-вопрос: при `[❌ Не уколола]` контакт финализируется как `not_joined`, или остаётся в каком-то промежуточном state?
- Бизнес-вопрос: при `[📅 Перенести]` ДИФ — это переносит ДИФ-укол на новую дату? Что значит «дата ДИФ» в UI?
- Бизнес-вопрос: что если 17-й день коков НЕ наступил а флоу таблеток уже закрылся (например прекратила пить)? ДИФ навсегда красная?

**Workflow:**
1. This entry commits as initial scope.
2. Follow-up session: discuss UI layouts, button colors, exact text, open business questions → expand design-doc.
3. After full design done — `/clear`, write implementation plan via `superpowers:writing-plans`.
4. Plan goes to `docs/plans/2026-05-03-phase-s16.md`.
5. Implement in main context.
6. Post-work cycle per §3.2.

#### Phase S15 (PENDING — scoped 2026-05-02): Two-doctor verdict for surrogate+donor program

**Design spec (authoritative — single source of truth):** `docs/plans/2026-05-02-phase-s15-design.md`. This entry is a high-level pointer.

**Motivation:** business needs a 2-tier doctor's verdict for girls who opt into the «суррогатное материнство + донор» program. Today the analyses flow has one doctor's verdict (verdict_ok / verdict_treatment / verdict_rejected). For donor-bound girls, after the 1st doctor's positive verdict a 2nd doctor (donor specialist) needs to approve the donor side specifically. If donor doctor refuses, the girl falls back to the «сурмама only» path (1st doctor's approval still stands).

**Three sub-scopes (A–C):**

**A. Pre-analyses validation + program choice screen.**

- 5 required fields validated before `[🧪 Анализы]` action: `age`, `height`, `weight`, `children_count`, `cesarean_count`. (Blood type NOT required.)
- Button color via `styled_button(style=...)`:
  - All fields filled → `style="primary"` (blue)
  - Any field missing → `style="danger"` (red); on tap shows popup listing missing fields.
- After valid tap, age check at click time:
  - **age ≤ 31 (inclusive)** → show 2-button program-choice screen `[👶 Сурмама]` / `[🥚 Сурмама + донор]` BEFORE the date picker.
  - **age > 31** → straight to date picker, `program_type = surrogate` set implicitly.

**B. Storage + verdict logic.**

- New column on `contacts`: `program_type ENUM('surrogate', 'surrogate_donor') NULL`. Set on first `[🧪 Анализы]` tap when ≤ 31 picks a button (or implicitly `surrogate` for >31). **Immutable** thereafter — preserves the original choice for analytics.
- New event type: `analysis_donor_result`. Payload identical shape to `analysis_result`: `{verdict: 'ok'|'rejected', short_ru, short_uz, full_ru, full_uz, original_lang, normalized_by_llm}`. The `verdict` enum has only 2 values (no «treatment» — donor doctor only approves/rejects donor side).
- Verdict logic:
  - `program_type = surrogate` → 1 doctor as today (ok / treatment / rejected).
  - `program_type = surrogate_donor`:
    - 1st verdict `rejected` → full reject (no donor doctor invoked).
    - 1st verdict `treatment` → treatment flow as today; donor doctor only invoked AFTER successful retake → new `analysis_result(verdict=ok)`. No new architecture needed — the `analysis_donor_result` event simply waits for the next positive `analysis_result`.
    - 1st verdict `ok` → new track_b state `WAITING_DONOR_VERDICT` → donor sub-card appears.
  - Donor doctor verdict via `analysis_donor_result` event:
    - `verdict=ok` → state transitions to `CLOSED_SUCCESS`, program stays `surrogate_donor`.
    - `verdict=rejected` → state transitions to `CLOSED_SUCCESS`, **effective** program downgrades to `surrogate` (computed from event), but `contacts.program_type` field stays `surrogate_donor` for analytics.
- Effective program rendering rule (computed from events, not stored):
  - If `program_type = surrogate_donor` AND latest `analysis_donor_result.verdict = 'rejected'` → display `🎯 Сурмама` (downgrade visible).
  - Otherwise display matches `program_type`.

**C. Card UX + new cases.**

- New visual element under `👩 {name}` header: program line `🎯 Сурмама` or `🎯 Сурмама + донор` (effective). Shown on every card that has `program_type` set.
- New track-state `WAITING_DONOR_VERDICT` (3-line, no `«short»`, no blockquote — exception to S14 §1.8 2-line rule for «active without short»). Same text on main-card track-line and sub-card header:
  ```
  🧪 1-й врач одобрил
  ждёт 2-го врача (донор)
  2 дня назад (5 мая)
  ```
  Timer from date of 1st doctor's approval.
- New donor sub-card: same 3-line header as track-line + 2 buttons `[✅ Подходит]` / `[❌ Не подходит]` + `[◀ Назад]`. `[❌ Не подходит]` triggers LLM text input flow for the doctor's reason (parallel to current verdict_rejected flow).
- Modify S14 §1.8 case 15 (`closed_analyses_ok`): drop relative date for finals — final state has no urgency timer. Was `сдала 15 дней назад (22 апреля)` → becomes just `сдала 22 апреля`. Same for the new full-success path (1st ✅ + 2nd ✅).
- New 2-state Track B for donor rejection (extends the S14 12-cases catalog to 13 with-blockquote cases). When `analysis_donor_result.verdict=rejected`, Track B section shows TWO state-blocks:
  ```
  ✅ Анализы — всё ок
  сдала 22 апреля

  ❌ Донор не подошёл
  «<short от 2-го врача>»
  <blockquote expandable>полная причина</blockquote>
  ```
  The donor-rejection block is the new 13th case in the «with-blockquote» catalog.

**Affected templates / files (preview — full list in design-doc):**

- `db/migrations/potential/00X_program_type_and_donor_event.sql` — NEW migration adding `contacts.program_type` enum + `analysis_donor_result` to `EventType` enum.
- `potential/models/enums.py` — add `EventType.ANALYSIS_DONOR_RESULT`, add `TrackStateKind.WAITING_DONOR_VERDICT`, add `ProgramType` enum.
- `potential/services/track_state/analysis.py::compute_track_b` — new state branch for `WAITING_DONOR_VERDICT` + donor-rejection 2-state CLOSED_SUCCESS rendering.
- `potential/services/analysis_service.py` — new method `record_donor_verdict(contact_id, telegram_id, verdict, short_*, full_*)`.
- `potential/services/protocols.py` — new Protocol method `DonorVerdictRecorder`.
- `potential/features/potential_pipeline/handlers/track_b/` — new sub-router for donor verdict (`donor_verdict_ok.py` / `donor_verdict_rejected_flow.py`); modify `dispatcher.py` to route to donor sub-card when state == `WAITING_DONOR_VERDICT`.
- `potential/features/potential_pipeline/handlers/track_b/program_choice.py` — NEW: 2-button program-choice screen between `[🧪 Анализы]` and the date picker (age ≤ 31).
- `potential/features/potential_pipeline/render/track_b_line.py` — new branches.
- `potential/features/potential_pipeline/render/sub_donor_verdict.py` — NEW sub-card render.
- `potential/features/potential_pipeline/render/main_card.py` — program-line display under name + 2-state Track B for donor rejection.
- `potential/features/potential_pipeline/templates/main_card.py` — new program-line label, validation popup, button styling logic.
- `potential/features/potential_pipeline/templates/analysis_templates.py` — donor verdict bilingual strings.
- `potential/features/potential_pipeline/callbacks.py` — new CallbackData prefix for program-choice + donor-verdict actions.
- `.claude/rules/handlers.md` §11 — register new prefixes.

**Spec updates (MANDATORY per rule 1.1 after implementation):**
- `docs/potential/main-card.md` — add program line under name + WAITING_DONOR_VERDICT state + 2-state Track B section for donor rejection.
- `docs/potential/architecture.md` — `analysis_donor_result` event + `program_type` column + state machine update.
- `docs/potential/llm-normalization.md` — donor verdict reason flow uses existing rules (no new prompt).
- `CLAUDE.md` — append "S15 DONE" bullet.

**Workflow:**
1. After this entry commits + design-doc commits, `/clear` for new session.
2. New session: write implementation plan via `superpowers:writing-plans` per §3.1 + §2.1 / §2.2 skill review. Plan goes to `docs/plans/2026-05-02-phase-s15.md`.
3. **Sequencing relative to S14:** S15 depends on S14 (touches the same template files; S14's icon unification + 3-line layout are prerequisites). Implement S14 first; S15 builds on top.
4. Execute in main context (no subagents per §3.1).
5. Post-work cycle per §3.2.

**Persistent rules from S9 / S13** (still apply): bilingual UI via `_t`, every state in Redis, `state.set_state(None)` (not `clear`) on CANCEL paths, drift-locks for any new source-grep contract.

#### Phase S14 (PENDING — scoped 2026-05-02): Card text + icon overhaul + remove per-card История

**Design spec (authoritative — single source of truth):** `docs/plans/2026-05-02-phase-s14-design.md`. The design doc captures the final UX and the mapping table for every one of the 12 blockquote cases; this entry is the high-level pointer.

**S14 ALSO INCLUDES (folded from former Phase S16, session 2026-05-04):** every flow CANCEL handler MUST add `StateFilter(<flow_SG.state>)` adjacent to the `FlowStepCb.filter(F.step == FlowStepAction.CANCEL)` decorator. Without it, aiogram's "first match wins" routing fires the wrong handler when multiple flows share the same callback (`AssertionError: state.expected is not None` in production). Affected: 9 existing handlers being rewritten in S14 (`period_cancel_flow`, `coke_stop_flow`, `analyses_cancel_flow`, `treatment_cancel_flow`, `verdict_rejected_flow`, `other_cancel_flow`, `not_joined_flow`, `archive_flow`, `return_flow`) + every NEW handler added in S14/S15/S16/S17/S18. Drift-lock test `tests/potential/.../test_cancel_handlers_have_state_filter.py` source-greps every flow file and asserts each `FlowStepCb.filter(...CANCEL)` decorator has a `StateFilter(...)` adjacent. Old design doc `docs/plans/2026-05-02-phase-s16-design-DEPRECATED-folded-to-s14.md` retained for archive — DO NOT implement as separate phase.

**Motivation:** post-S13 review surfaced two UX issues that survive S13's main-card overhaul. (1) Domain-specific icons on closed track-state lines (`🌙❌` / `💊❌` / `🧪❌` / `🤒❌` / `🔖❌` / `⏳`) are visually noisy — the closed line's text body already names the track, so the icon is redundant. (2) The per-card `[📜 История]` chronological view is "very inconvenient to look at" and not used in the active workflow.

**Two sub-scopes (A–B):**

**A. Card text + icon overhaul.**

- **Closed-state icons:** drop the domain-specific prefix (`🌙` / `💊` / `🧪` / `🤒` / `🔖`) and the `⏳` modifier on every closed track-state line; replace with `✅` (positive) or `❌` (negative).
- **Active states keep domain icons** (`🌙 / 💊 / 🤒 / 🧪 / 🔖`) — parallel cycles can run on the same contact and the icon distinguishes them at a glance.
- **Mode banners reduced to 1** (`🏁 NOT_JOINED` only). `🔴 REJECTED` DELETED — doctor-rejected contacts now render as a normal card with track buttons styled `danger` (popup `⚠️ Контакт получил отказ врача`); rejection is shown as Track B `❌ Не подошла врачу` line. `💉 IN_PROGRAM` DELETED — see §1.8. `🏁 NOT_JOINED` stays as a banner.
- **3-line layout for every blockquote case (12 total):**
  1. icon + verb-phrase ("Лечение", "Коки", "Не пришла на анализы", "Не пошла в программу", etc.)
  2. `«short»` (LLM-derived ≤25 chars, was ≤20 in S11–S13 — bumped because the dedicated line gives more horizontal budget; iPhone SE 1 stays safe)
  3. date
  - The LLM `full_*` accordion (`<blockquote expandable>`) follows untouched.
- **2-line layout for active cases without `«short»`** (waiting_period, coke_active, analyses_appointed, etc.): icon + verb-phrase / date. No LLM text → no middle line.
- **Date format (Variant C — relative + absolute in parentheses):**
  - `сегодня (DD месяц)` — special word for offset 0 (no `«через 0 дней»`)
  - `через N дней (DD месяц)` — future
  - `N дней назад (DD месяц)` — past
  - `просрочено N дней (срок DD месяц)` — overdue
  - Year suffix (` YYYY`) added only when `event.year != business_today().year`
  - Russian plurals via `_plural_ru` (день / дня / дней)
  - Uzbek branch via existing `format_day_month()` UZ path
- **Remove all hint lines** (`💡 / ⏰ / ⚠️ / 🔴 Осталось N дней` / `Срок прошёл N дней назад` / etc.) on every sub-card and main-card surface — the relative+absolute date in line 3 carries that information now. Sub-card hint helpers (`compute_hint`, `WAITING_HINTS_RU`/`UZ`, `COKE_HINTS_*`, `ANALYSES_*_HINTS_*`, `TREATMENT_HINTS_*`) become dead code.
- **D5 NOT_JOINED — no `Причина:` prefix.** Single unified format like the other 11; `«short»` self-explains.
- **Active states catalog (15 cases — 2-line layout, no `«short»`).** Track A: empty / waiting in time / задержка месячных (overdue) / coke active 1-20 / coke last day / coke overdue (с «подтверди») / coke success ✅. Track B: empty / appointment in time / appointment overdue (`?`) / retake appointment in time / retake appointment overdue (`?`) / submitted-waiting (any age) / retake-submitted-waiting (any age) / analyses ok ✅. **Submitted-waiting collapse**: 4 templates (in-time + overdue × normal/retake) → 2 templates; urgency lives only in the day-count number, not the verb-phrase. Period overdue uses clinical word «Задержка месячных» instead of «просрочено». Empty states stay 1-line. Full catalog with sample rendering in design-doc §1.8.
- **Mode 4 IN_PROGRAM banner — DELETED entirely.** Reason: after `joined_program` writes its event, contact's status flips to `in_program`, the list filter excludes it, and (sub-scope B) the `[📜 История]` button is gone — so there's no UI path to ever see the banner. After `[✅ Попала в программу]` the bot navigates to list directly. Touches: delete `MainCardTemplates.mode_in_program_banner`, delete the Mode 4 branch in `_build_mode_body`, rewrite `joined_handler.py` to navigate to list after action (popup-vs-silent decision parked as §1.8 open question — resolve during implementation). Likely drop `CardMode.IN_PROGRAM` enum value.
- **Mode 3 REJECTED banner — DELETED entirely (NEW in S14, decided 2026-05-03).** Reason: the banner duplicated Track B's `rejected_by_doctor` line — same icon (`❌`), same short, same date, same blockquote. Removing it lets the manager see the rejection in context with other track-states (period state, coke history, other) on a normal card. Track-action buttons (`[🌙]/[🧪]/[🔖]/[🎉]`) on a doctor-rejected card go 🔴 (`style="danger"`) with popup `⚠️ Контакт получил отказ врача`. `[↩️ В обзвон]` + `[🗑 В архив]` stay 🔵 — manager finalises via the standard preconfirm flows (S17); the «🔴 if any track active» rule does NOT apply to rejected contacts (a closed_negative state is not «active»). Touches: delete `MainCardTemplates.mode_rejected_banner`, delete the Mode 3 branch in `_build_mode_body`, add `popup_track_blocked_rejected` template, update `build_main_card_keyboard` to render the standard 8-button keyboard with track buttons styled `danger` when a doctor-rejected closed_negative state is present. Likely drop `CardMode.REJECTED` enum value.

   **Affected templates (~12 strings across 3 files):**
   - `period_templates.py` — 4 closed-state templates (period_closed_stopped / period_closed_cancelled / coke_closed_stopped / coke_closed_finished): drop `🌙` / `💊` / `⏳` prefix, switch to 3-line shape.
   - `analysis_templates.py` — `treatment_in_time` / `treatment_overdue` (active with short), `closed_analyses_no_show` / `closed_treatment_failed` / `rejected_by_doctor` (closed — now in B5 form `❌ Не подошла врачу`, no banner), and the rest of the active states (8 ANALYSIS_ACTIVE variants — drop hint, keep 2-line).
   - `track_c.py` — `mode_other_active_banner` (3-line for active with short).
   - `main_card.py` — `mode_not_joined_banner` (3-line); **delete `mode_rejected_banner` and `mode_in_program_banner` entirely**; add `popup_track_blocked_rejected`.

   Bilingual UZ branches updated symmetrically. Existing `_t(ru, uz)` tests (1 per template file) catch UZ leak.

   **New helper:** `format_relative_date(d, today)` in `render/relative_date.py` — returns `"сегодня (DD месяц)"` / `"через N дней (DD месяц)"` / `"N дней назад (DD месяц)"` / `"просрочено N дней (срок DD месяц)"` per `_lang_var`. Year suffix conditional. Existing `format_day_month()` (S13) reused for the absolute portion.

   **LLM contract change:** `short_*` cap 20 → 25 chars. **NEW rule for `full_*`:** 2+ independent actions / decisions / consultations → numbered list (one per line, sequential, each item self-contained with WHY inline; conditional clauses stay INSIDE their parent item). Single thought / event / one treatment with stages → plain prose, no numbering. System prompt grows by 6 new worked examples (3 multi-action, 3 prose) prepended to existing 13 — total 18, ~3500 tokens, cache-eligible. **Probe-validated 2026-05-02:** `scripts/probe_full_text_format_v2.py` ran 13 cases against `claude-sonnet-4-5` with the new prompt → 13/13 passed; multi-action cases produced numbered lists with correct semantic ordering, prose cases stayed prose. Kept as regression-check tool. Full rule + research grounding in design-doc §1.6.

**B. Remove per-card `[📜 История]` button + sub-card.**

- **Decision: Option A — accept invisibility for finalized contacts.** After `joined_program` / `not_joined_program` / `archived` the contact disappears from the active list (filter `status IN ('hot','warm')`); without История there is no UI path back. Source data remains in `candidate_events` + `contacts` / `contacts_trash` (audit-safe) but the bot UI no longer surfaces it. If a manager needs to look back, SQL/admin tools.
- `HistoryService` + `HistoryFetcher` Protocol + provider deleted (no other consumer once the sub-router is gone).

   **Files affected:**
   - `potential/features/potential_pipeline/handlers/history.py` — delete (entire sub-router).
   - `potential/features/potential_pipeline/render/main_card.py::build_main_card_keyboard` — remove `[📜 История]` button + the empty-state `style="danger"` red variant; bump button-count assertions.
   - `potential/features/potential_pipeline/services/history_service.py` — delete; `HistoryFetcher` Protocol drops too.
   - `potential/features/potential_pipeline/services/history_view.py::is_history_visible` — delete (only consumer was the keyboard's red-state predicate).
   - `potential/features/potential_pipeline/templates/main_card.py` — drop `btn_history` + `popup_history_empty` + `popup_session_expired` (history-specific).
   - `potential/providers/history_service.py` — delete.
   - `tests/potential/features/potential_pipeline/handlers/test_history_handler.py` — delete.
   - `tests/potential/features/potential_pipeline/render/test_main_card.py` — drop history-related assertions.
   - `register_all` — remove history sub-router include.
   - `models/enums.py::CardAction.HISTORY` — delete.
   - `.claude/rules/handlers.md` §11 — drop `HISTORY` action mention if any.

**Spec updates (MANDATORY per rule 1.1 after implementation):**
- `docs/potential/main-card.md` — closed-state icon table replaced with the 3-line layout + Variant C date table. Document Option A. Drop the `[📜 История]` button row.
- `docs/potential/list-history.md` (if exists) — drop per-card history sections.
- `docs/potential/architecture.md §17 / §20` — note removal.
- `docs/potential/llm-normalization.md` — bump `short_*` cap to 25 + reflect new prompt.

**Workflow:**
1. After this entry commits + design-doc commits, `/clear` for a new session.
2. New session: write implementation plan via `superpowers:writing-plans` per §3.1 + §2.1 / §2.2 skill review.
3. Implementation plan → `docs/plans/2026-05-02-phase-s14.md`.
4. Execute in main context (no subagents per §3.1).
5. Post-work cycle per §3.2.

**Persistent rules from S9 / S13** (still apply): bilingual UI via `_t`, every state in Redis, `state.set_state(None)` (not `clear`) on CANCEL paths, drift-locks for any new source-grep contract.

**Session 2026-05-03 part 2 — additional rules added to S14 §7.7 (FINAL):**

1. **REJECTED banner DELETED** — doctor-rejected card = normal card with `❌ <b>Анализы</b> {date}` track-line; track-action buttons 🔴 with popup `⚠️ Контакт получил отказ врача`; `[↩️ В обзвон]` + `[🗑 В архив]` 🔵.
2. **Action в track-line = название трека**, не глагол. `❌ <b>Анализы</b>` (не `Не подошла врачу`), `❌ <b>ДИФ</b>` (не `Не уколола`), `❌ <b>Финал</b>` (не `Не улетела`), `✅ <b>Анализы</b>` (не `сдала`), `✅ <b>ДИФ</b>` (не `уколола`). Глаголы запрещены — статус выражается через ИКОНКУ + «short» + дату. Sur+donor = одна Track B строка `✅ <b>Анализы</b> {date 2-го врача}`.
3. **Иконка отражает статус, не действие.** `❌` = terminal (не сделан / отказ — RESET для D). Domain icon (🌙/💊/🧪/🤒/🔖/💉/🎉) = active или rescheduled (живое). `✅` = success.
4. **Counter коков в header persists.** `🎯 <b>Сурмама</b> N/21 день` показывает ПОСЛЕДНИЙ цикл (даже после допила/прекращения). Резет на старте нового цикла. Заменяет правило "If no active coke: counter omitted" из §7.6.
5. **Track-line коков:** active → `💊 Коки {end_date}` (когда 21-й день); closed positive → `✅ Коки {stop_date}` (manager picked); closed negative → `❌ Коки {stop_date}` + «short» + blockquote. Counter только в header.
6. **Кнопка `[📅 Продлить]` в sub_coke (NEW)** — для случая «доктор назначил вторую пачку». Доступна только во время активных коков. Тап → DatePicker → новый цикл коков, counter резет `1/21`, event `coke_extended`. Layout sub_coke 5 кнопок: `[✅ Готова][❌ Прекратила] / [📅 Перенести][📅 Продлить] / [◀ Назад]`.
7. **Универсальный layout sub-card:** ряд 1 = positive/negative pair, ряд 2 = даты (Перенести / Продлить — если применимо), последний ряд = `[◀ Назад]`. `[📅 Продлить]` только в sub_coke + sub_treatment. Остальные sub-cards 4 кнопки (positive/negative/Перенести/Назад) или меньше.
8. **Track B остаётся 2-датный** (без промежуточной кнопки `[✅ Получила результаты]`). Стадии: `[✅ Сдала]` → DatePicker «когда ждём результат»; (sur+donor) `[✅ Подходит]` 1-й врач → DatePicker «когда 2-й врач».
9. **Track C = обычный трек (Mode 2 OTHER_ACTIVE DELETED).** `[🔖 Другое]` больше не захватывает всю карточку как баннер — показывается как track-line рядом с A/B/D в 8-button layout. Параллелен с A/B (никакой эксклюзивности). Active → `🔖 <b>Другое</b> {date}` + «short» + blockquote; closed positive → `✅ <b>Другое</b> {date}`; closed negative → `❌ <b>Другое</b> {date}` + «short» + blockquote. Удаляется `mode_other_active_banner` template + `CardMode.OTHER_ACTIVE` enum value.
10. **Track B substage icon transformation (NEW session 2026-05-04).** Кнопка + track-line меняют иконку и название по стадии: `[🧪 Анализы]` (appointment scheduled) → `[🥼 1-й врач]` (sdala, ждём вердикт) → `[🤒 Лечение]` (verdict_treatment) → `[🥼🥼 2-й врач]` (sur+donor 1-й OK, ждём 2-го). Closed states возвращаются к `❌`/`✅` + название стадии где закрытие случилось (`✅ 1-й врач 18 мая` / `❌ 2-й врач 22 мая`). Новый цикл повторного Track B возвращает кнопку к `[🧪 Анализы]`. В списке (S18) — те же иконки + labels по substage. Затрагивает: `compute_track_b`, `track_b_line.py`, `build_main_card_keyboard`, `analysis_templates.py`, S15 + S16 design'ы (donor использует `🥼🥼`).
11. **Все `[📅 Перенести]` = LLM compound flow (NEW session 2026-05-04).** Унификация 7 мест (период / анализы appointment / анализы result / лечение / другое / ДИФ / Финал / 2-й врач). Manager всегда вводит причину + дату. Никаких 2-button choice. Event-write: `action_extended` с новыми `short_*`/`full_*` + `new_date`.
12. **Все `[📅 Продлить]` = LLM compound flow (NEW session 2026-05-04).** Унификация 2 мест (коки новая пачка / лечение). **ОТМЕНЯЕТ S13 sub-scope C** (`TreatmentProlongChoice` 2-button screen) — удалить callback prefix `tpc` + SG + screen. Прямой вход в compound flow.
13. **Иконка переноса/продления в track-line НЕ добавляется (NEW session 2026-05-04).** Track-line показывает current state. История переносов в blockquote + «short». Статистика — SQL из `candidate_events`.
14. **Универсальный 3-строчный header на ВСЕХ sub-card / flow surfaces (NEW session 2026-05-04).** Replace 2-строчный header из S14 §6. Формат: `👩 Имя Фамилия` / `28 лет  📍 Ташкент` / `🎯 Сурмама [N/21]` (опциональный coke counter в строке 3 per Rule 4 — без слова «день», simplified session 2026-05-04 part 7). Применяется на: все sub-cards (sub_period/coke/treatment/other/analyses_*/dif/final/donor_verdict), text input («Введите текст…»), DatePicker («Выбери дату»), preconfirm screens (архив/обзвон), confirmation Yes/No. Main-card имеет полный блок (3-line header + физ. данные + телефон); sub-card / flow — ТОЛЬКО 3-line header без физ. данных. Why: manager уже знает контекст с main-card, экономим экран на action-area.
15. **Финализация ТОЛЬКО 3 путями (NEW session 2026-05-04).** Контакт выпадает из списка только при: (a) `[✅ Улетела]` → `status='in_program'`, (b) `[↩️ В обзвон]` (manager) → `callback`, (c) `[🗑 В архив]` (manager) → `archived`. Все остальные негативные события — остаются в воронке как 💤: отказ врача / лечение провалено / прекратила коки / отменили / **не уколола ДИФ / не улетела**. Это закрывает open S16 question по `dif_skipped` и меняет `not_flown` поведение (раньше план был `status='not_joined'` → теперь status НЕ меняется). `status='not_joined'` enum значение становится unused (можно убрать). Why: дать manager шанс re-engage после неудачи; финализация = явное manager-driven решение, не automatic side-effect.
16. **Track-line порядок на карточке: фиксированный A → B → C → D (NEW session 2026-05-04).** В main-card track-lines идут всегда в порядке Track A (месячные/коки) → Track B (анализы/1-й врач/лечение/2-й врач) → Track C (другое) → Track D (ДИФ/Финал) независимо от того какой трек определил группу в списке. Asymmetric vs list (S18 §3.7 — там priority-first). Why: card = detail view, предсказуемый порядок для быстрой навигации; list = триаж, главный трек первым.

**ИТОГ Mode banners — ВСЕ УДАЛЕНЫ:** Mode 2 OTHER_ACTIVE (Rule 9) + Mode 3 REJECTED (Rule 1) + Mode 4 IN_PROGRAM (S14) + Mode 5 NOT_JOINED (S14, заменён `❌ Финал` track-line через S16). Карточка ВСЕГДА Normal — единая структура: header + track-lines (A/B/C/D) + 8-button keyboard. `compute_card_mode` упрощается до constant Normal или удаляется.

Полная спецификация всех 16 правил с примерами карточек — `docs/plans/2026-05-02-phase-s14-design.md §7.7`.

#### Phase S13 (DONE — 2026-05-02): Main-card full-text rendering + compound-flow nav + 2-button Продлить + LLM error UX + legacy cleanup

**Design spec (authoritative — single source of truth):** `docs/plans/2026-05-01-phase-s13-design.md`. Brainstorm output (2026-05-01) supersedes the earlier 3-sub-scope draft of S13 (legacy cleanup / full-text / nav-fix). The design doc captures the full UX and motivation for every change; this entry is the high-level pointer.

**Six sub-scopes (A–F):**
- **A. Full-text rendering on main card + 7 sub-cards** — `«short_*»` (≤20 char) inside track-line + `<blockquote expandable>{full_*}</blockquote>` after the line. Native Telegram accordion, no manual line-wrap inside `full_*`. Applies uniformly to all 5 modes (Normal / Track C active / Mode 3 Не подходит / Mode 4 В программе / Mode 5 Не пошла) and to every sub-card whose state has LLM-derived text. ~6h TDD.
- **B. Compound-flow SAVE → main card** — three flows (`treatment_prolong`, `verdict_treatment`, `track_c_other_end_date`) render the main card after stage-2 SAVE. CANCEL stays on the source sub-card (Track C entry CANCEL → main per other-flow.md exception). ~1.5h.
- **C. `[📅 Продлить]` 2-button picker** — closes T10 from S12. After tap, show `[📅 Только дата]` / `[📝 Уточнить]` choice instead of forcing text input. `Только дата` = DatePicker only, no LLM, reuses previous event's `short_*`/`full_*`. `Уточнить` = full compound flow (text + date). ~2h.
- **D. LLM error 3-category UX** — render the source surface (sub-card or main card) with one of three banners on LLM failure: 🔴 `Сервис временно перегружен` (429-min/500/529/Connection/Timeout post-3-retries) / 🚫 `Ошибка системы, обратись к администратору` (401/403/404/429-day) / ⚠️ `Не удалось обработать текст, переформулируй` (`stop_reason="refusal"`/413/Pydantic ValidationError). Trainee text NOT persisted as draft — re-enter via the same flow. Remove FSM `waiting_manual` / `waiting_manual_confirm` states (4 → 2). All three categories logged to error-topic. ~3h.
- **E. Unified text-input prompt** — single `Введите текст...` (RU) / `Matnni kiriting...` (UZ) for all 9 LLM-flow operations. No per-operation personalization. Saves 18 translations. ~1h.
- **F. Legacy payload-key cleanup** — drop 8 redundant `reason_*` / `description_*` / `doctor_note_*` / `added_description_*` keys from event-write payload (6 service files, 12 handler files, ~30 reader sites). Drop `@deprecated` `NormalizedResult.reason_ru`/`reason_uz` properties. Drop `SaveContext.reason_*` fields. No graceful fallback chain — user confirmed no pre-S12 events exist. ~4h.

**Total estimated effort:** ~17.5h focused work + post-work cycle.

**Pre-mortem (PM-S13-N) and drift-locks:** see design-doc §9 (DL-S13-1 through DL-S13-4 source-grep tests).

**Workflow:**
1. `/clear` after this design commit (brainstorm + design context is noise for the implementation plan)
2. New session: read `.claude/rules/development-plan.md`, the design-doc, then `superpowers:writing-plans` per §3.1 (TDD steps + skill review per §2.1, §2.2)
3. Implementation plan goes to `docs/plans/2026-05-01-phase-s13.md` (no `-design` suffix)
4. Execute in main context (no subagents) per §3.1
5. Post-work cycle per §3.2

**Update specs and rules (MANDATORY — part of phase completion per rule 1.1):**
- `docs/potential/main-card.md` — already authoritative; mark Phase S13 expandable + `«short»` + 2-button Продлить applied at completion
- `docs/potential/llm-normalization.md` §16 — mark S13 cleanup applied; legacy keys gone
- `docs/potential/architecture.md` §14.4 / §22 — note bilingual payload keys are exactly `short_ru/short_uz/full_ru/full_uz`
- `.claude/rules/handlers.md` §37 + §38 — drop legacy `reason_*` mention; add compound-flow nav rule (SAVE → main, CANCEL → sub); add unified prompt rule
- `.claude/rules/templates.md` §11 — `«short»` quotes go in track-line, `full_*` goes in `<blockquote expandable>`; LLM error 3-category banners
- `CLAUDE.md` — append "S13 DONE" bullet
- This file — move S13 to DONE-list; bump done range to "S1a–S13 DONE"

**Out of scope (deferred to S14 or later):**
- Auto-delete trainee's text-input messages after SAVE
- `[📅 Перенести]` symmetric 2-button picker (date-only / clarify) for the 4 reschedule flows
- 🎯 СЕГОДНЯ banner / cycle-stage spine `📍 Анкета · 🌙 · 💊 · 🧪 · 💉 · 🏁` / days-in-stage badge (original S13 ambition)

**Persistent rules that survive S9 (still apply to any future phase):**

**State persistence rule (MANDATORY):** every piece of per-user / per-session state (FSM data, flow-in-progress data, session fields, caches with semantic meaning, locks, counters) lives in Redis. Zero in-memory module-level dicts or sets holding user data. Bot restart must NOT lose any in-progress trainee flow. aiogram FSM uses `RedisStorage`; custom state uses `Redis` Hash/String keys with explicit key schemas. Only truly transient process-local state is allowed in memory: `asyncio.Task` strong-reference sets (`_pending: set[Task]` with `add_done_callback(set.discard)`) and TTLCaches where the cache miss is acceptable post-restart (e.g. denied-user lookup cache).

**Bilingual UI rule (MANDATORY):** every UI-text the trainee sees — topic titles, message bodies, button labels, placeholders, popups, hints, auto-criteria suggestions — MUST go through `libs.i18n._t(ru, uz)`. The language is picked from `_lang_var` ContextVar (set by `LangMiddleware` from `event.from_user.language_code`, default `ru`). Hardcoded Russian strings in `potential/` are forbidden except: persisted values (event_type, reason_code, FilterCategory — stability rule PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enum values (City, BloodType) use the `_city_display()`/`_blood_type_display()` helpers in `libs/i18n.py`. Every templates file MUST have at least one test that asserts the UZ branch via `_lang_var.set("uz")`. See `docs/potential/architecture.md §0` for full details.
