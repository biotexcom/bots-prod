---
name: dev-system-spec
description: Use when writing, updating, or syncing a feature's TECHNICAL system spec under docs/system/apps/<proj>/ or docs/system/libs/<code-path> — whenever a feature's behaviour, screens, data, or flows change. The developer-facing half of the spec pair.
---

# System spec — the technical twin

The system spec is the LIVING technical reference for one feature: every screen→file,
data shape, branch, invariant. It is the developer-facing half of the spec pair; the
manager-facing half is the skill in `ai/` (see `dev-manager-skill`).

## Where it lives
- App feature → `docs/system/apps/<proj>/<feature>.md`.
- Shared `libs/` code → `docs/system/libs/<exact package path>.md` (mirror the code tree).
- One file = one feature. New feature → new file; never bloat an existing one.

## Hard rules (non-negotiable)
1. **All technical detail lives HERE, and only here.** The manager skill carries ZERO
   technical tokens (drift-locked): file, symbol, column, enum, event, branch → system spec.
2. **English only** — prose, headings, tables. The ONE exception is a verbatim on-screen
   string you quote (button / popup / any user-facing functional text), and it MUST appear
   as its FULL language pair `RU «…» / UZ «…»` (plus every future UI language) — never a
   bare single language. Prefer `emoji + English meaning` (`🟢 Done`, `◀ Back`); quote the
   literal pair only when the exact wording carries behaviour.
3. **Source of truth is the CODE.** `grep`/read it — never invent. Something planned but
   absent from code is marked `does not exist in code (grep empty)`, never written as live.

## Procedure (build)
1. **Read the code first** — handlers, services, renderers, models, migrations. List every
   user-facing surface and the symbol that produces it.
2. **Map Screens ↔ files** — one table row per surface → `path.py::symbol`.
3. **Document state + events** (if stateful) — enum transitions and every payload key.
4. **Walk every branch** — each flow, edge case, invariant, each citing `file.py::symbol`.
5. **Mark dead code** — symbols with no live caller, grep-verified.
6. **Write the footer** — `## Files` list + cross-links to sibling system specs.

## House structure
The line directly after the H1 is the spec's ONE-LINE description —
`docs/system/FEATURES.md` (generated feature index) extracts it; a spec without it is
flagged in the index debt counter (`specs without a description`).
```
# System — <feature>
Technical twin of the `<proj>:<feature>` manager skill. Source of truth: apps/<proj>/ code.
Cross-links: `system/<other>.md`, …

## Screens ↔ files
| Surface | File · symbol |

## State + events     (if stateful: enum transitions, payload keys)
## <flows / invariants / rules>   (each cites `file.py::symbol`)
## Dead code          (optional: dead symbols, marked "grep empty")
## Files              (footer: file list + cross-links)
```

## Lifecycle in the dev cycle
- Design — draft alongside the design doc.
- Plan — re-review ("what outcome did we miss?").
- Execute — FINAL task: 100% match with shipped code, then run the gate below.

## Self-review — the 100%-match gate
Invoke `superpowers:verification-before-completion`, then re-read the spec against the CODE:
- [ ] every surface the feature renders → a `file·symbol` row (nothing user-visible missing)
- [ ] every state transition + event/payload key documented
- [ ] every branch / edge / invariant covered, each backed by code
- [ ] every cited `file·symbol` re-grepped — exists, not stale or invented
- [ ] dead code grep-verified and marked
- [ ] prose English-only; quoted on-screen strings are full RU/UZ pairs
- [ ] no technical token leaked into the manager skill; no manager-only wording here
- [ ] `## Files` footer + cross-links current
- [ ] a brand-new spec added to the floor list in `tests/libs/docs/test_docs_system_structure.py`
Fix inline until the re-read is clean — only then update the hand-off.

## Related skills
`dev-manager-skill` (the paired half) · `dev-design` (upstream design doc) ·
`dev-hand-off` (file-naming convention, no-thin-docs rule).
