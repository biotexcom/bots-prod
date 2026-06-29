# ai/ brain bundles — design (repo restructure phase 4)

**Status:** Design — structure + scope LOCKED with owner (2026-06-29). Ready for Plan.
**Date:** 2026-06-29
**Sequence:** phase 4 of the repo restructure (after `libs/` reorg → `apps/` move → `docs/`+process-rules). Do AFTER `libs/` reorg to avoid editing `libs/config.py` + the engine twice; otherwise independent.
**Scope:** give every LLM brain ONE repo-root home `ai/`, simplify the engine to load brains by path (no build script, no per-bundle `.git`, no generated bundles). Move ALL current brains — incl. the qa assistant. The brains' CONTENT is unchanged (pure relocation + engine wiring).
**Out of scope:** `docs/` inversion to `docs/system/<proj>/`; dissolving the spec rules (KEPT in `CLAUDE.md`, NOT deleted — owner reversal 2026-06-29) into the `dev-*` stage skills + a path-map rule (future `specs.md` pass); the `others/` repo-root catch-all; `doctor-operator` (unwired draft — moves with MED-DOC). See §11.

---

## 1. Goal

One obvious home for every brain (the prompt/skills driving each `claude -p` surface), and the smallest runtime: the engine points at a folder and reads it. No build step, no `.git` ceremony, no gitignored bundles, no generator script.

Today: brain sources scattered across `docs/**/system/normalizer/`, `docs/libs/vision/`, `docs/lab/system/normalizer/`, `docs/<proj>/*.md`; three build scripts in `scripts/`; four gitignored bundles at repo root (each its own git repo). This phase collapses all of that.

`libs/llm/` = engine CODE (Python, after libs-reorg); repo-root `ai/` = brain SOURCES (this phase). Distinct names by design.

---

## 2. Locked decisions (owner-confirmed)

- **`ai/` = content only** (markdown), three buckets: `common/` (shared, DRY) · `surfaces/` (user-facing brains) · `mcp/` (helper brains spawned by an MCP tool). No `brains/` wrapper (ai/ IS the brain home). The per-surface registry stays CODE in `libs/`.
- **Canonical layout per surface:** `CLAUDE.md` (main prompt) + `.claude/rules/*.md` (extra fragments). qa adds per-project skill folders (below). No `settings.json` in `ai/` — permissions are programmatic (§5).
- **No build, no `.git`, no bundles.** The engine reads the source folder and injects it: `system_prompt` from the brain files + `setting_sources=[]` (isolation) — verified §6. All 3 scripts deleted.
- **qa is IN this phase.** Its skills are authored directly in `ai/surfaces/qa-assistant/<proj>/skills/<feature>/SKILL.md` (one folder per project = one local PLUGIN, loaded via the SDK `plugins` option, auto-namespaced `<proj>:<feature>`). NO `plugins/` folder in the path, NO `specs-index` (skill descriptions ARE the table of contents). `setup_qa_assistant.sh` deleted.
- **The CLAUDE.md spec-sync block is KEPT — DO NOT DELETE it** (owner DECISION REVERSED 2026-06-29; supersedes the earlier "delete entirely / option B"). The docs-process-rules phase moved these blocks into `CLAUDE.md` `## Spec sync` (deferred to a future `.claude/rules/specs.md`); ai/ brain bundles leaves the spec governance in place. CAVEAT: the **ASSISTANT DELIVERY** block describes `setup_qa_assistant.sh`, which THIS phase deletes — so UPDATE that block's mechanics wording (point it at the `ai/surfaces/qa-assistant/` loader) rather than delete the spec rules. SPEC SYNC + ENGLISH SKILLS prose stays as-is.
- **Engine is ONE class** (`ClaudeProcessManager`), already parametrized per surface by `cwd` + flags. Only `_build_options` + `SurfaceConfig` change. No second engine.
- **Shared fragments** live once in `ai/common/rules/` and are referenced by path in each surface's config (concatenated into the prompt). `messaging.md` + `purchase-control.md` move now.

---

## 3. Target `ai/` tree (LOCKED)

```
ai/
├── common/
│   └── rules/
│       ├── messaging.md                       # ← docs/libs/normalizer/messaging.md
│       └── purchase-control.md                # ← docs/libs/normalizer/purchase-control.md
├── surfaces/
│   ├── potential-normalizer/
│   │   ├── CLAUDE.md                          # ← potential-normalizer-claude.md
│   │   └── .claude/rules/
│   │       ├── 1-formatting.md  2-glossary.md  3-examples.md  4-actions.md
│   │       └── 5-reason-quality.md  6-pipeline-knowledge.md  7-treatment.md
│   ├── lab-operator/
│   │   └── CLAUDE.md                          # ← docs/lab/system/normalizer/lab-operator.md
│   └── qa-assistant/
│       ├── CLAUDE.md                          # ← docs/qa/system/assistant-claude.md
│       ├── call/skills/<feature>/SKILL.md         # call:<feature>      (each <proj>/ = one plugin)
│       ├── potential/skills/<feature>/SKILL.md    # potential:<feature>
│       ├── qa/skills/<feature>/SKILL.md
│       ├── webapp/skills/<feature>/SKILL.md
│       ├── ad_telegram/skills/<feature>/SKILL.md
│       └── lab/skills/<feature>/SKILL.md
└── mcp/
    └── document-reader/
        └── CLAUDE.md                          # ← docs/libs/vision/document-reader.md
```

Per-surface contract:
- `system_prompt = CLAUDE.md + .claude/rules/*.md (sorted) + the common fragments listed in the surface's config`.
- qa only: `plugins = [ai/surfaces/qa-assistant/<proj> for each project]`, `skills="all"`.
- `setting_sources=[]` everywhere (nothing read implicitly from disk).

---

## 4. Move table (`docs/` → `ai/`)

| From | To |
|---|---|
| `docs/potential/system/normalizer/potential-normalizer-claude.md` | `ai/surfaces/potential-normalizer/CLAUDE.md` |
| `…-formatting.md` `…-glossary.md` `…-examples.md` `…-actions.md` | `…/.claude/rules/1-formatting.md … 4-actions.md` |
| `reason-quality.md` `pipeline-knowledge.md` `treatment.md` | `…/.claude/rules/5-reason-quality.md … 7-treatment.md` |
| `docs/lab/system/normalizer/lab-operator.md` | `ai/surfaces/lab-operator/CLAUDE.md` |
| `docs/libs/vision/document-reader.md` | `ai/mcp/document-reader/CLAUDE.md` |
| `docs/libs/normalizer/messaging.md` | `ai/common/rules/messaging.md` |
| `docs/libs/normalizer/purchase-control.md` | `ai/common/rules/purchase-control.md` |
| `docs/qa/system/assistant-claude.md` | `ai/surfaces/qa-assistant/CLAUDE.md` |
| `docs/<proj>/*.md` (manager specs; proj ∈ call, potential, qa, webapp, ad_telegram, lab) | `ai/surfaces/qa-assistant/<proj>/skills/<feature>/SKILL.md` |

`git mv` preserves history. Update the 1 backlog citation of `purchase-control.md` (MED-TREAT row) to `ai/common/rules/purchase-control.md`.

**Stays in `docs/`** (system specs, not brains): `docs/<proj>/system/**` twins, `docs/libs/{access,claude,mcp,topics}/`, `docs/libs/vision/read-file-service.md`, `docs/qa/system/{report,claude-code-errors-and-compaction}.md`, `docs/potential/system/normalizer/{analyses,history-scoping,potential-normalizer-lifecycle,program-panels}.md` (unwired drafts / code specs — not moved this phase).

---

## 5. Engine change (`libs/`)

ONE class, one method. Files (current paths; under `libs/llm/engine/` after libs-reorg):

- `libs/services/normalizer_surface.py` — `SurfaceConfig` gains source paths: `brain_dir` (the surface folder), `common` (shared fragments to fold in), `skills_roots` (per-project plugin roots; empty for non-qa). Drop `bundle_dir`.
- `libs/services/claude_process_manager.py::_build_options`:
  ```python
  return ClaudeAgentOptions(
      model=cfg.model,
      system_prompt=_read_brain(cfg),          # CLAUDE.md + .claude/rules/* + common fragments
      setting_sources=[],                      # isolation: nothing implicit from disk
      plugins=[{"type": "local", "path": r} for r in cfg.skills_roots],
      skills="all" if cfg.skills_roots else None,
      allowed_tools=allowed_tools,             # per-surface permissions, now programmatic
      mcp_servers=mcp_servers,
      session_store=store, resume=resume, max_buffer_size=_MAX_BUFFER_SIZE,
  )
  ```
  `_read_brain(cfg)` = `cfg.brain_dir/CLAUDE.md` + `sorted(cfg.brain_dir/.claude/rules/*.md)` + each `cfg.common` fragment (deterministic order).
- `libs/providers/claude_pools.py` — build configs with the new paths (into `ai/…`), no `bundle_dir` env lookup.
- `libs/config.py` — the brain paths point into `ai/…` (computed from one `ai/` root, or per-surface settings).

Per-surface permissions (old `settings.json` deny/allow, e.g. document-reader allows Read, lab-operator denies it) become programmatic `allowed_tools` in `SurfaceConfig`.

---

## 6. Verified SDK mechanics (2026 docs)

- **Nothing loads implicitly by default** — pass `setting_sources=[]` to load nothing from disk. With `["project"]` it walks UP every parent (CLAUDE.md/rules) and to the repo root (skills) — that is the leak we avoid. ([Claude Code features in the SDK](https://code.claude.com/docs/en/agent-sdk/claude-code-features))
- **System prompt can be injected directly** without CLAUDE.md files. (same page)
- **Plugins load skills from explicit local paths:** `plugins=[{"type":"local","path":…}]`; path = the plugin ROOT (parent of `skills/`); skills auto-namespaced by plugin name; multiple plugins; relative/absolute. ([Plugins in the SDK](https://code.claude.com/docs/en/agent-sdk/plugins))
- **`skills="all"`** enables discovered skills + adds the Skill tool. ([Agent Skills in the SDK](https://code.claude.com/docs/en/agent-sdk/skills))

One impl detail to confirm with a 10-min LAB spike at Execute: per-project plugins + `setting_sources=[]` enable skills as `<proj>:<feature>` (check the init message).

---

## 7. CLAUDE.md + tests

- **`CLAUDE.md`:** KEEP the spec-sync block (owner reversal 2026-06-29 — see §2). The SPEC SYNC + ENGLISH SKILLS governance stays in `CLAUDE.md` `## Spec sync`. The ONLY edit allowed here is UPDATING the **ASSISTANT DELIVERY** block's mechanics wording (it references `setup_qa_assistant.sh`, which this phase deletes) to describe the new `ai/surfaces/qa-assistant/` loader — NOT deleting the spec rules. Full re-homing into `dev-*` / a `specs.md` is still the docs pass (out of scope).
- **Drift-lock tests `tests/libs/docs/*`:** repoint the qa skill paths from the generated `qa-assistant/.claude/skills/*` to `ai/surfaces/qa-assistant/<proj>/skills/*/SKILL.md` if/where they assert on the moved skill files (the English-only / banner / no-dup checks keep enforcing the style mechanically). The manager-spec sources in `docs/<proj>/*.md` do NOT move; `SKILL_PROJECTS` over `docs/` is unaffected. This repoint is independent of the (now-cancelled) spec-block deletion.

This is the test repoint + the ASSISTANT-DELIVERY mechanics wording update — both because qa physically moves. The spec-sync governance itself is NOT removed.

---

## 8. Config / Docker / .gitignore

```
scripts/setup_potential_normalizer.sh  → DELETED
scripts/setup_surface.sh                → DELETED
scripts/setup_qa_assistant.sh           → DELETED
deployment/Dockerfile                   → remove the RUN setup_*.sh lines (no build step)
libs/config.py                          → brain paths → ai/…
.gitignore                              → drop potential-normalizer/ qa-assistant/ document-reader/ lab-operator/ (now ai/, tracked)
.env.test                               → *_PROJECT_PATH → ai/… paths
```

---

## 9. Risks / gotchas

- **Delivery mechanism change is behaviour-adjacent.** Filesystem auto-load → explicit `system_prompt`/`plugins` must reproduce the exact effective prompt + tools. Mitigation: a per-surface test asserting the assembled `system_prompt` equals the old concatenation and the tool set matches.
- **Spec block is KEPT, not deleted** (owner reversal 2026-06-29). The manager/system pair mandate + English-skills/RU-UZ authoring rules stay in `CLAUDE.md` `## Spec sync`; the drift-lock TESTS still enforce the style. Watch-out: the ASSISTANT-DELIVERY block names `setup_qa_assistant.sh` (deleted this phase) — update that block's mechanics wording to the `ai/` loader so it does not go stale; do NOT remove the spec governance.
- **`setting_sources=[]` does not block everything** — managed policy, `~/.claude.json`, auto-memory still load. Set `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` in the bot env. ([SDK page](https://code.claude.com/docs/en/agent-sdk/claude-code-features))
- **Old gitignored bundles** (`potential-normalizer/` etc. at repo root) must be removed on LAB/prod after the move — the deploy no longer creates them.
- **Normalizer rule order** preserved by the `1-…7-` prefix; verify the concatenated prompt matches today's CLAUDE.md + rules order.
- **qa skill discovery** — confirm per-project plugins resolve (LAB spike, §6) before relying on it.
- **libs-reorg interaction** — if it lands first, engine files live under `libs/llm/engine/`; re-point there.

---

## 10. Acceptance

- `ai/{common,surfaces,mcp}` exists, tracked in git; all brains (incl. qa) moved per §4.
- Each surface loads via the engine's `system_prompt` + `setting_sources=[]` (qa adds `plugins`); a per-surface test asserts prompt + tools match the pre-move behaviour.
- All 3 `setup_*.sh` deleted; Dockerfile runs no build step; no per-bundle `.git`.
- `CLAUDE.md` spec-sync block KEPT (owner reversal — not deleted); only the ASSISTANT-DELIVERY mechanics wording updated to the `ai/` loader; drift-lock tests repointed where qa skills physically moved and green.
- `libs/config.py` / `.env.test` / `.gitignore` re-pointed; full suite green (`pytest tests/`).
- No brain CONTENT changed (diff = relocation + engine wiring + the deletions/repoints above).

---

## 11. Out of scope

- `docs/` inversion to two roots `development/` + `system/<proj>/**` (+ `docs/system/libs/logging/logging-events.md`) — docs pass.
- Re-homing the (KEPT, not deleted) spec-sync guidance into the `dev-*` stage skills (Design forms → Plan expands → Execute writes → Post-work verifies) + a path-map rule — future `specs.md` docs pass.
- The `others/` repo-root catch-all (e.g. `contacts/`) — separate restructure item.
- `doctor-operator` (unwired draft `docs/lab/system/normalizer/doctor-operator.md`) — moves with MED-DOC.
- Any change to brain CONTENT, the report builder, or MCP tools.
</content>
