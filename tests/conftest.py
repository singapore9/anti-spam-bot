import copy
import os
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

# Must be set before config is imported: it reads env at import time.
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("TELEGRAM_TOKEN", "123:abc")
os.environ.setdefault("WEBHOOK_SECRET", "secret")

import pytest  # noqa: E402

from bot.storage import ChatItem, ChatUser, Greylist, UserPatterns  # noqa: E402

CHAT_ID, USER_ID = -100, 42


def _decimals(value):
    if isinstance(value, dict):
        return {k: _decimals(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_decimals(v) for v in value]
    if isinstance(value, int) and not isinstance(value, bool):
        return Decimal(value)
    return value


class FakeTable:
    def __init__(self):
        self.items = {}

    def get_item(self, Key):
        item = self.items.get(Key["chat"])
        return {"Item": _decimals(copy.deepcopy(item))} if item else {}

    def put_item(self, Item):
        self.items[Item["chat"]] = copy.deepcopy(Item)


@pytest.fixture(autouse=True)
def table(monkeypatch):
    fake = FakeTable()
    monkeypatch.setattr(ChatItem, "table", fake)
    return fake


@pytest.fixture
def greylist():
    return Greylist(CHAT_ID)


@pytest.fixture
def patterns():
    return UserPatterns(CHAT_ID)


@pytest.fixture
def user():
    return ChatUser(CHAT_ID, USER_ID)


@pytest.fixture
def context():
    ctx = MagicMock()
    ctx.bot.ban_chat_member = AsyncMock()
    ctx.bot.delete_message = AsyncMock()
    ctx.bot.send_message = AsyncMock()
    return ctx


@pytest.fixture
def make_update():
    def make(text=None, new_chat_members=(), reply_to_message=None):
        message = MagicMock(
            text=text,
            chat_id=CHAT_ID,
            message_id=1,
            new_chat_members=list(new_chat_members),
            sender_chat=None,
            reply_to_message=reply_to_message,
        )
        message.from_user.id = USER_ID
        message.from_user.full_name = "Spam Bot"
        message.reply_text = AsyncMock()
        return MagicMock(
            effective_message=message,
            message=message,
            effective_user=message.from_user,
            effective_chat=MagicMock(id=CHAT_ID),
            callback_query=None,
        )

    return make


@pytest.fixture
def make_callback():
    def make(data):
        query = MagicMock(data=data)
        query.message.chat_id = CHAT_ID
        query.message.message_id = 9
        query.answer = AsyncMock()
        return MagicMock(
            callback_query=query,
            effective_message=query.message,
            effective_user=MagicMock(id=USER_ID),
            effective_chat=MagicMock(id=CHAT_ID),
        )

    return make


def last_reply(update):
    return update.message.reply_text.await_args.args[0]
