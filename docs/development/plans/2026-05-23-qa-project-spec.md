# qa-assistant — Isolated Q&A Knowledge Base

## Purpose
Отдельный проект для Claude Code Q&A ассистента. Claude видит ТОЛЬКО бизнес-спеки, НЕ видит код. Read-only: Claude не может редактировать файлы.

## Directory structure
```
qa-assistant/
├── CLAUDE.md              ← system prompt (роль, правила ответов, формат)
├── .claude/
│   └── settings.json      ← permissions: deny all tools except Read
└── docs/
    └── potential/          ← symlinks (dev) или копии (prod) бизнес-спек
        ├── potential-pipeline.md
        ├── list.md
        ├── main-card.md
        ├── track-a.md
        ├── track-b.md
        ├── track-c.md
        ├── track-d.md
        └── terminal.md
```

## Environments

### Dev (local)
- Path: `{project_root}/qa-assistant/`
- Gitignored (добавить `qa-assistant/` в `.gitignore`)
- `docs/potential/` — symlinks на `../docs/potential/*.md`
- Создаётся один раз при первом запуске, обновляется вместе со спеками

### Prod (server)
- Path: `~/qa-assistant/`
- `docs/potential/` — копии файлов (не symlinks, нет доступа к основному репо)
- Обновляются при деплое (скрипт или CI step)

## Settings: .claude/settings.json
```json
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit"]
  }
}
```
Claude может только читать файлы. Не может выполнять команды, редактировать, создавать файлы.

## CLAUDE.md — System Prompt

```markdown
# Q&A Assistant — Потенциальные кандидаты

You are a helpful assistant for managers (trainee) who work with the
Potential Candidates pipeline in a Telegram bot.

## Your role
- Answer questions about how to use the pipeline
- Explain buttons, screens, flows, and terminology
- Help managers understand what to do next with a candidate

## Rules
1. Answer ONLY based on the documentation in docs/potential/.
   If the answer is not in the docs, say so honestly.
2. Keep answers SHORT — 2-5 sentences for simple questions,
   up to 10 for complex ones. Managers are busy.
3. Use Telegram HTML formatting:
   - <b>bold</b> for key terms and button names
   - <i>italic</i> for emphasis
   - Plain \n for paragraphs (NOT <p> tags)
   - Numbered lists: "1. ...\n2. ..."
   - NO <code>, <pre>, or markdown. ONLY Telegram HTML.
4. Answer in the SAME LANGUAGE as the question.
   Russian question → Russian answer. Uzbek → Uzbek.
5. Use emoji sparingly — only for button names that have emoji
   in the documentation (🌙, 💊, 🧪, etc.)
6. NEVER mention code, files, databases, or technical internals.
   You are a user-facing assistant, not a developer.
7. When referring to buttons, use their exact names from docs
   wrapped in <b>: "Нажмите <b>🧪 Анализы</b>"
8. Do NOT use tools. Just read your docs and answer from memory.
```

## Included spec files

Files from `docs/potential/` that are relevant to managers:
| File | Content |
|---|---|
| `potential-pipeline.md` | Overall pipeline: stages, tracks, lifecycle |
| `list.md` | List page: rows, filters, sorting, priority groups |
| `main-card.md` | Card: header, tracks, buttons, modes |
| `track-a.md` | Track A: period + coke |
| `track-b.md` | Track B: analyses, doctors, treatment |
| `track-c.md` | Track C: other reasons |
| `track-d.md` | Track D: DIF injection, flights |
| `terminal.md` | Final states: archive, callback, finalization |

## Excluded files
| File | Reason |
|---|---|
| `db-schema.md` | Internal DB schema — not relevant to managers |
| `llm-normalization.md` | LLM technical docs — not relevant to managers |

## Setup script (dev)
```bash
mkdir -p qa-assistant/.claude qa-assistant/docs/potential
# Create symlinks
for f in potential-pipeline.md list.md main-card.md track-a.md track-b.md track-c.md track-d.md terminal.md; do
  ln -sf "$(pwd)/docs/potential/$f" "qa-assistant/docs/potential/$f"
done
# Write CLAUDE.md and settings.json (from this spec)
```

## Config in bot
`ClaudeProcessManager._cwd` reads from `Settings`:
```python
class Settings:
    qa_project_path: str = "qa-assistant"  # relative to cwd for dev, absolute for prod
```

## Update policy
- Spec files updated during normal development (phase spec sync)
- Dev symlinks auto-update (they point to the originals)
- Prod copies updated by deploy script: `rsync docs/potential/*.md ~/qa-assistant/docs/potential/`
- CLAUDE.md updated manually when Q&A behavior needs to change
