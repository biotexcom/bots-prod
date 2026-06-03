"""FSM state groups for Track D (DIF + Flight) flows."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class DifOkSG(StatesGroup):
    waiting_date = State()


class DifSkipSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_skip_date = State()


class DifRescheduleSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_date = State()


class DifEntrySG(StatesGroup):
    waiting_date = State()


class FlyOkSG(StatesGroup):
    waiting_date = State()


class NotFlownSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_not_flown_date = State()


class FlightRescheduleSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_date = State()


class FlightEntrySG(StatesGroup):
    waiting_date = State()


__all__ = [
    "DifEntrySG",
    "DifOkSG",
    "DifRescheduleSG",
    "DifSkipSG",
    "FlightEntrySG",
    "FlightRescheduleSG",
    "FlyOkSG",
    "NotFlownSG",
]
