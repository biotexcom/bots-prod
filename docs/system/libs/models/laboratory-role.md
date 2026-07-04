# Laboratory role — RETIRED (1c §4.9)

`ManagerRole.LABORATORY` and `Manager.lab_id` are GONE. A lab operator is no
longer a manager row at all: labs live in the `call_bot.lab_partners` DB
registry and operators in the `lab_partner_operators` whitelist — see
`docs/system/apps/lab/lab-partners.md` (the authoritative spec).

What remains of the old MED0 D7 design:
- `db/migrations/call_bot/017_managers_lab_id.sql` — the `managers.lab_id`
  COLUMN is still in place but DEAD (no reader); dropping it is a
  post-big-bang cleanup migration (database.md §19).
- Migration `019_lab_partners.sql` deleted the `role='laboratory'` rows
  (dev/LAB only; prod never had any).
- The MCP gate now models "no managers row": `ToolContext.role` is
  `ManagerRole | None`; `None` = a surface-authenticated caller (whitelisted
  operator) — role-gated tools are invisible to it
  (`libs/llm/mcp/server.py::_tool_visible`).

Retirement drift-locks: `tests/apps/lab/test_lab_registry_extinct.py` (the old
libs registry module is extinct), `tests/libs/models/test_enums.py::
test_laboratory_role_retired` (the enum value cannot silently return).
