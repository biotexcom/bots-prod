# dry cards — libs/models zone

Shared data vocabulary — the value sets both projects persist and read. Split
out by PACKAGE (SKILL §4) because `cards-libs.md` sits at the house line cap.

## Contents
- `libs.models.trash_reasons` — the PIPELINE-side trash reason vocabulary

### libs.models.trash_reasons
`libs/models/trash_reasons.py`
**Card scope:** paths `libs/models/trash_reasons.py` · verified `9e51bc8fd`
- **Use when:** you write or read a `contacts_trash.trash_reason` value that the
  SYSTEM produced when a girl left the potential pipeline. Today that is one
  value, `PipelineTrashReason.ARCHIVED_BY_MANAGER = "archived_by_manager"`,
  written by `apps/potential/services/archive_service.py` and read by the
  call_bot phone-history query. It lives in `libs/` because both projects touch
  the same column from opposite sides and cross-project imports are forbidden.
- **Extension points:** a new pipeline-authored trash reason is a new member
  here — and, wherever a check asks "is this a valid trash reason", it joins the
  union with the call_bot enum rather than being copied into it.
- **NOT for:** what a TRAINEE presses in the call flow — that is
  `apps.call_bot.models.enums.TrashReason` (rejected · wrong_gender ·
  dead_number · not_exists · wrong_number) and it stays app-local. The two enums
  are deliberately separate because their ORIGIN differs (LOCKED §21); they are
  combined only at the point a check needs both, e.g. `HISTORY_TRASH_REASONS`.
  `duplicate` is deliberately absent: the 12 production rows carrying it are
  deleted by the phase's data job and no writer emits it.
