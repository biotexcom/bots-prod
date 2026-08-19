---
name: webapp-audit
description: Audit webapp code across all 7 webapp dimensions using parallel subagents. Check architecture, styles, forms, performance, SDK usage, and testing checklist.
---
Audit webapp code by launching 7 parallel subagents — one per dimension. Each subagent reads that dimension's parts of the `building-webapps` group, reads all webapp/ code, and reports violations.

## Steps

1. **Launch 7 subagents in parallel** (one Agent call per skill, all in background):

   For each dimension, spawn an Agent with this prompt template:
   ```
   You are auditing webapp/ code against the [DIMENSION] rules.

   1. Read [PARTS] — every part named for this dimension below
   2. Read all .js, .css, .html files in webapp/ and webapp/src/
   3. Check every file against those rules
   4. Report in this format:

   ## [DIMENSION] Audit
   **Issues found: N**

   | # | File:Line | Issue | Severity | Fix |
   |---|-----------|-------|----------|-----|
   | 1 | src/api/client.js:15 | Missing error handling | HIGH | Add try/catch |

   If no issues: "No violations found."
   ```

   Dimensions to audit — each names the parts its subagent reads. All paths are
   under `.claude/skills/building-webapps/` unless stated otherwise:
   - `architecture` — every `architecture*.md` part — folder structure, API→State→UI, component pattern, destroy()
   - `styles` — every `styles*.md` part — TG theme vars, safe areas, viewport height, touch targets
   - `vanilla JS` — every `js.md` / `js-*.md` part EXCEPT `js-perf*` — ESM patterns, async, AbortController, no deprecated APIs
   - `Mini App SDK` — every `miniapp*.md` part under `.claude/skills/building-telegram-bots/` — SDK lifecycle (ready/expand), MainButton, initData auth, version checks
   - `forms` — every `forms*.md` part — inputmode, 44px targets, 16px font, validation, keyboard scroll
   - `performance` — every `js-perf*.md` part — layout thrashing, event delegation, passive listeners, composite animations
   - `testing` — every `webapp-testing*.md` part — static checklist verification (ready() exists, destroy() exists, novalidate, etc.)

2. **Wait for all subagents to complete**

3. **Collect results** and show unified summary:

   | Skill | Issues | HIGH | MEDIUM | LOW |
   |-------|--------|------|--------|-----|
   | architecture | ... | ... | ... | ... |
   | styles | ... | ... | ... | ... |
   | ... | ... | ... | ... | ... |
   | **Total** | **N** | **N** | **N** | **N** |

4. **Fix HIGH issues** — apply fixes directly

5. **List manual testing items** from webapp-testing checklist that can't be verified statically
