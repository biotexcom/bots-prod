# Step ledger — conveyor-1-fix-2a (Design session, 2026-07-08)

Prior ledgers (obzvon-1 Post-work; earlier phases) are in `git log`. This session:
`dev-design` §1–§11 over the fix-2a slice of the round-2 live-acceptance fixes.

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL (13 render/brain/UX items); full chain run.
- [x] Step 2 (Appetite): DONE — ~1 day; round-2 polish, no new package/service/migration.
- [x] Step 3 (Discover): DONE — read-by-hand of the two brains (`dialog-output.md`, `8-producer.md` + rules `1..7`), the lab board/service/topic layer (`render.py`, `intake_render.py`, `templates.py`, `board/handlers.py`, `board_service.py`, `send_service.py`, `topic_sweep_source.py`) and git history (round-1 `lab-fix1`/`lab-fix2` shipped `4f8aab87`→`cd8281ec`). **External-dependency checks:** NONE external — every change is in-repo. Load-bearing facts verified from OUR code, not memory: (a) global `parse_mode=HTML` + the safe `md_to_telegram_html` escaper — `libs/telegram/markdown_html.py:1-70` + `libs/providers/infra.py`; (b) `format_full_text_block` accordion helper — `templates.md §13`; (c) Telegram topic APIs (`createForumTopic`/`editGeneralForumTopic`/`pinChatMessage`) already used by the shipped `TopicService`/`send_service`. **Spike:** none — no external model/format bet in fix-2a (the Sonnet/Gemini spikes belong to fix-2b). **0 research agents** (owner-confirmed — pure local read).
- [x] Step 4 (Define): DONE — §1 context / drivers / success / out-of-scope.
- [x] Step 5 (Clarify): DONE — forks closed WITH the owner: two-phase split (2a first); item 5 = default-collapsed (`expanded=False`); item 6 = **6-fast** eager topic; item 14 = card→HTML via `md_to_telegram_html`; item 15 = **REROUTE** (not remove) girl-less questions into General «Анализы».
- [x] Step 6 (Brainstorm): DONE — options weighed inline: item 6 eager-vs-optimistic, then 6-fast-vs-6-simple; item 5 native-accordion-vs-default-collapse.
- [skip] Step 7 (Decide matrix): SKIPPED — every open call was 2-option / one-dominant-criterion; reasons stated in §2 / §4 (no ≥3-option × ≥4-criterion decision).
- [x] Step 8 (Grill): DONE — §5 pre-mortem + red-team + inversion; 7 failure scenarios + mitigations + 2 required tests.
- [x] Step 9 (Write): DONE — `docs/development/plans/2026-07-08-conveyor-1-fix-2a-design.md` §1–§8 (owner-reviewed item-by-item; §4.15 corrected reroute; §4.6 6-fast).
- [x] Step 10 (Self-review): DONE — §6, passed (fixes folded inline).
- [x] Step 11 (Finish): DONE — doc approved by owner; ledger + hand-off (`NEXT: Plan`) + backlog rows written; committed (pre-authorized).
