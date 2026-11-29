from unittest.mock import AsyncMock, MagicMock

import pytest

import commands
import storage
from conftest import CHAT_ID, last_reply
from storage import SpamExamples, SpamRules


def test_examples_drop_oldest():
    examples = SpamExamples(CHAT_ID)
    for i in range(storage.MAX_SPAM_EXAMPLES + 1):
        examples.add(str(i))
    assert len(examples.all()) == storage.MAX_SPAM_EXAMPLES
    assert examples.all()[0] == "1"


def test_remove_by_number():
    rules = SpamRules(CHAT_ID)
    rules.add("a")
    rules.add("b")
    assert rules.remove(0) is None
    assert rules.remove(3) is None
    assert rules.remove(1) == "a"
    assert rules.all() == ["b"]


def test_rules_and_examples_are_separate():
    SpamRules(CHAT_ID).add("rule")
    SpamExamples(CHAT_ID).add("example")
    assert SpamRules(CHAT_ID).all() == ["rule"]
    assert SpamExamples(CHAT_ID).all() == ["example"]


def test_old_item_without_spam_fields_loads(table):
    table.items[str(CHAT_ID)] = {"chat": str(CHAT_ID), "greylist": {"a": 1}}
    assert SpamRules(CHAT_ID).all() == []
    assert SpamExamples(CHAT_ID).all() == []


@pytest.mark.parametrize(
    "text, reply",
    [
        ("/spam_rule_add", "requires rule text"),
        ("/spam_rule_add   ", "requires rule text"),
        ("/spam_rule_add " + "x" * (storage.MAX_SPAM_RULE_LEN + 1), "too long"),
        ("/spam_rule_add no ads", "Rule saved"),
    ],
)
async def test_spam_rule_add(make_update, context, text, reply):
    update = make_update(text)
    await commands.spam_rule_add(update, context)
    assert reply in last_reply(update)


async def test_spam_rule_add_count_cap(make_update, context):
    for i in range(storage.MAX_SPAM_RULES):
        SpamRules(CHAT_ID).add(str(i))
    update = make_update("/spam_rule_add one more")
    await commands.spam_rule_add(update, context)
    assert "Too many rules" in last_reply(update)
    assert len(SpamRules(CHAT_ID).all()) == storage.MAX_SPAM_RULES


async def test_spam_rule_show_and_remove(make_update, context):
    SpamRules(CHAT_ID).add("no ads")
    update = make_update("/spam_rule_show")
    await commands.spam_rule_show(update, context)
    assert last_reply(update) == "Rules are:\n1. no ads"

    for text, reply in [
        ("/spam_rule_remove x", "requires a number"),
        ("/spam_rule_remove 2", "No rule #2"),
        ("/spam_rule_remove 1", "Removed rule #1: no ads"),
    ]:
        update = make_update(text)
        await commands.spam_rule_remove(update, context)
        assert reply in last_reply(update)
    assert SpamRules(CHAT_ID).all() == []


async def test_spam_example_add_from_reply(make_update, context):
    replied = MagicMock(text=None, caption="buy crypto", message_id=5)
    update = make_update("/spam_example_add", reply_to_message=replied)
    await commands.spam_example_add(update, context)
    assert SpamExamples(CHAT_ID).all() == ["buy crypto"]
    context.bot.delete_message.assert_awaited_once_with(CHAT_ID, 5)
    assert last_reply(update) == "Example saved"


async def test_spam_example_add_delete_failure_is_logged(make_update, context):
    context.bot.delete_message.side_effect = RuntimeError("no rights")
    replied = MagicMock(text="buy crypto", message_id=5)
    update = make_update("/spam_example_add", reply_to_message=replied)
    await commands.spam_example_add(update, context)
    assert SpamExamples(CHAT_ID).all() == ["buy crypto"]
    assert last_reply(update) == "Example saved"


async def test_spam_example_add_needs_reply(make_update, context):
    update = make_update("/spam_example_add")
    await commands.spam_example_add(update, context)
    assert "Reply to a message" in last_reply(update)
    assert SpamExamples(CHAT_ID).all() == []


async def test_spam_example_show_and_remove(make_update, context):
    SpamExamples(CHAT_ID).add("x" * 150)
    update = make_update("/spam_example_show")
    await commands.spam_example_show(update, context)
    assert last_reply(update) == "Examples are:\n1. " + "x" * 100 + "..."
    for text, reply in [
        ("/spam_example_remove", "requires a number"),
        ("/spam_example_remove 0", "No example #0"),
        ("/spam_example_remove 1", "Removed example #1"),
    ]:
        update = make_update(text)
        await commands.spam_example_remove(update, context)
        assert reply in last_reply(update)


@pytest.mark.parametrize(
    "name, arg",
    [
        ("spam_rule_add", " x"),
        ("spam_rule_remove", " 1"),
        ("spam_example_remove", " 1"),
    ],
)
async def test_spam_commands_are_admin_only(make_update, context, name, arg):
    SpamExamples(CHAT_ID).add("keep")
    context.bot.get_chat_member = AsyncMock(return_value=MagicMock(status="member"))
    update = make_update(f"/{name}{arg}")
    await commands.COMMANDS[name](update, context)
    update.message.reply_text.assert_not_awaited()
    assert SpamRules(CHAT_ID).all() == [] and SpamExamples(CHAT_ID).all() == ["keep"]
