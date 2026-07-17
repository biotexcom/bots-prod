# Observer action precedents (RAG over actions) — ROADMAP (future project)

> Date: 2026-07-17 · Status: **ROADMAP / future project** (NOT being built now).
> A separate project with its own Design→Plan→Execute→Post-work cycle — third sibling of
> `2026-07-02-ai-verdict-design.md` and `2026-07-17-behavior-patterns-roadmap.md`. It does
> NOT affect current work — nothing in the conveyor phases depends on it; this file only
> preserves the owner-agreed direction (recorded 2026-07-17, f7→f8 probe-review session).

## 0. Goal (owner's words, distilled)
Embed the observer's SITUATIONS and ACTIONS, so that on a new situation the brain
retrieves similar PAST situations — "what did similar cases lead to, what was asked, what
the doctor decided" — and uses them to give the doctor a READY decision immediately
instead of asking extra questions. The ai-verdict idea ("model proposes the verdict, the
doctor confirms"), generalized from verdicts-by-analyses to ALL observer behaviour: what
to propose, whom to relay to, which single question to ask, which complaint to raise.

## 1. Precondition — the fate-table corpus from prod
The training pairs are "situation → what the brain proposed → what the human did"
(confirmed / edited to WHAT / cancelled). That substrate is ALREADY being written by
shipped/locked code — nothing extra to collect:
- `call_bot.observer_proposals` (f7): every proposal with kind, payload, trigger span,
  brain_version, model, and its FATE (`confirmed` / `edited_confirmed` + `edit_diff` /
  `cancelled` / `superseded` / `expired`, `wrong_role_presses`);
- f8 adds the designated-presser columns (who was chosen to press, by which criterion,
  the brain's one-line rationale) — the rights-protocol improvement loop;
- decisions carry non-empty motivation (the §9А "no verdict without substance" invariant);
- the girl's own history is already injected per-topic (HISTORY) — this project adds
  memory ACROSS girls ("how similar cases went").
The table starts filling only when the conveyor lives on prod → start AFTER volume
accumulates (same precondition family as ai-verdict's §9А corpus).

## 2. Shape (owner-agreed direction; details at the project's own Design)
- **ONE retrieval layer, shared with ai-verdict — never built twice.** The ai-verdict
  design §4 already fixes it: Postgres + pgvector in the existing DB (no dedicated vector
  product), hybrid search (hard SQL eligibility filters + semantic similarity), careful
  retrieval only (Nature Medicine 2026: bad RAG harms a strong model — relevance measured
  separately, the judge may ignore retrieved items). This project EXTENDS the indexed
  unit set: clinical cases (ai-verdict) AND observer action episodes (this file).
- **Unit of indexing:** a normalized situation description (who wrote what kind of thing,
  girl context, files involved) + the action taken + its fate. Embeddings are DERIVED
  data — computed retroactively over the whole accumulated corpus at start; nothing is
  lost by not embedding today (raw truth is what cannot be recovered, and it is captured).
- **Serving:** top-k precedent actions injected as ADVISORY context into the observer's
  turn ("in similar situations the doctor ruled X / the confirmed action was Y") — the
  judge (frontier Claude) stays un-fine-tuned, exactly per the ai-verdict rule; the §4а
  option (fine-tune small embedding/reranker models on our pairs) applies to this corpus
  identically.
- Precedents are HINTS to the brain, never auto-commits — every action still lands as a
  proposal with buttons (the standing guess-first + confirm safety net).

## 3. Expected wins (owner-confirmed intent)
1. Fewer questions to the clinic: the brain's FIRST guess is right more often, because it
   has seen how the same doctor handled the same shape of situation before.
2. Consistency: recurring case shapes (the doctor's own recurring formulas — e.g. the
   «нужна консультация эндокринолога» family) get recognized and proposed uniformly.
3. The improvement loop closes: edit_diffs and cancellations become hard negatives —
   the corpus teaches exactly where the brain guessed wrong.

## 4. Relation to the sibling roadmaps
- `2026-07-02-ai-verdict-design.md` — CLINICAL precedents (case → ruling). This project
  reuses its retrieval layer verbatim and adds the ACTION corpus. Neither depends on the
  other to start, but if both run they share one pgvector layer by design.
- `2026-07-17-behavior-patterns-roadmap.md` — TEMPORAL habits (person → timing). Same raw
  substrate (capture/fate tables), different axis; no dependency either way.

## 5. When
After the conveyor is on prod and the fate table has volume (§1); owner triggers it
explicitly. Backlog row: `docs/development/backlog.md` → medtrack section →
"Прецеденты действий наблюдателя".

## Self-verify (gate — Plan hook; genre = roadmap, gates mapped honestly)

- **GROUND-TRUTH** — §1's substrate claims verified in code this session: the fate table
  columns (kind/payload/fate/edit_diff/wrong_role_presses/brain_version) read live in
  probe rows (`libs/flows/observer_proposals.py::ProposalRow`); designated-presser
  columns are a LOCKED f8 hand-off item (rights protocol item 7); the motivation
  invariant is `record_response` code per foundation §9А.
- **CROSS-REFS** — backlog row ↔ this file ↔ the two sibling roadmaps (§4; both files
  exist) ↔ the ai-verdict design §4 retrieval decisions this file defers to; the f8
  hand-off's improvement-loop item points at the same columns.
- **PATH-PIN** — referenced paths exist (checked 2026-07-17):
  `docs/development/plans/2026-07-02-ai-verdict-design.md`,
  `docs/development/plans/2026-07-17-behavior-patterns-roadmap.md`,
  `libs/flows/observer_proposals.py`, `docs/development/backlog.md`.
- **BLAST-GREP** — a roadmap: zero code changes; repo grep for `action-precedents` finds
  only the backlog row and this file.
- **REUSE-CATALOG** — reuse is the document's core rule: ONE retrieval layer shared with
  ai-verdict (§2 bans building it twice), existing Postgres/pgvector decision inherited,
  existing capture/fate tables as the corpus; no new mechanism proposed.
- **OBSERVABILITY** — the project's own Design defines serving metrics (ai-verdict §4
  already mandates recall@k/MRR measured separately via DeepEval); today's only live
  claim (pairs being captured) is observable in the named tables.
- **ERROR-SURFACING** — precedents are advisory and land as button-gated proposals (§2):
  a wrong precedent costs one ✏️/◀ press and becomes a recorded hard negative — errors
  surface through the existing fate/improvement loop, never silently.
- **RED-FIXTURES** — N/A for a roadmap (no code, no tests); the future phase writes its
  own RED fixtures at its Plan stage per the standard cycle.
