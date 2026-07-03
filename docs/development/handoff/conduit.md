# Hand-off — medtrack conduit (foundation-first redesign)

> Cross-session hand-off for the medical conduit. A fresh `/clear`'d session reads THIS file first,
> then acts. Updated + committed at the end of every cycle step. Backlog row:
> `docs/development/backlog.md` → ### medtrack. Freely editable + auto-committed.
> SEEDED 2026-07-02 when the conduit was RE-DESIGNED foundation-first (owner brainstorm).
> This REPLACES the old `lab3-manager-wiring.md` hand-off (deleted).
> LANGUAGE: this hand-off (and every dev-cycle artifact) is English-only (owner rule 2026-07-03).

## State
- **Conveyor-0 · Foundation — DESIGN DONE** → `docs/development/plans/2026-07-02-conduit-0-foundation-design.md`.
  SOLE source of truth. Now includes **§9А** (doctor-verdict + analysis-data, first stage;
  collision-checked against §3/§6/§7/§8/§9/§10/§15). It has NO own Plan/Execute — it is built inside the phases.
- **Future project "AI verdict (doctor copy)"** — DESIGN (ROADMAP) → `2026-07-02-ai-verdict-design.md`
  (precondition = the §9А corpus has accumulated; a backlog row exists). NOT built now.
- **harvest — DONE 2026-07-02:** 2000 messages · 1328 files · 29 GB in `others/harvest/data/` on LAB
  (git-ignored, NOT in git). `roles.json` labelled (incl. 2 former managers = manager). Findings: ~65 direct
  media→verdict pairs (golden-set seed; more without a reply link), donor threads exist, AMH lives inside
  the blood PDF panels (not in text), 74 ultrasound videos (29.5 GB). Script `others/harvest/harvest.py`
  (resumable — a re-run tops up).
- Phases queued: ~~harvest~~ DONE → **Conveyor-1 Analyses** (SPLIT into 1a/1b/1c/1d; 1a Design DONE →
  **1a Plan NEXT**) → 2 Doctor → 3 Treatment → 4 Other.

## Conveyor-1 SPLIT into 4 sub-phases (2026-07-03, agreed with owner)
The Conveyor-1 build-map as a monolith is forbidden (`dev-design` §9) → 4 sub-phases, each its own cycle:
- **1a · Foundation "vision + capture + storage"** — **DESIGN DONE 2026-07-03** →
  `docs/development/plans/2026-07-03-conduit-1a-vision-capture-design.md`. NEXT = **Plan 1a**.
- **1b · Manager brain** — split `call_bot.managers` → `staff`/`lab_partners`/`doctor_partners`/`nurses`(+M2M)
  + partner registry; unify the 2 normalizer subclasses onto `SurfaceConfig`; `conductor.md`; surface
  `MANAGER_ANALYSES`; a thin `manager-operator`. (The `managers` split is moved here from 1a — it is needed
  where partner names / routing are read; 1a has no dependency on it.)
- **1c · Producer (D1–D4)** — passport vision, identity A/B match, dispatch; `libs/lab_link` ports (the first
  cross-project call — moved here from the shared build-map; earlier = YAGNI); `send_to_lab` /
  `link_by_passport` / `set_switch_program`; rewrite the 🧪 producer.
- **1d · Receive + Q&A + analysis data** — lab events → fold, deviations / colours / 💬 badge, composer §5,
  `deliver_to_topic`; §9А(в) analysis data (`record_analysis` / `Slot.parameters` + `unit` /
  `reference_range`-as-printed / `lab_source` / `ref_version` / `extraction_confidence`, FHIR form from
  `fhir.resources`).
  **+ GCS-failure reconciliation (moved here from 1a — owner 2026-07-03, folds with the linking copy+delete):**
  a background job that (a) re-uploads `files` rows left with `gs_uri=NULL` after a GCS-upload failure
  (crash/outage between `capture`'s insert and `set_gs_uri`, or a swallowed `GoogleAPIError`/`GoogleAuthError`)
  and (b) reaps orphan GCS objects whose row never got a `gs_uri`. Until then a GCS-upload-failed file simply
  PARKS + is retried by the intake poller (the file is not lost — `telegram_file_id` remains). RELATED
  code-review finding (F1): the lab `read_file` path rebuilds `FileRef` from the row with `local_path=None`,
  so on the failed turn NEITHER eye can read it — the true "no-GCS → read the local disk copy" fallback needs
  either the row to persist a local path OR this re-upload job. Design it here.
- golden-set / `reason_code` seeding is folded into each sub-phase's Post-work, not a separate sub-phase.

## Conveyor-1a checklist
- [x] Design · commit `05b69c33` (+ `26d7cc2a` DI §15 reconciliation)
- [x] Plan · commit `8430c727`
- [x] Execute · commits `63590156` … `b802afd9` (16 TDD tasks + owner decisions + code-review fixes)
- [ ] Post-work · commit `<hash>`

## NEXT — Conveyor-1a · Post-work (fresh `/clear`'d session: `process.md` → `dev-post-work`)

**Execute is DONE.** 16 TDD tasks on `master` (commits `63590156` … `9bb32c6f`) + owner decisions
(`495254ea`) + code-review fixes (`b802afd9`), one green commit per task. NOT deployed, NOT pushed.
Full `pytest tests/` = **5428 passed, 1 xfailed, 0 failed**. Ledger: `docs/development/ledger.md`.

**What shipped (the invisible 1a foundation):** `VisionReader` port + `FileRef`; `GeminiVisionReader`
(native `gs://`, safety-off, `llm_usage` row, fallback signals) + `ClaudeVisionReader` fallback (Opus
manager + ffmpeg montage, NO usage recording); `DocumentReaderService` on the port, resolving the `FileRef`
by `ctx.file_id`; total capture (`FileCaptureService` → one `call_bot.files` row + one GCS blob per file,
before the model); `LlmUsageRecorder` (Gemini-only); migration namespace `conduit` + `files` + `llm_usage`;
lab intake rewired (captures every file; **video read Gemini-native, montage → fallback**; `mime` threaded);
4 APP-scope providers in `get_libs_providers()`; old `DocumentReaderProvider` retired. Spec:
`docs/system/libs/vision/vision-capture.md` (+ `intake.md` synced).

**Owner decisions applied this session (2026-07-03):**
1. Fixed the red drift-lock `test_skill_carries_gemini_wiring[dev-plan]` — sentinel → `"Gemini review"`
   (dev-design keeps it advisory, dev-plan is MANDATORY; the old string is gone from dev-plan). The test is
   NOT owner-governed; the skill file was untouched.
2. **Claude usage is NOT tracked — only Gemini** is accounted (`ClaudeVisionReader` dropped the recorder).
3. Orphan-GCS reconciliation + the true no-GCS local-read fallback → **moved into the 1d scope** above.

**Code-review (workflow-backed, high) — 8 verified findings, all handled:** F2 poller doc-mime →
`application/pdf`; F3 capture also catches `GoogleAuthError`; F4 unreadable = WARNING, not an error-topic
page; F5 `BlobStorageProvider` sets its own ADC env (no resolution-order trap); F6/F8/F1 doc-corrected
(Gemini usage only on a response; the vision semaphore is a flat module cap by design — no nesting, no
deadlock; `FileRef.local_path` is None on the DB path → a GCS-upload-failed file parks + retries). F7
(full-file `content_hash` on the intake path is design-mandated for the later dedup, but never yet READ) →
**owner: decide** whether to keep hashing 1 GB videos on the fire-and-forget intake path or defer the hash
until the dedup feature exists.

**Post-work MUST do (`dev-post-work` chain):**
- Run the gate chain: `/lint` → `/test-quality` → `/audit` (+ `/db-audit` if SQL warrants) →
  `/pr-review-toolkit:review-pr`. Fix every finding.
- **LAB acceptance with real GCP creds** (the deferred real-vision checks): a real Gemini read of a deep
  multi-parameter panel (CBC/hormones + printed ranges) AND a long 8–14 min ~1 GB ultrasound clip via
  `gs://` (the DOMINANT case) — verify natively read, `llm_usage` row + cost sane; the Claude fallback path
  (empty/SAFETY → montage → Opus); real `files` rows + GCS objects on the dev bucket.
- Golden-set / `reason_code` seeding folded into this Post-work (per the split plan).
- Do NOT deploy `master`→`main` this phase (big-bang §17 — one deploy at the end of Conveyor-1).

**Deviations (justified, in the ledger):** `BlobStorageProvider` (name collision with the FSM
`StorageProvider`); `vision_montage_*` events (montage left intake); `intake_file(mime=…)` default.

---

### Execute reference (historical — Post-work orphan-sweep may trim)
**1a design:** `docs/development/plans/2026-07-03-conduit-1a-vision-capture-design.md` (READ FIRST, all of it).
**1a plan:** `docs/development/plans/2026-07-03-conduit-1a-vision-capture-plan.md` (16 TDD tasks — the
build order; self-verify gate PASS). 1a = an invisible foundation (no manager UI): a `VisionReader` port +
Gemini/Claude adapters behind the unchanged `read_file`; `files` + total capture; **GCS archive** (folder =
key prefix; Gemini reads `gs://` DIRECTLY); `llm_usage`; move `video_frames.py` → `libs/vision/`.

**Plan resolved the 3 open items:**
1. `db/migrate.py` — `MIGRATION_NAMESPACES` is a hardcoded dict; adding `"conduit"` (after `"lab"`) is a
   ONE-LINE entry; the `(namespace,filename)` composite PK already supports it — NO runner logic change.
   `tests/libs/test_migrate_fresh_db.py` asserts `applied==21` → bump to **23** + add `files`/`llm_usage`.
2. Video branch = **montage-then-read** (`intake_file` calls `extract_montage` DIRECTLY at line ~235, passes
   the montage image to the operator). 1a rewire: video → capture (upload RAW video to GCS) → operator reads
   `gs://` via Gemini NATIVE; the montage moves into the `ClaudeVisionReader` FALLBACK only; `intake_file`
   drops its `extract_montage` import.
3. context7 FULL sweep DONE (genai response/`finish_reason`/`usage_metadata`/`errors` +
   `google-cloud-storage` upload/download/errors) — the plan's External-API ledger, every line cited.

**Plan DISCOVERIES to carry into Execute (verified against the code this session):**
- `StreamEvent` carries ONLY `kind`+`text` — **NO token counts**. The Claude-fallback `llm_usage` row records
  tokens=0 (the row EXISTS → 100 % "row-per-call") + a warning. Real Claude accounting = a follow-up
  (owner-proposals #3). The design's "Claude cost from engine token counts" is NOT yet supported.
- `LabSend` has **no `contact_id`** → at lab intake `files.contact_id = NULL`, GCS prefix `unassigned/`.
- `get_libs_providers()` (`libs/providers/__init__.py`) is a **MANUAL list** (NOT auto-discovered) → the 4 new
  providers MUST be registered there; the old `DocumentReaderProvider` (in `claude_pools.py`) is REPLACED by
  the new `VisionProvider`. (Design's "zero edits to composition root" is wrong for LIBS providers.)
- `ToolContext` already carries `file_kind` ("code-supplied at the seam, never a model arg") → add `file_id`
  the SAME way; `read_file._run` forwards `ctx.file_id` → `DocumentReaderService` resolves the `FileRef` by
  `telegram_file_id`. Deterministic + media-group-safe (better than parsing the brain's echo).
- Memory safety for the 1 GB video: `BlobStore` STREAMS (`put_file`=`upload_from_filename`,
  `download`=`download_to_filename`) + chunked hash; bytes never fully in memory; Gemini reads `gs://` (no
  bytes through the vision path).

**⚠️ Owner — confirm/decide BEFORE (or at the start of) Execute** (plan §"Owner — confirm / proposals"):
1. **Package layout** (design §2.6 "confirm before Execute"): `libs/vision/`, `libs/storage/`, `libs/files/`,
   `libs/llm/usage.py`, `db/migrations/conduit/`. Confirm or name an alternative.
2. **FileRef via `ctx.file_id`** (Clarify D1) vs the design §4.1 "brain-echoes" wording — plan chose the
   deterministic `ctx.file_id`. Veto if you want the parse-the-echo variant.
3. **Claude-fallback usage** = tokens=0 row now + a follow-up to surface CLI `usage` through `StreamEvent`
   (cross-cutting engine change; could fold into cost-tracking).
4. **GCS retry** = SDK-native `DEFAULT_RETRY` (not `@stamina.retry`) — consistent with `client.py`.
5. **Queue-poller retry mime**: re-derive from `file_kind` (coarse) OR add a `mime` column to
   `lab_intake_queue` (tiny extra migration). Confirm the choice.

**Spike DONE (`others/gemini_spike.py`):** models confirmed; medical PDFs pass with SAFETY OFF; a short
ultrasound clip reads natively. STILL must-test on LAB in Execute/Post-work: a deep multi-parameter panel
(CBC/hormones+ranges) + a long 8–14 min 1 GB clip via `gs://` (the DOMINANT case). Also verify the exact
installed `errors.APIError(...)` test-constructor signature (plan T9, the one GROUND-TRUTH item deferred).

**Rule §15 — reconcile AT Execute (rule + code together):** already updated by commit `26d7cc2a` (Gemini now
has TWO roles: dev reviewer w/o provider + production vision WITH an APP-scope provider). Task 15 ships that
production provider — no further rule edit needed.

**Owner prerequisites — ✅ DONE 2026-07-03:** 2 GCS buckets — prod **`clinic-bot-files-prod`** + dev
**`clinic-bot-files-dev`** (`europe-central2`, Standard, Uniform, public-access-prevented, Soft-Delete 7d,
lifecycle Coldline≥90d→Archive≥365d, SA `gemini-reviewer-sa@biotexcom-ai...` = Storage Object Admin).
**At Execute (Task 2):** put the names in `.env` (`GCS_FILES_BUCKET=clinic-bot-files-prod`) / `.env.test`
(`=clinic-bot-files-dev`) + add `google-cloud-storage>=3.3` to `pyproject.toml`. Optional: a $20/mo Budget alert.

## LOCKED (from the foundation — do NOT re-litigate; read the doc for the why)
Read `2026-07-02-conduit-0-foundation-design.md` in full. Headlines:
- **Brain-as-conductor** (§3): the brain sees role + history, self-classifies, self-calls MCP. The manager is
  NO LONGER code-driven. One brain = conductor + translator + normalizer.
- **MCP-vs-code split** (§3): the brain does judgment + MCP; CODE holds only 2 seatbelts (money arithmetic,
  the irreversible DIF/flight gate) + the fold. The gate is LIGHT first (Claude may pass with a recorded
  justification event + flag), hardened later from data.
- **Brains = Variant B** (§4): a per-surface thin brain (`lab-operator`, `doctor-operator`, `manager-operator`;
  1st/2nd doctor = one brain, role in STATE) + a shared `conductor.md` (a method, NOT a brain).
  `document-reader` = a one-shot vision eye.
- **Vision → Gemini** (§7): docs → `gemini-3.1-pro`, ultrasound video → `gemini-3.5-flash` (native, no
  frame-slicing; frames = a dynamic libs fallback). `safety_settings=OFF×4` (NOT BLOCK_NONE). Neutral
  extraction prompt (never "diagnose"). Empty/SAFETY reply → fallback to Opus vision. Confirm models + that
  medical content passes via a SPIKE on real files (DONE, see NEXT). Separate GCP bill.
- **Data** (§9): partner registry = split `call_bot.managers` → `staff` / `lab_partners` / `doctor_partners`
  (+ `nurses` + `doctor_nurse` M2M). Doctor: `medical_role` {chief / gynecologist / nurse} +
  `handles_surrogate` / `handles_donor`; surrogate/donor & 1st/2nd are STATE, not columns. Routing = a MODEL
  via MCP on the girl's data (city / program / prior sends), NO code auto-default. Identity: anchor
  `contact_id`; passport = verify + list; background discover-and-link (contact↔contact "same person") by
  passport № / DOB / phone / wa_id, no merge yet. Append-only + compensating events (never delete); idempotent
  key; order-robust fold; row-lock.
- **Capture** (§10): CODE saves EVERY inbound file/message unconditionally (even screenshots); the model only
  labels each (Gemini Flash, dedup by content_hash). `files` is a table (not JSONB), two sources (telegram
  file_id + `gs_uri`). **Storage = GCS** (⚠️ revised 2026-07-03: Drive rejected — the Workspace domain blocks
  an external SA in a Shared Drive; GCS has no barrier + Vertex reads `gs://` directly; lifecycle
  Standard→Coldline→Archive). `llm_usage` table (provider = gemini/claude, 100%).
- **UX** (§11–12): templates on the Potential base; formatting vocab (bold=key, italic=secondary,
  expandable=detail, a link only if tappable). No pings; a pull "needs attention" list; the manager reminds a
  partner via `deliver_to_topic`. Errors: a per-type banner + Cancel on the card; EVERY LLM error → owner
  topic; serious (credit/auth) immediately. A kill-switch per surface.
- **Rollout** (§17): big-bang — build all on `master`, validate per-phase on LAB, ONE deploy master→main at the
  end (audit + acceptance). DB additive-only; refactors as pure-move commits.
- **Validation** (§16): trace-logs (every step), AI-driven then human acceptance in each phase's Post-work on
  LAB; corpus = real + TG-harvest golden-set + synthetic/mutated fixtures.

## build-map (§17) — who builds the shared foundation
- **Conveyor-1 (Analyses) builds:** `libs/lab_link` ports · a Gemini vision adapter behind `read_file` ·
  the `MANAGER_ANALYSES` surface config · unify the 2 normalizer subclasses onto `SurfaceConfig` ·
  `conductor.md` · manager+lab tools (`send_to_lab`, `link_by_passport`, `send_to_doctor`, `set_switch_program`,
  `deliver_to_topic`) · extract dedup+video into `libs/` · split `call_bot.managers` · rewrite the 🧪 surface
  (`apps/potential/.../track_b`).
- **Conveyor-2 (Doctor) builds:** `apps/doctor/` + a `doctor-operator` brain + the `DOCTOR_OPERATOR` surface
  config + doctor tools (`record_response`, `set_program_gate`).
- Later phases only EXTEND (a new surface row + brain + own tools), never rewrite the common core.

## OPEN for the owner (foundation §18)
- Storage — ⚠️ RE-DECIDED 2026-07-03: **GCS** (was Drive). The Biotexcom Workspace domain blocks an external SA
  as a Shared Drive member → Drive dropped. GCS: SA native in the project, Vertex reads `gs://` directly,
  lifecycle Standard→Coldline→Archive (~$1–4/mo·TB). Setup (owner) DONE: 2 buckets prod/dev (`europe-central2`)
  + SA Storage Object Admin + lifecycle. See 1a design §2.3.
- Final event-name list (fixed at the first phase that writes them).
- Chief-doctor authority (a label now; resolved in Conveyor-2).
- Money-gate strictness per type (Conveyor-3/4).

## Captured design inputs (harvest session 2026-07-02/03, owner — do NOT lose)
- **The doctor decision capture MUST record the REASON, not just the outcome** (Conveyor-2): reject→why,
  accept/fit→why/conditions, treatment→what is prescribed + why. Phase-2 ONLY saves it (reason = a first-class
  field on the decision event). Rationale: cases REPEAT → later Claude pre-issues the verdict and the doctor
  only CONFIRMS ("Claude = a copy of the doctor"; it may catch what the doctor missed). The auto-verdict engine
  is trained LATER on this corpus + ~1 year of groups. See [[project_doctor_verdict_copy_vision]].
- **Ultrasound = raw VIDEO** in "Первичка Узбекистан" (30 MB–1 GB clips); the manager sends "take a look, does
  she fit?", the gynecologist reviews the video directly; the doctor pings "where is the ultrasound video?"
  when it is missing. Confirms foundation §7 (ultrasound video → Gemini native). Some girls have no ultrasound
  video → a screening gate.
- **The harvest sample is rich** (recent 400/2000): manager 230 · translator 84 · gynecologist 74 · chief 5;
  media 181 PDF (analyses, machine-readable — verified DiaLab PAP/PCR) · 71 jpg · 13 mp4 (ultrasound). The
  doctor gives a reasoned reject/accept + treatments (euthyrox, iron, COC, trichomoniasis treatment). Donor
  analyses are expected deeper in the 2000 → a strong golden-set seed.
- **Owner research ask (when there is time):** who already does "AI pre-verdict, clinician confirms" for
  medical intake + what it takes to build it (a deep-research pass).
- **Ultrasound → doctor: deliver as ONE BLOCK so the doctor does NOT open files (Conveyor-1/2).** Video present
  → [ultrasound video + conclusion file] + **the conclusion text below it**, in one block message. No video →
  [conclusion document] + a description text below it. The file is still attached (for cross-check), but the
  conclusion text is already written below the video/document. (Extends the delivery form, foundation §11.)
- **Uzbek→Russian translation for the doctor** — confirmed by `messaging.md` specifically for
  ultrasound/conclusions/analyses (the doctor group is Russian-speaking). **Uzbek quality is a separate ROADMAP
  design** `docs/development/plans/2026-07-03-uz-translation-quality-design.md` (glossary + few-shot / an
  external Uzbek MT Tilmoch/Yandex / back-translation QA / UzLiB; after the phases). During Conveyor-1 it is
  worth starting to expand the glossary `ai/surfaces/potential-normalizer/.claude/rules/2-glossary.md`
  IMMEDIATELY (translation is central there).
- **Manager re-verify on an uncertain/foreign source:** if the manager sends an ultrasound/conclusion "from
  elsewhere" (a foreign lab / unsure) → the system RE-ASKS the manager for the exact conclusion and asks them
  to re-check the reading from Uzbek. A data-quality gate BEFORE sending to the doctor.
- **Golden-set sewing — NOT only by reply_to.** The doctor often answered not as a reply but as the next
  message → analysis↔verdict pairs cannot be stitched by reply_to; read SEQUENTIALLY (message by message) +
  by the girl's name/context. For the phase that builds the golden-set/backfill.
- **Ultrasound facts (frame analysis 2026-07-02):** a gynecological pelvic ultrasound (the screen in **GYN**
  mode, measurements, date); **the video = a PHONE FILMING A MONITOR** (not DICOM: the room + TV in frame,
  overlay in Uzbek) → Gemini must extract values from the "screen recording"; the doctor **cross-checks the
  video against the written conclusion** ("the ultrasound and the conclusion describe different things" — a
  real case). Donor: the doctor requires "all hormones + **AMH** → to the reproductologist" (AMH is real for a
  donor — §9А program criteria).
- **Ultrasound form — VIDEO-dominant (harvest 2026-07-02):** 74 videos; a separate WRITTEN ultrasound
  conclusion as a document is RARE. Check: "a doc next to the ultrasound" mostly catches analysis forms, not
  ultrasound conclusions (one example read turned out to be a "blood group" from Zilola). The exact split is a
  Gemini classification in the phase; `document-reader` (`ai/mcp/document-reader/CLAUDE.md`) distinguishes by
  content: `analysis form` vs `medical conclusion` (a written conclusion) vs `ultrasound video` (+ region:
  pelvis/abdomen/kidneys+bladder/thyroid/breast). The "no video → conclusion document" delivery branch is real
  but rarer than "video".
- **Ultrasound video = OFTEN ONE clip for SEVERAL organs (montage analysis 2026-07-03):** 66/74 clips are
  >3 min (8–14 min, 1–1.5 GB) — ONE continuous sweep across many regions: a linear probe (thyroid/breast) →
  a convex probe (abdomen/kidneys) → a transvaginal probe (pelvis). So ONE clip covers several/all `us_*` slots,
  NOT "one clip = one region" (only 4 short clips 38–73 s = one region). The device is a Mindray. **There is NO
  conclusion text on the video** — only raw stills + an overlay (date, MI/TIS). **Design impact
  (Conveyor-1/2):** Gemini must SEGMENT the long video → which regions + timecodes → fill SEVERAL `us_*` slots
  from one clip (the lab-intake rule "one clip fills several slots" = the DOMINANT case, a heavy 8–14 min vision
  task). For doctor delivery: the conclusion text below the single video must cover ALL shown regions.
- **A written ultrasound conclusion DOES EXIST — when a finding is present (confirmed 2026-07-03):** the kidney
  case (Ibragimova Khumora) — the file `751737.jpg` = a screenshot of the PDF "Ibragimova Khumora **kidney**.pdf"
  = a real renal ultrasound report (Zilola/Star Med): "a 0.6×0.5 cm stone… Conclusion: urolithiasis, a stone in
  the right kidney". This is the source of the doctor's "a stone in the kidney". → **The owner's hypothesis is
  CORRECT:** the sonographer writes a conclusion WHEN they find a deviation; when normal — probably only video
  (verify across cases in the phase).
- **Doctor delivery rule (clarified by the owner 2026-07-03):** everything in **ONE message** — the file(s)
  (video / PDF / ultrasound screenshot where the sonographer saw it + the conclusion) + the **FULL
  description/conclusion in RUSSIAN below, 100% complete** (text = not a summary but the whole meaning of the
  file), so the doctor **does NOT open the file at all**. **The filename says briefly WHAT it is** (organ/type:
  "kidney", "pelvis", "cytology"), **WITHOUT the girl's name** (her topic already sets that). An ultrasound
  conclusion also arrives as a SCREENSHOT/photo of a PDF, not only a clean PDF. (Extends the delivery form,
  foundation §11.)
- **Conveyor-1 Design — re-check on real samples in `others/harvest/data`:** does the girl have an ultrasound
  conclusion in the files (in addition to the video), what do the forms/conclusions look like. The full required
  catalog of analyses + ultrasound is in `apps/lab/features/board/panels.py` (per-program); 897 PDFs in the
  folder are mostly image scans (no text layer) → full reading = Gemini in the phase, not by hand.
- **The analyses + ultrasound catalog EXISTS, per-program (a correction of an earlier note):** a hard checklist
  in `apps/lab/features/board/panels.py` → `PANEL_ITEMS[LabProgram]` (English keys — which is why an earlier
  Russian grep missed it; I was wrong that "there is no list"). Ultrasound per program: **Surrogate** =
  pelvis/abdomen/kidneys+bladder/thyroid/breast (5); **Donor** = `us_pelvis_afc` (pelvis + antral follicle count)
  + breast + an AMH analysis; **Surrogate+Donor** = the 5 surrogate + AMH + smears + fluorography. Surrogate
  analyses: CBC, blood group + Rh, HIV/hep B/C/syphilis, PCR gono/urea/trich/myco/chlam, PAP, TORCH
  (toxo/rubella/CMV), TSH/T4/T3/anti-TPO/prolactin, coagulogram, glucose/HbA1c/HOMA-IR, bilirubin/ALT/AST.
  `document-reader` reads a CONCRETE form generically (norms FROM the form, §9А(в)); slotting matches what was
  read to these slots. Verified forms: DiaLab cytology, Zilola blood group.

## READ-FIRST (next session)
- `.claude/rules/process.md` + the `dev-design`/`dev-plan` skill + `CLAUDE.md`.
- `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` — the foundation (all of it).
- Detailed flow behaviour (until replaced): `docs/development/plans/2026-06-18-lab-system-unified-design.md`
  §4/§5/§4.7a (manager+lab), §13 (doctor). Archive/reference only.
- Code anchors: `libs/llm/mcp/` (MCP framework) · `libs/llm/engine/` (engine, document_reader,
  normalizer_surface, pools) · `ai/surfaces/lab-operator/` + `ai/mcp/document-reader/` (brain templates) ·
  `ai/common/rules/messaging.md` + `purchase-control.md` · `apps/lab/` (reference impl) · `apps/potential/`
  (tracks, fold, candidate_events) · `libs/llm/gemini/` (Vertex client, today a dev-only text reviewer — the
  multimodal path is net-new) · `call_bot.managers` (mig 001 + 017).

## harvest — DONE 2026-07-02 (reference)
Result: 2000 messages · 1328 files · 29 GB in `others/harvest/data/` (LAB, git-ignored, NOT in git). Script
`others/harvest/harvest.py` (Telethon, resumable: `send-code`→`sign-in`→`dialogs`→`participants`→
`messages --limit N`). Group "Первичка Узбекистан" (id=4871337970). `roles.json` labelled by the owner (incl.
2 former managers = manager). ~65 direct media→verdict pairs, donor threads exist, AMH inside the PDF panels,
74 ultrasound videos (29.5 GB). The full golden-set/stitching is done inside the phases. The how-to detail is
in the harvest script + git log.

`NEXT:` **Conveyor-1a · Post-work** (fresh session, `dev-post-work`). Execute is DONE (16 TDD tasks +
owner decisions + code-review fixes on `master`, full suite green, NOT deployed). The Post-work briefing —
the gate chain, the LAB real-vision acceptance checks, golden-set seeding, and the owner item F7
(content_hash hashing) — is in "## NEXT — Conveyor-1a · Post-work" above.
