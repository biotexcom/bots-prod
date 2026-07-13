---
name: dev-ai-brain
description: Use when creating or editing an LLM surface BRAIN — the CLAUDE.md system prompt plus its .claude/rules/* and shared ai/common/rules/* for a Claude-driven surface (normalizer, lab-operator, doctor, document-reader, qa-assistant). The system-prompt half of a surface — not a manager skill, not a system spec.
---

# AI brain — the system prompt of a working LLM surface

A brain is the `system_prompt` of a Claude-driven surface (injected with `setting_sources=[]`). Use
this skill to CREATE a new brain or EDIT an existing one. It is NOT a manager skill
(`dev-manager-skill`) and NOT a system spec (`dev-system-spec`). It governs three file kinds: the
core `CLAUDE.md`, its `.claude/rules/*` (layered knowledge), and shared `ai/common/rules/*`.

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
   triggered skill (via `dev-manager-skill`); shared by 2+ brains → `ai/common/rules/*` (see below).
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
  `description` and is authored via `dev-manager-skill` (which mandates `skill-creator`). Rule =
  always-loaded; skill = loaded on trigger.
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
- [ ] interface tokens intact & pinned: tokens the brain shares with the code (injected directives/
      labels, parsed markers + keys, tool & argument names) stay byte-identical. Enumerate by
      grepping each backticked token's stable prefix — cut before placeholders (`OUTPUT-LANGUAGE: `,
      not `OUTPUT-LANGUAGE: ru|uz`) — in apps/ + libs/ *.py; every hit is a contract. Known
      contracts ride drift-lock pins (testing.md §27); a new one extends the pin test in the same
      change. Evals grade outcomes — they never see a weakened token match.
- [ ] a brand-new brain/surface is registered where the engine wires brains

## Related skills
`dev-manager-skill` (the surface's triggered skills — mandates `skill-creator`) · `dev-system-spec` ·
`dev-design` · `dev-hand-off`.
