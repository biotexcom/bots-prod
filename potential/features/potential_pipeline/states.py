"""FSM groups for potential pipeline. S2 introduces only CardSG.viewing."""

from aiogram.fsm.state import State, StatesGroup


class CardSG(StatesGroup):
    """The trainee is viewing a candidate's main card.

    `contact_id` is stored in state.data, set when PotListOpen fires and
    read by every PotCard handler. FSM state is required so content-filter
    middleware (S3+) can pin expected message types per step.
    """

    viewing = State()


class SearchSG(StatesGroup):
    waiting_query = State()
