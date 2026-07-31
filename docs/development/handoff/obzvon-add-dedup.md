# Hand-off — obzvon-add-dedup

**Backlog row:** `docs/development/backlog.md` → Backlog → call_bot → "obzvon-add-dedup".
**Design:** `docs/development/plans/2026-07-30-obzvon-add-dedup-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-30-obzvon-add-dedup-plan.md` (READ IN FULL — 22 tasks,
the Clarify log C-1…C-11 closes every ambiguity the design left).

## Checklist
- [x] Design · commit `62e56f66c`
- [x] Plan · commit `7c35711be`
- [x] Execute · commits `6a79ff2c5` … `20d2304ea` (26 on `master`: one per task + 2 plan amendments + the self-audit + the ledger + two owner-driven follow-ups)
- [x] Post-work · commits `20628ba47` (steps 1–5 fixes) + `9f5fe36db` (timezone.md registry row, own commit per the rules door) + `e2d957177` (step-6 reviewer-fan-out fixes)

## WHAT this phase is
The обзвон manual-add flow («➕ Добавить анкету») dead-ends on any number already in the base, so a
manager who meets a girl in person cannot put her into Потенциальные; when the check DOES let the
form through it creates a twin card, because the save endpoint never looks at the phone. Three
deliverables: (1) duplicate-proof adoption of an existing card, (2) the screen decides by the
girl's real STATE instead of the stale `assigned_to` stamp, (3) Georgia (+995) becomes a supported
country in the manual flow. Phone cap rises 5 → 10 along the way.

**This phase ships to PRODUCTION ahead of the big-bang merge.** That is a hard constraint on HOW it
is delivered — see `## PORT TO main` below. It is not optional and not negotiable by a later stage.

## LOCKED decisions
All from the owner, in chat, 2026-07-30. Do NOT re-litigate; do NOT re-ask at Design.

1. **Adoption, not refusal.** A number already in the base must be addable to Потенциальные by the
   manager in front of the girl. The existing card is REUSED (updated), never duplicated.
2. **The screen branches on the girl's LIVE state, and reuses today's strings wherever one fits.**
   Six branches, in evaluation order — the first match wins:
   1. **A call is in progress on THIS girl** (per-contact Redis state: `started_at` set, no
      `result`) → refuse, do not touch her. NEW text, owner-approved:
      «📞 Ей сейчас звонит {имя} — попробуй через пару минут» /
      «📞 Unga hozir {имя} qo'ng'iroq qilyapti — bir necha daqiqadan keyin urinib ko'ring».
      Buttons: `[◀ Отмена]` only.
   2. **She is ACTIVE in the adding manager's own Потенциальные** → existing string
      «✅ Она уже в твоём списке», `[◀ Отмена]` only.
   3. **She is ACTIVE in ANOTHER manager's Потенциальные** → existing string
      «⚠️ Закреплён за {имя}», `[◀ Отмена]` only. Pulling a girl out of another manager's
      Потенциальные is the transfer flow and is OUT of this phase.
   4. **She has any HISTORY** (archived out of Потенциальные, or a trash row, or an обзвон
      «👎 Не интересно» / «👨 Мужчина») → the HISTORY BLOCK (item 11) + `[◀ Отмена]`
      `[➕ Создать анкету]`.
   5. **She sits in somebody's обзвон list** — called or not, disposition set or not, and with no
      history worth showing → today's «✅ Номер свободен» + `[◀ Отмена]` `[➕ Создать анкету]`.
      **The screen deliberately says nothing about the other manager.** Owner ruling, verbatim:
      «если ещё не звонили тогда надо номер свободен, зачем другой текст, она подумает какая-то
      фигня и не добавит». The take-and-replace of item 3–4 happens silently, on save.
   6. **Nothing found at all** → «✅ Номер свободен» + the same two buttons.
3. **The previous holder is told nothing.** No toast, no message. His list is simply re-rendered.
   If he is standing on her card at that moment, re-render him to the list. Same when no
   replacement card was available — the list is one card shorter and that is fine.
4. **Replacement card.** When a girl is taken out of somebody's list, pull him one fresh card
   through the ordinary batch machinery and append it to his list. Batch exhausted → leave the
   list shorter; never fail, never block the manager who is adopting.
5. **The duplicate guard moves INTO the save.** One transaction: digit-keyed lookup of every
   entered number → `FOR UPDATE` on the found card → update it (form data + `hot` +
   `manually_added` + `assigned_to` = the manager who filled the form + the pipeline event), or
   INSERT when nothing was found. The pre-form check stays as UX, but it is no longer the guard.
6. **Phones are MERGED, never replaced.** Existing numbers of an adopted card are kept; entered
   numbers are added. Exactly one ⭐ survives (the one the manager marked). Owner verbatim:
   «должны все сохраниться».
7. **Phone cap 5 → 10.** Four places (see GOTCHAS). Needs a migration; naming rule in
   `## PORT TO main`.
8. **Entered numbers pointing at TWO different existing cards** → refuse the save, `logger.error`
   with both contact ids so it reaches the error topic, and tell the manager:
   «⚠️ Номера ведут на две разные анкеты. Передал разработчику — он разберётся» /
   «⚠️ Raqamlar ikki xil anketaga olib boradi. Dasturchiga yubordim — u hal qiladi».
   Automatic merging of two people is forbidden — it destroys data.
9. **Georgia (+995) is supported** in the manual flow. Five places, including a NEW flag asset.
10. **A TRASHED number gets a NEW card — the trashed row is never restored.** Owner-approved
    2026-07-30 on the precedent already in the codebase: `libs/ad_intake/service.py:143-157` does
    exactly this (a fresh signal on a trashed number creates a new card and logs
    `ad_lead_trash_resurfaced`; it does not resurrect). Ours logs `manual_add_trash_resurfaced`
    with the trashed contact id. Rationale: no restore machinery exists, the old journal survives
    on the trash row (migration `005` dropped the CASCADE and keeps the same id), and the two
    surfaces then behave identically. The girl's history is still SHOWN — item 11.
    **Rule of thumb for the whole phase: a LIVE card is adopted, a TRASHED card is not — a new
    card is created beside it.**
11. **The HISTORY BLOCK — what the manager sees when the number has a past.** Header
    «♻️ История», then one entry per event, oldest first, ALL of it inside one accordion.
    **What goes IN — and nothing else:**
    - every ARCHIVE out of Потенциальные (`contact_archived`);
    - from обзвон, only the two dispositions where somebody actually spoke to her:
      «👎 Не интересно» and «👨 Мужчина».
    **What stays OUT** (owner ruling — these tell the manager nothing): returns to the обзвон
    queue (`contact_returned_to_queue` — 108 of them on production vs 9 archives, they would bury
    the screen), and every not-reached disposition: «📵 Не дозвонилась», «☎️ Занято»,
    «📴 Абонент выключен», «⏳ Абонент недоступен», «🔒 Номер заблокирован»,
    «🚫 Номер не существует», «❌ Неправильно набранный номер», «🔁 Не поговорили»,
    «🔇 Ничего не слышно». Owner verbatim: «занято это не архив, только случаи когда дозвонилась».
    **Shape — ONE accordion holds the WHOLE history** (owner 2026-07-30, superseding the earlier
    per-line accordions): outside the block there is nothing but the header; every entry, reason
    texts included, lives inside a single `<blockquote expandable>`. There is no nesting — an
    archive reason is plain text on its own lines inside that one block.
    - header, on its own line above the block: **«♻️ История»** — no count. The owner rejected
      «Что было раньше» and rejected the number («без цифр»); Telegram's collapsed preview already
      shows the first lines, so the volume is visible without one;
    - **dates are bold**, they are the eye's anchor: `19 июня 2026 — 👎 Не интересно`;
    - an archive by CRITERION (👴 Возраст / ✂️ Кесарево / 👶 Без детей) is one line:
      `20 июня 2026 — 🗑 Архив: возраст`;
    - an archive with a TEXT reason continues on the same entry, the text following the date line;
    - a blank line separates entries so long reasons do not run together.
      ```
      ♻️ История
      ▏19 июня 2026 — 👎 Не интересно
      ▏
      ▏28 июля 2026 — 🗑 Архив: у пациентки очень выраженный
      ▏аденомиоз матки — по видеозаписи УЗИ (выполненного
      ▏некачественно) брать её в программу нельзя.   ⌄ ещё
      ```
    **Never hand-build the HTML — the converter already exists and is mandatory here.**
    `libs/telegram/markdown_html.py::md_to_telegram_html` is the ONLY sanctioned way to turn a
    stored reason into Telegram HTML. It escapes the whole string FIRST and only then emits its
    own `<b>` / `<i>` / `<code>` tags, so a reason written by a doctor, a manager or the brain can
    never break the message with a stray `<` or an unbalanced tag — the "can't parse entities"
    class of production failure is impossible by construction. Subset it renders: `**bold**` ·
    `*italic*` · `` `code` `` · `#`-headings (→ bold) · `[label](url)` restricted to `https://` and
    `tg://user?id=`, every other scheme staying literal text as an injection guard. It does NOT do
    `_underscore_` or `~~strike~~`. Every one of the 9 production archive reasons already carries
    `**bold**` around its medical terms, so this is not a hypothetical.
    `apps/potential/features/potential_pipeline/render/full_text_block.py::format_full_text_block`
    is the closest existing wrapper — it picks `full_ru` / `full_uz` by the reader's language and
    calls the converter — but it wraps ONE text per block, so the whole-history variant either
    extends it or reuses `md_to_telegram_html` directly per entry while emitting a single
    `<blockquote expandable>` around them all. `parse_mode="HTML"` is mandatory on that render
    (`templates.md` §13).
    Production evidence the texts are human sentences and not codes — all 9 archive events carry a
    written `full_ru` + `full_uz` (e.g. «Пока не хочет участвовать в программе — муж не дал
    разрешения.»), and `criteria_matched` is empty in every one of them, i.e. the three criterion
    buttons have never been pressed in production.
12. **Dates carry the YEAR, always** (owner 2026-07-30: «и давай год ставить»): `28 июля 2026`.
    No «г.», no dot after the year. Business time is Tashkent, like every manager-facing date
    (`.claude/rules/timezone.md`). **The month name follows the reader's language** — an Uzbek
    trainee reads `28 iyul 2026`. Month names come from an EXISTING bilingual source; do not
    author a second one. (Design superseded the original `calendar.py::_MONTHS` pointer with the
    better existing home: `libs/core/date_format.py` — the purpose-built bilingual date RENDERER
    with the same month tables — extended with an always-year variant. Design §2.5/§4.6.)
13. **EVERY string on this screen is bilingual RU/UZ — owner 2026-07-30, no exceptions.** The
    project rule (`.claude/rules/templates.md` §11) already demands `_t(ru, uz)` plus a test that
    asserts the UZ branch; this item exists because the screen is assembled from four different
    sources and each one has to be checked:
    - **fixed labels** — new pairs to author: «♻️ История» / «♻️ Tarix» ·
      «🗑 Архив» / «🗑 Arxiv» · «🗑 Архив: возраст» / «🗑 Arxiv: yosh» ·
      «🗑 Архив: кесаревы» / «🗑 Arxiv: kesarcha» · «🗑 Архив: нет детей» / «🗑 Arxiv: bolalar
      yo'q». Drafts only — Design finalises the Uzbek with the same care as any manager-facing
      text.
    - **disposition labels** («👎 Не интересно», «👨 Мужчина») — already bilingual in
      `apps/call_bot/features/trainee/templates/disposition.py`; REUSE them, never retype the
      Russian.
    - **the archive reason text** — already stored bilingual on the event (`full_ru` + `full_uz`,
      confirmed on all 9 production rows) and `format_full_text_block` picks the right one by
      `_lang_var` with a cross-language fallback. Nothing to author.
    - **the date** — see item 12.
    The history block is the strictest case of this rule and the owner said so explicitly
    («история может быть на узбекском полностью, всё»): for an Uzbek trainee the header, the month
    name, the disposition label and the reason text switch TOGETHER. A block that is half Russian
    is a defect, not a rough edge — the UZ mockup in the SCREEN section is the acceptance shape.
15. **Drop all FOUR "one decision per girl" unique indexes** (owner 2026-07-30: «снимаем»). They
    live in `db/migrations/potential/001_init.sql:37-52`, created in one block, one per event type:
    `contact_joined_program` · `contact_archived` · `contact_not_joined_program` ·
    `contact_returned_to_queue`. They encode "a girl finalises once in her life", which reality
    contradicts — she enters Потенциальные, falls through, is returned to обзвон, is called again,
    enters again. A NEW migration drops them. Their real job — stopping a double-tap from writing
    the same event twice — moves into the service as a domain check: **refuse only when a return
    already happened AFTER the girl's LAST `added_to_pipeline`**. That distinguishes a stale-button
    double-tap from a legitimate second lap; a unique index cannot.
16. **The «↩️ В обзвон» failure path behaves exactly like «🗑 Архив»** (owner-approved
    2026-07-30, with the Telegram mockups drawn in chat). Today they diverge:
    - archive on failure (`archive_flow.py:895-924`) → re-fetches the card, re-renders it, keeps
      the confirmation screens, and `logger.exception` reaches the error topic. Correct;
    - return on the lock trip (`callback_service.py:120-133` → `return_flow.py:786-791`) →
      `logger.info` only, then falls THROUGH to the success path: success toast, screens deleted,
      girl dropped from the Redis batches, list re-posted. The girl never moved — the whole screen
      lies, not just the text.
    Done means: on any failure the return keeps the card on screen and re-renders it, does NOT
    navigate to the list, does NOT delete the confirmation screens, and pages the error topic.
17. **A self-dismissing toast replaces the modal alert — on BOTH buttons** (owner 2026-07-30:
    «для обзвона и архива!»). Today the archive failure uses `show_alert=True`, a modal the
    manager must close by hand. Both failure surfaces become `show_alert=False` — which is also
    what `.claude/rules/middleware.md` §5 already mandates for a denied callback.
18. **A mid-flight abort pages the error topic too.** If the network dies AFTER the DB commit, the
    girl is returned in the database but never removed from the Redis batches and the list is never
    re-posted — the manager keeps seeing a ghost until he re-opens the list. That path must reach
    the error topic like every other prod-reachable failure.
20. **Ten phones is the ceiling and nothing fails at it** (owner 2026-07-30: «оставить 10 и не
    трогать»). When merging the entered numbers into an existing card would push the total past
    ten, the surplus is simply not added — no refusal, no error, no message. The card keeps ten.
21. **Trash reasons stay TWO separate enums that are combined where a check needs both** (owner
    2026-07-30: «в коде есть два класса енумов, потом они объединяются»). Origin is the reason
    they differ: the first set is what a trainee presses in обзвон, the second is what the system
    writes when a girl leaves Потенциальные. Concretely:
    - `TrashReason` (`apps/call_bot/models/enums.py:75`) is UNCHANGED — five values, and
      `dead_number` STAYS (it has zero production rows but the trash-block renderer still maps it,
      guarded by `tests/apps/call_bot/features/trainee/test_render_card_trash.py`);
    - a second enum is added for the pipeline side, holding `archived_by_manager` (9 production
      rows, written by `apps/potential/services/archive_service.py:120` and never declared until
      now);
    - wherever "is this a valid trash reason" is asked, the union of the two is used.
    - `duplicate` is NOT declared: Job A deletes all 12 rows that carry it, so after the job the
      value has no rows and no future writer.
    The trash column itself is untouched — one text column, no migration, no second column: the
    word already tells you which side wrote it.
22. **Delivery:** the dev cycle runs on `master`; production gets ONE port commit on `main`. The
    conveyor work on `master` must NOT reach production. See the next section.
23. **`in_program` girl → truthful refusal** (owner 2026-07-31, closing the one gap the six
    branches left): the screen shows a NEW pair «✅ Она уже в программе» / «✅ U allaqachon
    dasturda», `[◀ Отмена]` only, evaluated right after the two Потенциальные branches; the save
    re-refuses in-transaction. Without it the save would adopt her back to `hot` and silently
    pull her OUT of the program (the 24241 live case). Design §4.4 branch 4 + §4.7d.

## SCREEN — the exact surface, owner-approved 2026-07-30
Every mockup below is drawn from REAL production rows, so the shapes are not hypothetical.

**Nothing found, or she is merely sitting in somebody's обзвон list** — the ordinary screen:
```
✅ Номер свободен
[◀ Отмена]  [➕ Создать анкету]
```

**A call is running on her right now:**
```
📞 Ей сейчас звонит Nigora — попробуй через пару минут
[◀ Отмена]
```

**She has a past — COLLAPSED**, which is how the manager first sees it (contact 24067's real
archive text, 2026-07-28). Only the header sits outside the block; Telegram shows the first lines
and offers «ещё»:
```
♻️ История
▏19 июня 2026 — 👎 Не интересно
▏
▏28 июля 2026 — 🗑 Архив: у пациентки очень выраженный
▏аденомиоз матки — по видеозаписи УЗИ (выполненного
▏некачественно) брать её в программу нельзя.   ⌄ ещё

[◀ Отмена]  [➕ Создать анкету]
```

**The same block EXPANDED** — dates bold, entries separated by a blank line, bold terms rendered
by `md_to_telegram_html` («**аденомиоз матки**», «**гипотиреоз**», «**трансаминазы**»,
«**коагулограмме**»):
```
♻️ История
▏19 июня 2026 — 👎 Не интересно
▏
▏28 июля 2026 — 🗑 Архив: у пациентки очень выраженный
▏аденомиоз матки — по видеозаписи УЗИ (выполненного
▏некачественно) брать её в программу нельзя.
▏
▏Также отягощают анамнез гипотиреоз, повышенные
▏трансаминазы и изменения в коагулограмме.
```

**The SAME block for an Uzbek trainee — every part of it, not just the labels** (owner
2026-07-30: «история может быть на узбекском полностью, всё»). Header, month name, disposition
label and the reason text all switch together; the «ещё» affordance is Telegram's own UI and is
localised by the client, not by us. Real `full_uz` of the same production event:
```
♻️ Tarix
▏19 iyun 2026 — 👎 Qiziq emas
▏
▏28 iyul 2026 — 🗑 Arxiv: Bemorda juda aniq ifodalangan
▏bachadon adenomiozi — UZI videoyozuvi (sifatsiz
▏bajarilgan) bo'yicha uni dasturga olib bo'lmaydi.  ⌄
```
Sources, none of them invented: month names from `libs/telegram/calendar.py::_MONTHS["uz"]`
(`iyun`, `iyul`, …); disposition labels from
`apps/call_bot/features/trainee/templates/disposition.py` («👎 Qiziq emas», «👨 Erkak»); the reason
from the event's own `full_uz`, which every one of the 9 production archives carries.

**A short archive reason needs no special case** — it is simply a short entry inside the same
block (contact 3966, 2026-07-17): `17 июля 2026 — 🗑 Архив: Пока не хочет участвовать в программе.`

**An archive by criterion is a one-line entry:**
```
20 июня 2026 — 🗑 Архив: возраст
20 июня 2026 — 🗑 Архив: кесаревы
20 июня 2026 — 🗑 Архив: нет детей
```

## PRODUCTION DATA OPERATIONS — two jobs, owner-ordered 2026-07-30, NOTHING executed yet
The owner kept these deliberately separate: «я хочу чёткое разделение — дубли и те что в архив
попали с потенциальных». Both run only after LOCKED §15 ships (the lock drop), and each one is
shown to him command-by-command before it executes. This session touched production only with
read queries and one `BEGIN … ROLLBACK` rehearsal.

### Job A — the duplicate twins (12 cards)
Yesterday's hand-cleanup moved 12 twins to trash with `trash_reason='duplicate'`, but their
journals stayed on the trashed ids. Three of them carry events; the live twin of each is a poorer
card:

| trashed | girl | events | live twin | its events |
|---|---|---|---|---|
| 8394 | Бурханова Шахноза | 9 | 24249 (hot) | 2 |
| 24177 | Дилдора | 4 | 3679 (warm) | 6 |
| 24209 | Жураева Мухаббат | 4 | 24142 (hot) | 4 |

Steps: (1) re-point those **17 events** at the live contact id — they sort by `created_at`, so the
timeline reassembles itself; (2) delete all 12 trash rows. **Phone safety verified** — all 13
phones of the 12 twins already exist on live cards, so nothing is lost by deleting them.
The rehearsal proved pairs 1 and 3 move cleanly and pair 2 (Дилдора) trips
`idx_unique_contact_returned_to_queue` — hence the ordering.

### Job B — the three girls the owner pulled back out of the archive
Owner picked them off the list of all 9 archive decisions; every doctor-driven archive he left
alone, so all three are non-medical:

| contact | girl | phone | archived | the reason recorded then |
|---|---|---|---|---|
| 2233 | Davlatova Sarvinoz | +998975452770 | 2026-06-08 | «Пока не хочет участвовать в программе — муж не дал разрешения» |
| 3966 | Чарос | +998947679795 | 2026-07-17 | «Пока не хочет участвовать в программе» |
| 24045 | Alimova Mohichehra | +998502102477 | 2026-06-22 | «У девушки пока нет средств на лечение, поэтому временно не может лечиться — возвращается в очередь обзвона. После того как найдутся средства и гинеколог проведёт лечение, она сможет продолжить участие в программе» |

The third one is the case where the recorded text SAYS «возвращается в очередь обзвона» and the
manager pressed 🗑 Архив instead of ↩️ В обзвон — the archive contradicted its own reason, and she
has been unreachable since.
Per girl: (1) remove the `contact_archived` event — his ruling, «в истории не должно быть архива»,
and it is also what keeps her out of the обзвон queue; (2) write a `contact_returned_to_queue`
event **carrying the SAME reason text that the archive carried** — his ruling, «текст причины уже
в архиве», so no new wording is invented; (3) move the card out of `contacts_trash` back into
`contacts` so she reaches the calling queue. Step 2 needs LOCKED §15 first: all three already own
a return event.

### Evidence gathered 2026-07-30 — do not re-derive it
- 108 return-to-queue events exist; **every girl has exactly one** — the index allows no more.
- The prod container log, ~960 000 lines covering 2026-06-19 → 2026-07-30, contains **zero**
  `contact_returned_to_queue_already_returned` lines: no manager has hit the wall yet.
- The first girl who will is **Zamira, contact 3446, hot** — she entered Потенциальные on 3 April,
  again on 2 June (returned that same day), and a third time on 27 July. A rollback-tested INSERT
  of a second return event for her was refused by the index.
- Only two girls have ever re-entered the pipeline after a return: 3966 (since archived) and 3446.
- `deleteMessages` is already covered by `TelegramTransientRetryMiddleware`
  (`libs/telegram/transient_retry.py`), so the "stale button survives a network blip" window is
  narrow; the suppressed errors are only `TelegramBadRequest` / `TelegramNotFound`, i.e. the cases
  where there is nothing left to delete.
- A fast double-tap is already covered twice: `ThrottleMiddleware` holds the key for the duration
  of the handler (1 s TTL as a crash net) and `events_isolation` serialises the second press.

## PORT TO `main` — the delivery protocol (READ THIS EVERY STAGE)
Written out in full because every stage is a fresh session and this is the part that gets
forgotten. Verified end-to-end on 2026-07-30 by a throwaway rehearsal (two temporary worktrees, a
synthetic patch through the whole pipeline, everything deleted afterwards).

### Why it exists
Production runs branch `main`, tip `6478d6c4c` (2026-06-19). `master` is **1940 commits ahead** and
carries the UNFINISHED medtrack conveyor. The owner will not ship the conveyor. Therefore, for this
phase: **`git merge master` into `main` is FORBIDDEN.** So is `git push origin master` and
`git push origin master:main`.

### Where the cycle runs
Design, Plan, Execute and Post-work run on `master` ONLY. Reasons, all measured 2026-07-30:
- `docs/development/` **does not exist on `main`** — the design, the plan and this hand-off have no
  home there and would pollute the production tree and collide at the big-bang merge.
- `.claude/` on `main` is **89 files / ~4900 lines behind** — a session opened inside a
  `main` worktree would obey rules, skills and hooks frozen on 2026-06-19.
- `main`'s test tree is the pre-`apps/` layout with its own conftest.

### The port commit — exact recipe
After Post-work is green on `master`:

1. `git worktree add --detach <path> origin/main` — a throwaway checkout of the production tip.
2. On `master`: `git format-patch <work-sha> --stdout > /tmp/p.patch` (several `-N` commits are
   fine; the port may be squashed into one commit).
3. Rewrite paths AND module names. The full map, verified file-by-file on 2026-07-30:

   | on `master` | on `main` |
   |---|---|
   | `apps/call_bot/**` | `call_bot/**` |
   | module `apps.call_bot.*` | module `call_bot.*` |
   | `libs/core/phone.py` | `libs/common/phone.py` |
   | module `libs.core.phone` | module `libs.common.phone` |
   | module `libs.core.config` | module `libs.config` |
   | module `libs.telegram.schedule_delete` | module `libs.common.schedule_delete` |
   | `webapp/**` | identical — no rewrite (the trees are byte-equal, re-verified 2026-07-30) |
   | `db/**` | same PATH on both branches — no rewrite (the migration SETS differ, the paths do not) |

   A plain `sed` over the patch text covers both the `diff --git` paths and the `import` lines.
   Check the patch for any OTHER `apps.`/`libs.` module that the change introduced — the map above
   is only what today's files need.
4. `git apply --check <rewritten patch>` in the production worktree. **This is the gate.** Clean →
   the two trees really are identical in the touched regions. Any rejection means a file diverged
   beyond imports: STOP, diff that file by hand, do not force it.
5. `git apply`, then commit. One commit, message says it is the production port of `<master-sha>`.
6. Prove it, and paste BOTH outputs to the owner verbatim — never a summary:
   - `git log origin/main..HEAD --oneline` → **exactly one line**.
   - `git diff origin/main..HEAD --stat` → **only the intended files**. Anything from
     `apps/potential`, `apps/lab`, `apps/doctor`, `ai/`, `docs/` means a leak: stop.
   - `git merge-base --is-ancestor origin/main HEAD` → true (the push is a fast-forward).
   - `git merge-base --is-ancestor master HEAD` → **must be FALSE** (no master commit crept in).
7. Only after the owner says so: `git push origin HEAD:main`. CI/CD builds and deploys from `main`
   by itself. `.claude/hooks/block-git-push.sh` blocks every push including `--dry-run` — that is
   intended, it is the belt that makes step 7 impossible to do by accident.
8. Rollback, if prod misbehaves: `git revert` of that single commit + push. Nothing else moves.

### Running `main`'s tests in the port worktree
The old suite is alive and must stay green. One-time setup of the throwaway worktree:
- `cp /root/clinic-bot/.env.test <worktree>/`
- run pytest with `PYTHONPATH=.` and the repo venv (`/root/clinic-bot/.venv/bin/pytest`) — the
  editable install points at `master`'s layout, so without `PYTHONPATH` the old conftest cannot
  import `call_bot`.
- the old conftest wants a plain database `bots_test` on the dev test container:
  `docker exec dev-pg-test-1 psql -U test -d postgres -c "CREATE DATABASE bots_test"` (created
  2026-07-30; the container is tmpfs-backed, so it disappears on container restart), then apply
  `main`'s migrations into it once via `db.migrate.run_migrations`.
- **Baseline measured 2026-07-30 on the pristine production tip: `5058 passed, 1 xfailed,
  3 failed`.** The three failures are `tests/potential/test_normalizer_prompt_no_confirm_line.py`
  and are NOT caused by any port — they read `<repo>/potential-normalizer/`, a directory that was
  never tracked in git on `main`, so it is absent from a fresh worktree. To make them green, copy
  `ai/surfaces/potential-normalizer/` from `master` to `<worktree>/potential-normalizer/`. Do not
  "fix" them.

### The migration file
- Name it so it collides with NOTHING: `master` already occupies `017` and `019`–`023` in the
  `call_bot` namespace (`018` is a historical gap — do NOT fill it, a future master migration may),
  production has applied up to `016`. Use **`024_phone_limit_10.sql`**.
- The file must exist on BOTH branches at the same path (`db/migrations/call_bot/`) with
  **byte-identical content**. `applied_migrations` is keyed by (namespace, filename): a same-named
  file with different content would never re-run on production and the schemas would silently
  diverge. At the big-bang merge production already has it applied and the runner skips it.
- Production's DB is at `016_assign_batch_excludes_fresh_ads.sql` (call_bot) and
  `002_program_type_donor.sql` (potential), measured 2026-07-30.
- Never edit an applied migration; a rollback is a NEW migration.

### The rule that this protocol contradicts
`.claude/rules/process.md` → «Git workflow» states deploy = `git merge master` → push and forbids
direct commits to `main`. It assumes production is always a subset of `master`, which stopped being
true 1940 commits ago. The owner authorised this port explicitly in chat on 2026-07-30. A rules
amendment (a PORT-commit clause) is queued for the Saturday selfheal run; do not amend it inside
this phase.

## SCOPE of next step
**T21 — the `main` port (OWNER-GATED; every command shown to the owner first), then T22 — the
two production data jobs.** Post-work is DONE and green; the quality gate is closed.

- **The phase diff for the port now ends at `e2d957177`** (Post-work added three commits on
  top of Execute's `20d2304ea`). The port patch must be cut from
  `35b660b8c..e2d957177` and then SCOPED per `## PORT TO main` — only `apps/call_bot/**`,
  `libs/core/phone.py`, `webapp/**`, `db/**` port; every `apps/potential/**`, `ai/**`,
  `docs/**`, `tests/**` and `.claude/**` hunk is dropped.
- **Port ruling — OWNER DECIDED 2026-07-31 in chat («можно сразу сделать при переносе»):**
  the batch_cleanup redis-exception fix RIDES the port. Post-work fixed a real bug in
  `libs/repositories/batch_cleanup.py` (`e2d957177`): the except caught the BUILTIN
  `ConnectionError`/`TimeoutError` while redis-py raises its OWN `RedisError` subclasses, so a
  real Redis outage propagated through the «never propagates» contract. That module does not
  port as a file (потенциальные-side, promoted to libs by T13), but `main`'s copy at
  `potential/services/batch_cleanup.py` carries the SAME bug in production — T21 applies the
  same one-line change (import `RedisError`, catch `(RedisError, OSError)`) to `main`'s copy
  INSIDE the single port commit (the protocol's «exactly one commit» proof stays intact) and
  names it in the commit message. Do not re-ask.
- The phase is NOT deployed. `main` is untouched.

**Green state at the end of Post-work (proof, not claim):**
- `uv run pytest tests/` → **8568 passed, 7 skipped, 1 xfailed** (8553 at end of Execute; +15
  net new tests: 2 property files, 6 mutant-killers, lock pins, regression tests).
- `node --test "webapp/tests/*.test.js"` → **329 pass, 0 fail**.
- `uv run ruff check` + `uv run mypy` on all 87 changed files → clean.
- `tooling/dry/check.sh` → **EXIT 0**: 40 jscpd pairs, **0 new, 1 healed** (the shared
  post-commit tail extraction removed a pre-existing near-twin), symbols ratchet 0 new
  undocumented, zero new `# noqa`.
- `gitleaks` over all phase commits → no leaks; `pip-audit` → no known CVEs.

## READ-FIRST
0. `## PORT TO main` below — the delivery contract for T21, unchanged and still owner-gated —
   plus the three Post-work commits (`20628ba47` · `9f5fe36db` · `e2d957177`), whose bodies list
   every fix the port patch now carries on top of Execute's tasks.
0a. `git log --oneline 35b660b8c..HEAD` — the full phase history. Every commit body states its
   RED proof and the owner ruling it implements. The load-bearing Execute commit is `97484f9b1`
   (T15, the save became the guard).
1. `docs/development/ledger.md` — the Execute step ledger (7 steps, each with its look-back and
   its evidence). It records the two plan amendments and every Execute-time finding.
2. `docs/development/plans/2026-07-30-obzvon-add-dedup-plan.md` — the instruction set that was
   executed, now carrying both amendments (T2+T3 land as ONE commit; the criterion codes).
3. `docs/system/apps/call/add-contact.md` + `contact-phones.md` — the specs, synced to the
   shipped code at T20. If a reviewer disagrees with a spec line, the CODE is the truth and the
   spec is the defect.
4. `tests/apps/call_bot/services/test_phone_guard_invariant.py` — THE guard test. It drives all
   three writers of `contact_phones` and asserts no digit key lives on two live contacts.
5. `## PORT TO main` below — unchanged, still the delivery contract, still owner-gated.

## GOTCHAS
- **There are THREE writers of `contact_phones`, not one.** Found on a second sweep 2026-07-30,
  after the first pass had named only the create endpoint:
  1. `contact_form_service.create_contact` (`POST /api/webapp/contact`) — line 201, no phone check;
  2. **`contact_form_service.update_form` (`PUT /api/webapp/form/{contact_id}`) — line 158, ALSO
     no phone-ownership check.** It validates format and that the caller owns the card
     (`contact.assigned_to != telegram_id` → `AccessDeniedError`, line 134) and nothing else. A
     manager editing his own girl can type a number that belongs to ANOTHER live card, and the
     result is two live cards sharing one number — the same defect as a twin, without creating a
     card. The guard test («no phone on more than one live contact») goes red on it, so this path
     MUST be in scope or the phase cannot go green.
  3. `libs/ad_intake/repo.py:161` — the ad / WhatsApp intake.
- **Merge semantics differ per path, do not unify them blindly.** ADOPT (an existing card taken
  through the add flow) merges phones — LOCKED §6, nothing may be lost. EDIT (`update_form`)
  legitimately REPLACES: the form is prefilled with the current numbers and the manager may be
  deleting a wrong one on purpose. Applying merge semantics to the edit path would make deletion
  impossible.
- **`has_uz_phone` must be recomputed from the MERGED set.** `normalize_phones` returns it from the
  phones it was handed (`contact_form_service.py:138,183`), which is correct where the list is
  replaced wholesale. On the adopt path the entered numbers are only part of the final set — a
  girl who keeps an Uzbek number in the base but is adopted with a Georgian one must not lose
  `has_uz_phone=true`, or she silently drops out of обзвон eligibility.
- **The correct lookup ALREADY EXISTS — reuse it, do not invent one.**
  `libs/ad_intake/repo.py::find_live_contact_by_phone_on_conn` finds a live card by phone with NO
  join to `managers`, which is exactly the shape the обзвон check is missing; its sibling
  `find_trashed_contact_by_phone_on_conn` answers the same question for the trash. The обзвон
  manual-add path re-implemented a narrower reader and got it wrong. Check the `dry` catalog before
  writing a third one.
- **The number may belong to a TRASHED card, and today nothing says what to do.** The intake path
  has a dedicated trash lookup; the manual-add flow has no rule at all. Design must decide:
  restore the trashed card, create a fresh one, or refuse and page the owner. Whatever it decides,
  the digit-keyed lookup must be explicit about searching LIVE cards only — `contact_phones_trash`
  is a separate table and a trashed twin is not a duplicate.
- **`get_existing_phones` (`contact_phone_repo.py:148`) is DEAD** — declared in the protocol,
  implemented, exercised only by `tests/apps/call_bot/repositories/test_contact_phone_repo.py`, and
  called from no production code. Either it becomes the digit-keyed batch lookup this phase needs,
  or it should go. Do not add a fourth phone reader beside it.
- **Do not hand-escape and do not hand-build tags anywhere on this screen.** `md_to_telegram_html`
  (`libs/telegram/markdown_html.py`) escapes first and emits only its own tags; anything assembled
  by hand around a stored reason risks the «can't parse entities» failure the moment a doctor
  writes an angle bracket. The owner asked for this to be written down so it is not rediscovered:
  the helper exists, it is used by the Потенциальные cards already, and it covers `**bold**`,
  `*italic*`, `` `code` ``, `#`-headings and scheme-whitelisted links — but NOT `_underscore_` or
  `~~strike~~`.
- **Rendering for ANOTHER manager needs HIS language explicitly.** `_lang_var` is a ContextVar and a
  background render inherits the CURRENT request's language — so re-rendering the previous holder's
  list from inside the adopting manager's request would show him the adopter's language. The
  established pattern is `apps/call_bot/services/webhook_card_renderer.py:115`, which sets
  `_lang_var` from the stored per-contact state before rendering. Do the same.
- **Clear the previous holder's `current_contact_id`** when the card he has open is taken away,
  otherwise his session keeps pointing at a card that is no longer his and the behaviour-capture
  middleware keeps stamping her id onto his events.
- **The duplicate hole has TWO mouths, not one.** `find_owner_by_phone` INNER-JOINs `managers` on
  `contacts.assigned_to`, so every OWNERLESS card is invisible to it and the screen answers
  «Номер свободен». Ownerless is the queue's normal state: **2850 of 7339 production cards** at
  2026-07-30 12:57 UTC. The second mouth is the save endpoint, which never checks at all. Closing
  only one of them leaves the bug alive.
- **That check compares exact strings**, `phone = '998…' OR phone = '+998…'`, not digits. Live rows
  exist in both formats. Use the digit key from mig 014 everywhere.
- **`uq_contact_phones_contact_digits` is per-CONTACT, not global.** Two different cards may hold
  the same number — that is how the twins were born. Production measured clean (0 shared-number
  groups, 2026-07-30 12:4x UTC), so a GLOBAL unique index is possible; the owner deliberately
  deferred it to a SEPARATE later change so the two can be rolled back independently. Do not smuggle
  it into this phase.
- **`assigned_to` is never cleared.** `assign_batch` sets it; no path resets it (checked every
  migration that mentions the column: 001, 002, 005, 006, 007, 010, 013, 016). It means "who held
  her last", not "who is working her now" — which is exactly why today's screen lies.
- **Return-to-queue is 3 days for `no_answer`/`busy`/`phone_off`/`unavailable`, 1 day for
  `not_talked`/`no_audio`** (`016_…:37-40`), and it is a FLOOR, not a schedule: each trainee scans
  forward from her own id cursor, so a card below everyone's cursor waits until a cursor wraps
  (`apps/call_bot/services/batch_service.py:117-118`).
- **"A call is in progress" is a per-CONTACT fact.** `call:state:{telegram_id}` is a Redis hash
  keyed by contact id; the blob has `started_at` and no `result` while the call runs, and
  `answered=true` once picked up (`apps/call_bot/repositories/redis_call_state.py`,
  `apps/call_bot/models/call_state.py`). The other key, `call:calling:{telegram_id}`, is
  per-MANAGER with a 60 s TTL — it cannot tell you WHICH girl is on the line. Do not use it here.
- **Taking a card out of a list** means: drop her id from the `batch` field of
  `call:session:{telegram_id}`, pull one replacement through the ordinary batch call with that
  manager's cursor, append, save, and re-render in the background
  (`fire_and_forget_batch_render`). All of it after the adopt transaction commits.
- **A girl entering Потенциальные without a task locks her owner's обзвон** (the potential-roster
  gate). The Mini App create path already fires the recompute after commit
  (`contact_form_service.py:214`); the adopt path must fire it too, or the gate state goes stale.
- **The form's flags are SVG assets, not emoji.** `webapp/src/ui/screens/phone-edit.js:65,174,181`
  builds `assets/flags/{iso-lowercase}.svg`; the seven existing files are 512×512 with a circular
  mask. The `flag:` emoji field in `webapp/src/i18n.js` is used by NOTHING in the form — the emoji
  run only lives in the bot's «доступны такие страны» message
  (`SUPPORTED_COUNTRY_FLAGS`). Georgia therefore needs a new `webapp/assets/flags/ge.svg`.
- **Georgia = five places:** `libs/core/phone.py:12-17` (`SUPPORTED_COUNTRIES` + the flag run) ·
  `webapp/src/i18n.js:126-134` (`COUNTRY_CODES`, dial `+995`) · `webapp/src/phone-validation.js:4-12`
  (`PHONE_LENGTHS.GE = 9`) · `webapp/src/utils/phone.js:18-25` (`FORMAT_MASKS.GE = [3, 3, 3]` →
  `+995 555 123-456`; without it the input falls back to the Uzbek grouping) ·
  `webapp/assets/flags/ge.svg` (new). Length 9 verified against the `phonenumbers` library the
  backend itself uses: mobile `+995 555123456`, fixed line `+995 322123456`.
- **A Georgian-only card never enters обзвон rotation** — `assign_batch` requires
  `has_uz_phone = true`. That is the existing behaviour for every foreign number and is not a bug
  to fix here.
- **The 5-phone cap lives in four places:** the DB trigger `check_phone_limit`
  (`db/migrations/call_bot/001_init.sql:167-184`) · `apps/call_bot/services/contact_form_service.py:233`
  · `apps/call_bot/api/routes/webapp/schemas.py:129` (`max_length=5`) ·
  `webapp/src/phone-manager.js:55,73`. No migration after 001 touches that trigger, so nothing will
  silently restore the 5.
- **Card rendering is unaffected by more phones** — they are printed as text lines through
  `format_anketa_block`, not as one button each; the 📞 button dials the ⭐ number.

### Found at EXECUTE (2026-07-31) — each already fixed in the commit that hit it
- **The country drift-lock binds Python to BOTH webapp tables.**
  `tests/libs/core/test_country_source_drift.py` asserts `COUNTRY_CODES` and `PHONE_LENGTHS`
  equal `SUPPORTED_COUNTRIES`, so a Python-only Georgia commit is red by construction. T2 and T3
  landed as ONE commit (plan amended in `27dc75275`).
- **The archive criterion codes are not what the plan wrote.** `archive_flow._criteria_list:343`
  persists `age_out_of_range` / `cesarean_too_many` / `no_children`; the plan's table said
  `age` / `cesarean`. The renderer keys on the REAL codes and degrades an unknown code to the
  bare «🗑 Архив» rather than showing a manager a raw string.
- **The dry lock-2 forces a card for EVERY new public `libs/` module**
  (`tests/tooling/dry/test_registry_drift.py`), and `MISSING_CARD_ALLOWLIST` is shrink-only — so
  C-7's «no card for `trash_reasons`» was not available. Two new shards exist now:
  `cards-libs-models.md` and `cards-libs-repositories.md`, both linked from `dry/SKILL.md` §4.
  **The dry catalog is English-only** (`test_no_cyrillic_in_dry_skill_outside_glossary_tables`) —
  the first card draft was rejected for the word «Потенциальные».
- **`Contact` had no `pipeline_added_at`.** The column exists and the in-transaction guard has to
  read it off the LOCKED row to tell «active in the pipeline» from «leftover `hot`». It is now a
  model field (defaulted, so nothing else changes).
- **A comment containing the literal `# noqa: CODE` makes ruff warn on every run** — it parses the
  text inside the comment as a directive. Phrase it as «a PLR0913 suppression» instead.
- **`node --test webapp/tests/` (the directory form) fails on this box** with
  `MODULE_NOT_FOUND` under node 22.22.1; `node --test "webapp/tests/*.test.js"` runs all 25 files.
  The `/webapp-test` skill and the plan both cite the directory form.
- **`/webapp-lint` cannot run: biome is not installed** (`~/.local/bin/biome` does not exist,
  no npm global, no node_modules — only `webapp/biome.json`). The JS in this phase was kept
  inside the config's own limits by hand (lineWidth 100, double quotes, semicolons).
- **`/prove-pure-move` over-reports in this repo**: its `find` walks UNTRACKED files, so
  `others/` scratch shows as ~14k added lines. Scope it to `git ls-files` — then T13's move
  proved IDENTICAL (208232 lines before and after).
- **A manually-added card is pipeline-active immediately**, so a SECOND manager adopting her is
  correctly refused with `taken`. An adopt test must start from an обзвон-side card
  (`assigned_to` null or a called card), not from one the manual flow just created.

### Found at PLAN (2026-07-31) — all eleven are resolved in the plan's Clarify log
- **The three-writer guard test is DEAD on master.**
  `tests/apps/call_bot/repositories/test_phone_write_path_drift.py:17` sweeps
  `_ROOTS = ("call_bot", "potential", "libs")` against the repo root; after the `apps/` move
  the first two directories do not exist, so `rglob` silently yields nothing and only `libs`
  is scanned. Proven: `repo/call_bot exists=False files=0 · repo/potential exists=False
  files=0 · repo/libs exists=True files=178`. `origin/main`'s copy is CORRECT for main's
  layout (`parents[3]`, un-prefixed roots) — so **plan T1 fixes master only and the fix is on
  T21's NOT-PORTED list**; a ported hunk would rewrite to main's existing text and fail
  `git apply`.
- **`ContactFormService.__init__` sits at EXACTLY the 8-arg cap** (`pyproject.toml:103`
  `max-args = 8`) and the `# noqa` ratchet is shrink-only (baseline `PLR0913 = 55`). Adding
  ANY constructor dep goes red. Cure in the plan: T15 splits the create/adopt use case into
  its own `ManualAddService` (7 deps) and DROPS three deps from `ContactFormService`. Same
  trap for the adopt write — a single `adopt_on_conn` would take 13 args, so it is two
  methods (`update_fields_on_conn` + `mark_adopted_on_conn`). **Never suppress; always split.**
- **No callback-flow «already returned» popup exists.** `templates/callback_flow.py` carries
  only `popup_no_ready_reason` / `popup_blocked_by_rejected` / `popup_save_failed_retry`. The
  archive twin `ArchiveFlowTemplates.popup_already_archived` (`archive_flow.py:151`) EXISTS but
  is referenced only by its own bilingual test — the archive handler uses
  `MainCardTemplates.popup_save_failed_retry`. Plan T18 authors the new pair.
- **Job B's return `reason_code` is `manager_custom`** — read at
  `apps/potential/features/potential_pipeline/handlers/callback/return_flow.py:523` (the ready
  path uses `negative_event`, line 472). No new persisted vocabulary is invented.
- **`test_migrate_fresh_db.py:77` hardcodes `applied == 51`.** The three migrations bump it to
  52 → 53 → 54; each migration task owns its own +1 so a half-finished Execute still has a
  truthful count.
- **The drain drift-lock greps for a MODULE-LEVEL `^def fire_and_forget_…` and for the
  module's STEM inside `tests/mock_server/client.py`** — a method on the service would slip
  past the guard while still leaking renders past fixture teardown. Plan T14 therefore defines
  `fire_and_forget_take_replace` + `drain_pending_take_replace` at module level in
  `take_replace_service.py` and imports the drain into `_drain_all_renders`.
- **`cards-libs.md` is 243 lines against a 250-line house cap** — the two new `libs/` cards
  cannot go there. Plan T13/T20 create the new shard `cards-libs-repositories.md` (dry SKILL
  §4 split-by-package rule) and link it from SKILL.md §4.
- **The cap change has a FIFTH site the design's four missed:** the user-facing
  `ERRORS.too_many_phones` in `webapp/src/i18n.js:113` still says «Не более 5 номеров».
- **One port-rewrite row is missing from the design's map:** `libs.core.ad_sources →
  libs.common.ad_sources` (`contact_repo.py:12`). Also a context hazard in the same file:
  master carries `# noqa: PLR0913` on `create_contact_on_conn` (line 507) and main does not,
  so T15's new methods are APPENDED at the END of the file to keep that line out of every
  hunk's context.
- **`main`'s `md_to_telegram_html(text)` has NO `quote` kwarg** (verified on `origin/main`) —
  the history renderer must call the DEFAULT single-argument form, or the port breaks.
- **The advisory-lock shapes are verified, not assumed** (live test container, `postgres:17`):
  `hashtext('998901234567')` → `integer` `2008756369`; `pg_advisory_xact_lock(int, int)` is
  accepted inside a transaction.

## NOT DONE / residual (mandatory)
- **T21 (the `main` port) and T22 (the production data jobs) were NOT started** — both owner-gated,
  both run after Post-work. Nothing about them was rehearsed again this session; the port rehearsal
  is still the synthetic six-line patch of 2026-07-30, so `git apply --check` on the REAL patch is
  still the unproven step. Neither production data job has run.
- **NOT DEPLOYED.** Every commit of this phase is on `master` only; `main` is untouched.
- **The webapp lint is STILL not run** — biome remains uninstalled at Post-work too (open
  repair 233 covers it); the JS diff of this phase shipped linted by hand only. `node --test`
  is green (329 pass) via the glob form; the directory-form breakage is open repair 234.
- **No TRUE DB-concurrency test exists for the three finalization writers** (return / archive /
  finale). Post-work added the finale row lock plus mock-level lock PINS for finale and callback
  (their removal now goes red), and `manual_add` owns the phase's only two real-Postgres race
  tests — but a `gather()`-style race test against real PG for the three finalizers was NOT
  built (heavy event arrangement; the test-coverage reviewer rated the gap 8/10). Candidate for
  a later phase or the Saturday queue.
- **`manual_add_trash_resurfaced` has no log-line assertion** — the trash lookup's only
  observable effect is that INFO line; the test-coverage reviewer rated it 3/10 and it was
  SKIPPED deliberately (log-only, no data outcome).
- **The E2E scenarios still drive the SAVE through the service, not over HTTP** (unchanged
  Execute residual; endpoint mapping covered by `test_contact.py` + the new `test_form.py` 409
  case).
- **Two accepted risks are LIVE and unchanged** (owner-visible, from the design):
  **G8** — production loses the four unique indexes when `potential/006` deploys and has no domain
  check until the big-bang, because the guard is `apps/potential` code that never ports. Exposure
  is double-tap-shaped, absorbed by prod's `ThrottleMiddleware` + `events_isolation`.
  **G9** — production's QA assistant keeps describing the OLD add flow until the big-bang, because
  `ai/**` never ports.
- **`docs/call_bot/logging-events.md` still does not exist** while `logging.md` §8 demands one per
  project. This phase added ~14 new business events with nowhere to register them (they ARE paired
  and the pairing guard is green — only the registry is missing). Queued for the Saturday selfheal
  run, deliberately not built here.
- **The E2E scenarios drive the SAVE through the service, not over HTTP.** The `e2e_bot` harness
  boots the aiogram dispatcher, not the FastAPI app, so the endpoint's own mapping (200 shape, the
  four 409 codes, the error-topic log) is covered by `tests/apps/call_bot/api/webapp/test_contact.py`
  instead. A true HTTP-level E2E would need a TestClient wired to the same container — not built.
- **selfheal journal — Post-work session: 2 observations journaled**: **236** `plan-blindspot`
  (the Plan reuse probe missed the request-schemas field-block clone jscpd caught; probe KPI
  recorded as a miss, 61 runs · 17 hits · 2 misses) and **237** `doc-miss` (timezone.md's
  registry lacked the history-block row; fixed in `9f5fe36db` through the rules door with the
  zero-context wording reader).
- **selfheal journal — Execute session: 4 observations journaled** (the breaker `doors=closed` stops REPAIRS, not
  journaling — the Saturday run is exactly where these belong, and the owner ruled so in chat):
  **232** `docs-english-only-unguarded` (open) — Russian prose in `docs/system`: the owner caught
  it, the call project was cleaned in `20d2304ea`, the remaining ~384 lines outside visa plus
  visa's own 1634 go to Saturday. Filed with BOTH halves: add the missing guard (the dry skill
  has one and stayed clean; `docs/system` has none and drifted) and clean the files.
  **233** `skill-cites-missing-binary` (open) — `/webapp-lint` calls a biome that does not exist
  on this box, so the JS half of this phase shipped unlinted and nothing noticed.
  **234** `skill-cites-broken-command` (open) — `/webapp-test` documents `node --test webapp/tests/`,
  which fails here under node 22; a session trusting it reads a red JS suite that is not red.
  **235** `prove-pure-move-gitignore-blindspot` (proposal) — a RECURRENCE of the already-open
  repair 134, this time in the default `py` mode, with the one-line cure (use `git ls-files`).
  Still NOT journaled, deliberately: the missing `docs/call_bot/logging-events.md` (already covered
  by open repair **5**) and the `process.md` deploy clause vs this phase's port protocol (the
  protocol is owner-authorised for this phase; amending the rule is out of scope by the hand-off's
  own OUT-of-scope list).

## Self-review (mandatory)
Post-work session (2026-07-31):
- **What I missed first, and what caught it:** my own delete-reorder in the return/archive
  tails pushed the two already-twin blocks over the jscpd threshold — the dry gate flagged MY
  edit as the phase's second new clone on the re-run. The habit that saved it: re-running the
  FULL gate after every fix batch, not once at the start. The extraction it forced
  (`navigate_to_list_after_commit`) ended up healing a pre-existing pair too, so the gate made
  the code better than my original fix.
- **What the mock rename exposed:** renaming `get_for_contact` → `get_for_contact_on_conn` in
  the callback tests turned only 2 of 14 red — the other 12 silently passed because a bare
  `AsyncMock`'s unset method iterates as empty. Bare AsyncMocks without `spec=` let a service
  call a method no test configured and still go green; `spec=`-pinned mocks would have refused.
  Candidate habit for the next phase's tests.
- **Where time leaked:** the smallest fixes cost double when applied before reading the
  direction of the error — the first E501 «fix» made the line LONGER (caught by the immediate
  re-check). Read the failing measurement before editing, not after.

Execute session (2026-07-31):
- **What I missed first, and what caught it:** I wrote T2 (Georgia in Python) as its own commit,
  exactly as the plan said, and only the country drift-lock told me a Python-only commit can never
  be green. The habit that failed: I trusted the plan's task boundaries without asking «what test
  binds these two files together?». Concrete rule for the next Execute: before splitting a data
  table across languages into separate commits, grep for a drift-lock that spans them.
- **What I did twice:** the dry symbol shards were regenerated after almost every task, once as a
  reaction to a red gate. Regenerating is cheap, but the FIRST time cost a full extra suite run;
  after that I folded `build_symbols` into the gate command itself. Next time: fold it in from
  task one — any task that changes a public symbol's signature or docstring will need it.
- **Could be simpler:** `ManualAddService` grew a `form` parameter threaded through four private
  methods. The self-audit turned it into a typed object, which is better, but the deeper simplification
  — passing the whole `CreateOutcome`-shaped context object instead of six keyword arguments per
  private call — was left alone because the arg cap is already satisfied and the change would have
  been refactor-for-taste at the end of a long phase.
- **What the owner caught that I did not (2026-07-31, after the phase was «done»):** two things.
  (a) The phone-cap change had a SIXTH site nobody enumerated — `edit-phones.js` hardcoded
  «N из 5» in the counter under the phone list, which is the ONLY place a manager actually reads
  the limit. Fixed in `3271eb4fa` with a drift-lock test. The lesson is sharper than «grep harder»:
  I enumerated the sites that ENFORCE the cap and missed the one that merely DISPLAYS it.
  (b) Russian prose had leaked into the system specs against STRICT ENGLISH. Fixed for the whole
  call project in `20d2304ea`; the rest is repair 232.
- **Where time leaked:** the biggest single leak was fixing tests I had broken structurally
  (the `ContactFormService` split touched 18 tests, the `_return_and_render` signature 6 more).
  Both were foreseeable from the plan text; doing the CALLER sweep before the edit — instead of
  letting the suite find each one — would have turned three red-fix cycles into one.

## NEXT
**T22 — the two production data jobs, OWNER-GATED, command-by-command with BEGIN…ROLLBACK
rehearsal first:** Job A (12 duplicate twins: re-point 17 events, delete the 12 trash rows),
then Job B (the three archived girls back to the queue). Both are UNBLOCKED now — the port
deployed and potential/006 is applied on production.

**T21 is DONE and DEPLOYED (2026-07-31, owner's word in chat «заливай на прод» + «делай»):**
- port commit `efd834e25` on `main`, pushed `6478d6c4c..efd834e25`; all four protocol proofs
  passed (1 commit · only intended files, 84 across call_bot/db/libs/webapp/tests + the
  owner-ruled `potential/services/batch_cleanup.py` rider · fast-forward · zero master commits);
- CI/CD deployed; prod container healthy, migrations applied on prod (`migration_applied` ×3:
  024, 025, potential/006 → `applied_new=3`), `telegram_webhook_set`, health 200, zero errors
  in the post-start log;
- main's suite in the port worktree: 3 consecutive runs at `5217 passed, 1 xfailed, 3 failed`
  (the pinned pre-existing normalizer-prompt trio; one unidentified 4th failure appeared ONCE
  in the first run and never reproduced across three re-runs — recorded, not chased);
- port adaptations beyond the rewrite map, all committed inside `efd834e25`:
  `tests/potential/test_unique_finalization_index.py` DELETED (its subject — the four indexes —
  is gone by owner ruling §15; mirrors master's T17 deletion; main has no domain guard = G8);
  the double-archive test now expects the post-006 mechanism (rollback via move_to_trash, any
  `ArchiveWriteError`, event count pinned to 1); `test_phone_write_path_drift.py` kept at
  main's own correct copy (the plan's NOT-PORTED list was right — my hunk broke it at runtime
  and was reverted); the master `potential-normalizer/` copy was NOT taken (master's brain no
  longer passes main's old prompt tests — the documented 3-failure baseline is the honest one);
  ported DB test modules carry main's `xdist_group("call_bot_db")` markers.

## OUT of scope
- Everything on `master` that belongs to the medtrack conveyor — `apps/potential`, `apps/lab`,
  `apps/doctor`, `ai/**`. Not a line of it may appear in the port diff.
- Transferring a girl out of another manager's Потенциальные (that is the existing transfer flow).
- The global unique phone index (separate later change, LOCKED §5 note above).
- Telephony: making a Georgian number dialable is a different subject entirely.
- Amending `.claude/rules/process.md` — queued for Saturday, not for this phase.
- Creating `docs/call_bot/logging-events.md` — the missing registry is a real estate gap
  (see NOT DONE) but it is queued for the Saturday selfheal run, NOT for Execute.
- Plan tasks **T21** (the `main` port) and **T22** (the production data jobs) — both are
  owner-gated and run only after Post-work is green.
- Re-opening any LOCKED decision or the design's §2 calls. The code now implements them; a
  Post-work finding against one of them is a finding about the CODE, not an invitation to
  re-litigate the ruling.
