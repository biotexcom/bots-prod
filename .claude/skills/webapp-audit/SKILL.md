---
name: webapp-audit
description: Audit webapp code against all 7 webapp skills using parallel subagents. Check architecture, styles, forms, performance, SDK usage, and testing checklist.
disable-model-invocation: true
---
Audit webapp code by launching 7 parallel subagents — one per skill. Each subagent reads its skill + references, reads all webapp/ code, and reports violations.

## Steps

1. **Launch 7 subagents in parallel** (one Agent call per skill, all in background):

   For each skill, spawn an Agent with this prompt template:
   ```
   You are auditing webapp/ code against the [SKILL_NAME] skill.

   1. Read the skill: ~/.claude/skills/[SKILL_NAME]/SKILL.md and ALL files in its references/ directory
   2. Read all .js, .css, .html files in webapp/ and webapp/src/
   3. Check every file against the skill's rules
   4. Report in this format:

   ## [SKILL_NAME] Audit
   **Issues found: N**

   | # | File:Line | Issue | Severity | Fix |
   |---|-----------|-------|----------|-----|
   | 1 | src/api/client.js:15 | Missing error handling | HIGH | Add try/catch |

   If no issues: "No violations found."
   ```

   Skills to audit:
   - `webapp-architecture` — folder structure, API→State→UI, component pattern, destroy()
   - `webapp-styles` — TG theme vars, safe areas, viewport height, touch targets
   - `vanilla-js-modern` — ESM patterns, async, AbortController, no deprecated APIs
   - `telegram-webapp` — SDK lifecycle (ready/expand), MainButton, initData auth, version checks
   - `mobile-form-ux` — inputmode, 44px targets, 16px font, validation, keyboard scroll
   - `js-performance` — layout thrashing, event delegation, passive listeners, composite animations
   - `webapp-testing` — static checklist verification (ready() exists, destroy() exists, novalidate, etc.)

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
