# conveyor-2-fix-2 — group dialog (F2-53 mechanism) — Execute plan

**Goal:** ship the unified group-dialog contract — free-form questions with no buttons,
ONE final message with a single blue «Подтвердить», button lift/return on later lines,
no bot-message deletion — plus its satellites: `[[REPLY:#id]]` (F2-12), the relayed-speech
composer (F2-45), service-message cleanup (F2-61), and the `donor_answer` fate kind with
the unknown-kind CLARIFY default (F2-06).

**Architecture:** all changes ride the existing engine seams: `libs/flows/brain_dialog.py`
(display path), `libs/flows/brain_markers.py` (marker grammar), the two group batch
runners, the observer fate hook, and `TopicGroupGuard`. Two NEW libs modules:
`libs/telegram/speech.py` (relayed-speech composer) and `libs/flows/group_confirm.py`
(single-blue-confirm keyboard + confirm-with-files poster + lift/restore helpers).
Brains are NOT touched — every brain-facing duty lands as verbatim text in the
Conveyor-5 case bank (tasks T14).

**Executor:** `dev-execute` (main context, TDD, one commit per task). NO subagents.

**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` §4.2 + §4.6 + §4.7.
**Ledger:** `others/acceptance/conveyor-2/conveyor-2-fix.md` (gitignored, LAB-only) —
F2-06 / F2-12 / F2-45 / F2-49 / F2-52 / F2-53 (+доп 1–3) / F2-61.

## Ledger-delta sweep (design §4.6 intake rule)

Swept 2026-07-24 (this Plan session): the newest ledger entries are F2-68 and F2-69
(both 2026-07-24) — both already dispositioned by the design (F2-68 → fix-4/fix-5;
F2-69 → deferred/polygon). NO entry newer than the design exists. Nothing to assign.

## Global constraints

- STRICT ENGLISH in code/comments/docs; user-facing strings ONLY via `_t(ru, uz)`.
- Line length ≤ 88 cols (ruff); `noqa` counts for C901/PLR0912/PLR0913/PLR0915 are a
  shrink-only ratchet — extract, never suppress.
- `libs/flows/brain_dialog.py` is at 936 lines of the 1000-line cap — new machinery goes
  to the NEW `libs/flows/group_confirm.py`, never inline.
- Marker symbols import from `libs/flows/brain_markers.py`; marker parse ORDER is a
  contract (value markers FIRST, `[[CONFIRM]]` LAST — F2-16); never reorder.
- Group sends/edits ride `GroupSender` (F2-21); `TelegramRetryAfter` is ITS alone; the
  session-level `TelegramTransientRetryMiddleware` retries only idempotent methods —
  no hand-rolled retry around `bot.*` (read `libs.telegram.transient_retry` card).
- Comments never cite ephemeral design sections — cite F2-xx ids or shas (repair 148).
- DM surfaces (potential producer dialog, QA) are byte-UNTOUCHED — F2-37 is fix-5.
- Brains (`ai/**`) untouched — polygon-only; the case bank is the carrier.
- `pytest tests/` is the one canonical green command (testing.md §1).
- After creating any new module: run
  `pytest tests/tooling/ tests/test_skill_size_drift.py tests/test_rule_guards_drift.py`
  (fix-1 habit — the three repo gates fire on ordinary work).
- New public `libs/` modules need a dry card + `uv run python -m
  tooling.dry.symbols.build_symbols` in the same commit.
- Living registries (rider R3): a task that adds a brain duty or a brain-text send site
  updates `tests/test_belt_coverage.py::BELT_ROWS` / `tests/test_brain_text_boundary.py::
  _BRAIN_TEXT_SITES` in the SAME commit.

## Skill audit trail (Plan §2)

- READ IN FULL: `python-idioms` (line-level style for all new code) ·
  `error-handling-patterns` (narrow catches, log-or-raise, fire-and-forget safety) ·
  `structured-logging` (event naming, contextvars, capture_logs) ·
  `python-testing-strategies` (AAA, AsyncMock at boundaries, factory fixtures) ·
  `telegram-features` + `references/messages.md` + `references/forum-topics.md`
  (ReplyParameters, deleteMessages permission matrix, undeletable service messages,
  colored buttons, album homogeneity) · `mock-telegram-server` (harness API — no new
  bot methods beyond mock coverage) · `async-python-patterns` (supervised
  fire-and-forget for the service-delete task) · `python-design-patterns` (functions
  first; seam callbacks over classes) · `python-layered-architecture` (libs placement
  for the composer + confirm poster) · `test-quality` (property tests for the new
  marker; its "when NOT" keeps handler tests at integration level).
- SKIPPED with proof: `postgres-patterns` (zero SQL/migration changes — `kind` column is
  plain text, ledger F2-06 scope line) · `redis-patterns` (only existing FSM-data keys;
  no new Redis structures — `seen_message_ids` rides the existing FSM blob) ·
  `fastapi-patterns` (no api/ routes touched) · `python-performance` (no hot path — all
  sends already paced by GroupSender) · `docker-*` (no deployment change) · webapp/js/
  ios skills (no webapp) · `telegram-webapp` (no Mini App).
- `context7`: not needed — no external library beyond aiogram, whose surface is verified
  against the INSTALLED package (probe below), the telegram-features skill, and the
  campaign's live probes (ПРОБЫ 1–7, Bot API 10.2 agent check in ledger F2-53/F2-61).

## External-API verification ledger (Plan §3)

All aiogram facts probed against the INSTALLED aiogram 3.29.1 / Bot API 10.1
(`uv run python` probe, this session, 2026-07-24):
- [x] `ReplyParameters` fields: `message_id`, `chat_id`, `allow_sending_without_reply`,
  `quote`, … — constructor verified; we use `message_id` + `allow_sending_without_reply=True`
  (a deleted reply target degrades to a plain send, never a failed send).
- [x] `InlineKeyboardButton.style` exists (colored buttons; `libs/telegram/colored_button.py`
  already fails fast on absence) — blue = `style="primary"`.
- [x] `ContentType` service members present in 3.29.1 (probe output): `NEW_CHAT_MEMBERS`,
  `LEFT_CHAT_MEMBER`, `CHAT_OWNER_LEFT`, `CHAT_OWNER_CHANGED`, `NEW_CHAT_TITLE`,
  `NEW_CHAT_PHOTO`, `DELETE_CHAT_PHOTO`, `GROUP_CHAT_CREATED`, `SUPERGROUP_CHAT_CREATED`,
  `CHANNEL_CHAT_CREATED`, `MESSAGE_AUTO_DELETE_TIMER_CHANGED`, `PINNED_MESSAGE`,
  `BOOST_ADDED`, `CHAT_BACKGROUND_SET`, `FORUM_TOPIC_*`, `GENERAL_FORUM_TOPIC_*`,
  `VIDEO_CHAT_SCHEDULED/STARTED/ENDED/PARTICIPANTS_INVITED`.
- [x] Delete permission matrix (telegram-features `references/messages.md`): bot deletes
  its own messages any age; other messages need `can_delete_messages` (GRANTED in all 3
  groups — live `getChatMember` 2026-07-24, hand-off «LOCKED decisions»);
  `forum_topic_created` / `*_chat_created` are UNDELETABLE by anyone.
- [x] `bot.send_photo` accepts `reply_parameters` (signature probe); `bot.delete_messages`
  caps at 100 ids (`delete_messages_chunked` already encodes it).
- [x] Album ∧ button impossibility + caption-on-last-renders-below: owner's live ПРОБЫ 1–7
  (ledger F2-53 §3 + доп), Bot API docs re-check 2026-07-22 (sendMediaGroup has NO
  reply_markup field). Single file + caption + button: WORKS (ПРОБА-7).
- [x] Bot default parse mode is HTML (`libs/providers/infra.py:93-94`
  `DefaultBotProperties(parse_mode=ParseMode.HTML)`) — a DM send WITHOUT an explicit
  parse_mode renders HTML; `GroupSender` methods pass explicit `parse_mode` (None = no
  parse) — group sites must pass `parse_mode="HTML"` for composed speech.
- No new-to-repo dependency surface → no consumer-shape probe needed beyond the above
  (aiogram is exercised repo-wide; every call shape used here already exists in the repo
  except `reply_markup` on `send_document`/`send_video` — plain Bot API params verified
  by the aiogram method signatures at T5 step 1's test run).

**Reuse catalog (Plan §3):** cards read: `cards-lab.md`, `cards-libs.md`,
`cards-libs-flows.md`, `cards-libs-llm.md`, `cards-libs-telegram.md` +
`docs/system/dry-registry.md` + `docs/system/dry-symbols/{libs,doctor,lab}.md` greps.
Nearest components: `brain_markers` (REPLY marker = its documented extension recipe),
`media_albums`/`dm_files` (album shapes — composed, not duplicated), `group_sender`
(extended with document/video keyboard params), `observer_proposals` (kind enum
extension per its card), `service_messages` (extended in place). Reused: `styled_button`,
`send_llm_text`, `md_to_telegram_html`, `partition_for_albums`, `input_media_for`,
`delete_messages_chunked`, `write_confirmed_fate`, `resolve_pending_row`. Probe: the
design's probe report `others/acceptance/conveyor-2/reuse-probe-2026-07-24.txt` covers
every fix-2 concept (reply marker · relayed speech format · service-message cleanup ·
single blue confirm); the only Plan-introduced concept beyond it — `donor_answer` kind —
is an enum-member extension of an existing carded module, not a new component (no re-run
needed).

## Norms & safeguards

- Logging: every new path emits structured events (below, per task); `manager_id`/
  `case_id`/`lab_id`/`flow_run_id` ride `log_extra` where present. New event names are
  snake_case and avoid the `*_started`/`*_completed` suffixes unless paired.
- Errors: narrow catches only; `TelegramBadRequest`+`TelegramNotFound` suppressed on
  routine strip/delete races at DEBUG; `TelegramForbiddenError` on service deletes pages
  ONCE per chat (F2-01 one-page pattern); fire-and-forget tasks ride a strong-ref set +
  done-callback.
- The confirm press path keeps its invariant chain: gate → toast → strip → record →
  fate; `outcome_ok` (C7) untouched.
- Keyboard carrier is ALWAYS the LAST posted message id of a confirm
  (`set_msg_id(pid, msg_ids[-1])` + `pending_by_msg_id` resolve by carrier).
- Mock parity: no new production `bot.<method>` beyond mock-server coverage
  (sendMediaGroup / editMessageReplyMarkup / deleteMessage(s) / sendDocument / sendVideo
  all routed) and no new update TYPE (service messages are ordinary `message` updates) —
  `/mock-sync` not triggered; F2-61 tests are guard-level unit tests on constructed
  `Message` objects (existing harness pattern in `tests/libs/middleware/
  test_topic_group_guard.py`).

## Clarify log (every ambiguity → resolution; nothing open)

1. **Blue button label.** RU «Подтвердить» is the owner's verbatim (F2-53 §3). UZ half
   «Tasdiqlash» — owner-CONFIRMED 2026-07-24 in chat («устраивает») after the Plan
   session's 🟡 flag. Both halves are settled wording.
2. **Album keyboard-carrier text** (2+ files → button as its own message): reuse
   `FlowPrompts.confirm_question()` («**Подтверждаешь?**» / «**Tasdiqlaysizmi?**») —
   no new wording invented.
3. **Lab relay speaker name** = the lab's name (`cfg.name`); `lab_partner_operators` has
   NO name column (mig `019_lab_partners.sql` — PK (lab_id, telegram_id) only). Icon 🔬.
4. **Lab confirm previews stay text-only** (no `confirm_files` seam on the lab): the
   glance files a lab RELAY_OUT answers are the operator's OWN messages already visible
   in the same topic — re-posting copies duplicates the screen. The doctor evidence
   files are non-adjacent (albums from the case snapshot) → posted with the confirm.
5. **Restore fires on POSTED and SILENT outcomes only.** FAILED keeps buttons lifted —
   the context question is unresolved until the retry turn lands (conductor retries on
   backoff; the eventual successful turn restores or supersedes). REBUILD loops
   immediately inside the worker; DROPPED = dead topic.
6. **Reply-target validation set** = message ids the brain's INPUT exposes: doctor =
   `speaker_map` keys (incl. current batch); lab = the new `seen_message_ids` FSM list
   (current + past batch line ids, capped 500 — the `speaker_map` precedent). A foreign/
   invented id → marker ignored + WARN (the `authorized_by_message_id` precedent).
7. **Card/inbox renders of relayed speech** (potential DM card, `inbox_items.py`) are
   fix-5 territory (card sweep F2-42/F2-59) — fix-2 formats only LIVE relay messages.
8. **Legacy ✏️/◀ presses after retirement**: unhandled → `CallbackAnswerMiddleware`
   auto-answers silently. Dev stands drain in-flight old-style proposals via the
   existing expiry sweep (dev op at deploy, no code — design §4.6).
9. **Dead code removed with the mechanism it served** (selfheal ruler #4):
   `collect_dialog_screen_ids`, `_delete_dialog_screen` (both surfaces),
   `album_ids_for_topic`, `record_album_msg_ids`, `FateHookSeams.post_evidence_album`,
   `_post_evidence_album`, `_build_evidence_album_cb`, `_write_cancel_fate`,
   `confirm_keyboard()` public alias, `LabDialogTemplates.commit_failed` (already dead —
   zero call sites, grep-verified this session).
10. **`board_service._post` flips its text send to `parse_mode="HTML"`** — after T3 BOTH
    `LabDispatcher.deliver` callers (producer `deliver_to_topic`
    `apps/potential/mcp_producer_tools.py:1564`, doctor `relay_executor._deliver_lab:309`)
    pass composed HTML. The lab parse-mode drift-lock
    (`tests/apps/lab/features/board/test_card_parse_mode_boundary.py::test_plain_sites_stay_none`)
    is updated in the SAME commit.
11. **F2-49 needs NO build** — the lab-General→manager route EXISTS:
    `_run_general_relay` → `_resolve_relay_target` → `_ManagerTarget` → `send_named_dm`
    (`apps/lab/features/dialog/handlers.py:421-544`), guarded by
    `tests/apps/lab/features/dialog/test_general_relay.py::
    test_general_relay_body_manager_dm_delivers_and_records`. The brain half is
    polygon (case-bank entry «relay misclassification … F2-49» exists). fix-2 only
    reformats its DM body via the T3 composer.
12. **Group dialogs lose the cancel affordance entirely** (F2-53 §3: no cancel button).
    A pending confirm ends by ✅, by supersede, or by the expiry sweep — accepted by
    design; `leave_claude_surface` on ✅ still closes the session.
13. **Log event rename**: `observer_confirmation_deleted` dies with delete-at-press; the
    new event is `observer_confirm_keyboard_stripped`. Registries
    (`docs/system/apps/{doctor,lab}/logging-events.md`) sync at T15.

## Task graph

| # | Task | Depends on | [P]? |
|---|---|---|---|
| T1 | `SpeakerRole` → libs + `LAB_OPERATOR` member | — | |
| T2 | `libs/telegram/speech.py` composer | T1 | |
| T3 | Composer wired at the 5 relay sites | T2 | |
| T4 | `[[REPLY:#id]]` marker grammar | — | [P] with T1–T3 |
| T5 | `libs/flows/group_confirm.py` + GroupSender params | — | [P] with T1–T4 |
| T6 | Engine: single-button confirm, files shapes, reply threading | T4, T5 | |
| T7 | Runners: seams, lab `[#id]` tags, lift/restore | T6 | |
| T8 | `donor_answer` kind + unknown→CLARIFY | — | [P] |
| T9 | Press retirement (no delete, strip, ✏️/◀ gone, dead code) | T5 | |
| T10 | `propose_relay` tool site → single button + files shape | T5, T9 | |
| T11 | F2-61 service-message cleanup | — | [P] |
| T12 | Doctor keyboard-lift edits ride GroupSender | — | [P] |
| T13 | Living registries: BELT_ROWS + brain-text sites + dry artifacts | T2–T11 | |
| T14 | Case-bank contract texts (verbatim below) | T6–T10 | |
| T15 | Knowledge-sync: specs + logging-events registries | T6–T11 | |
| T16 | Final gate: full suite + repo gates + hand-off | all | |

---

### T1 — Move `SpeakerRole` to libs + add `LAB_OPERATOR`

**Files:**
- Modify: `libs/models/enums.py` (add `SpeakerRole`)
- Modify: `apps/doctor/models/enums.py` (re-export)
- Modify: `tests/apps/doctor/test_brain_contract.py:217-225`
  (`test_speaker_role_vocabulary_is_pinned_to_the_enum`)
- Test: `tests/libs/models/test_speaker_role.py` (create)

**Interfaces — produces:** `libs.models.enums.SpeakerRole` with members
`DOCTOR/CHIEF_DOCTOR/NURSE/MANAGER/OWNER/LAB_OPERATOR` (values unchanged for the first
five; `LAB_OPERATOR = "lab_operator"`). `apps.doctor.models.enums.SpeakerRole` stays a
working import path (re-export) — consumers (`speakers.py`, tests) need zero edits.

- [ ] **Step 1: failing test** — create `tests/libs/models/test_speaker_role.py`:

```python
"""F2-45: SpeakerRole lives in libs (the speech composer is libs-side and libs
must not import apps.*); the doctor package re-exports it unchanged."""

from apps.doctor.models import enums as doctor_enums
from libs.models.enums import SpeakerRole


def test_lab_operator_member_exists() -> None:
    assert SpeakerRole.LAB_OPERATOR.value == "lab_operator"


def test_doctor_reexport_is_the_same_object() -> None:
    assert doctor_enums.SpeakerRole is SpeakerRole


def test_legacy_values_unchanged() -> None:
    # The [HH:MM #id] Name (role) prefix vocabulary is brain-pinned — moving the
    # enum must not change a single persisted/prompted value.
    assert {m.value for m in SpeakerRole} == {
        "doctor", "chief_doctor", "nurse", "manager", "owner", "lab_operator",
    }
```

- [ ] **Step 2:** `pytest tests/libs/models/test_speaker_role.py -x -q` → FAIL
  (`ImportError: cannot import name 'SpeakerRole' from 'libs.models.enums'`).
- [ ] **Step 3: implementation.** In `libs/models/enums.py` add (verbatim move of the
  class body from `apps/doctor/models/enums.py:23-33`, docstring updated):

```python
class SpeakerRole(StrEnum):
    """Who wrote a relayed/prefixed line, as brains and the speech composer read
    it (owner 2026-07-15: English enum values, never string literals). Moved from
    apps.doctor at fix-2 (F2-45 — the libs-side composer keys its icon map on it);
    LAB_OPERATOR joined then (the 🔬 half of the icon set). Rights are a separate
    question (`verdict_rights`)."""

    DOCTOR = "doctor"
    CHIEF_DOCTOR = "chief_doctor"
    NURSE = "nurse"
    MANAGER = "manager"
    OWNER = "owner"
    LAB_OPERATOR = "lab_operator"
```

  In `apps/doctor/models/enums.py`: delete the class, add
  `from libs.models.enums import SpeakerRole` near the top with the comment
  `# fix-2 F2-45: moved to libs (composer icon map); re-exported for consumers.`
  and keep the name exported. **Amended at Execute (2026-07-24):** a plain import
  does NOT suffice — ruff F401 flags it as unused (`apps/doctor/models/enums.py:8`).
  Write the PEP 484 explicit-re-export form
  `from libs.models.enums import SpeakerRole as SpeakerRole` (ruff-clean, mypy-clean,
  no `__all__` needed — the module has none and the repo's package-level re-exports
  live in `__init__.py` files).
- [ ] **Step 4: scope the contract pin.** In `tests/apps/doctor/test_brain_contract.py`
  replace the loop body of `test_speaker_role_vocabulary_is_pinned_to_the_enum`:

```python
    from apps.doctor.models.enums import SpeakerRole

    # F2-45: LAB_OPERATOR exists for the speech composer's icon map; the doctor
    # speaker prefix can never emit it (resolve_speaker returns doctor-group
    # roles only), so the doctor brain has no duty to name it.
    prefix_roles = set(SpeakerRole) - {SpeakerRole.LAB_OPERATOR}
    text = _brain_text()
    for role in prefix_roles:
        assert f"`{role.value}`" in text, f"brain never names the `{role.value}` role"
```

- [ ] **Step 5:** `pytest tests/libs/models/test_speaker_role.py tests/apps/doctor/test_brain_contract.py tests/apps/doctor/services/test_speakers.py -q` → PASS.
- [ ] **Step 6:** commit `git add -A && git commit -m "fix-2 T1: SpeakerRole moves to libs, gains LAB_OPERATOR (F2-45)"`.

**DoD:** `from libs.models.enums import SpeakerRole` works; doctor import path unchanged;
full doctor test dirs green. **Risk/rollback:** pure move + re-export — revert the commit.

---

### T2 — `libs/telegram/speech.py`: the relayed-speech composer

**Files:**
- Create: `libs/telegram/speech.py`
- Test: `tests/libs/telegram/test_speech.py` (create)
- Modify: `.claude/skills/dry/cards-libs-telegram.md` (new card, same commit)

**Interfaces — produces:**
`SPEAKER_ICONS: Mapping[SpeakerRole, str]` and
`compose_relayed_speech(role: SpeakerRole, name: str, text: str) -> str` (HTML-ready;
the SEND must pass `parse_mode="HTML"`).

- [ ] **Step 1: failing test** — `tests/libs/telegram/test_speech.py`:

```python
"""F2-45 — the ONE relayed-speech format: role icon + bold real name + blank
line + the human's words, HTML-escaped at the boundary (templates.md §10)."""

import pytest

from libs.models.enums import SpeakerRole
from libs.telegram.speech import SPEAKER_ICONS, compose_relayed_speech


def test_owner_format_verbatim() -> None:
    # The owner's worked example (ledger F2-53 ДОП-2, «брак УЗИ-видео»):
    # 🥼 **Natalya Nikolayevna** / blank line / the doctor's words.
    out = compose_relayed_speech(
        SpeakerRole.DOCTOR,
        "Natalya Nikolayevna",
        "Video ma'lumotsiz — bunday olmang, qayta oling.",
    )
    assert out == (
        "🥼 <b>Natalya Nikolayevna</b>\n\n"
        "Video ma'lumotsiz — bunday olmang, qayta oling."
    )


@pytest.mark.parametrize(
    ("role", "icon"),
    [
        (SpeakerRole.MANAGER, "👩‍💼"),
        (SpeakerRole.DOCTOR, "🥼"),
        (SpeakerRole.CHIEF_DOCTOR, "⚕️"),
        (SpeakerRole.NURSE, "💉"),
        (SpeakerRole.LAB_OPERATOR, "🔬"),
        (SpeakerRole.OWNER, "🎩"),
    ],
)
def test_icons_pinned_forever(role: SpeakerRole, icon: str) -> None:
    # Ledger F2-45: «Иконки ролей — закреплены навсегда».
    assert SPEAKER_ICONS[role] == icon
    assert compose_relayed_speech(role, "X", "y").startswith(f"{icon} ")


def test_every_role_has_an_icon() -> None:
    assert set(SPEAKER_ICONS) == set(SpeakerRole)


def test_html_escaped_at_the_boundary() -> None:
    out = compose_relayed_speech(SpeakerRole.MANAGER, "R <o>&", "a < b & c")
    assert out == "👩‍💼 <b>R &lt;o&gt;&amp;</b>\n\na &lt; b &amp; c"
```

- [ ] **Step 2:** `pytest tests/libs/telegram/test_speech.py -x -q` → FAIL (ModuleNotFoundError).
- [ ] **Step 3: implementation** — `libs/telegram/speech.py`:

```python
"""Relayed-speech composer — the ONE format for any human words the bot re-posts
(F2-45): role icon + bold real name + blank line + the words, HTML-escaped here
(templates.md §10). Every send of the composed text MUST pass parse_mode="HTML".
No colon, no role words — the ICON carries the role. Names come from the DB
(managers.pseudonym / doctor full name / nurses / the lab's name)."""

from __future__ import annotations

import html
from collections.abc import Mapping
from types import MappingProxyType

from libs.models.enums import SpeakerRole

# Pinned forever (owner 2026-07-22, ledger F2-45) — never restyle.
SPEAKER_ICONS: Mapping[SpeakerRole, str] = MappingProxyType(
    {
        SpeakerRole.MANAGER: "👩‍💼",
        SpeakerRole.DOCTOR: "🥼",
        SpeakerRole.CHIEF_DOCTOR: "⚕️",
        SpeakerRole.NURSE: "💉",
        SpeakerRole.LAB_OPERATOR: "🔬",
        SpeakerRole.OWNER: "🎩",
    }
)


def compose_relayed_speech(role: SpeakerRole, name: str, text: str) -> str:
    """HTML body for one relayed human message; caller sends with HTML."""
    # quote=False: a text node needs only < > & escaped — the default would turn
    # every Uzbek apostrophe (ma'lumot, o'sha) into &#x27; noise.
    return (
        f"{SPEAKER_ICONS[role]} <b>{html.escape(name, quote=False)}</b>"
        f"\n\n{html.escape(text, quote=False)}"
    )
```

  **Amended at Execute (2026-07-24):** the two `html.escape` calls carry
  `quote=False` and the import is `collections.abc.Mapping` (repo convention; zero
  `typing.Mapping` uses in the tree). The plan's own verbatim
  `test_owner_format_verbatim` proved the default `quote=True` wrong — it renders
  `ma&#x27;lumotsiz` for the owner's example.

  NOTE the manager icon is 👩 + ZWJ + 💼 — write the literal `"👩‍💼"` in code; the
  escape above only documents the sequence.
- [ ] **Step 4:** `pytest tests/libs/telegram/test_speech.py -q` → PASS.
- [ ] **Step 5:** dry card in `cards-libs-telegram.md` (Contents line + card
  `### libs.telegram.speech` — Use when: any human words the bot re-posts into a group
  or a relay DM; NOT for: bot-authored texts (those ride `md_to_telegram_html`),
  card/list renders (fix-5)). Run
  `uv run python -m tooling.dry.symbols.build_symbols`; then
  `pytest tests/tooling/ tests/test_skill_size_drift.py tests/test_rule_guards_drift.py -q` → PASS.
- [ ] **Step 6:** commit `"fix-2 T2: relayed-speech composer (F2-45)"`.

**DoD:** composer pure, escaped, icon-complete. **Risk:** none — new module, no consumers yet.

---

### T3 — Wire the composer at the 5 relay sites

**Files:**
- Modify: `libs/doctor_link/__init__.py:93-107` (Protocol: `deliver_manager_message`
  gains `sender_role: SpeakerRole = SpeakerRole.MANAGER`)
- Modify: `tests/libs/doctor_link/test_port_boundary.py` — **added at Execute
  (2026-07-24), a BLAST-GREP miss:** the port carries an IMPORT drift-lock
  (`test_doctor_link_imports_stay_narrow`: stdlib + `libs.lab_link` only), so naming
  `SpeakerRole` in the Protocol reds it. Resolution: allow exactly
  `libs.models.enums` (a leaf module importing only `enum`/`typing` — it drags
  neither aiogram/dishka nor `apps.*` into the seam, and BOTH sides already import
  it) alongside `libs.lab_link`; the module docstring + the lock's docstring say so.
  Rejected alternative: typing the param `str` — the owner's 2026-07-15 rule is that
  code-shared vocabulary travels as an ENUM, never a string literal.
- Modify: `apps/doctor/adapters/doctor_link.py` (`deliver_manager_message`,
  `_deliver_named` — compose + `parse_mode="HTML"`)
- Modify: `apps/doctor/services/relay_executor.py:272` (`_deliver_manager`) and `:311`
  (`_deliver_lab`)
- Modify: `apps/lab/features/dialog/handlers.py:559-602` (`_general_relay_body` — both
  the manager-DM body and the girl-less doctor-General branch; the girl-bound doctor
  branch passes `sender_role=SpeakerRole.LAB_OPERATOR`)
- Modify: `apps/potential/mcp_producer_tools.py:1567` (`deliver_to_topic` lab text)
- Modify: `apps/lab/services/board_service.py:192-196` (`_post` text send →
  `parse_mode="HTML"`)
- Modify: `tests/apps/lab/features/board/test_card_parse_mode_boundary.py`
  (`test_plain_sites_stay_none` counts)
- Tests: `tests/apps/doctor/services/test_relay_executor*.py` (existing file(s) under
  `tests/apps/doctor/services/` — locate by `grep -rln _deliver_manager tests/`),
  `tests/apps/lab/features/dialog/test_general_relay.py`,
  `tests/apps/doctor/` doctor_link tests (locate by `grep -rln deliver_manager_message tests/apps/doctor/`)

**Interfaces — consumes:** `compose_relayed_speech` (T2). **Produces:** every relayed
human message in groups and relay DMs is `<icon> <b>Name</b>\n\n<text>` with HTML.

- [ ] **Step 1: failing tests.** In `tests/apps/lab/features/dialog/test_general_relay.py`
  the format is ALREADY pinned by
  `test_general_relay_body_manager_dm_delivers_and_records` — change its expected DM
  body line (currently `dm.await_args.args[2] == "Лаборатория:\nответ"`) to the F2-45
  shape:

```python
    # F2-45: lab answer to a manager = 🔬 + bold lab name + blank line + text.
    assert dm.await_args.args[2] == "🔬 <b>Лаборатория</b>\n\nответ"
```

  Add the analogous assertions (exact expected strings, doctor icon 🥼) to the relay
  executor tests: `text == compose_relayed_speech(SpeakerRole.DOCTOR, doctor_name,
  payload.text_ru)` for `_deliver_manager`, and
  `text_uz == compose_relayed_speech(SpeakerRole.DOCTOR, doctor_name, guarded)` for
  `_deliver_lab`; to the doctor_link tests: the posted group text is
  `compose_relayed_speech(sender_role, sender_name, text_ru)` and the send carries
  `parse_mode="HTML"`; to the producer-tools test for `deliver_to_topic`: the
  `text_uz` argument equals `compose_relayed_speech(SpeakerRole.MANAGER, name, text_uz)`.
- [ ] **Step 2:** run the touched test files → FAIL (old `{name}:\n{text}` shapes).
- [ ] **Step 3: implementation.**
  - `_deliver_named` (doctor adapter): new kw-only param
    `sender_role: SpeakerRole = SpeakerRole.MANAGER`; the text send becomes

```python
        posted = await self._sender.send_message(
            cfg.tg_group_id,
            message_thread_id=thread_id,
            text=compose_relayed_speech(sender_role, sender_name, text_ru),
            parse_mode="HTML",
            reply_parameters=(
                ReplyParameters(
                    message_id=reply_to_message_id,
                    allow_sending_without_reply=True,
                )
                if reply_to_message_id is not None
                else None
            ),
        )
```

    (keep the existing reply handling if `_deliver_named` already builds
    `ReplyParameters` — read the current lines 398-405 and only swap text+parse_mode).
    `deliver_manager_message` + the libs Protocol gain and forward `sender_role`;
    `ask_question`/`cancel_question` keep the MANAGER default (no call-site edits).

    **Amended at Execute (2026-07-24) — the 9th argument hits PLR0913 (house cap 8)
    on THREE signatures, and this plan bans a new `noqa` (shrink-only ratchet), so
    each reduces by extraction instead:**
    - `_deliver_named` swaps the `sender_name` + `sender_role` pair for the EXISTING
      `apps.doctor.services.speakers.Speaker(name, role)` frozen dataclass — the
      exact pair `compose_relayed_speech` consumes (reuse over a new struct; `dry`
      ladder). 3 internal call sites build it; `sender_id` stays separate (it is
      `delivered_refs` bookkeeping, not voice). 9 → 8 args.
    - `deliver_manager_message` (Protocol + adapter) DROPS the legacy single-`file`
      param, superseded by `files` (the adapter already concatenated them —
      `([file] if file is not None else []) + list(files)`). One production caller
      passes it (`apps/potential/mcp_producer_tools.py:1162`) and one test
      (`test_deliver_manager_message_records_manager_msg`) — both move to `files=`.
      9 → 8 args, one legacy shape gone (ruler #4/#6).
  - `relay_executor._deliver_manager`:
    `text = compose_relayed_speech(SpeakerRole.DOCTOR, doctor_name, payload.text_ru)`
    (DM — bot default parse mode HTML applies, verified in the ledger above).
  - `relay_executor._deliver_lab`:
    `text_uz=compose_relayed_speech(SpeakerRole.DOCTOR, doctor_name, guarded)`.
  - lab `_general_relay_body`: `body = compose_relayed_speech(SpeakerRole.LAB_OPERATOR,
    cfg.name, text_ru)`; the girl-less doctor-General branch sends `body` with
    `parse_mode="HTML"`; the girl-bound branch passes
    `sender_role=SpeakerRole.LAB_OPERATOR` to `deliver_manager_message`.
  - producer `deliver_to_topic`:
    `text_uz=compose_relayed_speech(SpeakerRole.MANAGER, name, text_uz)`.
  - `board_service._post`: text send `parse_mode="HTML"` (all `deliver_message` callers
    now pass composed HTML — clarify 10); update
    `test_card_parse_mode_boundary.py::test_plain_sites_stay_none` expected counts for
    `apps/lab/services/board_service.py` (one `parse_mode=None` fewer).
- [ ] **Step 4:** run the touched test files + `pytest tests/apps/doctor tests/apps/lab tests/apps/potential -q` → PASS.
- [ ] **Step 5:** commit `"fix-2 T3: relayed speech format at all 5 relay sites (F2-45)"`.

**DoD:** grep `':\\n{' apps libs` shows ZERO relay sites left (only
`inbox_items.py:78` — fix-5, clarify 7). **Risk:** HTML parse errors on odd names —
prevented by escaping; rollback = revert.

---

### T4 — `[[REPLY:#id]]` marker grammar (F2-12)

**Files:**
- Modify: `libs/flows/brain_markers.py` (REPLY_PREFIX, `split_reply_line`,
  `ParsedReply.reply_to_id`, `parse_reply_markers`, `__all__`)
- Test: `tests/libs/flows/test_brain_markers_reply.py` (create)
- Modify: `tests/libs/flows/test_brain_markers_properties.py` (one property)

**Interfaces — produces:** `ParsedReply.reply_to_id: int | None`;
`split_reply_line(text) -> tuple[str, int | None]`; `REPLY_PREFIX = "[[REPLY:"`.

- [ ] **Step 1: failing test** — `tests/libs/flows/test_brain_markers_reply.py`:

```python
"""F2-12 — the [[REPLY: #id]] whole-line marker: the brain asks, the engine
executes and validates (the [[PHOTO:]] precedent). Parse order stays the
F2-16 contract: value markers first, [[CONFIRM]] last."""

import pytest

from libs.flows.brain_markers import parse_reply_markers, split_reply_line


def test_reply_line_split_and_id() -> None:
    body, mid = split_reply_line("Вижу.\n[[REPLY: #211]]")
    assert body == "Вижу."
    assert mid == 211


@pytest.mark.parametrize("raw", ["[[REPLY: #211]]", "[[REPLY:#211]]", "[[REPLY: 211]]"])
def test_tolerant_value_forms(raw: str) -> None:
    _, mid = split_reply_line(f"x\n{raw}")
    assert mid == 211


def test_malformed_value_reads_none_but_line_is_stripped() -> None:
    body, mid = split_reply_line("x\n[[REPLY: банан]]")
    assert mid is None
    assert body == "x"


def test_parse_reply_markers_any_order_with_confirm() -> None:
    parsed = parse_reply_markers(
        "Записываю вердикт\n[[CONFIRM]]\n[[REPLY: #42]]\n[[TOAST: ок]]"
    )
    assert parsed.is_confirm is True
    assert parsed.reply_to_id == 42
    assert parsed.toast == "ок"
    assert "[[" not in parsed.body


def test_no_marker_reads_none() -> None:
    assert parse_reply_markers("привет").reply_to_id is None
```

  In `test_brain_markers_properties.py` add:

```python
@given(mid=st.integers(min_value=1, max_value=2**31))
def test_reply_marker_roundtrip(mid: int) -> None:
    from libs.flows.brain_markers import parse_reply_markers

    parsed = parse_reply_markers(f"body\n[[REPLY: #{mid}]]\n[[CONFIRM]]")
    assert parsed.reply_to_id == mid and parsed.is_confirm
```

  (match the file's existing hypothesis import/settings style.)
- [ ] **Step 2:** `pytest tests/libs/flows/test_brain_markers_reply.py -x -q` → FAIL
  (`ImportError: split_reply_line`). RED-probe evidence for the behaviour half: this
  session ran `parse_reply_markers("ok\n[[REPLY: #123]]\n[[CONFIRM]]")` → the line
  survives in `body`, no `reply_to_id` attr.
- [ ] **Step 3: implementation** in `brain_markers.py` — after `SILENT_PREFIX`:

```python
# [[REPLY: #<message_id>]] (F2-12) — the brain anchors THIS reply to one concrete
# earlier message; the engine validates the id against the topic's known ids and
# sets reply_parameters. Tolerant value forms: optional '#', optional spaces.
REPLY_PREFIX = "[[REPLY:"
```

  new splitter (below `split_silent_line`):

```python
def split_reply_line(text: str) -> tuple[str, int | None]:
    """Strip the FIRST whole `[[REPLY: …]]` line; return (text, message_id|None).
    A malformed value still strips the line (no raw marker to humans) and reads
    None — the engine then posts un-anchored."""
    body, value = _split_marker_line(text, REPLY_PREFIX)
    if value is None:
        return body, None
    digits = value.lstrip("#").strip()
    return body, int(digits) if digits.isdigit() else None
```

  `ParsedReply` gains `reply_to_id: int | None`; `parse_reply_markers` inserts
  `body, reply_to_id = split_reply_line(body)` between the PHOTO split and the CONFIRM
  check and passes it through; `__all__` gains `REPLY_PREFIX`, `split_reply_line`.
- [ ] **Step 4:** `pytest tests/libs/flows/ -q` → PASS (the scrubber covers the new
  marker for free — `MARKER_LINE_RE`; no display-path edit).
- [ ] **Step 5:** commit `"fix-2 T4: [[REPLY:#id]] marker grammar (F2-12)"`.

**DoD:** all four splitters + REPLY compose in any order; property green. **Risk:** none.

---

### T5 — `libs/flows/group_confirm.py` + GroupSender keyboard params

**Files:**
- Create: `libs/flows/group_confirm.py`
- Modify: `libs/templates/flows.py` (add `FlowPrompts.group_confirm_label`)
- Modify: `libs/telegram/group_sender.py` (`send_document`/`send_video` gain
  `reply_markup` + `reply_parameters`; `send_media_group` gains `reply_parameters`)
- Modify: `libs/telegram/llm_message.py` (`send_llm_text` + `_send_one` gain
  `reply_parameters` — attached to the FIRST chunk)
- Tests: `tests/libs/flows/test_group_confirm.py` (create),
  `tests/libs/telegram/test_group_sender.py` (+2 pass-through asserts),
  `tests/libs/telegram/test_llm_message.py` (+1)
- Modify: `.claude/skills/dry/cards-libs-flows.md` (new card) +
  `cards-libs-telegram.md` (group_sender extension line) — same commit

**Interfaces — produces:**
- `group_confirm_keyboard() -> InlineKeyboardMarkup` — ONE blue button, label
  `FlowPrompts.group_confirm_label()` = `_t(ru="Подтвердить", uz="Tasdiqlash")`,
  callback `FlowStepCb(step=FlowStepAction.CONFIRM)` (press handlers unchanged).
- `post_group_confirm(bot, sender, chat_id, thread_id, *, body_md, files, keyboard,
  reply_parameters=None) -> list[int]` — the F2-53 §3 shapes; the keyboard carrier is
  ALWAYS the last returned id.
- `lift_pending_confirm_keyboards(proposals: ProposalStateReader, sender, chat_id,
  thread_id) -> None` and `restore_pending_confirm_keyboards(proposals, sender,
  chat_id, thread_id, *, log_extra) -> int`.

- [ ] **Step 1: failing tests** — `tests/libs/flows/test_group_confirm.py`:

```python
"""F2-53 §3/§4 — the single blue «Подтвердить» and the confirm-with-files
shapes; the keyboard carrier is always the LAST posted message (the
pending_by_msg_id resolve anchors on it)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from libs.core.i18n import _lang_var
from libs.flows.group_confirm import (
    group_confirm_keyboard,
    post_group_confirm,
    restore_pending_confirm_keyboards,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb

_CHAT, _THREAD = -100500, 7


def test_keyboard_is_one_blue_confirm_button() -> None:
    kb = group_confirm_keyboard()
    assert len(kb.inline_keyboard) == 1 and len(kb.inline_keyboard[0]) == 1
    btn = kb.inline_keyboard[0][0]
    assert btn.text == "Подтвердить"
    assert btn.style == "primary"
    assert FlowStepCb.unpack(btn.callback_data or "").step == FlowStepAction.CONFIRM


def test_keyboard_label_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert group_confirm_keyboard().inline_keyboard[0][0].text == "Tasdiqlash"
    finally:
        _lang_var.reset(token)


def _bot() -> AsyncMock:
    bot = AsyncMock()
    bot.send_message.return_value = SimpleNamespace(message_id=101)
    bot.send_photo.return_value = SimpleNamespace(message_id=102)
    bot.send_media_group.return_value = [
        SimpleNamespace(message_id=103),
        SimpleNamespace(message_id=104),
    ]
    return bot


async def test_text_only_confirm_keyboard_on_message() -> None:
    bot = _bot()
    ids = await post_group_confirm(
        bot, None, _CHAT, _THREAD,
        body_md="Записываю вердикт", files=[], keyboard=group_confirm_keyboard(),
    )
    assert ids == [101]
    kwargs = bot.send_message.await_args.kwargs
    assert kwargs["reply_markup"] == group_confirm_keyboard()


async def test_single_file_rides_caption_plus_keyboard() -> None:
    # ПРОБА-7: one file + caption + button = one message.
    bot = _bot()
    ids = await post_group_confirm(
        bot, None, _CHAT, _THREAD,
        body_md="Основание — файл.", files=[("fid1", "photo")],
        keyboard=group_confirm_keyboard(),
    )
    assert ids == [102]
    kwargs = bot.send_photo.await_args.kwargs
    assert kwargs["caption"] == "Основание — файл."
    assert kwargs["parse_mode"] == "HTML"
    assert kwargs["reply_markup"] == group_confirm_keyboard()


async def test_album_gets_caption_on_last_and_trailing_button_message() -> None:
    # ПРОБЫ 1-4: album(2+)+button is impossible — caption on the LAST item,
    # the button follows as its own message (the keyboard carrier, LAST id).
    bot = _bot()
    ids = await post_group_confirm(
        bot, None, _CHAT, _THREAD,
        body_md="Итог по файлам.", files=[("f1", "photo"), ("f2", "photo")],
        keyboard=group_confirm_keyboard(),
    )
    assert ids == [103, 104, 101]  # album ids then the carrier
    media = bot.send_media_group.await_args.kwargs["media"]
    assert media[0].caption is None and media[-1].caption == "Итог по файлам."
    carrier = bot.send_message.await_args.kwargs
    assert carrier["reply_markup"] == group_confirm_keyboard()
    assert "Подтверждаешь?" in carrier["text"]


async def test_restore_puts_the_keyboard_back_on_pending_rows() -> None:
    sender = AsyncMock()
    row = SimpleNamespace(proposal_msg_id=55)
    proposals = AsyncMock()
    proposals.pending_for_topic.return_value = [row]
    n = await restore_pending_confirm_keyboards(
        proposals, sender, _CHAT, _THREAD, log_extra={}
    )
    assert n == 1
    sender.edit_message_reply_markup.assert_awaited_once_with(
        _CHAT, 55, group_confirm_keyboard()
    )
```

- [ ] **Step 2:** `pytest tests/libs/flows/test_group_confirm.py -x -q` → FAIL
  (ModuleNotFoundError).
- [ ] **Step 3: implementation.**
  `libs/templates/flows.py` — add to `FlowPrompts`:

```python
    @staticmethod
    def group_confirm_label() -> str:
        """The ONE blue group confirm button (F2-53 §3) — both halves
        owner-confirmed 2026-07-24."""
        return _t(ru="Подтвердить", uz="Tasdiqlash")
```

  `group_sender.py` — `send_document` and `send_video` each gain
  `reply_markup: InlineKeyboardMarkup | None = None` and
  `reply_parameters: ReplyParameters | None = None`, forwarded into the `bot.*` call;
  `send_media_group` gains `reply_parameters: ReplyParameters | None = None` forwarded.
  `llm_message.py` — `send_llm_text(..., reply_parameters=None)`; `_send_one` gains the
  param and passes it to BOTH dispatch arms; the list comprehension in `send_llm_text`
  passes `reply_parameters if index == 0 else None` (the reply anchors the FIRST chunk;
  the keyboard stays on the LAST — unchanged).
  `libs/flows/group_confirm.py` (complete file):

```python
"""Group single-confirm mechanics (F2-53): the ONE blue «Подтвердить» keyboard,
the confirm-with-files posting shapes (single file + caption + button; 2+ files
= album with the body under the LAST item and the button as its OWN trailing
message — Telegram drops reply_markup on albums, live ПРОБЫ 1-4/6/7), and the
button lift/restore pair the batch runners drive around every re-judged turn
(F2-53 §4: someone wrote after the button → it lifts; meaning unchanged → it
returns). Split out of `brain_dialog` (the 1000-line cap) — fix-2."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.telegram.colored_button import styled_button
from libs.telegram.llm_message import send_llm_text
from libs.telegram.markdown_html import md_to_telegram_html
from libs.telegram.media_albums import FilePair, input_media_for, partition_for_albums
from libs.templates.flows import FlowPrompts

if TYPE_CHECKING:
    from aiogram.types import Message, ReplyParameters

    from libs.flows.observer_protocols import ProposalStateReader
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

_CAPTION_MAX = 1024


def group_confirm_keyboard() -> InlineKeyboardMarkup:
    """The ONE blue «Подтвердить» (F2-53 §3) — no edit, no cancel; the press
    handlers keep filtering FlowStepCb.step == CONFIRM unchanged."""
    button: InlineKeyboardButton = styled_button(
        FlowPrompts.group_confirm_label(),
        FlowStepCb(step=FlowStepAction.CONFIRM).pack(),
        style="primary",
    )
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


async def post_group_confirm(  # noqa: PLR0913 — one seam per posting shape
    bot: Bot,
    sender: GroupSender | None,
    chat_id: int,
    thread_id: int | None,
    *,
    body_md: str,
    files: list[FilePair],
    keyboard: InlineKeyboardMarkup | None,
    reply_parameters: ReplyParameters | None = None,
) -> list[int]:
    """Post one group confirm in the owner's shapes; the keyboard carrier is
    ALWAYS the last returned id (pending_by_msg_id resolves by it)."""
    if not files:
        msgs = await send_llm_text(
            bot,
            chat_id,
            body_md,
            reply_markup=keyboard,
            message_thread_id=thread_id,
            sender=sender,
            reply_parameters=reply_parameters,
        )
        return [m.message_id for m in msgs]
    caption = md_to_telegram_html(body_md)
    if len(files) == 1 and len(caption) <= _CAPTION_MAX:
        msg = await _send_one_file(
            bot,
            sender,
            chat_id,
            thread_id,
            files[0],
            caption=caption,
            reply_markup=keyboard,
            reply_parameters=reply_parameters,
        )
        return [msg.message_id]
    ids: list[int] = []
    caption_fits = len(caption) <= _CAPTION_MAX
    parts = partition_for_albums(files)
    for pi, part in enumerate(parts):
        last_album = pi == len(parts) - 1
        if len(part) == 1:
            msg = await _send_one_file(
                bot,
                sender,
                chat_id,
                thread_id,
                part[0],
                caption=caption if (last_album and caption_fits) else None,
                reply_markup=None,
                reply_parameters=reply_parameters if pi == 0 else None,
            )
            ids.append(msg.message_id)
            continue
        media = [
            input_media_for(
                kind,
                fid,
                caption
                if (last_album and caption_fits and i == len(part) - 1)
                else None,
            )
            for i, (fid, kind) in enumerate(part)
        ]
        if sender is not None:
            assert thread_id is not None
            msgs = await sender.send_media_group(
                chat_id,
                media,
                message_thread_id=thread_id,
                reply_parameters=reply_parameters if pi == 0 else None,
            )
        else:
            msgs = await bot.send_media_group(
                chat_id=chat_id,
                media=media,
                message_thread_id=thread_id,
                reply_parameters=reply_parameters if pi == 0 else None,
            )
        ids.extend(m.message_id for m in msgs)
    carrier_md = FlowPrompts.confirm_question() if caption_fits else body_md
    msgs = await send_llm_text(
        bot,
        chat_id,
        carrier_md,
        reply_markup=keyboard,
        message_thread_id=thread_id,
        sender=sender,
    )
    ids.extend(m.message_id for m in msgs)
    return ids


async def _send_one_file(  # noqa: PLR0913 — kind dispatch over one seam
    bot: Bot,
    sender: GroupSender | None,
    chat_id: int,
    thread_id: int | None,
    pair: FilePair,
    *,
    caption: str | None,
    reply_markup: InlineKeyboardMarkup | None,
    reply_parameters: ReplyParameters | None,
) -> Message:
    file_id, kind = pair
    parse_mode = "HTML" if caption is not None else None
    if sender is not None:
        assert thread_id is not None
        if kind == "photo":
            return await sender.send_photo(
                chat_id, file_id, message_thread_id=thread_id, caption=caption,
                parse_mode=parse_mode, reply_markup=reply_markup,
                reply_parameters=reply_parameters,
            )
        if kind == "video":
            return await sender.send_video(
                chat_id, file_id, message_thread_id=thread_id, caption=caption,
                parse_mode=parse_mode, reply_markup=reply_markup,
                reply_parameters=reply_parameters,
            )
        return await sender.send_document(
            chat_id, file_id, message_thread_id=thread_id, caption=caption,
            parse_mode=parse_mode, reply_markup=reply_markup,
            reply_parameters=reply_parameters,
        )
    common: dict[str, object] = {
        "chat_id": chat_id, "caption": caption, "parse_mode": parse_mode,
        "reply_markup": reply_markup, "reply_parameters": reply_parameters,
        "message_thread_id": thread_id,
    }
    if kind == "photo":
        return await bot.send_photo(photo=file_id, **common)  # type: ignore[arg-type]
    if kind == "video":
        return await bot.send_video(video=file_id, **common)  # type: ignore[arg-type]
    return await bot.send_document(document=file_id, **common)  # type: ignore[arg-type]


async def lift_pending_confirm_keyboards(
    proposals: ProposalStateReader,
    sender: GroupSender,
    chat_id: int,
    thread_id: int | None,
) -> None:
    """F2-53 §4 first half: a new batch is being judged — lift every pending
    confirm's button (context may have changed). Covers tool-raised previews the
    handler-side dialog_msg_ids strip cannot see. Races are routine (DEBUG)."""
    for row in await proposals.pending_for_topic(chat_id, thread_id):
        if row.proposal_msg_id is None:
            continue
        try:
            await sender.edit_message_reply_markup(chat_id, row.proposal_msg_id, None)
        except TelegramAPIError as exc:
            logger.debug(
                "observer_confirm_lift_skipped",
                chat_id=chat_id,
                message_id=row.proposal_msg_id,
                error=str(exc),
            )


async def restore_pending_confirm_keyboards(
    proposals: ProposalStateReader,
    sender: GroupSender,
    chat_id: int,
    thread_id: int | None,
    *,
    log_extra: dict[str, object],
) -> int:
    """F2-53 §4 second half: the re-judged turn changed nothing (SILENT / a
    non-confirm reply) — the button RETURNS to every still-pending confirm.
    A row raised by the turn itself re-edits to the same markup — Telegram's
    «message is not modified» is routine (DEBUG). Returns how many restored."""
    restored = 0
    for row in await proposals.pending_for_topic(chat_id, thread_id):
        if row.proposal_msg_id is None:
            continue
        try:
            await sender.edit_message_reply_markup(
                chat_id, row.proposal_msg_id, group_confirm_keyboard()
            )
            restored += 1
        except TelegramBadRequest as exc:
            logger.debug(
                "observer_confirm_restore_noop",
                message_id=row.proposal_msg_id,
                error=str(exc),
                **log_extra,
            )
        except TelegramAPIError as exc:
            logger.warning(
                "observer_confirm_restore_failed",
                message_id=row.proposal_msg_id,
                error=str(exc),
                **log_extra,
            )
    if restored:
        logger.info("observer_confirm_keyboard_restored", count=restored, **log_extra)
    return restored
```

- [ ] **Step 4:** `pytest tests/libs/flows/test_group_confirm.py tests/libs/telegram/test_group_sender.py tests/libs/telegram/test_llm_message.py -q` → PASS
  (add the two GroupSender pass-through asserts + one send_llm_text first-chunk
  reply_parameters assert while here — mirror each file's existing test style).
- [ ] **Step 5:** dry cards (new `### libs.flows.group_confirm` in `cards-libs-flows.md`;
  extension note in the group_sender card) + `uv run python -m
  tooling.dry.symbols.build_symbols`; run the three repo gates → PASS.
- [ ] **Step 6:** commit `"fix-2 T5: group_confirm module — blue button, files shapes, lift/restore (F2-53)"`.

**Amended at Execute (2026-07-24):** the two `# noqa: PLR0913` in the plan's code
literal are DEAD — both signatures land at exactly 8 params (the house cap), so ruff
RUF100 reds them; shipped without. `send_llm_text`/`_send_one` likewise stay under the
cap with `reply_parameters` added. No other deviation.

**DoD:** all shapes covered by tests incl. carrier-last invariant. **Risk:** GroupSender
signature growth — additive kwargs, no caller breaks.

---

### T6 — Engine: single-button confirm, files shapes, reply threading

**Files:**
- Modify: `libs/flows/brain_dialog.py` (`ObserverSeam`, `_reply_keyboard`,
  `_turn_task_body`, `_send_reply`, new `_reply_marker_params` +
  `_resolve_confirm_files`; imports)
- Modify: `tests/libs/flows/test_brain_dialog_observer.py`
- Tests also touched by ripple: `tests/libs/flows/test_brain_dialog.py`,
  `test_brain_dialog_topic_turn.py`, `test_brain_dialog_silent.py` (only if keyboard
  asserts fire — run and fix expectations to the new group keyboard where the seam is
  observer).

**Interfaces — consumes:** T4 `ParsedReply.reply_to_id`, T5 poster/keyboard.
**Produces:** `ObserverSeam(on_reply_posted, confirm_files=None,
reply_targets=frozenset())`; observer confirms post via `post_group_confirm`; every
group reply may carry `ReplyParameters`.

- [ ] **Step 1: failing tests** — in `test_brain_dialog_observer.py` REPLACE
  `test_observer_confirm_keeps_three_buttons_and_tracking` with, and ADD:

```python
async def test_observer_confirm_has_single_blue_confirm_button(
    ctx: ToolContext,
) -> None:
    # F2-53 §3: ONE blue «Подтвердить», no edit, no cancel (RED against the
    # 3-button screen — probe 2026-07-24: rows were [[✅ Подтверждаю, ✏️ Исправить],
    # [◀ Отмена]]).
    deps = _deps(observer_seam=ObserverSeam(on_reply_posted=_noop_hook))
    await _run(deps, ctx, "Записываю вердикт\n[[CONFIRM]]")
    kb = _sent_keyboard(deps)
    assert _actions(kb) == [[FlowStepAction.CONFIRM]]
    assert kb.inline_keyboard[0][0].text == "Подтвердить"
    data = await deps.state.get_data()
    assert data.get("dialog_msg_ids") == [101]


async def test_observer_confirm_with_one_evidence_file(ctx: ToolContext) -> None:
    # F2-53 §3 + ДОП-2: show the subject in the message — 1 file → captioned
    # file + the button, ONE message.
    async def files(_facts: str | None) -> list[FilePair]:
        return [("fid9", "photo")]

    deps = _deps(
        observer_seam=ObserverSeam(on_reply_posted=_noop_hook, confirm_files=files)
    )
    cast(AsyncMock, deps.bot.send_photo).return_value = MagicMock(message_id=77)
    await _run(deps, ctx, 'Отказ — файл.\n[[FACTS: {"kind": "verdict"}]]\n[[CONFIRM]]')
    kwargs = cast(AsyncMock, deps.bot.send_photo).await_args.kwargs
    assert kwargs["photo"] == "fid9"
    assert kwargs["reply_markup"] is not None
    data = await deps.state.get_data()
    assert data.get("dialog_msg_ids") == [77]


async def test_reply_marker_threads_reply_parameters(ctx: ToolContext) -> None:
    # F2-12: a known id → reply_parameters on the reply.
    deps = _deps(
        observer_seam=ObserverSeam(
            on_reply_posted=_noop_hook, reply_targets=frozenset({211})
        )
    )
    await _run(deps, ctx, "Уточняю.\n[[REPLY: #211]]")
    rp = cast(AsyncMock, deps.bot.send_message).await_args.kwargs["reply_parameters"]
    assert rp is not None and rp.message_id == 211
    assert rp.allow_sending_without_reply is True


async def test_foreign_reply_id_is_ignored_with_warning(ctx: ToolContext) -> None:
    # F2-12: the authorized_by_message_id precedent — foreign id → ignore + WARN.
    deps = _deps(
        observer_seam=ObserverSeam(
            on_reply_posted=_noop_hook, reply_targets=frozenset({211})
        )
    )
    with capture_logs() as logs:
        await _run(deps, ctx, "Уточняю.\n[[REPLY: #999]]")
    rp = cast(AsyncMock, deps.bot.send_message).await_args.kwargs["reply_parameters"]
    assert rp is None
    assert any(e["event"] == "brain_dialog_reply_rejected" for e in logs)
```

  Imports to add in the test file: `from structlog.testing import capture_logs`,
  `from libs.telegram.media_albums import FilePair`, `MagicMock`.
- [ ] **Step 2:** run the file → FAIL (3-button keyboard; no `confirm_files`/
  `reply_targets` fields; `reply_parameters` kwarg absent).
- [ ] **Step 3: implementation** in `brain_dialog.py`:
  - Imports: `from libs.flows.group_confirm import group_confirm_keyboard,
    post_group_confirm`; `from libs.telegram.media_albums import FilePair`;
    `from aiogram.types import ReplyParameters` (top-level — used at runtime).
  - `ObserverSeam` gains:

```python
    confirm_files: Callable[[str | None], Awaitable[list[FilePair]]] | None = None
    reply_targets: frozenset[int] = frozenset()
```

    (docstring: the F2-53 evidence-file resolver — facts_raw → pairs, doctor-only;
    the F2-12 known-message-id set the reply marker validates against.)
  - `_reply_keyboard`: the observer confirm branch returns `group_confirm_keyboard()`:

```python
    if is_confirm:
        if deps.observer_seam is not None:
            return group_confirm_keyboard()
        return _confirm_keyboard()
    return None if deps.observer_seam is not None else _cancel_keyboard()
```

  - New helpers (place near `_resolve_photo_marker`):

```python
def _reply_marker_params(
    deps: BrainTurnDeps, reply_to_id: int | None, log_extra: dict[str, Any]
) -> ReplyParameters | None:
    """F2-12: honor [[REPLY:#id]] ONLY for an id the topic's INPUT exposed —
    the authorized_by_message_id precedent; foreign/invented → ignore + WARN."""
    if reply_to_id is None:
        return None
    seam = deps.observer_seam
    if seam is None or reply_to_id not in seam.reply_targets:
        logger.warning(
            "brain_dialog_reply_rejected", reply_to_id=reply_to_id, **log_extra
        )
        return None
    return ReplyParameters(message_id=reply_to_id, allow_sending_without_reply=True)


async def _resolve_confirm_files(
    deps: BrainTurnDeps, facts: str | None, log_extra: dict[str, Any]
) -> list[FilePair]:
    """The confirm's subject files via the seam ([] = text-only confirm). A
    resolver failure never blocks the confirm — human-first, text-only."""
    seam = deps.observer_seam
    if seam is None or seam.confirm_files is None:
        return []
    try:
        return await seam.confirm_files(facts)
    except Exception:
        logger.exception("brain_dialog_confirm_files_failed", **log_extra)
        return []
```

  - `_send_reply` gains `reply_parameters: ReplyParameters | None = None`, forwarded to
    `send_llm_text(...)` calls and `_send_photo` (which forwards to both arms — add the
    param there too).
  - In `_turn_task_body`, replace the send block:

```python
    keyboard = _reply_keyboard(deps, is_confirm=is_confirm)
    reply_params = _reply_marker_params(deps, parsed.reply_to_id, log_extra)
    if is_confirm and deps.observer_seam is not None:
        confirm_files = await _resolve_confirm_files(deps, facts, log_extra)
        msg_ids = await post_group_confirm(
            deps.bot,
            deps.group_sender,
            deps.target.chat_id,
            deps.target.thread_id,
            body_md=body,
            files=confirm_files,
            keyboard=keyboard,
            reply_parameters=reply_params,
        )
    else:
        msg_ids = await _send_reply(
            deps, body, keyboard, photo_id, reply_parameters=reply_params
        )
```

- [ ] **Step 4:** `pytest tests/libs/flows/ -q` → PASS (fix any keyboard-shape ripple in
  the other brain_dialog test files to the new expectations — the DM tests must stay
  byte-identical; only observer-seam tests change).
- [ ] **Step 5:** commit `"fix-2 T6: engine — single blue confirm, confirm files, [[REPLY]] threading (F2-53/F2-12)"`.

**Amended at Execute (2026-07-24):** the plan's two helpers written INLINE push
`brain_dialog.py` to 1009 lines — over the 1000-line cap the plan's own constraint
names (`test_size_ratchets.py` went red). Both moved into `group_confirm.py` with
NARROW signatures (no `BrainTurnDeps`, so no import cycle): `reply_marker_params(
reply_to_id, reply_targets, log_extra)` and `resolve_confirm_files(resolver, facts,
log_extra)`; `brain_dialog` keeps a 3-line `_seam_reply_targets(deps)` accessor and
lands at 992. Behaviour identical — same events, same degrade.

**DoD:** DM keyboards untouched (`test_dm_default_keyboard_unchanged` green as-is);
observer confirm = 1 blue button; reply threading validated. **Risk:** ripple in
keyboard asserts — contained by running the whole flows dir.

---

### T7 — Runners: seams, lab `[#id]` tags, lift/restore wiring

**Files:**
- Modify: `apps/doctor/features/dialog/runner.py` (drop `_build_evidence_album_cb`;
  add `_confirm_files_cb`, `_evidence_nos`; wire `confirm_files` + `reply_targets`;
  lift/restore around `run_topic_turn`)
- Modify: `apps/doctor/features/dialog/handlers.py` (`_resolve_evidence_pairs` moves to
  `runner.py` — handlers import it from runner; keep behaviour)
- Modify: `apps/lab/features/dialog/runner.py` (`[#id]` line tags in `_compose_prompt`;
  `seen_message_ids` FSM accumulation; `reply_targets`; lift/restore)
- Tests: `tests/apps/doctor/features/dialog/test_runner.py`,
  `tests/apps/lab/features/dialog/test_lab_dialog.py`

**Interfaces — consumes:** T5 lift/restore + T6 seam fields; `ProposalStateReader`
(resolved from the request container — the `AnyOf` provider already serves it; no
container graph change).
**Produces:** doctor `reply_targets` = `speaker_map` keys; lab = `seen_message_ids`
(cap 500); both runners lift before the turn and restore on POSTED/SILENT.

- [ ] **Step 1: failing tests.** In `tests/apps/lab/features/dialog/test_lab_dialog.py`
  add (match its `_compose_prompt` test style):

```python
def test_compose_prompt_tags_every_line_with_message_id() -> None:
    # F2-12/F2-52: the reply-marker vocabulary — the brain can only cite ids
    # its INPUT exposes, so every lab line now carries [#id].
    lines = (
        _line(message_id=31, text="Qon tahlili tayyor"),
        _line(message_id=32, text="Ertaga keladi"),
    )
    prompt = _compose_prompt("place", lines, first_turn=False, rebuild=False)
    assert "[#31] Qon tahlili tayyor" in prompt
    assert "[#32] Ertaga keladi" in prompt
```

  In `tests/apps/doctor/features/dialog/test_runner.py` add. IMPORTANT fixture prep:
  `_container_with_bot` already maps `ProposalStateReader`/`GroupSender` mocks, but its
  `proposals` AsyncMock never sets `pending_for_topic` — the new lift/restore call would
  iterate a MagicMock. In the SAME edit set `proposals.pending_for_topic.return_value =
  []` inside `_container_with_bot` (default: no pending rows), then add:

```python
async def test_runner_lifts_then_restores_on_silent_outcome() -> None:
    # F2-53 §4: lift before the turn; SILENT (meaning unchanged) → the button
    # returns to the pending confirm.
    from libs.flows.group_confirm import group_confirm_keyboard
    from libs.telegram.group_sender import GroupSender

    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    sender = container._m[GroupSender]
    reader = container._m[ProposalStateReader]
    row = MagicMock()
    row.proposal_msg_id = 55
    reader.pending_for_topic.return_value = [row]
    runner = build_doctor_batch_runner(container)  # type: ignore[arg-type]
    with patch(
        "apps.doctor.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.SILENT),
    ):
        await runner(_KEY, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    calls = sender.edit_message_reply_markup.await_args_list
    assert calls[0].args == (_GROUP, 55, None)  # lift before the turn
    assert calls[-1].args == (_GROUP, 55, group_confirm_keyboard())  # restore


async def test_runner_keeps_buttons_lifted_on_failed_outcome() -> None:
    # Clarify 5: FAILED → the retry turn owns the restore; buttons stay lifted.
    from libs.flows.group_confirm import group_confirm_keyboard
    from libs.telegram.group_sender import GroupSender

    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    sender = container._m[GroupSender]
    reader = container._m[ProposalStateReader]
    row = MagicMock()
    row.proposal_msg_id = 55
    reader.pending_for_topic.return_value = [row]
    runner = build_doctor_batch_runner(container)  # type: ignore[arg-type]
    with patch(
        "apps.doctor.features.dialog.runner.run_topic_turn",
        AsyncMock(return_value=TurnOutcome.FAILED),
    ):
        await runner(_KEY, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    restored = [
        c
        for c in sender.edit_message_reply_markup.await_args_list
        if c.args[2] == group_confirm_keyboard()
    ]
    assert restored == []


async def test_runner_passes_speaker_map_ids_as_reply_targets() -> None:
    # F2-12: the doctor's known-id set is the speaker map (incl. this batch).
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    _outcome, rtt = await _run(
        container,
        (_line(601, _DOCTOR_TG, "Ок"), _line(602, _NURSE_TG, "можно")),
        _info(),
    )
    deps = rtt.await_args.args[0]
    assert deps.observer_seam is not None
    assert {601, 602} <= deps.observer_seam.reply_targets


async def test_runner_confirm_files_resolves_evidence_pairs() -> None:
    # F2-53 §3: the confirm's subject files — FACTS evidence_file_nos resolved
    # through the case snapshot (file_no=3 → ("f-oak", "photo") in _snapshot()).
    storage = MemoryStorage()
    container, _bot = _container_with_bot(storage=storage)
    _outcome, rtt = await _run(container, (_line(601, _DOCTOR_TG, "Ок"),), _info())
    deps = rtt.await_args.args[0]
    resolver = deps.observer_seam.confirm_files
    assert resolver is not None
    pairs = await resolver('{"evidence_file_nos": [3]}')
    assert pairs == [("f-oak", "photo")]
```
- [ ] **Step 2:** run both files → FAIL.
- [ ] **Step 3: implementation.**
  - Doctor runner: delete `_build_evidence_album_cb`; move
    `_resolve_evidence_pairs` here (rename arg order unchanged; handlers.py imports it
    from runner — direction already handlers→runner); add:

```python
def _confirm_files_cb(
    dialog: DoctorDialogService, topic: TopicCase
) -> Callable[[str | None], Awaitable[list[FilePair]]]:
    """F2-53: the confirm's subject files — FACTS evidence_file_nos resolved
    through the case snapshot (the album now rides IN the confirm, F2-53 §3)."""

    async def _resolve(facts_raw: str | None) -> list[FilePair]:
        return await _resolve_evidence_pairs(dialog, topic, facts_raw)

    return _resolve
```

    In `run(...)`: resolve `state_reader = await request.get(ProposalStateReader)`;
    `FateHookSeams` loses `post_evidence_album`; `ObserverSeam(...)` gains
    `confirm_files=_confirm_files_cb(dialog, topic)` and
    `reply_targets=frozenset(int(mid) for mid in speaker_map)`;
    around the turn:

```python
            await lift_pending_confirm_keyboards(
                state_reader, sender, key.chat_id, key.thread_id
            )
            outcome = await run_topic_turn(...)
            if outcome in (TurnOutcome.POSTED, TurnOutcome.SILENT):
                await restore_pending_confirm_keyboards(
                    state_reader, sender, key.chat_id, key.thread_id,
                    log_extra=log_extra,
                )
            await dialog.touch(topic.case.id)
            return outcome
```

  - Lab runner: `_compose_prompt` prefixes every line
    `text = f"[#{line.message_id}] {text}"` BEFORE the reply suffix append; in `run(...)`
    accumulate

```python
            seen = [int(m) for m in data.get("seen_message_ids", [])]
            seen.extend(ln.message_id for ln in lines)
            seen = seen[-500:]  # the speaker_map cap precedent
            updates["seen_message_ids"] = seen
```

    `_lab_observer_seam` gains a `reply_targets: frozenset[int]` parameter wired into
    `ObserverSeam(..., reply_targets=reply_targets)`; lift/restore around
    `run_topic_turn` exactly as the doctor runner (the lab already resolves
    `GroupSender`; add `ProposalStateReader`).
- [ ] **Step 4:** `pytest tests/apps/doctor/features/dialog/ tests/apps/lab/features/dialog/ -q` → PASS.
- [ ] **Step 5:** commit `"fix-2 T7: runners — confirm files, reply targets, [#id] tags, lift/restore (F2-53/F2-12)"`.

**Amended at Execute (2026-07-24):**
- `_resolve_evidence_pairs` moved to `runner.py` as the PUBLIC `resolve_evidence_pairs`
  (handlers import it) — the confirm-commit path still calls it for the verdict
  surface; the leading underscore drops since it now crosses modules.
- The lab `run` body crossed the 50-statement cap (PLR0915). Rather than a `noqa`
  (banned), the identical lift→run→restore triple in BOTH runners extracted to
  `libs/flows/group_confirm.py::run_turn_with_confirm_lift(proposals, sender,
  chat_id, thread_id, *, log_extra, run)` — a genuine 2-site pattern the §4 contract
  locks identical. Lab-specific `seen_message_ids` accumulation → local
  `_accumulate_seen_ids(data, lines)`. Both runners now wrap `run_topic_turn` in a
  lambda passed to the wrapper (the `patch(...runner.run_topic_turn...)` in tests
  still intercepts — the name resolves at lambda-call time).
- Two existing lab prompt tests updated for the new `[#id]` line prefix;
  `test_lab_state_lines_ride_first_turn_prompt` relaxed to `assert_any_await` (the
  lift/restore pair now also reads `pending_for_topic`).

**DoD:** both runners drive the full F2-53 §4 loop; lab prompts expose ids. **Risk:**
prompt-shape ripple in lab tests — run the dir; the brain-side vocabulary lands in the
case bank (T14), brains untouched.

---

### T8 — `donor_answer` kind + unknown→CLARIFY default (F2-06)

**Files:**
- Modify: `libs/flows/observer_proposals.py` (`ObserverProposalKind.DONOR_ANSWER`,
  `_PAYLOAD_MODEL_BY_KIND`, `_DECISION_HOOK_KINDS`, `_classify_reply` default)
- Modify: `apps/doctor/services/decision_rights.py` (`DecisionKind.DONOR_ANSWER`)
- Modify: `apps/doctor/features/dialog/handlers.py` (`_DECISION_KINDS` gains the pair)
- Modify: `tests/apps/doctor/test_facts_kind_vocabulary_drift.py` (docstring + new test)
- Modify: `tests/apps/doctor/test_brain_contract.py::test_decision_kind_vocabulary_pinned`
  — **added at Execute (2026-07-24), a BLAST-GREP miss**: this pin iterates the
  `DecisionKind` enum and asserts the doctor brain names every member. `DONOR_ANSWER`
  is engine-added here but brain-named only at the polygon (T14's case-bank duty), so
  it is excluded from the pin exactly as T1 excluded `LAB_OPERATOR` from the
  SpeakerRole pin. Same enum-iteration-vs-polygon-brain shape.
- Test: `tests/libs/flows/test_observer_proposals.py` (classify cases)
- Modify: `tests/libs/flows/test_observer_proposals_properties.py` — **added at
  Execute (2026-07-24), a BLAST-GREP miss**: a hypothesis property
  (`test_classify_confirm_without_known_kind_falls_to_verdict`) was a deliberate
  mutant-kill (M4) pinning the OLD "unknown kind → verdict" contract that F2-06
  reverses. Split into two: absent/unparsable/non-dict kind → VERDICT (legacy
  default, kept); PRESENT-but-unknown kind → CLARIFY/unsure (the new F2-06 contract).

**Interfaces — produces:** `ObserverProposalKind.DONOR_ANSWER = "donor_answer"` (plain
text column — NO migration, ledger F2-06 scope); unknown FACTS kind on a confirm files
CLARIFY/unsure (never VERDICT/confident).

- [ ] **Step 1: failing tests** — add to `tests/libs/flows/test_observer_proposals.py`:

```python
def _posted(facts: str | None) -> ReplyPosted:
    return ReplyPosted(body="x", is_confirm=True, facts_raw=facts, msg_ids=(1,))


def test_donor_answer_kind_is_classified() -> None:
    # F2-06 live fact 2026-07-21: the donor confirm filed as kind=verdict.
    kind, conf = _classify_reply(_posted('{"kind": "donor_answer", "answer": "no"}'))
    assert kind is ObserverProposalKind.DONOR_ANSWER
    assert conf is ProposalConfidence.CONFIDENT


def test_unknown_kind_defaults_to_clarify_unsure() -> None:
    # F2-06 item 3: the next forgotten kind must never file a confident VERDICT
    # (RED probe 2026-07-24: returned (VERDICT, CONFIDENT)).
    kind, conf = _classify_reply(_posted('{"kind": "made_up_tomorrow"}'))
    assert kind is ObserverProposalKind.CLARIFY
    assert conf is ProposalConfidence.UNSURE


def test_donor_answer_is_a_decision_hook_kind() -> None:
    assert ObserverProposalKind.DONOR_ANSWER in _DECISION_HOOK_KINDS
```

  In `test_facts_kind_vocabulary_drift.py`: rewrite the module docstring line «an
  unknown kind falls back to VERDICT…» to «an unknown kind now files CLARIFY/unsure
  (F2-06) — this lock keeps every DOCUMENTED kind a member so a documented decision
  never degrades to a clarify», and add:

```python
def test_donor_answer_is_a_decision_hook_kind() -> None:
    from libs.flows.observer_proposals import _DECISION_HOOK_KINDS

    assert ObserverProposalKind.DONOR_ANSWER in _DECISION_HOOK_KINDS
```

- [ ] **Step 2:** run both files → FAIL (probe evidence above).
- [ ] **Step 3: implementation.** Enum member `DONOR_ANSWER = "donor_answer"` (comment:
  `# F2-06: the doctor's ruling on the after-a-reject donor question (fix-2).`);
  `_PAYLOAD_MODEL_BY_KIND[ObserverProposalKind.DONOR_ANSWER] = DecisionPayload`;
  `_DECISION_HOOK_KINDS` gains it; `_classify_reply` tail becomes:

```python
    if not kind_raw:
        # No declared kind — the legacy lenient default. A bare doctor confirm
        # (the brain emits FACTS on real decisions; its absence) stays a verdict.
        return ObserverProposalKind.VERDICT, ProposalConfidence.CONFIDENT
    try:
        return ObserverProposalKind(kind_raw), ProposalConfidence.CONFIDENT
    except ValueError:
        # F2-06: a PRESENT but unrecognized kind must never file a confident
        # VERDICT — the next forgotten kind degrades to an unsure clarify.
        return ObserverProposalKind.CLARIFY, ProposalConfidence.UNSURE
```

  **Amended at Execute (2026-07-24) — the plan's original single `try/except`
  flipped BOTH the empty (no-FACTS) case AND the unknown-value case to CLARIFY,
  which un-gated an existing E2E (`test_two_writers_one_dialog_...`: a bare
  `[[CONFIRM]]` verdict whose nurse-press must be refused). F2-06's owner intent is
  a PRESENT-but-unrecognized kind (exactly how `donor_answer` was mis-filed as
  verdict) → CLARIFY; an ABSENT kind is "no declared decision", the legacy lenient
  default, and stays VERDICT. The `if not kind_raw` guard above preserves that. The
  plan's `test_unknown_kind_defaults_to_clarify_unsure` uses a non-empty unknown, so
  it stays green.**

  `DecisionKind.DONOR_ANSWER = "donor_answer"` (comment: the press finger stays the
  duty doctor — `resolve_press_actor` is kind-blind); doctor handlers
  `_DECISION_KINDS[ObserverProposalKind.DONOR_ANSWER] = DecisionKind.DONOR_ANSWER`.
- [ ] **Step 4:** `pytest tests/libs/flows/test_observer_proposals.py tests/apps/doctor/ -q` → PASS.
- [ ] **Step 5:** commit `"fix-2 T8: donor_answer fate kind + unknown→CLARIFY default (F2-06)"`.

**DoD:** donor confirms classify correctly; the family is immunised. **Risk:** an
unknown-kind confirm now renders a CLARIFY row while its screen still carries the blue
button — press flows through `confirm_turn` exactly as a legacy row (gate: decision_kind
None → no finger fallback needed); covered by existing press tests.

---

### T9 — Press retirement: no delete, strip instead; ✏️/◀ gone; dead code out

**Files:**
- Modify: `apps/doctor/features/dialog/handlers.py` (remove `on_doctor_edit`,
  `on_doctor_cancel`, `_run_doctor_edit`, `_run_doctor_cancel`,
  `_delete_dialog_screen`; `_press_gate` strips via GroupSender; `_run_doctor_confirm`
  strips instead of deleting)
- Modify: `apps/lab/features/dialog/handlers.py` (remove `on_lab_edit`, `on_lab_cancel`,
  `_run_lab_cancel`, `_write_cancel_fate`, `_delete_dialog_screen`; strip in
  `_run_lab_confirm` + `_run_general_relay`)
- Modify: `libs/flows/observer_proposals.py` (remove `collect_dialog_screen_ids`,
  `_post_evidence_album`, `FateHookSeams.post_evidence_album`,
  `record_album_msg_ids` + `album_ids_for_topic`; keep the confident-no-evidence WARN
  inline in the hook; keep `_without_album_ids` — old rows still carry the key)
- Modify: `libs/flows/observer_protocols.py` (drop the two album methods from the
  slices)
- Modify: `libs/flows/brain_dialog.py` (delete the `confirm_keyboard()` public alias —
  after T10 nothing imports it)
- Modify: `apps/lab/features/dialog/templates.py` (delete dead `commit_failed`;
  if the class becomes empty, delete the file + its import sites — grep first)
- Tests: `tests/apps/doctor/features/dialog/test_dialog_handlers.py`,
  `test_confirm_commit.py`, `tests/apps/lab/features/dialog/test_lab_dialog.py`,
  `test_general_relay.py`, `tests/libs/flows/test_observer_proposals.py`

**Interfaces — consumes:** T5 keyboard. **Produces:** F2-53 §5/§8 — group bot messages
are NEVER deleted; a passed ✅ strips the pressed keyboard; only CONFIRM handlers remain
registered on the two group routers.

**Amended at Execute (2026-07-24) — ordering fix (each commit must stay green):**
`record_album_msg_ids` and the `brain_dialog.confirm_keyboard()` alias each have their
LAST caller in T10's `apps/doctor/mcp_tools_observer.py` (`_stamp_posted_relay` and the
relay preview post), so deleting them in T9 would red the suite until T10. Both are
DEFERRED to T10; T9 removes only what T9 itself orphans (`album_ids_for_topic`,
`_post_evidence_album`, `FateHookSeams.post_evidence_album`, `collect_dialog_screen_ids`,
`_delete_dialog_screen` in both handlers, `_write_cancel_fate`, `commit_failed`, and the
✏️/◀ handlers). `_without_album_ids` stays (old rows carry the key; the C8 compare in
`write_confirmed_fate` still needs it). NOTE: the lab BOARD's own
`apps/lab/features/board/render.py::confirm_keyboard(sid, action)` is a DIFFERENT function
(the came/no-show board keyboard) and is untouched — only the `libs.flows.brain_dialog`
alias retires.
**Amended at Execute (2026-07-24) — the strip's GroupSender routing is dep-budget
constrained (a BLAST-GREP miss):** `test_no_container_get_in_business_code` pins
`container.get` counts shrink-only, and `on_doctor_confirm` is already at the
handlers.md §2 five-`FromDishka` cap (dialog, board, manager, conductor, proposals) —
fix-1 T5 ALREADY hit this and left the doctor confirm's GroupSender wiring as a
"fix-4 residual". So a GroupSender cannot enter the DOCTOR confirm path by either
route. Its strip (both `_press_gate`'s stale/outdated branch AND the post-toast
confirm strip) uses a raw `cb.bot.edit_message_reply_markup` — the SAME call the
pre-fix-2 gate already used; a single user-initiated press-response strip is not the
flood scenario F2-21 guards, and F2-21's GroupSender routing for this capped handler
stays the pre-existing fix-4 residual. The LAB confirm handler has only 4
`FromDishka` (registry, sink, manager, conductor), so it takes `sender:
FromDishka[GroupSender]` cleanly (no new `container.get`) for the GIRL-TOPIC confirm
strip. The GENERAL-relay strip stays a raw `cb.bot` edit — threading the sender into
`_run_general_relay` would push it to 9 args and grow the shrink-only PLR0913 noqa
ratchet (`test_noqa_counts_do_not_grow`), so that one seam keeps the raw-edit pattern
too. Net: doctor tests assert on `cb.bot.edit_message_reply_markup`; the lab
girl-topic confirm asserts on `mocks.bot.edit_message_reply_markup` (its real
GroupSender forwards to the bot) and the general relay asserts on the same `cb.bot`.

Additional test surgery the plan's enumeration missed (delete-at-press → strip world):
in `test_confirm_commit.py` also DELETE every `on_doctor_edit`/`on_doctor_cancel` test
(`test_cancel_writes_cancelled_fate`, `test_cancel_after_committed_confirm_is_a_noop`,
`test_cancel_by_wrong_presser_refused_dialog_intact`, `test_edit_by_legal_presser_is_silent`,
`test_edit_by_wrong_presser_toasts`, `test_cancel_delete_includes_evidence_album_ids`) —
`test_edit_and_cancel_handlers_are_gone` replaces them; and the two stale/outdated-strip
tests (`test_press_on_missing_or_fated_row_strips_and_logs_stale`,
`test_outdated_message_press_toasts_and_strips`) move their strip assertion from
`cb.bot.edit_message_reply_markup` to the injected GroupSender (the gate strip rides F2-21).

- [ ] **Step 1: failing tests.** Doctor side — in
  `tests/apps/doctor/features/dialog/test_confirm_commit.py`: (a) extend `_mocks()`
  with `"sender": AsyncMock(spec=GroupSender)` and give `_Deps` a matching `@provide`
  (the confirm handler now resolves `GroupSender` from the request container);
  (b) DELETE `test_press_delete_includes_evidence_album_ids` and
  `test_repeat_entry_success_deletes_all_including_pressed_confirm` (the
  delete-at-press world they pin retires) and drop the
  `assert cb.bot.delete_messages.await_args.args == (_GROUP, [601, 610])` line from
  `test_press_resolves_pending_row_and_runs_confirm_under_lock`; (c) ADD:

```python
async def test_confirm_press_strips_keyboard_and_deletes_nothing() -> None:
    # F2-53 §8: bot messages in groups are NEVER deleted — the press lifts the
    # pressed keyboard and the dialog stays on screen.
    mocks = _mocks()
    conductor = _conductor()
    seen: list[ToolContext] = []
    cb = _cb()
    await _drive(cb, mocks, conductor, MemoryStorage(), seen, commits=True)
    await _wait(lambda: mocks["board"].commit_verdict_surface.await_count > 0)
    mocks["sender"].edit_message_reply_markup.assert_awaited_with(_GROUP, 610, None)
    cb.bot.delete_messages.assert_not_awaited()
    cb.bot.delete_message.assert_not_awaited()
    await conductor.shutdown()


def test_edit_and_cancel_handlers_are_gone() -> None:
    # F2-53 §5: the ✅/✏️/◀ proposal-card world retires in groups — only the
    # CONFIRM press survives on the group router.
    from pathlib import Path

    src = Path("apps/doctor/features/dialog/handlers.py").read_text(encoding="utf-8")
    assert "FlowStepAction.EDIT" not in src
    assert "FlowStepAction.CANCEL" not in src
    assert "delete_messages" not in src
```

  Mirror both tests for the lab file (`tests/apps/lab/features/dialog/test_lab_dialog.py`
  drives `_run_lab_confirm` through its own harness — assert the sender strip of the
  pressed message id + `delete_messages` never awaited + the source grep on
  `apps/lab/features/dialog/handlers.py`). In `test_observer_proposals.py` drop/replace
  the `collect_dialog_screen_ids` and album-tracking tests with:

```python
def test_screen_cleanup_collector_is_gone() -> None:
    # F2-53 §8: nothing collects group screens for deletion anymore.
    import libs.flows.observer_proposals as op

    assert not hasattr(op, "collect_dialog_screen_ids")
```

- [ ] **Step 2:** run the four handler test files → FAIL.
- [ ] **Step 3: implementation.** Doctor confirm: after `_flash_toast`, replace the
  delete block with

```python
    sender = await dishka_container.get(GroupSender)
    with contextlib.suppress(TelegramBadRequest):
        await sender.edit_message_reply_markup(
            message.chat.id, message.message_id, None
        )
    logger.info("observer_confirm_keyboard_stripped", kind=row.kind.value, **log_extra)
```

  `_press_gate` gains a `sender: GroupSender` parameter for its outdated-strip branch
  (replacing the raw `cb.bot.edit_message_reply_markup`); `_run_doctor_confirm` resolves
  it once and passes it. Remove the two handler registrations + bodies; drop the now
  unused imports (`delete_messages_chunked`, `collect_dialog_screen_ids`,
  `leave_claude_surface` stays — the ✅ paths use it). `_close_dialog_after_failure`
  keeps closing the dialog; update its comment: the screen now STAYS but its keyboard is
  stripped — recovery is a manual owner op off the error-topic page (F2-53 §8).
  Lab: same surgery in `_run_lab_confirm` (resolve `GroupSender` from
  `dishka_container` — the handler already carries the container) and
  `_run_general_relay` (strip AFTER the recipient resolve — an unresolvable recipient
  still refuses BEFORE any strip, keyboard survives for the retry). Remove
  `on_lab_edit`/`on_lab_cancel`/`_run_lab_cancel`/`_write_cancel_fate`. The
  `pending_files` cancelled-outcome logging dies with ◀ (confirmed outcome logging in
  `_relay_body.finally` stays).
  `observer_proposals.py`: inline the WARN in the hook where `_post_evidence_album` was
  called:

```python
            if is_decision and confidence is ProposalConfidence.CONFIDENT:
                nos = [
                    n
                    for n in facts.get("evidence_file_nos", [])
                    if isinstance(n, int)
                ]
                if not nos:
                    logger.warning("observer_confirm_no_evidence", pid=pid)
```

  then delete the album machinery + protocol methods + the brain_dialog alias.
- [ ] **Step 4:** `pytest tests/apps/doctor tests/apps/lab tests/libs/flows -q` → PASS.
- [ ] **Step 5:** grep-proof zero consumers:
  `grep -rn "collect_dialog_screen_ids\|album_ids_for_topic\|record_album_msg_ids\|post_evidence_album\|_write_cancel_fate\|commit_failed" apps libs tests` → only
  historical mentions in tests being edited; fix any leftover.
- [ ] **Step 6:** commit `"fix-2 T9: press keeps the screen — strip not delete; ✏️/◀ retire in groups (F2-53 §5/§8)"`.

**DoD:** zero `delete_messages` in group dialog handlers; registrations = CONFIRM only.
**Risk:** legacy pending screens keep dead ✏️/◀ buttons on dev — auto-answered
(clarify 8); prod is empty pre-big-bang.

---

### T10 — `propose_relay` preview: single button + files shape

**Files:**
- Modify: `apps/doctor/mcp_tools_observer.py:510-545` (post via `post_group_confirm`;
  `_stamp_posted_relay` drops the album post + `record_album_msg_ids`)
- Test: `tests/apps/doctor/test_mcp_tools_observer.py`

**Interfaces — consumes:** T5 poster/keyboard. **Produces:** a tool-raised relay preview
= the F2-53 §3 shape; `set_msg_id` anchors the keyboard carrier (last id).

- [ ] **Step 1: failing test** — in `test_mcp_tools_observer.py` (reuse its
  propose_relay fixture):

```python
async def test_relay_preview_is_single_blue_button_with_files_shape() -> None:
    # F2-53 §3: 2 files → album (body under the LAST item) + the button as its
    # OWN trailing message; set_msg_id anchors the carrier.
    # Arrange the existing propose_relay fixture with two file_ids; act; then:
    proposals.set_msg_id.assert_awaited_once()
    _, stamped_mid = proposals.set_msg_id.await_args.args
    assert stamped_mid == carrier_message_id  # the LAST posted id
    proposals.record_album_msg_ids.assert_not_called()
```

- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: implementation** — replace the `sender.send_message(...,
  reply_markup=confirm_keyboard())` + `_stamp_posted_relay` album half with:

```python
    sender = await ctx.container.get(GroupSender)
    thread_id = case.topic_thread_id or 0
    pairs = [(fid, kind_by_id.get(fid, "document")) for fid in valid.file_ids]
    msg_ids = await post_group_confirm(
        ctx.bot,
        sender,
        chat_id,
        thread_id,
        body_md=body,
        files=pairs,
        keyboard=group_confirm_keyboard(),
    )
    await _stamp_posted_relay(
        proposals,
        sender,
        _RelayPost(
            pid=pid,
            prev=prev,
            posted_msg_id=msg_ids[-1],
            chat_id=chat_id,
            thread_id=thread_id,
            surface=surface,
        ),
    )
```

  `_stamp_posted_relay` loses its `pairs` parameter and the `post_file_albums` +
  `record_album_msg_ids` calls (supersede half unchanged). Drop the
  `confirm_keyboard` import (T9 deleted the alias).
- [ ] **Step 4:** `pytest tests/apps/doctor/test_mcp_tools_observer.py -q` → PASS.
- [ ] **Step 5:** commit `"fix-2 T10: relay preview rides the single-confirm shape (F2-53)"`.

**DoD:** preview = files-then-button; carrier anchored. **Risk:** none beyond T5 shapes.

---

### T11 — F2-61: service-message cleanup [P]

**Files:**
- Modify: `libs/telegram/service_messages.py` (extend `SERVICE_CONTENT_TYPES`; add
  `UNDELETABLE_SERVICE_TYPES`, `DELETABLE_SERVICE_TYPES`, `spawn_service_delete`)
- Modify: `libs/middleware/feature/topic_group_guard.py` (`_on_message` delete branch)
- Tests: `tests/libs/telegram/test_service_messages.py`,
  `tests/libs/middleware/test_topic_group_guard.py`

**Interfaces — produces:** every deletable Telegram service plaque in a guarded group is
deleted immediately on arrival; `forum_topic_created`/`*_chat_created` stay (API-
undeletable); DM behaviour (`ManagerAccessMiddleware` pass-through) unchanged.

- [ ] **Step 1: failing tests.** Extend `tests/libs/telegram/test_service_messages.py`:

```python
def test_deletable_set_covers_the_f2_61_classes() -> None:
    # Ledger F2-61: вход/выход, смена владельца, названия/фото, закреп, таймер,
    # фон, буст, темы (edited/closed/reopened/hidden), видеозвонки — все виды.
    extra = {
        ContentType.NEW_CHAT_TITLE,
        ContentType.CHAT_OWNER_CHANGED,
        ContentType.CHAT_OWNER_LEFT,
        ContentType.BOOST_ADDED,
        ContentType.CHAT_BACKGROUND_SET,
        ContentType.VIDEO_CHAT_SCHEDULED,
        ContentType.VIDEO_CHAT_STARTED,
        ContentType.VIDEO_CHAT_ENDED,
        ContentType.VIDEO_CHAT_PARTICIPANTS_INVITED,
    }
    assert extra <= DELETABLE_SERVICE_TYPES
    assert ContentType.PINNED_MESSAGE in DELETABLE_SERVICE_TYPES


def test_undeletable_set_is_exactly_the_api_permanent_plaques() -> None:
    # Bot API: topic/chat creation service messages can't be deleted by anyone.
    assert UNDELETABLE_SERVICE_TYPES == {
        ContentType.FORUM_TOPIC_CREATED,
        ContentType.GROUP_CHAT_CREATED,
        ContentType.SUPERGROUP_CHAT_CREATED,
        ContentType.CHANNEL_CHAT_CREATED,
    }
    assert not (UNDELETABLE_SERVICE_TYPES & DELETABLE_SERVICE_TYPES)
    assert DELETABLE_SERVICE_TYPES | UNDELETABLE_SERVICE_TYPES == SERVICE_CONTENT_TYPES
```

  (also extend the existing `test_covers_forum_and_chat_service_types` expected set with
  the new members.) In `test_topic_group_guard.py` KEEP
  `test_bot_service_message_is_ignored` (its `forum_topic_created` case stays ignored —
  undeletable) and ADD, using the file's existing `_allow`/`_message` helpers:

```python
import asyncio

from libs.telegram import service_messages


async def _drain_service_deletes() -> None:
    await asyncio.gather(*service_messages._SERVICE_DELETE_TASKS)


async def test_deletable_service_plaque_is_deleted_immediately() -> None:
    # F2-61 (RED against today: the guard only logs group_message_ignored —
    # topic_group_guard.py:104-119 + the old pinned test).
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    msg = _message(is_bot=True, content_type="pinned_message")
    msg.message_id = 555
    msg.message_thread_id = 99
    handler = AsyncMock()
    result = await guard(handler, msg, {})
    await _drain_service_deletes()
    assert result is None
    msg.bot.delete_message.assert_awaited_once_with(chat_id=-100500, message_id=555)
    handler.assert_not_called()


async def test_delete_forbidden_pages_once_per_chat() -> None:
    # F2-01 one-page pattern: rights revoked → ONE error page, then silence.
    from aiogram.exceptions import TelegramForbiddenError
    from structlog.testing import capture_logs

    service_messages._FORBIDDEN_PAGED_CHATS.clear()
    guard = TopicGroupGuard(_allow(True), group_id=-100500, board_topic_id=2)
    handler = AsyncMock()
    with capture_logs() as logs:
        for mid in (556, 557):
            msg = _message(is_bot=True, content_type="pinned_message")
            msg.message_id = mid
            msg.message_thread_id = 99
            msg.bot.delete_message.side_effect = TelegramForbiddenError(
                method=MagicMock(), message="Forbidden: not enough rights"
            )
            await guard(handler, msg, {})
            await _drain_service_deletes()
    errors = [
        e
        for e in logs
        if e["event"] == "group_service_delete_forbidden"
        and e["log_level"] == "error"
    ]
    assert len(errors) == 1
```

  (`TelegramForbiddenError(method=..., message=...)` — verify the constructor against an
  existing raiser first: `grep -rn "TelegramForbiddenError(" tests/ | head`; adjust to
  that exact pattern if it differs.)
- [ ] **Step 2:** run both files → FAIL.
- [ ] **Step 3: implementation.** `service_messages.py`:

```python
SERVICE_CONTENT_TYPES: frozenset[ContentType] = frozenset(
    {
        # …the existing 12 members…
        ContentType.NEW_CHAT_TITLE,
        ContentType.CHAT_OWNER_CHANGED,
        ContentType.CHAT_OWNER_LEFT,
        ContentType.GROUP_CHAT_CREATED,
        ContentType.SUPERGROUP_CHAT_CREATED,
        ContentType.CHANNEL_CHAT_CREATED,
        ContentType.BOOST_ADDED,
        ContentType.CHAT_BACKGROUND_SET,
        ContentType.VIDEO_CHAT_SCHEDULED,
        ContentType.VIDEO_CHAT_STARTED,
        ContentType.VIDEO_CHAT_ENDED,
        ContentType.VIDEO_CHAT_PARTICIPANTS_INVITED,
    }
)

# Bot API: creation plaques are permanent — deleting them 400s guaranteed.
UNDELETABLE_SERVICE_TYPES: frozenset[ContentType] = frozenset(
    {
        ContentType.FORUM_TOPIC_CREATED,
        ContentType.GROUP_CHAT_CREATED,
        ContentType.SUPERGROUP_CHAT_CREATED,
        ContentType.CHANNEL_CHAT_CREATED,
    }
)

DELETABLE_SERVICE_TYPES: frozenset[ContentType] = (
    SERVICE_CONTENT_TYPES - UNDELETABLE_SERVICE_TYPES
)
```

  plus the supervised deleter (same module — it IS the service-message home):

```python
_SERVICE_DELETE_TASKS: set[asyncio.Task[None]] = set()
_FORBIDDEN_PAGED_CHATS: set[int] = set()  # F2-01: one page per chat per process


def spawn_service_delete(bot: Bot, chat_id: int, message_id: int) -> None:
    """F2-61: delete a service plaque NOW — supervised fire-and-forget (the
    handler must not sleep out a 429). Races are routine; rights loss pages ONCE."""
    task = asyncio.create_task(
        _delete_service_message(bot, chat_id, message_id),
        name=f"service-delete-{chat_id}-{message_id}",
    )
    _SERVICE_DELETE_TASKS.add(task)
    task.add_done_callback(_SERVICE_DELETE_TASKS.discard)


async def _delete_service_message(bot: Bot, chat_id: int, message_id: int) -> None:
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except TelegramRetryAfter as exc:
        await asyncio.sleep(exc.retry_after)
        with suppress(TelegramBadRequest, TelegramNotFound):
            await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except (TelegramBadRequest, TelegramNotFound) as exc:
        # An admin raced us / plaque already gone — routine.
        logger.debug(
            "group_service_delete_suppressed",
            chat_id=chat_id,
            message_id=message_id,
            error=str(exc),
        )
    except TelegramForbiddenError as exc:
        if chat_id in _FORBIDDEN_PAGED_CHATS:
            logger.debug(
                "group_service_delete_forbidden", chat_id=chat_id, error=str(exc)
            )
            return
        _FORBIDDEN_PAGED_CHATS.add(chat_id)
        # can_delete_messages was revoked — page ONCE per chat (F2-01 pattern).
        logger.error(
            "group_service_delete_forbidden", chat_id=chat_id, error=str(exc)
        )
```

  Guard `_on_message` — the first branch becomes:

```python
        if msg.content_type in DELETABLE_SERVICE_TYPES:
            # F2-61: service plaques are junk in a working group — delete on
            # sight (bot-authored pin plaques included). The three groups grant
            # can_delete_messages (verified live 2026-07-24).
            assert msg.bot is not None
            spawn_service_delete(msg.bot, msg.chat.id, msg.message_id)
            logger.info(
                "group_service_message_deleted",
                chat_id=msg.chat.id,
                message_id=msg.message_id,
                content_type=msg.content_type,
            )
            return None
        if (msg.from_user is not None and msg.from_user.is_bot) or (
            msg.content_type in SERVICE_CONTENT_TYPES  # the undeletable rest
        ):
            …unchanged ignore branch…
```

  NOTE the order: the service check now runs BEFORE the is_bot check so bot-authored
  pin plaques are deleted too. Two guards per group (board + dialog routers) may race
  the same plaque — the second delete 400s and is suppressed (routine).
- [ ] **Step 4:** `pytest tests/libs/telegram/test_service_messages.py tests/libs/middleware/ -q` → PASS.
- [ ] **Step 5:** commit `"fix-2 T11: service plaques deleted on sight in work groups (F2-61)"`.

**DoD:** deletable plaques deleted, creation plaques ignored, forbidden pages once, DM
untouched (`ManagerAccessMiddleware` uses the widened SERVICE_CONTENT_TYPES only to
pass service messages through — behaviour identical). **Risk:** double-delete race
between the two per-group guards — suppressed by design.

---

### T12 — Doctor keyboard-lift edits ride GroupSender [P]

**Files:**
- Modify: `apps/doctor/features/dialog/media.py:101-115` (`_retire_live_keyboards`
  gains a `sender: GroupSender` param — mirror of the lab twin)
- Modify: `apps/doctor/features/dialog/handlers.py` (`on_doctor_dialog_text` +
  `on_doctor_dialog_media` resolve/pass the sender)
- Test: `tests/apps/doctor/features/dialog/test_media_lines.py`

- [ ] **Step 1: failing test** (in `test_media_lines.py`, mirroring the lab's
  `_retire_live_keyboards` test if present, else a new one):

```python
async def test_keyboard_lift_rides_group_sender() -> None:
    # F2-21: group edits never go raw — the lift is a group edit.
    sender = AsyncMock()
    state = _state_with(dialog_msg_ids=[41, 42])
    await _retire_live_keyboards(_msg(), state, sender)
    assert sender.edit_message_reply_markup.await_count == 2
```

- [ ] **Step 2:** run → FAIL (signature has no sender; raw `msg.bot` edit).
- [ ] **Step 3:** copy the lab implementation shape (`apps/lab/features/dialog/
  handlers.py:121-134`) — suppress `(TelegramBadRequest, TelegramNetworkError,
  TelegramServerError)` per edit via `sender.edit_message_reply_markup(msg.chat.id,
  int(mid), None)`; the doctor text handler resolves `sender: FromDishka[GroupSender]`
  (it has 4 DI deps — stays under the 5-cap); add `sender` to `DoctorMediaSeam`.
  **Amended at Execute (2026-07-24):** the plan said resolve the seam's 5th dep via
  `dishka_container.get(GroupSender)` in `on_doctor_dialog_media` — but that adds a
  6th `container.get` over the shrink-only pin (`test_no_container_get_in_business_code`).
  Instead `on_doctor_dialog_media` now takes ALL 5 seam deps as `FromDishka` (they are
  APP-scoped singletons — the same instances whether injected or resolved, so the
  fire-and-forget tasks stay safe), which SHRINKS the container.get pin by 4 (only
  `_execute_relay`'s `RelayExecutor` remains). No `noqa` (7 params < 8-cap). The
  media test `_seam` + the dialog-handler test provider gain a GroupSender;
  `test_enqueue_retires_live_keyboards` asserts on the sender, not `msg.bot`.
- [ ] **Step 4:** `pytest tests/apps/doctor/features/dialog/ -q` → PASS.
- [ ] **Step 5:** commit `"fix-2 T12: doctor keyboard lift rides GroupSender (F2-21 residue)"`.

---

### T13 — Living registries + dry artifacts

**Files:**
- Modify: `tests/test_belt_coverage.py` (`BELT_ROWS` += 2 polygon rows)
- Modify: `tests/test_brain_text_boundary.py` (`_BRAIN_TEXT_SITES` += group_confirm)
- Verify: dry cards/symbols staged in T2/T5 commits (re-run the gates)

- [ ] **Step 1:** add to `BELT_ROWS` (rider R3 — the fix-2 brain duties):

```python
    BeltRow(
        "anchor a reply when answering ONE concrete message (F2-12 smart reply)",
        "doctor+lab",
        "polygon_only",
        "",
        "",
    ),
    BeltRow(
        "re-judge after new lines: unchanged → SILENT (button returns), "
        "changed → new confirm (F2-53 §4)",
        "doctor+lab",
        "polygon_only",
        "",
        "",
    ),
```

  and to `_BRAIN_TEXT_SITES`:

```python
    # fix-2: the group confirm poster converts the brain body for captions.
    ("libs/flows/group_confirm.py", "md_to_telegram_html(", 1),
```

- [ ] **Step 2:** `pytest tests/test_belt_coverage.py tests/test_brain_text_boundary.py -q` → PASS.
- [ ] **Step 3:** commit `"fix-2 T13: belt map + brain-text registry rows (rider R3)"`.

---

### T14 — Case-bank contract texts (rider R1 — VERBATIM, copy-paste as-is)

**Files:**
- Modify: `docs/development/conveyor-5-brain-case-bank.md` (append the three sections
  below at the end; replace `<sha>` with the T6/T7 commit short-shas)
- Verify: the existing «Design decision: unified group-dialog mechanism … (F2-53)»
  entry stays as-is (checked complete this Plan session — voice, buttonless questions,
  button-return, Telegram bounds all present).

- [ ] **Step 1:** append VERBATIM:

```markdown
## fix-2 engine contract — the group single-confirm mechanism (F2-53, engine sha <sha>)
Engine facts for the polygon (doctor + lab group brains):
- A group confirm now posts ONE blue «Подтвердить» (no ✏️, no ◀); questions stay
  plain buttonless messages. The old ✅/✏️/◀ cards, popups and delete-at-press are
  GONE — bot messages in groups are never deleted; a passed ✅ only lifts the
  pressed keyboard.
- Confirm with subject files: 1 file → one message (file + brain body as caption
  + button); 2+ files → album with the body under the LAST item, the button as
  its OWN next message; a confident decision's `evidence_file_nos` now posts AS
  the confirm's files (no separate under-proposal album).
- Button lift/return: any new human line lifts every pending confirm's button;
  the engine re-runs the brain on the full picture. The brain's duty: meaning
  UNCHANGED → answer `[[SILENT: …]]` (the engine puts the button back); meaning
  CHANGED → raise a NEW confirm (the old one is superseded, its button stays
  off). Never re-raise an identical confirm — that files a duplicate proposal.
- `[[TOAST:]]` behaviour is unchanged; `[[CONFIRM]]` still marks a confirm and
  order among trailing marker lines stays free (fix-1 tolerance) — keep emitting
  it LAST as insurance.

## fix-2 engine contract — the [[REPLY: #id]] marker (F2-12 + ДОП-3 smart reply, engine sha <sha>)
- NEW whole-line marker: `[[REPLY: #<id>]]` — the engine posts the reply
  anchored (Telegram reply) to that message. Value forms tolerated: `#123`,
  `123`. The line never reaches humans.
- The id MUST be one the INPUT exposed: doctor lines carry `[HH:MM #id]`, lab
  lines now carry `[#id]`. A foreign/invented id is IGNORED (the reply posts
  un-anchored) and logged — inventing ids is the F2-15 fabrication family.
- Judgment rule (owner ДОП-3): anchor when the answer addresses ONE concrete
  message (a clarification to the just-said; a question→answer→question chain);
  when the meaning is assembled from SEVERAL messages — no reply, a plain
  message. Files: answering ABOUT a specific file → reply to that file's
  message (F2-52: verdicts only after a real deep read; human names for files,
  never internal ids).

## fix-2 engine contract — the donor-answer fate kind (F2-06, engine sha <sha>)
- The donor confirm's FACTS vocabulary is now pinned:
  `[[FACTS: {"kind": "donor_answer", "answer": "yes"|"no"}]]` on the
  after-a-reject donor question confirm. The kind is an
  `ObserverProposalKind` member — the vocabulary drift-lock guards it once the
  doctor brain contract names it (polygon duty: add `"kind": "donor_answer"` to
  the contract's FACTS examples).
- Engine default flipped: an UNKNOWN `kind` on a confirm now files
  CLARIFY/unsure — a forgotten kind can no longer masquerade as a confident
  VERDICT (the 2026-07-21 live row-17 lie is impossible).
```

- [ ] **Step 2:** commit `"fix-2 T14: case-bank engine contracts (F2-53/F2-12/F2-06)"`.

---

### T15 — Knowledge-sync (enumerated — no bare "sync the docs")

**Files / template per file (harden-skill templates — Read each template IN FULL +
run its self-review gate before editing):**
- `spec-template.md` → `docs/system/apps/doctor/observer.md` — «Proposal lifecycle» +
  «Manager side» + f8b album sections: single blue button; no delete-at-press
  (messages stay, keyboards strip); lift/restore; `[[REPLY:#id]]`; `donor_answer`
  kind + unknown→CLARIFY; evidence files ride IN the confirm.
- `spec-template.md` → `docs/system/apps/lab/general-board.md` — «Access» (service
  plaques deleted on sight; `forum_topic_created` excluded) + the General relay press
  (single button, strip not delete) + lab INPUT `[#id]` tags.
- `spec-template.md` → `docs/system/libs/flows/topic-turns.md` — the runner
  lift/restore contract around `run_topic_turn` outcomes.
- `docs/system/apps/doctor/logging-events.md` + `docs/system/apps/lab/
  logging-events.md` — retire `observer_confirmation_deleted`; add
  `observer_confirm_keyboard_stripped`, `observer_confirm_keyboard_restored`,
  `brain_dialog_reply_rejected`, `group_service_message_deleted`,
  `group_service_delete_forbidden`, `brain_dialog_confirm_files_failed`.
- `user-template.md`: N/A — no manager-DM behaviour change (F2-37 is fix-5).
- `brain-template.md`: N/A — brains untouched (T14's case bank carries the contracts).

- [ ] Steps: edit each file per its template; run each template's self-review gate;
  `pytest tests/ -q -k "docs or spec or drift"` for any docs-structure locks; commit
  `"fix-2 T15: specs + logging registries synced"`.

---

### T16 — Final gate

- [ ] `ruff check . && uv run mypy .` (or the `/lint` flow) → clean.
- [ ] `pytest tests/` → ALL green (canonical command; ~30s).
- [ ] `pytest tests/tooling/ tests/test_skill_size_drift.py tests/test_rule_guards_drift.py -q` → green (dry gates, size caps, rule guards).
- [ ] Grep sweeps (each must return empty in group-dialog code):
  `grep -rn "delete_messages" apps/doctor/features/dialog apps/lab/features/dialog`,
  `grep -rn "':\\\\n{'" apps libs | grep -v inbox_items`,
  `grep -rn "confirm_keyboard()" apps libs`.
- [ ] Update the hand-off (`dev-hand-off`) → `NEXT: Post-work`; backlog row; commit.

---

## Spec-coverage map (requirement → task)

| Requirement | Task(s) |
|---|---|
| F2-53 §1 voice / no ❓ (brain) | T14 (case bank; polygon) |
| F2-53 §2 questions buttonless, free-form | already engine-true (f8b row 22) — pinned by `test_observer_non_confirm_reply_has_no_keyboard`; reply-on-file via T4/T6/T7 |
| F2-53 §3 single blue «Подтвердить», files shapes | T5, T6, T10 |
| F2-53 §4 button lift + return / re-judge | T5, T7, T14 |
| F2-53 §5 replaces cards/popups (DM untouched) | T9 (+ clarify 8 dev drain) |
| F2-53 §6 toasts stay | no change — `_flash_toast` untouched (T9 keeps it) |
| F2-53 §7 files by stored file_id, no re-upload | T5 (`FilePair` sends), T10 |
| F2-53 §8 bot messages never deleted | T9, T14 |
| F2-12 reply marker + validation | T4, T6, T7, T14 |
| F2-45 speech format + icons + SpeakerRole | T1, T2, T3 |
| F2-49 lab-General→manager route | verified existing (clarify 11); DM body via T3; polygon belt row already in BELT_ROWS |
| F2-52 reply-on-file seams / ids for humans | T4, T6, T7 (лаб `[#id]`), T14 (voice rules) |
| F2-61 service cleanup | T11 |
| F2-06 donor kind + CLARIFY default | T8, T14 |
| Rider R3 living belt map | T13 |
| Case-bank duties (design §4.2 end) | T14 |
| Knowledge-sync gate | T15 |

## Suggested skill/rule improvements (propose-only)

- `handlers.md` §22/§23 mention delete-at-press implicitly via f7 notes — none found
  stale; `middleware.md` needs no edit (the guard's service branch is spec'd in
  general-board.md at T15).
- The `dry` card for `libs.flows.observer_proposals` describes the album tracking
  (`record_album_msg_ids` / `album_ids_for_topic`) — T9 must update that card in the
  same commit (card update ships with the component change — dry skill §1).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every §4.2 design line maps to a task (spec-coverage map);
  terminology matches code (`FlowStepCb`, `ObserverSeam`, `ProposalStateReader`,
  `FilePair` all read from source this session).
- [x] COMPLETENESS: PASS — coverage map has no orphan requirement/task; clarify log
  closes all 13 ambiguities; error paths per task (strip races, restore failures,
  forbidden deletes, confirm_files failure, malformed REPLY value) each carry a step.
- [x] GRANULARITY: PASS — 16 tasks, each independently testable + rejectable; the XL
  item is split T5/T6/T7/T9/T10.
- [x] DEPENDENCY: PASS — graph column verified topologically (T1→T2→T3; T4,T5→T6→T7;
  T5→T9→T10; T11/T12 parallel; T13–T16 tail). No migrations → no two-deploy split.
- [x] TESTABILITY: PASS — every task names test file(s), run command, expected
  FAIL→PASS; verbatim test code included (R1).
- [x] FRESH-EXECUTOR: PASS — exact paths, line anchors, full code blocks; every test
  is written verbatim against the REAL harnesses (fixtures read this session:
  `test_runner.py` `_container_with_bot`/`_run`, `test_confirm_commit.py`
  `_mocks`/`_drive`/`_cb`, `test_topic_group_guard.py` `_allow`/`_message`,
  `test_general_relay.py` `_container`/`_general_relay_body` call shape).
- [x] SAFETY: PASS — all tasks revert-safe (no migrations, no data ops); the only
  behavioural cliff (✏️/◀ retirement) has the clarify-8 drain note.
- [x] RELOCATIONS: PASS — the only symbol move (SpeakerRole) grep-enumerated this
  session: consumers = apps/doctor/models/enums.py, apps/doctor/services/speakers.py,
  libs/flows/observer_proposals.py (comment only), 3 test files — all covered by the
  T1 re-export (zero repoints), pin test included.
- [x] OBSERVABILITY: PASS — new events enumerated per task + registry sync at T15:
  `observer_confirm_keyboard_stripped/restored`, `brain_dialog_reply_rejected`,
  `brain_dialog_confirm_files_failed`, `group_service_message_deleted/…_forbidden`,
  lift/restore DEBUG trails; all INFO+ carry ids via log_extra.
- [x] ERROR-SURFACING: PASS — forbidden service deletes page once per chat (F2-01
  pattern); confirm_files failure logs exception + degrades text-only; restore failure
  WARNs; press failures keep paging via confirm_turn (unchanged); no new silent path.
- [x] GROUND-TRUTH: PASS — External-API ledger filled and probed against installed
  aiogram 3.29.1 (ReplyParameters fields, ContentType members, button style,
  send_photo reply_parameters, delete_messages cap); internal facts carry file:line
  (infra.py:93 parse mode; guard :104-119; migration 019 no-name-column; general relay
  :421-544; `_post` :192-196). Zero deferrals.
- [x] CROSS-REFS: PASS — grepped the finished doc for `T\d`/task refs after final
  numbering; all 16 targets exist; clarify refs (7, 8, 10, 11) point at the right rows.
- [x] RED-FIXTURES: PASS — live probes run this session: `_classify_reply` →
  (VERDICT, CONFIDENT) on donor_answer; observer confirm keyboard = 3 buttons;
  `parse_reply_markers` has no `reply_to_id`; relay shapes read-verified at their
  file:lines; the F2-61 current ignore behaviour is pinned by the existing green
  `test_bot_service_message_is_ignored` + guard source. New-module tests are
  ImportError-exempt.
- [x] PATH-PIN: PASS — every cited path `ls`/read-verified this session; new files
  (`libs/telegram/speech.py`, `libs/flows/group_confirm.py`,
  `tests/libs/models/test_speaker_role.py`, `tests/libs/telegram/test_speech.py`,
  `tests/libs/flows/test_group_confirm.py`, `tests/libs/flows/
  test_brain_markers_reply.py`) marked "create" in their tasks; test homes
  (`test_llm_message.py`, `test_group_sender.py`, `test_mcp_tools_observer.py`,
  `test_media_lines.py`, `test_general_relay.py`) verified to exist.
- [x] BLAST-GREP: PASS — no DI graph change (no new providers; `ProposalStateReader`
  already served via AnyOf). Hardcoded-inventory hits enumerated with their update
  steps: SERVICE_CONTENT_TYPES equality test (T11), SpeakerRole enum-iteration pin
  (T1), parse-mode count table (T3), BELT_ROWS well-formedness (T13), keyboard-shape
  asserts (T6/T9/T10), dead-symbol grep list (T9 step 5). No migration → no
  fresh-DB count. No ban-list contradicts the plan's own mandates.
- [x] REUSE-CATALOG: PASS — the §3 catalog line names the 5 card shards read, the
  nearest components and the reuse verdicts; probe = the design's
  `reuse-probe-2026-07-24.txt` (fix-2 concepts covered; sole new concept is a carded
  enum extension).
