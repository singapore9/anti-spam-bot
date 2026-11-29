from unittest.mock import AsyncMock, MagicMock

import pytest
from telegram import Chat

from bot import commands
from conftest import CHAT_ID, last_reply


@pytest.mark.parametrize(
    "text, stored, reply",
    [
        (
            "/repeat_phrase_add 3 buy crypto",
            {"buy crypto": 3},
            "was added into repeat phrases",
        ),
        ("/repeat_phrase_add 0 spam", {}, "not a positive number"),
        ("/repeat_phrase_add -2 spam", {}, "not a positive number"),
        ("/repeat_phrase_add many spam", {}, "not a positive number"),
        ("/repeat_phrase_add 5", {}, "NUMBER and PHRASE"),
        ("/repeat_phrase_add", {}, "NUMBER and PHRASE"),
        ("/repeat_phrase_add 03 spam", {"spam": 3}, "limit as 3 repeats"),
        ("/repeat_phrase_add \u00b3 spam", {}, "not a positive number"),
        ("/repeat_phrase_add 2 buy (crypto", {}, "Invalid regex"),
    ],
)
async def test_greylist_phrase_add(greylist, make_update, context, text, stored, reply):
    update = make_update(text)
    await commands.greylist_phrase_add(update, context)
    assert greylist.limits() == stored
    assert reply in last_reply(update)


@pytest.mark.parametrize(
    "texts, reply",
    [
        (["/users_pattern_add"], "requires 1 argument"),
        ([r"/users_pattern_add \w+bot"], "was added"),
        ([r"/users_pattern_add \w+bot"] * 2, "already in list"),
        (["/users_pattern_add ("], "Invalid regex"),
    ],
)
async def test_users_pattern_add(make_update, context, texts, reply):
    for text in texts:
        update = make_update(text)
        await commands.users_pattern_add(update, context)
    assert reply in last_reply(update)


@pytest.mark.parametrize(
    "command", [commands.users_pattern_remove, commands.greylist_phrase_remove]
)
async def test_remove_requires_argument(make_update, context, command):
    update = make_update("/remove")
    await command(update, context)
    assert "requires 1 argument" in last_reply(update)


async def test_add_show_remove_roundtrip(greylist, patterns, make_update, context):
    async def run(command, text=None):
        update = make_update(text)
        await command(update, context)
        return last_reply(update)

    await run(commands.greylist_phrase_add, "/repeat_phrase_add 4 free money")
    await run(commands.users_pattern_add, r"/users_pattern_add \d+")
    assert "(free money) for 4 times" in await run(commands.greylist_phrase_show)
    assert r"(\d+)" in await run(commands.users_pattern_show)

    await run(commands.greylist_phrase_remove, "/repeat_phrase_remove free money")
    await run(commands.users_pattern_remove, r"/users_pattern_remove \d+")
    assert greylist.limits() == {}
    assert patterns.all() == []


@pytest.mark.parametrize(
    "status, sender_chat, stored",
    [
        ("member", None, []),
        ("administrator", None, [".*"]),
        ("left", Chat(id=CHAT_ID, type="supergroup"), [".*"]),
        ("administrator", Chat(id=-200, type="channel"), []),
    ],
)
async def test_commands_are_admin_only(
    patterns, make_update, context, status, sender_chat, stored
):
    context.bot.get_chat_member = AsyncMock(return_value=MagicMock(status=status))
    update = make_update("/users_pattern_add .*")
    update.effective_message.sender_chat = sender_chat
    await commands.COMMANDS["users_pattern_add"](update, context)
    assert patterns.all() == stored
