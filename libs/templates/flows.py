"""Universal prompts for `libs/flows/` consumers.

Single source of truth for text-input + date-picker flow strings.
Bilingual via `libs.core.i18n._t(ru, uz)` resolved at call time per the
user's `_lang_var`.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from libs.core.i18n import _t

# Mirrors `AsyncStrGetter` / `AsyncTitleGetter` in `libs.flows.*` — declared
# here (a plain alias, no runtime import) to avoid a libs.templates ↔ libs.flows
# import cycle.
AsyncStrGetter = Callable[[int, int, str], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class FlowPrompts:
    """Bilingual prompt strings for text-input + date-picker flows.

    `text_input()` — used by every `TextInputLLMConfig.prompt_text` consumer.
    `date_picker()` — used by all date-picker flows (standalone and compound stage-2).
    """

    @staticmethod
    def text_input() -> str:
        """Universal text-input prompt — `«Введите текст…»` / `«Matn kiriting…»`."""
        return _t(
            ru="<b>«Введите текст…»</b>",
            uz="<b>«Matn kiriting…»</b>",
        )

    @staticmethod
    def date_picker() -> str:
        """Universal date-picker title — `«Выбери дату»` / `«Sanani tanlang»`."""
        return _t(
            ru="<b>«Выбери дату»</b>",
            uz="<b>«Sanani tanlang»</b>",
        )

    @staticmethod
    def flow_cancel_label() -> str:
        return _t(
            ru="◀ Отмена",
            uz="◀ Bekor qilish",
        )

    @staticmethod
    def calendar_cancel_label() -> str:
        return FlowPrompts.flow_cancel_label()

    @staticmethod
    def confirm_label() -> str:
        return _t(ru="✅ Подтверждаю", uz="✅ Tasdiqlayman")

    @staticmethod
    def group_confirm_label() -> str:
        """The ONE blue group confirm button (F2-53 §3) — both WORDS
        owner-confirmed 2026-07-24; the ✅ prefix added fix-2 (ledger 7,
        «должно быть одинаково») so every surface's confirm looks the same
        as the DM's `confirm_label`."""
        return _t(ru="✅ Подтвердить", uz="✅ Tasdiqlash")

    @staticmethod
    def confirm_question() -> str:
        # D10 (smart-normalizer): code-appended, rendered bold. Markdown form
        # is MANDATORY: the sole render path (send_llm_text) html-escapes the
        # whole text BEFORE converting the Markdown subset, so literal <b> tags
        # would show as text while **…** becomes a real <b>.
        return _t(ru="**Подтверждаешь?**", uz="**Tasdiqlaysizmi?**")

    @staticmethod
    def llm_processing_toast() -> str:
        return _t(
            ru="⏳ Подождите, обрабатываю...",
            uz="⏳ Kuting, qayta ishlanmoqda...",
        )

    @staticmethod
    def brain_entry_prompt() -> str:
        """The ONE idle «what now» line on every action surface (fix-2
        ledger 4, owner 2026-07-28): bold, NO quotes or brackets around it.
        Mid-flow per-action prompts are untouched — handlers-potential.md
        §39 keeps them. The entry header itself is rendered by the consumer
        adapter."""
        return _t(
            ru="<b>Что делаем дальше?</b>",
            uz="<b>Endi nima qilamiz?</b>",
        )

    @staticmethod
    def brain_could_not_process() -> str:
        """Brain-dialog generic failure banner (engine last-resort + unknown)."""
        return _t(
            ru="Не получилось обработать. Попробуйте ещё раз или отмените.",
            uz="Qayta ishlab boʻlmadi. Yana urinib koʻring yoki bekor qiling.",
        )

    @staticmethod
    def brain_input_failed() -> str:
        """F2-38 item 3 — the inbound path died even after retries: never dead
        silence; the ◀ cancel keyboard rides along (F2-37: ◀ is eternal)."""
        return _t(
            ru="⚠️ Не получилось обработать сообщение — отправьте ещё раз.",
            uz="⚠️ Xabarni qayta ishlab boʻlmadi — qaytadan yuboring.",
        )

    @staticmethod
    def brain_send_file_or_text() -> str:
        """Content-rule reply for a disallowed type in a brain dialog (C8)."""
        return _t(
            ru="Отправьте текст или фото/скан паспорта",
            uz="Matn yoki pasport foto/skanini yuboring",
        )

    @staticmethod
    def brain_doing() -> str:
        """Instant ✅ toast FALLBACK when the brain skipped its [[TOAST: …]]
        line — process wording only (the outcome is not known yet)."""
        return _t(ru="⏳ Выполняю…", uz="⏳ Bajaryapman…")

    @staticmethod
    def press_session_stale() -> str:
        """✅ pressed with nothing staged (fix-3 §4.6) — the engine restarted
        between the confirm and the press, so there is nothing to commit. Say
        so instead of pretending the press worked."""
        return _t(
            ru="Сессия устарела — повтори",
            uz="Sessiya eskirdi — qaytadan bajaring",
        )

    @staticmethod
    def press_state_drifted() -> str:
        """A staged action re-validated at press time and REFUSED — her card
        changed between the confirm and the press (fix-3 §4.6). The fresh card
        beside this line shows the real state."""
        return _t(
            ru="Не получилось — состояние карточки изменилось, открой карточку заново",
            uz="Bajarilmadi — karta holati oʻzgardi, kartani qaytadan oching",
        )

    @staticmethod
    def brain_saved_screen_stale() -> str:
        """✅ outcome IS committed but the success render (collapse / fresh
        card) broke — tell the truth instead of the failure banner, so the
        manager never re-✅s an already-committed dialog."""
        return _t(
            ru="✅ Сохранено, но экран не обновился — откройте карточку заново.",
            uz="✅ Saqlandi, lekin ekran yangilanmadi — kartochkani qaytadan oching.",
        )


async def flow_prompt_text_input(
    _telegram_id: int,
    _entity_id: int,
    _lang: str,
) -> str:
    """Phase S13 sub-scope E — single async prompt for all text-input flows.

    Wraps `FlowPrompts.text_input()` to match the `AsyncStrGetter` signature
    (`Callable[[int, int, str], Awaitable[str]]`) expected by
    `TextInputLLMConfig.prompt_text`. Args are intentionally unused —
    trainee's context is implicit from the button she just tapped.
    """
    return FlowPrompts.text_input()


def static_prompt(getter: Callable[[], str]) -> AsyncStrGetter:
    """Adapt a sync no-arg bilingual template method to `AsyncStrGetter`.

    Used by `TextInputLLMConfig.prompt_text` / `DatePickerConfig.title_text`
    consumers that want a fixed per-action prompt (Bug 3). The trainee's
    context is implicit from the button she tapped, so the (tid, eid, lang)
    args are intentionally unused — `_t` resolves the language via `_lang_var`.
    """

    async def _getter(_telegram_id: int, _entity_id: int, _lang: str) -> str:
        return getter()

    return _getter


__all__ = [
    "AsyncStrGetter",
    "FlowPrompts",
    "flow_prompt_text_input",
    "static_prompt",
]
