# Hand-off — conveyor-2-core (ф4)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф4 conveyor-2-core".
**Design:** `docs/development/plans/2026-07-14-conveyor-2-core-design.md` (READ FIRST — the
phase spec, self-contained). Parent spec of record:
`docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.23-A row ф4 + the sliced
§4.x it names — the phase design cites it; open the parent only where the phase design points.
The parent SURVIVES until ф9's Post-work — never delete it here.
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `e83d7786`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The CORE of the doctor conduit: when a girl's lab work reads «собрано», she REACHES the right
doctor, fully delivered. Doctor-side tables + registry, the silent dispatch trigger on
`ANALYSES_COLLECTED` with an always-leaves retry sweep, doctor board card + personal topic +
full delivery composition, guard/whitelist, the manager-facing blue 🥼 line, the close
seatbelt, the 👑 replace. Phase design §3 = the numbered 16-change map.

## LOCKED decisions
- **Task ceiling for ф4 = 18** (owner 2026-07-14 in chat: «можно больше задач чем 16, если
  будет 18 тоже сойдёт»; dated note at parent §4.23-A budget bullet). ф5+ keep ≤16. Plan
  counts 19+ → STOP, back to the owner; natural ф4b cut = delivery composition (№9).
- **The OWNER is a WRITER in both doctor groups** (owner 2026-07-14, supersedes the parent
  §4.5-5 owner-half — amended there with a dated note): `is_allowed` = active duty holders +
  their nurses + active OWNER (the lab-guard bypass parity). MANAGERS stay read-only (plain
  «нет доступа», §4.16-C unchanged). Owner messages are stored WITH ATTRIBUTION by the same
  machinery as everyone's — in ф4 there are NO message handlers at all (brain = ф5); the
  obligation is scheduled: ф5 §4.18-A1 ROLE must resolve the owner as a named speaker (from
  `managers`, not `doctor_partners`); ф7 `doctor_message` + ф2 capture then store his
  messages like a doctor's. DO NOT drop this in ф5/ф7.
- Design decisions D1–D7 (phase design §2) are SETTLED — do not re-litigate at Plan:
  D1 `CollectedSetReader` read port (not a fat sink payload) · D2 trigger = potential sink
  adapter post-commit, supervised f&f + DB-derived retry sweep (pending = collected without
  `sent_to_doctor` per `send_id`) · D3 program→duty routing doctor-side · D4 `force_ru()` on
  every doctor render · D5 guard whitelist above · D6 video re-upload with the file_id
  single-message fallback (dispatch NEVER blocks on the video) · D7 doctor card ops mirror
  the lab discipline, never merge with lab code (wrong-abstraction tripwire).
- Grill-3/5 HARD constraints (parent §5.3/§5.5): per-case append-only `file_no` ordinals
  FROZEN at dispatch capture, ONE assignment site; ONE `post_to_topic` choke point for every
  doctor-topic message + a drift-lock enumerating senders. (Grill-4 Redis debounce is ф5 —
  not ф4.)
- At-least-once delivery: a retried dispatch may re-post files into the topic — accepted over
  any chance of a lost girl; `SENT_TO_DOCTOR` is the commit mark (design §4.5, grill §5.4).
- ≤16→18 aside, all parent-level locks stand: `apps/doctor` mirrors `apps/lab`; migrations
  registry in `call_bot` namespace + cases in NEW `db/migrations/doctor/`; cross-app imports
  FORBIDDEN — only `libs/lab_link` + new `libs/doctor_link` seams.

## SCOPE of next step
**Plan** (`dev-plan`) — turn the phase design's §3 (16 numbered changes) + §4 detail into a
TDD task graph ≤18 tasks. The design's §4.16 clustering estimate (~15–16) says which changes
merge; with the relaxed ceiling Plan may split №8 (board/topic) and №13 (fold+readers)
instead of cramming. Every «Plan detail» named in the design has an owning change row —
grep the design for "Plan" to collect them (SQL index shape for the pending query, GroupSender
InputFile/`send_media_group` plumbing + mock parity, `ensure_personal_topic` key naming,
sweep writeback mirror, E2E scenes).

## READ-FIRST
1. `docs/development/plans/2026-07-14-conveyor-2-core-design.md` — the whole file (it is the
   spec; §3 table = completeness gate, §4.16 = task budget).
2. Parent §4.23-A row ф4 + §4.10 (DDL verbatim — copy, don't re-derive) + §4.6-1..5/9/10
   (delivery renders with owner-approved verbatim RU captions) + §4.1-1..5.
3. The mirror sources (Plan cites them per task): `apps/lab/services/send_service.py`
   (create_send + eager topic), `board_service.py` (open_topic/rebuild/post seam),
   `apps/lab/features/board/__init__.py` (guard wiring), `apps/lab/providers/lab.py`
   (registry snapshot provider), `scheduled_jobs.py` (sweep job shape).
4. The trigger/seam sources: `apps/potential/adapters/lab_sink.py` (analyses_collected —
   the hook site), `libs/lab_link/__init__.py`, `apps/lab/services/lab_intake_service.py:203-237`
   (ANALYSIS_SLOTTED journal), `libs/files/model.py` (FileRecord: mime/size/gs_uri).
5. `.claude/skills/dry/SKILL.md` + `docs/system/dry-registry.md` — re-probe the phase's own
   slices at Plan (standing rule); the design's probe report is in its §New components.

## GOTCHAS
- **Uzbek leak into doctor renders:** the dispatch runs inside the lab operator's update
  context (`_lang_var` = uz) — every doctor render MUST `force_ru()` (design D4/grill-1);
  test it under `_lang_var.set("uz")`.
- **Multi-file slots are journal-resolved, not snapshot-resolved:** `Slot.file_id` = latest
  only; per-slot files come from `lab_events(ANALYSIS_SLOTTED)` + kind/size/GCS from
  `call_bot.files` (design §4.3 selection rule — analysis: current only; ultrasound: current
  + video/*; анкета: all pages). Do not invent a second source.
- **`get_libs_providers` is a MANUAL list** (DI §6) — `libs/doctor_link` needs no provider
  (Protocols only), but any new libs-level provider must be hand-added; app-level doctor
  providers auto-discover, `main.py` still needs the 3 composition-root lines (design §4.2).
- **fresh-DB migration count moves 37→39** (`test_migrate_fresh_db.py`); `/db-audit` becomes
  a triggered Post-work gate (ф3's «no migration» assumptions flip).
- **`sendMediaGroup`:** mock server has the route (`tests/mock_server/methods/media.py`) but
  `GroupSender` has NO `send_media_group` yet — new production surface → mock-parity rule
  applies in the SAME phase (mock-feature test + `/mock-sync`).
- **Video ≥50 MB cannot upload via cloud Bot API** — D6 fallback is the designed path; the
  local Bot API server is a conveyor-wide deploy prerequisite, NOT a ф4 task.
- **Double-dispatch race:** the sweep must skip rows younger than the in-flight window
  (~2 min) — the inline attempt writes `sent_to_doctor` only after `dispatch_case` returns.
- **Deploy-day zero-change:** fold branches are ADDITIVE in the same chronological walk —
  add a fixture test replaying prod-shaped legacy doctor events (`ok`/`treatment_needed`/
  `rejected`) asserting identical states before/after (grill-5 §5.5… design grill item 5).
- **Registry mis-seed:** no active primary duty → `DoctorNotConfiguredError` → sweep keeps
  retrying + 1 h stale escalation to the error topic; never a silent drop.
- The two STRAY dirty files (`docs/development/plans/2026-07-10-dry-4-research-brief.md`,
  `tooling/dry/probe/kpi.json`) belong to the separate dry-4 session — keep them OUT of every
  ф4 commit (they were excluded from `e83d7786` by pathspec).
- Hook friction: `require-selfverify.sh` R4 checks the literal `Reuse verdict:` LINE for a
  backticked key — keep keys on that line (observation filed 2026-07-14).

## NOT DONE / residual (mandatory)
- Plan / Execute / Post-work — not started (this session = Design only).
- Carry-forward item 3 (BloodType typed end-to-end across the sink chain) — DEFERRED by
  design (§4.3): type-hardening with no ф4 behaviour; stays an owner-proposal.
- ф4 ships NO doctor-group message handling/storage — deliberate phase map (brain ф5,
  `doctor_message` ф7); the owner-attribution obligation is recorded in LOCKED above.
- Doctor-2 delivery's «Заключение 1-го врача» supplement slot ships EMPTY in ф4 (verdicts
  don't exist until ф5); ф6 fills it — recorded in design §4.9 so ф6 doesn't re-design.
- Existing lab topics keep the old 🤰👶 icon after the 👑 replace (icons set at creation,
  no retro-edit — accepted, design §4.13).
- ф4 inherits NOT-DEPLOYED status (whole conveyor-2 waits for the owner's big-bang).
- process-observations: 1 line appended this session (R4 line-scope friction).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-14-conveyor-2-core-plan.md`
(≤18 tasks), then refresh this hand-off with NEXT: Execute.

## OUT of scope
- ф5+ scope: verdicts/doctor brain/group-dialog mechanics (ф5), gates/plan hints/rounds 2+/
  reply chain/§4.1-6..8 branching (ф6), messaging/badges/inbox/`read_case_file`/deliveries
  map itself (ф7 — ф4 lays only the single post seam), triage/girl-less shelf (ф8),
  program questions (ф9).
- Any redesign of parent §4.x — ф4 IMPLEMENTS its slice.
- lab-access-mcp doctor-group management (groups seeded by hand for acceptance).
- Deployment — separate, owner-authorised step.
