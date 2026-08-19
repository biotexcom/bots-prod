# Filters and FSM

## Contents

- [Filter imports](#filter-imports)
- [Command](#command)
- [StateFilter](#statefilter)
- [Magic filter (`F`)](#magic-filter-f)
- [Custom BaseFilter](#custom-basefilter)
- [ChatMemberUpdatedFilter](#chatmemberupdatedfilter)
- [ExceptionTypeFilter / ExceptionMessageFilter](#exceptiontypefilter-exceptionmessagefilter)

aiogram 3.x filter types, custom filters, FSM states/storage/strategy, event isolation, Scenes framework.

## Filter imports

```python
from aiogram.filters import (
    BaseFilter, Filter,
    Command, CommandObject, CommandStart,
    StateFilter,
    ChatMemberUpdatedFilter,
    IS_MEMBER, IS_NOT_MEMBER, IS_ADMIN,
    MEMBER, ADMINISTRATOR, CREATOR, LEFT, KICKED, RESTRICTED,
    JOIN_TRANSITION, LEAVE_TRANSITION, PROMOTED_TRANSITION,
    MagicData, ExceptionMessageFilter, ExceptionTypeFilter,
    and_f, or_f, invert_f,
)
from aiogram import F   # magic filter
```

## Command

```python
Command(
    *values: str | re.Pattern | BotCommand,
    commands=None,               # iterable form
    prefix: str = "/",           # accept multiple: "/!"
    ignore_case: bool = False,
    ignore_mention: bool = False,   # False = reject /foo@OtherBot
    magic: MagicFilter | None = None,
)
```

Injects `command: CommandObject` into the handler:
- `command.command` — the command name (without prefix)
- `command.prefix` — `/` or whatever prefix matched
- `command.args` — everything after the command
- `command.mention` — mentioned bot username or None
- `command.regexp_match` — re.Match if command was a Pattern

`CommandStart(deep_link=False, deep_link_encoded=False, ignore_case=False, ignore_mention=False, magic=None)` — `/start` only. As of aiogram 3.27, `deep_link=False` **properly rejects** `/start <payload>` (previously accepted).

## StateFilter

```python
@router.message(StateFilter(TopicSG.waiting_csv))
async def h(message, state): ...

@router.message(StateFilter("*"))   # any state (including None)
async def any_state(message, state): ...

@router.message(StateFilter(None))   # no state set
async def no_state(message, state): ...
```

aiogram 3 accepts `StatesGroup` members, `*`, `None`, or string state names. The built-in FSMContextMiddleware handles state resolution before the filter runs.

## Magic filter (`F`)

`F` from `aiogram` is the magic_filter library — lets you write predicates on event fields without writing classes.

```python
F.text                              # field exists and is truthy
F.text == "/start"                  # exact match
F.text.startswith("/pay_")
F.text.endswith("?")
F.text.contains("spam")
F.text.regexp(r"^\d+$")
F.text.len() > 5
F.text.lower() == "ok"

F.chat.type == "private"
F.chat.type.in_({"group", "supergroup"})
F.from_user.id.in_({1, 2, 3})
F.from_user.id == 42
F.from_user.is_bot                   # True if field is True
~F.from_user.is_bot                  # negation

F.photo                              # Message has photo field
F.document
F.video
F.voice
F.audio
F.animation
F.sticker
F.video_note
F.is_topic_message                   # Message.is_topic_message == True
F.message_thread_id == 42
```

Combinators on Filter + MagicFilter:
```python
Command("help") | F.text == "help"          # OR
StateFilter(SG.a) & F.text                  # AND
~F.from_user.is_bot                         # NOT
and_f(filter1, filter2)                     # same as &
or_f(filter1, filter2)                      # same as |
invert_f(filter1)                           # same as ~
```

## Custom BaseFilter

Return `True`, `False`, or a dict. Dicts get merged into handler kwargs.

```python
from aiogram.filters import BaseFilter

class IsAdult(BaseFilter):
    def __init__(self, min_age: int) -> None:
        self.min_age = min_age

    async def __call__(self, message: Message, user_service: UserService) -> bool | dict:
        user = await user_service.by_id(message.from_user.id)
        if user.age < self.min_age:
            return False
        return {"user": user}   # merged into handler kwargs

@router.message(IsAdult(min_age=18))
async def handler(message: Message, user: User) -> None:  # user injected by the filter
    ...
```

Filters can access any injected dependency (via Dishka middleware data) by declaring it as a parameter.

## ChatMemberUpdatedFilter

For `my_chat_member` / `chat_member` updates:

```python
from aiogram.filters import ChatMemberUpdatedFilter, JOIN_TRANSITION, LEAVE_TRANSITION

@router.chat_member(ChatMemberUpdatedFilter(member_status_changed=JOIN_TRANSITION))
async def on_user_joined(event: ChatMemberUpdated) -> None: ...

@router.chat_member(ChatMemberUpdatedFilter(member_status_changed=LEAVE_TRANSITION))
async def on_user_left(event: ChatMemberUpdated) -> None: ...
```

Constants available: `IS_MEMBER`, `IS_NOT_MEMBER`, `IS_ADMIN`, `MEMBER`, `ADMINISTRATOR`, `CREATOR`, `LEFT`, `KICKED`, `RESTRICTED`, `JOIN_TRANSITION`, `LEAVE_TRANSITION`, `PROMOTED_TRANSITION`.

## ExceptionTypeFilter / ExceptionMessageFilter

For `dp.errors(...)`:

```python
from aiogram.filters import ExceptionTypeFilter, ExceptionMessageFilter
from aiogram.exceptions import TelegramForbiddenError

@dp.errors(ExceptionTypeFilter(TelegramForbiddenError))
async def on_forbidden(event: ErrorEvent) -> None: ...

@dp.errors(ExceptionMessageFilter(pattern=r".*blocked.*"))
async def on_blocked(event: ErrorEvent) -> None: ...
```
