import pytest

import commands
from conftest import last_reply


@pytest.mark.parametrize(
    "text, stored, reply",
    [
        (
            "/greylist_phrase_add 3 buy crypto",
            {"buy crypto": 3},
            "was added into greylist",
        ),
        ("/greylist_phrase_add 0 spam", {}, "not a positive number"),
        ("/greylist_phrase_add -2 spam", {}, "not a positive number"),
        ("/greylist_phrase_add many spam", {}, "not a positive number"),
        ("/greylist_phrase_add 5", {}, "NUMBER and PHRASE"),
        ("/greylist_phrase_add", {}, "NUMBER and PHRASE"),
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
    ],
)
async def test_users_pattern_add(make_update, context, texts, reply):
    for text in texts:
        update = make_update(text)
        await commands.users_pattern_add(update, context)
    assert reply in last_reply(update)


async def test_add_show_remove_roundtrip(greylist, patterns, make_update, context):
    async def run(command, text=None):
        update = make_update(text)
        await command(update, context)
        return last_reply(update)

    await run(commands.greylist_phrase_add, "/greylist_phrase_add 4 free money")
    await run(commands.users_pattern_add, r"/users_pattern_add \d+")
    assert "(free money) for 4 times" in await run(commands.greylist_phrase_show)
    assert r"(\d+)" in await run(commands.users_pattern_show)

    await run(commands.greylist_phrase_remove, "/greylist_phrase_remove free money")
    await run(commands.users_pattern_remove, r"/users_pattern_remove \d+")
    assert greylist.limits() == {}
    assert patterns.all() == []
