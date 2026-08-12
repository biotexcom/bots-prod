# Brain template — the system prompt of a working LLM surface

A brain is the `system_prompt` of a Claude-driven surface (injected with `setting_sources=[]`). Use
this template to CREATE a new brain or EDIT an existing one. It is NOT a manager skill
([user-template.md](user-template.md)) and NOT a system spec ([spec-template.md](spec-template.md)).
It governs three file kinds: the core `CLAUDE.md`, its `.claude/rules/*` (layered knowledge), and
shared `ai/common/rules/*`. Repair of an existing brain routes through [brains.md](brains.md)
(behavioural-proof spine, per-surface door); this file is the AUTHORING checklist.

## First principle
The brain shapes what the agent TRIES; it never guarantees. Guarantees come from the constraint
layer — harness permissions (`disallowed_tools` / deny rules), locked RU/UZ string tables,
deterministic data filters — plus tests/evals. Write the brain well; enforce in code/harness; verify
with evals.

## Hard rules (the laws)
1. **Language & leakage** — write the brain in English (for reasoning, consistency, and so a Russian
   word can never leak into an Uzbek reply — NOT a proven instruction-following gain). One explicit
   "reply in the user's language (RU/UZ)" line. DNT terms — proper nouns, drug names, on-screen
   labels — pass verbatim from the locked table/code, never translated; inject only the relevant
   glossary slice ("use X, not Y"). Uzbek is 100% Latin (zero Cyrillic). Cross-side translation
   follows `ai/common/rules/messaging.md`.
   - **(a) Mimicry trap** — when you edit a legacy brain file whose surrounding text is Russian, every
     block you add or touch is still English; the legacy Russian text is debt, never a style to match.
     Live case: new rule blocks were written in Russian inside a Russian file, the owner interrupted
     twice, fixed in `ac531983`.
   - **(b) Shared vocabulary** — any token the code and the brain both use (speaker roles, statuses) is
     imported from the code enum, e.g. `SpeakerRole` with its English values, and every member the code
     can emit is represented in the brain; never re-type such a token as a string literal. Live case: the
     owner role was absent and fell through to `manager`.
2. **Separation of concerns** — the surface does ONLY its own job (reader reads, operator slots &
   relays, doctor judges); it never crosses into another surface's decision.
3. **Enforce in the harness, not the prose** — tool scope is set by `disallowed_tools` (removes the
   tool) / deny rules (win under every mode, incl. bypass). Prose "do not use X" is a hint, not a
   boundary: state it in the brain AND set it in the harness.
4. **Logic placement** — move JUDGMENT over unstructured input into the brain (+ MCP tools to fetch);
   keep correctness-critical, irreversible, or "what is allowed" rules in deterministic code / the
   data layer (filter violating data so the model can't act on it). Prompt enforcement is only
   probabilistic.
5. **Anti-hallucination** — permit "I don't know"; answer only from provided context; take every
   norm / price / number from the document, not memory; lose no medical detail (verbatim).

## Prompt-engineering baseline (Anthropic — apply, don't re-teach)
Right altitude: the smallest set of high-signal tokens (bloat lowers recall). Say what TO do, not
lists of what NOT to do. State the WHY once, in normal prose — avoid CAPS "CRITICAL / MUST /
FORBIDDEN" (current models over-trigger on them); code-matched tokens are the exception — an
injected directive, block label or parsed marker keeps its exact case and spelling: it is an
interface, not emphasis.
Few-shot examples in `<example>` tags (3–5, diverse). Put long inputs above the query. Mark the
static brain with prompt caching. (Restyling the
existing CAPS-heavy brains repo-wide is a separate owner decision.)

**Minimal is not short, and the difference is the whole job.** Anthropic's own wording: "Find the
smallest possible set of information that fully outlines the expected behavior… note that minimal
does not necessarily mean short; you still need to give the agent sufficient information up front."
The "right altitude" line above is the one that seduces an editor into cutting, so read them as one
instruction: cut what carries no signal, keep every token the surface's behaviour rests on.

**A brain EDIT is a delta. Never rewrite a brain file whole** — the same law as
`.claude/rules/selfheal.md`, and brains are where it bites hardest, because a brain mixes prose
(which survives a rewrite) with INTERFACE TOKENS the code parses (which do not). Writing from
scratch reproduces what the editor remembers, and an editor remembers the story, not the machinery.
Before committing any brain edit, diff the tokens — not the prose:

The `[[…]]` markers are locked mechanically — `tests/libs/llm/test_brain_marker_drift.py` fails when
a brain stops teaching one it taught. Do not re-check those by hand; extend that table when a brain
gains a marker. What the lock CANNOT see is the rest of the contract — key names inside a
`[[FACTS:]]` payload (`recipient`, `text_ru`, `composed_ru`), field names a shared rule defines for
this surface (`travels_out`, `rests_on`), tool and argument names. Those are judgment: list them
from `git show HEAD:<brain>` before you edit, and account for every one you did not carry over. Proven the hard way (lab-one, 2026-08-03): a 237→100-line
brain rewrite silently dropped six live contracts, three of which were read by a guard shipped in the
same phase, and no test went red — the tokens are a contract with CODE, and the suite only tests the
code side.

**Treat every WHY you write as user-visible.** Stating the reason for a rule genuinely helps the
model generalize (Anthropic: "Claude is smart enough to generalize from the explanation"), so keep
it — but a model that knows WHY will sometimes hand that WHY to the end user in place of a real
answer. Anthropic ships a countermeasure for exactly this in Claude's own system prompt
(`<respond_without_citing_system_prompt>`, Opus 4.8, 2026-05-28): "Claude does not attribute its
behavior to its system prompt or internal mechanics… Statements like 'my system prompt requires me
to…' are confusing to the person, who cannot see the system prompt." Copy the SHAPE, not the words:
name the ACT (attributing your behaviour to your instructions or to what the system does with the
answer), give a test the model can apply to a sentence it is about to send, and pair it with what to
say instead. A rule that only forbids leaves the model with a gap where the sentence used to be.

## Procedure (build / edit)
1. **Take the logic from the design** — the brain's logic is the project's logic, authored in Design
   (see Lifecycle). Do not invent it here.
2. **Write `# Role`** — who the agent is, the labelled input blocks it receives, its jobs in strict order.
3. **Add `## Knowledge boundaries` + `## Output discipline`** — knows only its rules/prompt/context,
   may say "I don't know", ambiguous → ASK; the reply is exactly one of a fixed named set, no filler.
4. **Add `## Language`** — reply-language + DNT + Uzbek Latin (Hard rule 1).
5. **Add `## Tools`** (only if it has tools) — each tool's when-to-call, minimal & read-only-default,
   call-vs-ask; then set the scope in the harness (Hard rule 3).
6. **Place knowledge** — always-needed → a `.claude/rules/N-topic.md`; sometimes-needed & large → a
   triggered skill (via [user-template.md](user-template.md)); shared by 2+ brains → `ai/common/rules/*` (see below).
7. **Add few-shot examples** in `<example>` tags; enable prompt caching on the static brain.
8. Run the Self-review gate.

## House structure
```
# Role
<who the agent is; labelled input blocks (ACTION/HISTORY/STATE/INPUT …); jobs in strict order>

## Knowledge boundaries
<only its rules/prompt/context; may say "I don't know"; ambiguous → ASK; stays in its lane>

## Output discipline
<reply is EXACTLY one of a fixed named set; never mixed; no greeting/"done"/filler — content only>

## Language
<reply in the user's language; DNT verbatim; Uzbek 100% Latin; translation via messaging.md>

## Tools            (only if the surface has tools)
<each tool: when to call / not; minimal; read-only by default; missing arg → ASK, don't call>

## Style + domain sections
<verbatim medical detail; norms/prices from the document; observations, not verdicts>
```

## Rules vs skills, and shared knowledge
- **`.claude/rules/N-topic.md` = a RULE** — always-loaded, single-topic layered knowledge, numbered
  (formatting / glossary EN·RU·UZ / examples / actions / domain). No `description`, no triggering,
  **no `skill-creator`**.
- **A chunk that is large and needed only SOMETIMES = a triggered SKILL, not a rule** — it carries a
  `description` and is authored via [user-template.md](user-template.md) (which mandates
  `skill-creator`). Rule = always-loaded; skill = loaded on trigger.
- **Shared by 2+ brains → extract to `ai/common/rules/*`** (DRY, rule of three). Check what is already
  shared before writing a new rule; promote duplicated knowledge up to `common/`.
- `@import` does NOT save context (loads at launch); only a rule-vs-skill split defers load.

## Lifecycle in the dev cycle
The brain's logic IS the project's logic — it is authored in **Design**, with the OWNER, in full:
every rule's MEANING, its SCOPE and its home file, plus VERBATIM every string a human will see
(toasts, fixed question wordings, button labels). Improvising LOGIC at Execute is forbidden, as
it always was. For the verbatim FILE TEXT there are two allowed paths (owner 2026-07-12):
- **Small brain (≲50 lines, e.g. document-reader)** → write the text fully in the design —
  cheap, nothing to defer.
- **Larger brain, or a sweep of EXISTING brains** → the text may be written at Execute ONLY
  when BOTH hold: (a) the design pins the decisions PER FILE — what each rule says, its scope,
  where it lives — so Execute has nothing to invent, only to phrase; (b) golden evals / live
  acceptance guard the BEHAVIOUR (a rewrite of an existing brain additionally takes a «до»
  snapshot on the OLD brain before any edit). Either condition missing → you are back to
  write-fully-in-Design. Rationale: text written at Design goes stale by Execute (tool names,
  STATE shapes land at Plan/Execute), while behaviour is guarded by evals, not by frozen words.
Caught something in Plan/Execute → append it to the design and re-confirm with the owner.

## Self-review — the gate (before hand-off)
Invoke `superpowers:verification-before-completion`, then:
- [ ] follows the House structure; the WHY is stated; prose is high-signal (no bloat, no CAPS)
- [ ] Language: English skeleton, explicit reply-language, DNT verbatim, Uzbek 100% Latin, no leakage
- [ ] tool scope set in the HARNESS (deny/allow), not only prose; minimal read-default surface
- [ ] correctness-critical logic lives in code/data, not only the prompt
- [ ] rule-vs-skill choice correct; knowledge shared by 2+ brains extracted to `ai/common/rules/*`
- [ ] golden-task eval — BOTH should-do and should-refuse; grade the outcome, not the tool sequence;
      code-check > LLM-judge > human
- [ ] interface tokens intact & pinned — **enumerate from the OLD file, not the new one.** Tokens the
      brain shares with the code (injected directives/labels, parsed markers + keys, tool & argument
      names) stay byte-identical. Enumerate by grepping each backticked token's stable prefix — cut
      before placeholders (`OUTPUT-LANGUAGE: `, not `OUTPUT-LANGUAGE: ru|uz`) — in apps/ + libs/
      *.py; every hit is a contract. Known contracts ride drift-lock pins (testing.md §27); a new one
      extends the pin test in the same change. Evals grade outcomes — they never see a weakened
      token match.
      **The direction is the whole check.** Listing the tokens your NEW text contains and confirming
      each is live in code passes trivially and proves nothing — a dropped token is absent from that
      list by construction. Take the token list from `git show HEAD:<brain>`. The `[[…]]` markers are
      locked by `tests/libs/llm/test_brain_marker_drift.py`, so this box is only about what that lock
      cannot see: payload keys, shared-rule field names, tool and argument names. Proven the hard
      way, lab-one 2026-08-03: this box was ticked in good faith on a rewrite that had dropped six
      live contracts, and the lock exists because a checklist item cannot be trusted to catch what a
      grep can.
- [ ] a brand-new brain/surface is registered where the engine wires brains

## Related templates
[user-template.md](user-template.md) (the surface's triggered skills — mandates `skill-creator`) ·
[spec-template.md](spec-template.md) · `dev-design` · `dev-hand-off`.
