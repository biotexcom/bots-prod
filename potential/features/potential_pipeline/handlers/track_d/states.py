"""FSM state groups for Track D (DIF + Flight) flows."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class DifOkSG(StatesGroup):
    waiting_date = State()


class DifSkipSG(StatesGroup):
    waiting_input = State()


class DifRescheduleSG(StatesGroup):
    waiting_choice = State()
    waiting_input = State()
    waiting_date = State()


class FlyOkSG(StatesGroup):
    waiting_date = State()


class NotFlownSG(StatesGroup):
    waiting_input = State()


class FlightRescheduleSG(StatesGroup):
    waiting_choice = State()
    waiting_input = State()
    waiting_date = State()


__all__ = [
    "DifOkSG",
    "DifRescheduleSG",
    "DifSkipSG",
    "FlightRescheduleSG",
    "FlyOkSG",
    "NotFlownSG",
]
