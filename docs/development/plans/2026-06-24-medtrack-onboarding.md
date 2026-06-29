# Medtrack — onboarding / handoff for the next session (updated 2026-06-24 eve)

Read this FIRST, in the main context (NOT subagents — they summarize and lose nuance). This is a
DESIGN/PLAN phase, not Execute. `master` = dev; everything below is committed there.

## STATUS — the medical-conduit DESIGN is DONE (this session)
The whole conduit (lab + doctor 1st/2nd + treatment + money + the manager wiring) is now drafted as
**brain files + design-doc sections**, all English (0 Cyrillic), DRY. **Nothing is built yet.** ~30 commits
on master this session (from `b3915389`).

## NEXT SESSION = study the CURRENT code → a reuse/consistency plan → then build
Owner's directive: **study the current code as-is, then write what to build, extracting MAXIMALLY into
`libs/` (or standalone reusable functions) so every partner group/surface reuses ONE codebase and scales
easily.** Confirmed: by-and-large ALL the code is reusable. Concretely, the next session must produce
(Design/Plan, not Execute):
1. **Reuse map** — what is shared (`libs/`) vs per-surface (brain/config). Almost everything shared.
2. **MCP registry** — ONE list of tools, role-gated per surface (who may call what).
3. **Popup / toast policy** — consistent across all surfaces (e.g. toast "sent to the doctor"; NO popup on
   reschedule/cancel — the refreshed card IS the confirmation; the blocked-button toasts).
4. **Auto-transition graph** — which events auto-trigger which (all CODE): DIF/flight stop the coke course ·
   collected → send-to-doctor · cure-first → gate block · proceed → gate clear · treatment done → re-take →
   doctor · came → awaiting result · sent-to-doctor → awaiting verdict (1st / 2nd).
5. **MCP-vs-code split (the principle):** the AI writes EVENTS where judgment is needed, via MCP
   (`record-analysis`, `record-response`=verdict, `send-to-doctor`, no-show); the STATUS lines + the
   auto-transitions are CODE (the `candidate_events` fold). "пришла/ждём/собрано", DIF-stops-coke, the
   gate = code; the verdict/slot/send = MCP.

## CORE PRINCIPLES (decided this session — do NOT re-litigate)
- **One engine** (`claude_process_manager`); **per-surface brain (rules) + language + tools allow-list**.
  "One normalizer, rules by place." A focused prompt per surface — NOT one mega-prompt.
- **3 SHARED brain files** (copied into each surface's bundle by its setup script): `messaging.md` ·
  `document-reader.md` · `purchase-control.md`. Plus the per-surface operator brains.
- **Reading files = a `read-file` tool** → a FRESH isolated session PER FILE (cheap: read once; accurate:
  no cross-file mix-ups). Shared by ALL surfaces (passport / forms / receipts / video).
- **Hard gates = CODE/deterministic; AI = judgment.** DIF/flight block, send-to-doctor completeness, the
  fold/statuses = code. The AI slots, reads, verdicts, composes, clarifies.
- **Lab ≈ doctor ≈ 2nd-doctor groups behave identically** — one `TopicGroupGuard`, one topic engine
  (create/delete/rebuild-by-`file_id`), one passport/caption renderer; only brain + language + tools differ.
- **One history source** (`candidate_events`), **role-scoped slices** — the lab sees ONLY its part (uploads
  + its Q&A), never onward routing or doctor decisions (it is an external partner).
- **No pings** — pull badge `💬N` (tab / list row / card section button); manager↔partner via `messaging.md`
  + `deliver-to-topic`.
- **Send-to-doctor lives on the MANAGER side** (the analyses normalizer has full context), NOT the lab.

## DONE — the artifacts to read
Brain files (English, 0 Cyrillic):
- `docs/lab/system/normalizer/lab-operator.md` — lab group operator (UZ): read forms, slot, deviations;
  no-show; lab knows only its part.
- `docs/lab/system/normalizer/doctor-operator.md` — 1st+2nd doctor (RU, role-aware): verdict = ONE of four
  outcomes (proceed / cure-first / awaiting-more / reject) + TWO buckets (analyses / treatment); gate;
  reject-by-role/program; clarify-from-the-numbers; switch = 1st only.
- `docs/libs/vision/document-reader.md` — shared universal reader (9 doc types) — extracts facts only.
- `docs/libs/normalizer/messaging.md` — shared composer (clean / translate-to-recipient / answer-vs-new /
  reply-to-document / media / confirm / cleanup).
- `docs/libs/normalizer/purchase-control.md` — shared money (SELF/REIMBURSE/PREPAY; pieces in ANY order;
  reconcile; flags; closing gate; accountability; agreed-set per surface).
- `docs/potential/system/normalizer/treatment.md` — conduit treatment (doctor-prescribed, ✍️ timing+money,
  reschedule/cancel/done, after-treatment loop).
- `docs/potential/system/normalizer/analyses.md` — manager analyses (program/passport/date, partner
  messaging, switch-permission gate, money→purchase-control, tools incl. send-to-lab/send-to-doctor,
  sequential doctor routing).
- `docs/potential/system/normalizer/program-panels.md` — panels (donor age ≤ 31).
Design doc `docs/plans/2026-06-18-lab-system-unified-design.md`: §3 (lab) · **§3.16** (lab-operator
architecture + plumbing #1–8) · §4 (producer / receive / **§4.7a badge**) · §5 (Q&A) · **§13** (doctor
conduit — verdict, buckets, **§13.8a** two-source gate, 2nd doctor, send-to-doctor MCP, awaiting-more).
Decision log: memory `project_other_retest_design.md` + `project_medtrack_conduit_design.md` (new).

## BUILD TODOs (after the reuse plan)
- **Infra:** lab / doctor / 2nd-doctor = separate PRIVATE forum groups; forum topic create/delete/rebuild
  (NEW in prod — only read today); local Bot API server (`--local`, 2GB video УЗИ) + ffmpeg; 8 GB instance;
  separate lab Claude pool.
- **MCP tools** (`libs/mcp`): read-file · record-analysis · record-response · set-program-gate ·
  deliver-to-topic · send-to-lab · send-to-doctor · link-by-passport · set/switch-program.
- **Setup scripts per surface, tools-ON** (vision+web+MCP) — the base `setup_potential_normalizer.sh` has
  `tools=""`; each surface copies the 3 shared files + its operator brain.
- **`libs/lab_link`** contract (LabDispatcher out / CandidateLabSink in) + an analogous doctor contract.
- **`candidate_events`** new events (came / no-show / collected+deviations / verdict outcomes /
  program-gate / money flags) + `advisor_context` renderers + ROLE-SCOPED slices + DOB/age model + passport
  JSONB + apply-passport.
- **Badge** (`build_tab_row` 3-row + `💬N` tab/list/card-section) + reset-on-read.
- **RECONCILE at build (do NOT now — would break prod):** `actions.md` + `pipeline-knowledge.md` describe
  the manager ENTERING doctor verdicts — superseded by the conduit (§3.16 #8). `treatment.md` + the money
  trims in `analyses.md` are LIVE files now changed for the conduit — they ship WITH the conduit, not in a
  stray deploy.
- **Tests on real forms** — `…/scratchpad/lab-test/` is ready; the owner will drop real manager files; tune
  `document-reader` + the operators on real data (run via the bot CLI or Read-as-Opus proxy).

## PROCESS / GOTCHAS
- Brain files **English only** (0 Cyrillic) — the model matches RU/UZ at runtime; drift-lockable.
- **Do NOT deploy** master→main until the conduit is built — `treatment.md`/`analyses.md` already carry
  conduit behaviour the running bot's wiring does not yet support.
- Record on the owner's «записывай»; SMALL pieces; the owner reviews drafts and wants simple words.
- Don't touch `CLAUDE.md` / `.claude/rules/*` (except a finished backlog row).
