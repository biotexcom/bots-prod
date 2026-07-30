# Hand-off — obzvon-add-dedup

**Backlog row:** `docs/development/backlog.md` → Backlog → call_bot → "obzvon-add-dedup".
**Design:** — not written yet (this is a SEED: the backlog row + the owner chat of 2026-07-30 are the input).
**Plan:** — not written yet

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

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
2. **No new wording where an existing string fits.** The screen after the phone prompt branches on
   the girl's live state, and three of the four branches keep today's strings:
   - **a call is in progress on THIS girl** → do not touch her. NEW text (approved):
     «📞 Ей сейчас звонит {имя} — попробуй через пару минут» /
     «📞 Unga hozir {имя} qo'ng'iroq qilyapti — bir necha daqiqadan keyin urinib ko'ring».
   - **she sits in someone's обзвон list, no call in progress** — whether or not a disposition was
     already set → TAKE her, and hand the previous holder a replacement card (see 4).
   - **she is already in Потенциальные** → unchanged behaviour, existing strings: his own →
     «✅ Она уже в твоём списке»; another manager's → «⚠️ Закреплён за {имя}». Pulling a girl out
     of another manager's Потенциальные is the transfer flow and is OUT of this phase.
   - **anything else** (called, disposition set, nobody working her) → today's «✅ Номер свободен»
     + «➕ Создать анкету», i.e. the manager walks the ordinary form.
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
10. **Delivery:** the dev cycle runs on `master`; production gets ONE port commit on `main`. The
    conveyor work on `master` must NOT reach production. See the next section.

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
   | `webapp/**` | identical — no rewrite (the trees are byte-equal) |
   | `db/**` | identical — no rewrite |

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
- Name it so it collides with NOTHING: `master` already occupies `017`–`023` in the `call_bot`
  namespace, production has applied up to `016`. Use **`024_phone_limit_10.sql`**.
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
Design only. Produce `docs/development/plans/2026-07-30-obzvon-add-dedup-design.md` covering:
- the state machine of the post-phone screen (four branches of LOCKED §2) and which existing
  strings serve which branch;
- the adopt-vs-insert transaction (LOCKED §5): where the digit-keyed lookup lives, what is locked,
  what is written, what the pipeline event carries;
- take-and-replace (LOCKED §3–4): which Redis keys move, who re-renders, what happens when the
  batch is exhausted or the previous holder has her card open;
- phone merge semantics and the ⭐ invariant (LOCKED §6), including the **open question**: what to
  do when a merge would exceed ten numbers — refuse the save, or keep the first ten;
- the 5 → 10 change and its migration;
- Georgia: the five places plus the authored `ge.svg`;
- the test plan, INCLUDING which of those tests exist in `main`'s old layout;
- a short "delivery" section that simply points at `## PORT TO main` in this file — do not
  paraphrase the protocol, it rots when copied.

## READ-FIRST
1. The backlog row `obzvon-add-dedup` — it carries the live evidence from the 2026-07-30 cleanup
   (12 duplicate groups / 25 cards hand-trashed, the named contact ids, the `+`-prefix storage
   inconsistency). It is the factual base of the phase; this hand-off does not repeat it.
2. `apps/call_bot/features/trainee/handlers/add_contact.py:160-225` — the whole post-phone screen,
   including today's dead end.
3. `apps/call_bot/repositories/contact_phone_repo.py:128-146` — `find_owner_by_phone`, the check
   that is being replaced.
4. `apps/call_bot/api/routes/webapp/contact.py:33-85` + `apps/call_bot/services/contact_form_service.py:150-218`
   — the save path that has no phone check at all and always INSERTs.
5. `apps/call_bot/services/disposition_service.py:101-137` — `_apply_pipeline_disposition`: the
   existing status + pipeline-event + marker transaction. The adopt path is modelled on it.
6. `db/migrations/call_bot/016_assign_batch_excludes_fresh_ads.sql` — the return-to-queue predicate
   and the field reset on re-assignment.
7. `db/migrations/call_bot/014_contact_phones_unique.sql` — the digit-keyed uniqueness that already
   exists per contact, and the digit key itself (`regexp_replace(phone,'\D','','g')`).
8. `.claude/rules/dev-setup.md` → «Parallel sessions» — every stage of this phase runs in its own
   worktree while `conveyor-2-fix-3` owns the main checkout.

## GOTCHAS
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

## NOT DONE / residual (mandatory)
- No design, no plan, no code. This session investigated production and rehearsed the port; that
  is all.
- The **global unique phone index** is deliberately NOT in this phase (owner: separate later
  change, so the two are independently revertible).
- **Open question left for Design:** what happens when merging phones would exceed ten — refuse the
  save, or accept the first ten. The owner was asked and said it can be settled at Design.
- The **Georgian flag SVG has not been authored** — it must be drawn in the same circle-masked
  512×512 style as the existing seven.
- The port rehearsal used a synthetic six-line patch, not the real change. It proves the mechanism
  and the path map; it does not prove that the real, larger patch applies. Step 4 of the recipe
  (`git apply --check`) is what proves that, and it must be run before anything is committed.
- **selfheal journal: 0 observations journaled this session.** The breaker is `doors=closed`, and
  the one estate defect found (the `process.md` deploy clause, see `## PORT TO main`) was reported
  to the owner in chat and queued for Saturday instead.

## Self-review (mandatory)
- **Missed at first pass:** I described the pre-form ownership check as a working wall and proposed
  moving the guard into the save endpoint as the only fix. The backlog row — seeded earlier the
  same day — already showed the wall has a hole for ownerless cards (the INNER JOIN), which is the
  larger of the two mouths. Reading the backlog row BEFORE designing a cure would have saved a
  full round of explanation. Concrete habit for the next stage: open `backlog.md` for the phase
  slug first, before touching source.
- **Done twice:** the country-support surface was enumerated twice — first as "three places"
  (Python whitelist + `i18n.js` + `phone-validation.js`), then corrected to five after the owner
  pushed back and asked what the form actually renders. The lesson is to grep the CONSUMER
  (`phone-edit.js`) rather than the data table when adding a value to a table.
- **Could be simpler:** the port protocol is long, but splitting it out of this file would break
  the "one file briefs the next session" contract. Keeping it inline is the deliberate trade.
- **Time leak:** roughly a third of the session went to re-explaining the same mechanism in shorter
  words. The written artifact should have been started earlier, with the chat pointing at it.

## NEXT
Design — invoke `dev-design` → `docs/development/plans/2026-07-30-obzvon-add-dedup-design.md`.
Per `.claude/rules/agent-models.md`, a session that BEARS a new design file runs on Fable +
ultracode; the owner switches the model, the session never switches itself.

## OUT of scope
- Everything on `master` that belongs to the medtrack conveyor — `apps/potential`, `apps/lab`,
  `apps/doctor`, `ai/**`. Not a line of it may appear in the port diff.
- Transferring a girl out of another manager's Потенциальные (that is the existing transfer flow).
- The global unique phone index (separate later change, LOCKED §5 note above).
- Telephony: making a Georgian number dialable is a different subject entirely.
- Amending `.claude/rules/process.md` — queued for Saturday, not for this phase.
