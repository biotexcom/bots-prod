# Ledger — lab-dob-cross-check · DESIGN (2026-08-05)

Session model Fable 5 — matches `agent-models.md` («Design of a NEW system → Fable +
ultracode»); mismatch line (ultracode off) said to the owner in the first message; he
proceeded without toggling. Session ran in worktree `lab-dob-design` (main checkout
claimed by a parallel live session — the claim guard routed the write there).

## Step ledger

- [x] Step 1 (Triage): DONE — NON-TRIVIAL (brain wording + a new verdict + a pure-gate
  extension + a cross-item dependency on lab-queue №8) → full chain ran.
  look-back: re-checked the short-path criteria — nothing here was mechanical; correct
  call.
- [x] Step 2 (Appetite): DONE — set at «about half a day» before research; held (one
  research agent, no ballooning).
  look-back: the appetite was never at risk; the owner's live iterations (belt → answer
  round → pack) were scope REFINEMENT, not creep — each landed as a doc edit within the
  same session.
- [x] Step 3 (Discover): DONE — LOCAL (by hand, in full): `slot_matcher.py` ·
  `slotting.py` · `enums.py` · `snapshot.py` · `templates.py` (+ its pinned tests) ·
  `intake_render.py` · `lab_intake_service.py` (record / fork / reuse / repaint paths) ·
  `send_service.create_send` / `repaint_identity` · `libs/lab_link` · `mirror.py`
  (`_IDENTITY_EVENTS`) · `libs/vision/prompt.py` (`LAB_PERCEPTION_PROMPT`,
  `perception_schema_for`) · migrations (conduit/003-004, lab/001) · the queue file
  `2026-08-05-lab-acceptance-queue.md` (§8 §9 §11) · `docs/system/apps/lab/intake.md`
  §2 · `ai/surfaces/lab-operator/CLAUDE.md` · dialog runner + `observer_proposals.py`
  fate-hook seam. EXTERNAL-DEPENDENCY checks: Splink `DateOfBirthComparison` levels +
  NULL-neutral handling — opened
  `moj-analytical-services.github.io/splink/topic_guides/comparisons/out_of_the_box_comparisons.html`
  myself; DOB transcription error rates — opened `pmc.ncbi.nlm.nih.gov/articles/PMC1592124`
  myself (1.2% overall · day 0.81% · month 0.24% · year 0.20%, n=2959). SPIKE-equivalent
  (real inputs, not docs): read real corpus forms visually —
  `others/harvest/data/files/712508.jpg` (state 052 бланк: NO printed birthdate, only a
  handwritten birth year) and `others/harvest/data/files/750285 (1).jpg` (private
  printed report: full «Дата рождения: 12.11.1989» field) — both branches of the
  cascade are real; load-bearing evidence copied INTO the design doc (§5.1, §2.3), not
  parked in `others/`. One sonnet research agent (owner-confirmed before launch);
  its two load-bearing claims re-verified at source as above. Reuse gate: `dry` skill
  invoked, ALL card shards read, `docs/system/dry-registry.md` opened, probe run and
  pasted into the doc. Reuse verdict: extend `apps.lab.services.slot_matcher` +
  `apps/lab/services/slotting.py`, compose with the conductor fork seam + the
  `lab_repo` contacts-JOIN precedent; build no new module.
  look-back: what I missed on the first pass — the escalation-RESOLUTION path (what
  happens after a human answers); traced it only when the owner asked «что потом», and
  it reshaped the belt into the answer round. Next design: trace the full
  question→answer→outcome loop before presenting, not after.
- [x] Step 4 (Define): DONE — design §1 (context · drivers · success criteria · out of
  scope), MADR shape.
  look-back: success criteria re-read against the final (pack-aware) §4 — still exact.
- [x] Step 5 (Clarify): DONE — owner questions one at a time, plain RU prose, no option
  buttons (per his standing feedback): research-plan confirmation → «запускай агента»;
  belt in/out → IN with the ARRIVED scoping ruling; the answer round → words, no
  button («если перепутала — не засчитываем»); pack semantics → one question on the
  first бланк, the answer covers the tail. Each ruling quoted verbatim in the doc.
  look-back: the sample brain message needed a literal RU translation on second ask —
  give translations unprompted next time.
- [skip] Step 6 (Brainstorm): SKIPPED — the solution space was owner-constrained to
  four 2-option calls (DOB source · transport · comparison semantics · belt scope),
  each settled live in chat; options are enumerated with reasons in design §2 instead
  of a brainstorming session. look-back: nothing lost — no call had a third credible
  option worth a divergent pass.
- [x] Step 7 (Decide): DONE — no weighted matrix (every call 2-option or
  one-dominant-criterion, allowed by §7); reasons stated per call in design §2.
  look-back: sensitivity check thought through for §2.3 (tolerant vs exact) — the
  dominant criterion (false-accept zero-tolerance) is owner-fixed, so the decision is
  insensitive to the research numbers.
- [x] Step 8 (Grill): DONE — design §5, 11 rows: ≥5 concrete failure causes
  (silent-nonexistence · false-reject annoyance · stale-rejection loop · duplicate
  statement · missed unpressed twin · brain mis-report), red-team, inversion list,
  prerequisite feasibility. Caveat recorded honestly: the `pre-mortem` skill file was
  not loaded; its design-grill framing («3 months later, why did it fail», ≥5 causes)
  was applied directly. look-back: the strongest grill catch (reuse-path staleness
  after a passport fix, §5.3) came from the inversion pass — keep inversion mandatory.
- [x] Step 9 (Write): DONE —
  `docs/development/plans/2026-08-05-lab-dob-cross-check-design.md`: numbered §1–§7 +
  `## New components/concepts` (probe report) + `Reuse verdict:` line; §3 overview
  presented to the owner BEFORE §4 detail; no new folders proposed (no scaffolding
  question needed); brain wording drafted verbatim in §4.6/§4.6a (Fable session).
  look-back: three owner iterations (answer round, pack) were folded in as edits with
  §2/§3/§4/§5/§6 kept in sync on each pass.
- [x] Step 10 (Self-review): DONE — design §6: cross-checks against the queue file, the
  shipped code, and the owner's four rulings; contradiction sweep (gate order stated
  identically in §2/§4.3/§4.4; no template strings anywhere; №8's deliverables
  untouched). look-back: one inconsistency caught and fixed during the sweep — the §3
  row 7 wording predated the pack ruling.
- [x] Step 11 (Finish): DONE — owner approval verbatim «да, утверждаю» (2026-08-05, in
  chat, after the task-count question); this ledger + hand-off
  `docs/development/handoff/lab-dob-cross-check.md` (NEXT: Plan) + backlog row synced +
  commits on `worktree-lab-dob-design` (main checkout claimed by another session);
  session-end mechanical check run before reporting done. Merge of the worktree branch
  into master is the recorded residual (hand-off NOT DONE section).
  look-back: nothing outstanding except the merge, which is deliberately deferred to
  when the main checkout frees.
