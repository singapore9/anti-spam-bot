import asyncio
import copy
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

for name in (
    "constants",
    "firebase_admin",
    "telegram",
    "telegram.ext",
    "telegram.ext.filters",
    "fastapi",
):
    sys.modules[name] = MagicMock()
sys.modules["firebase_admin"].db = SimpleNamespace(reference=None)

import firebase  # noqa: E402


class FakeRef:
    def __init__(self, store, path):
        self.store, self.path = store, path.strip("/")

    def get(self):
        data = self.store if not self.path else self.store.get(self.path)
        return copy.deepcopy(data)

    def update(self, value):
        self.store.update({str(k): copy.deepcopy(v) for k, v in value.items()})


@pytest.fixture
def ids():
    return SimpleNamespace(bot=1, chat=-100, user=42)


@pytest.fixture
def store(monkeypatch):
    data = {}
    monkeypatch.setattr(
        firebase.db, "reference", lambda path, app=None: FakeRef(data, path)
    )
    return data


@pytest.fixture
def run(ids):
    def run_handler(handler, text):
        message = SimpleNamespace(
            text=text,
            chat_id=ids.chat,
            from_user=SimpleNamespace(id=ids.user),
            reply_text=AsyncMock(),
        )
        update = SimpleNamespace(effective_message=message, message=message)
        context = SimpleNamespace(
            bot=SimpleNamespace(id=ids.bot, ban_chat_member=AsyncMock())
        )
        asyncio.run(handler(update, context))
        return [c.args[0] for c in message.reply_text.await_args_list]

    return run_handler
