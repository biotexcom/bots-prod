# Hand-off — conveyor-2-fix-2

**Backlog row:** `docs/development/backlog.md` → ### potential → "conveyor-2-fix-2".
**Design:** `docs/development/plans/2026-07-29-conveyor-2-fix-2-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet

## Checklist
- [x] Design · commit `f55c6e360`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Turn the 11 owner findings of the 2026-07-28/29 live run
(`others/acceptance/conveyor-2/conveyor-2-fix-2.md` — gitignored, lives in the MAIN
checkout's `others/`, readable from any session by absolute path) into shipped
behaviour: human bot voice, ONE thread-message per correspondence
(manager↔lab/doctor) with temp file links, unified 💬N badges and ✅ buttons,
instant confirm redraw with an unfinished-confirms net, and the brain bans. 13
changes in 4 phases (design §3): A quick UX → B correspondence core → C instant ✅
→ D brain voice.

## LOCKED decisions
- Conversation = event-fold over `candidate_events` + new per-performer
  `CONVERSATION_READ` event; NO dedicated conversation tables (design §2, D6).
- [Прочитано] = conversation closed; the next message starts a FRESH thread; old
  rounds live only in the DB/brain (owner: «если прочитано — начинается всё заново»).
- Files in threads are word-links («📎 фото 1  📎 фото 2  🎥 видео», SPACES only, no
  dots — owner hates dots) via our `GET /files/{token}` endpoint; tokens die on
  [Прочитано] + safety TTL; NO Google Cloud in this path.
- ONE bot serves every surface (verified `libs/providers/infra.py:90`) — file_id
  fetch works across groups/DM; prod big files come off the local Bot API disk.
- The untracked «plain message» delivery kind is REMOVED — one conversation shape;
  `mark_messages_seen` and the dialog re-telling are retired with it.
- The question line «🔵 … вопрос врачу/лаборатории», its expandable and the
  «💬 есть ответ — спроси меня» card line are REMOVED everywhere;
  `question_state.py` bookkeeping STAYS (gates + Q↔A pairing + brain STATE).
- Correspondence is its OWN layer, decoupled from actions (owner: они никогда не
  блокируют друг друга).
- Confirm buttons: ✅ + word everywhere; every confirm press toasts.
- Universal idle prompt **Что делаем дальше?** / **Endi nima qilamiz?** on the 4
  action surfaces ONLY — mid-flow per-action prompts stay (handlers-potential §39).
- Instant ✅: toast → sync `unfinished_confirms` INSERT → immediate card redraw +
  Redis binding → background work; failures page the error topic + repaint back; a
  startup lifespan step pages stale rows. No replay machinery (owner fixes by hand).
- Brain texts (phase D) are authored VERBATIM at Plan (R1 rider) and owner-approved
  before Execute; calibration examples from the findings ledger are NEVER
  transferred into the brain (not into 3-examples.md either).
- Native private-chat topics and Mini App chat: rejected/deferred — do not re-open
  (design §7).

## SCOPE of next step
Plan for Phase A (design §4.1–4.4 + §4.14: progress-bubble keyboard, universal
prompt, confirm-button+toast unification, markdown display boundary, age plural)
— smallest phase first; then B/C/D each straight to Plan (no new Design sessions, the
conveyor-2-fix precedent). If the owner prefers a different phase order, the
design supports any.

## READ-FIRST
1. `docs/development/plans/2026-07-29-conveyor-2-fix-2-design.md` — the full spec
   (§4 has exact file:line targets per change).
2. `others/acceptance/conveyor-2/conveyor-2-fix-2.md` (MAIN checkout `others/`) —
   the owner-verbatim findings ledger; the design cites it by entry number.
3. `libs/flows/brain_dialog.py` (placeholder + confirm keyboards, :246-281, :695)
   and `apps/potential/features/potential_pipeline/handlers/track_b/inbox.py` —
   the two files phase A/B rewire most.

## GOTCHAS
- **Branch:** the design commit `f55c6e360` lives on the WORKTREE branch
  `worktree-fix-6-postwork` (the main checkout was claimed by another live session
  at commit time). Master does NOT have it yet. Merge the worktree branch into
  master (ff expected if master still at `51453fb53`) BEFORE the Plan session
  reads docs from the main checkout — and only then remove the worktree.
- The findings ledger is GITIGNORED (`others/`) — it exists only as a file in the
  main checkout; do not look for it in git.
- `CONVERSATION_READ` must be strictly per-performer — a lab read must never close
  a doctor thread (grill §5.1).
- Removing the untracked delivery kind: migrate EVERY caller in the same phase —
  producer brain rules, inbox reply path, RelayExecutor, lab General relays
  (design §4.7 caller map) — or doctor relays break at runtime.
- `mark_messages_seen` must be retired WITH the re-telling rule, else the brain
  silently wipes badges (grill §5.6).
- Thread reposts on reply bursts need a debounce (grill §5.7).
- The list ladder (fix-5 `build_b_winner_line`) loses its question rung — re-map,
  don't just delete (grill §5.10).
- Cloud Bot API getFile caps at 20 MB (verified, official FAQ) — dev degrades
  honestly for big files; prod streams from the local Bot API disk.
- The `unfinished_confirms` startup check goes into `main.py` lifespan NEXT TO
  migrations (main.md boot order) — not into a feature router.

## NOT DONE / residual (mandatory)
- The worktree branch is NOT merged to master (main checkout claimed by a live
  session at commit time) — the merge is the next mechanical step; until then the
  design/hand-off/backlog exist only on `worktree-fix-6-postwork`.
- Phase plans not written (that is the next stage by definition).
- (resolved 2026-07-29) The «33 лет → 33 года» plural defect: owner ordered it
  («да сделай») — now design change 14, phase A (§4.14); ledger entry 12.
- Selfheal journal: 0 observations journaled this session — honest zero (the one
  process misstep, an unauthorized bank append, was reverted in-session and the
  owner set the write protocol in chat; nothing estate-broken found).

## Self-review (mandatory)
- Finding: I twice wrote artefacts before the owner's explicit «записывай» early
  in the session (bank append — reverted; F2-70 target rewrite) — the write
  protocol (show text → wait for the word) held for every later entry; the Plan
  session must keep it for brain texts (R1 already mandates owner approval).
- Finding: the design's §4.7 caller map is the highest-risk list to get wrong —
  Plan must grep-verify each caller anew, not trust the design's enumeration.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-29-conveyor-2-fix-2-plan.md`
(phase A first unless the owner reorders).

## OUT of scope
Mini App chat view; native private-chat topics; general-topic conversation history;
the plural fix; every surface outside потенциальные/lab/doctor correspondence and
the named files.
