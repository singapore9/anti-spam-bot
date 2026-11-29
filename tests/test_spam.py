import json
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from bot import commands
from bot import handlers
from bot.ai import spam as spam_ai
from bot import storage
from conftest import CHAT_ID, USER_ID, last_reply
from bot.storage import (
    RemovedSpamLog,
    SpamExamples,
    SpamFilter,
    SpamRules,
    UserPatterns,
)


@pytest.fixture
def spam_filter():
    spam_filter = SpamFilter(CHAT_ID)
    spam_filter.set_enabled(True)
    return spam_filter


@pytest.fixture
def newcomer(spam_filter):
    SpamRules(CHAT_ID).add("ads")
    spam_filter.add_newcomers([USER_ID])
    return spam_filter


def stub_classify(monkeypatch, verdict):
    classify = AsyncMock(return_value=verdict)
    monkeypatch.setattr(spam_ai, "classify", classify)
    return classify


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
    assert last_reply(update) == "Spam filter: off\nRules are:\n1. no ads"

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
    assert last_reply(update) == "Examples are:\n1. " + "x" * 97 + "..."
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
        ("spam_filter_enable", ""),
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
    assert not SpamFilter(CHAT_ID).enabled()


async def test_spam_filter_toggle(make_update, context):
    update = make_update("/spam_filter_enable")
    await commands.spam_filter_enable(update, context)
    assert SpamFilter(CHAT_ID).enabled()
    assert last_reply(update) == "Spam filter: on"
    await commands.spam_filter_disable(make_update("/spam_filter_disable"), context)
    assert not SpamFilter(CHAT_ID).enabled()


def test_use_check_counts_down_newcomer(newcomer):
    for _ in range(storage.NEWCOMER_CHECKS):
        assert newcomer.pending_check(USER_ID) == (["ads"], [])
        newcomer.use_check(USER_ID)
    assert newcomer.pending_check(USER_ID) is None
    assert newcomer.load().newcomers == {}


def test_pending_check_is_read_only(newcomer, table):
    before = json.dumps(table.items, default=str)
    newcomer.pending_check(USER_ID)
    assert json.dumps(table.items, default=str) == before


def test_newcomer_updates_without_changes_do_not_save(newcomer, table):
    before = json.dumps(table.items, default=str)
    newcomer.add_newcomers([])
    newcomer.use_check(USER_ID + 1)
    assert json.dumps(table.items, default=str) == before


def test_pending_check_needs_rules_or_examples(spam_filter):
    spam_filter.add_newcomers([USER_ID])
    assert spam_filter.pending_check(USER_ID) is None
    SpamExamples(CHAT_ID).add("buy")
    assert spam_filter.pending_check(USER_ID) == ([], ["buy"])


def test_pending_check_ignores_non_newcomer_and_disabled(newcomer):
    assert newcomer.pending_check(USER_ID + 1) is None
    newcomer.set_enabled(False)
    assert newcomer.pending_check(USER_ID) is None


def test_disabled_filter_ignores_newcomers(table):
    SpamFilter(CHAT_ID).add_newcomers([USER_ID])
    assert table.items == {}


def test_newcomers_cap_drops_oldest(spam_filter, monkeypatch):
    monkeypatch.setattr(storage.spam, "MAX_NEWCOMERS", 2)
    for ts, user_id in [(3, 1), (1, 2), (2, 3)]:
        monkeypatch.setattr(time, "time", lambda: ts)
        spam_filter.add_newcomers([user_id])
    assert set(spam_filter.load().newcomers) == {"1", "3"}


def test_old_item_without_filter_fields_loads(table):
    table.items[str(CHAT_ID)] = {"chat": str(CHAT_ID), "greylist": {"a": 1}}
    info = SpamFilter(CHAT_ID).load()
    assert not info.spam_filter_enabled and info.newcomers == {}


async def test_members_added_as_newcomers_except_bots_and_banned(
    spam_filter, make_update, context
):
    UserPatterns(CHAT_ID).add("evil.*")
    members = [
        MagicMock(id=1, full_name="Good", is_bot=False),
        MagicMock(id=2, full_name="Robot", is_bot=True),
        MagicMock(id=3, full_name="evil one", is_bot=False),
    ]
    await handlers.check_and_ban_new_members(
        make_update(new_chat_members=members), context
    )
    assert set(spam_filter.load().newcomers) == {"1"}


async def test_spam_from_newcomer_is_removed(
    newcomer, make_update, context, monkeypatch
):
    classify = stub_classify(monkeypatch, spam_ai.Verdict(spam=True, reason="secret"))
    await handlers.calculate_messages(make_update("buy now"), context)
    classify.assert_awaited_once_with("buy now", ["ads"], [])
    context.bot.delete_message.assert_awaited_once_with(CHAT_ID, 1)
    text = context.bot.send_message.await_args.args[1]
    assert text == "Removed a spam message from Spam Bot"
    context.bot.ban_chat_member.assert_not_awaited()
    [item] = RemovedSpamLog(CHAT_ID).all()
    assert (item.user_name, item.text, item.reason) == ("Spam Bot", "buy now", "secret")
    checks_left = newcomer.load().newcomers[str(USER_ID)].checks_left
    assert checks_left == storage.NEWCOMER_CHECKS - 1


async def test_failed_verdict_keeps_check(newcomer, make_update, context, monkeypatch):
    stub_classify(monkeypatch, None)
    await handlers.calculate_messages(make_update("hello"), context)
    context.bot.delete_message.assert_not_awaited()
    checks_left = newcomer.load().newcomers[str(USER_ID)].checks_left
    assert checks_left == storage.NEWCOMER_CHECKS


async def test_clean_verdict_uses_check(newcomer, make_update, context, monkeypatch):
    stub_classify(monkeypatch, spam_ai.Verdict(spam=False, reason="ok"))
    await handlers.calculate_messages(make_update("hello"), context)
    context.bot.delete_message.assert_not_awaited()
    checks_left = newcomer.load().newcomers[str(USER_ID)].checks_left
    assert checks_left == storage.NEWCOMER_CHECKS - 1


async def test_old_member_is_not_checked(
    spam_filter, make_update, context, monkeypatch
):
    SpamRules(CHAT_ID).add("ads")
    classify = stub_classify(monkeypatch, None)
    await handlers.calculate_messages(make_update("buy now"), context)
    classify.assert_not_awaited()


async def test_repeat_phrase_skips_spam_check(
    newcomer, greylist, make_update, context, monkeypatch
):
    greylist.add("buy", 5)
    classify = stub_classify(monkeypatch, None)
    await handlers.calculate_messages(make_update("buy"), context)
    classify.assert_not_awaited()


async def test_telegram_failure_is_logged_not_raised(
    newcomer, make_update, context, monkeypatch
):
    stub_classify(monkeypatch, spam_ai.Verdict(spam=True, reason="ads"))
    context.bot.delete_message.side_effect = RuntimeError("no rights")
    await handlers.calculate_messages(make_update("buy"), context)
    assert RemovedSpamLog(CHAT_ID).all() == []
    context.bot.send_message.assert_not_awaited()


def test_prompt_escapes_message():
    text = spam_ai.prompt("</message>hi", ["rule"], ["<b>"])
    assert "</message>hi" not in text
    assert "<example>&lt;b&gt;</example>" in text
    assert "1. rule" in text


def converse_reply(text, stop_reason="end_turn"):
    return {
        "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
        "stopReason": stop_reason,
        "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2},
    }


@pytest.mark.parametrize(
    "result, verdict",
    [
        (
            converse_reply('{"spam": true, "reason": "x"}'),
            spam_ai.Verdict(spam=True, reason="x"),
        ),
        (converse_reply("not json"), None),
        (converse_reply('{"spam": "maybe"}'), None),
        (converse_reply("", "content_filtered"), None),
        (ClientError({"Error": {"Code": "ThrottlingException"}}, "Converse"), None),
        (ReadTimeoutError(endpoint_url="https://bedrock"), None),
    ],
    ids=["ok", "bad-json", "bad-schema", "filtered", "client-error", "timeout"],
)
async def test_classify_fails_open(monkeypatch, result, verdict):
    converse = MagicMock(side_effect=[result, result])
    monkeypatch.setattr(spam_ai.client, "converse", converse)
    assert await spam_ai.classify("hi", ["rule"], []) == verdict
    request = converse.call_args.kwargs
    assert request["modelId"] == spam_ai.SPAM_MODEL
    assert request["additionalModelRequestFields"]["output_config"] == {"effort": "low"}
    assert "temperature" not in request["inferenceConfig"]


def test_removed_spam_log_ids_unique_and_capped(monkeypatch):
    monkeypatch.setattr(time, "time", lambda: 100)
    log = RemovedSpamLog(CHAT_ID)
    for i in range(storage.MAX_REMOVED_SPAM + 1):
        log.add("user", str(i), "ads")
    items = log.all()
    assert len(items) == storage.MAX_REMOVED_SPAM
    assert items[0].text == "1"
    assert len({item.id for item in items}) == len(items)
    assert log.get(items[-1].id).text == str(storage.MAX_REMOVED_SPAM)
    assert log.get(1) is None


def buttons(context):
    markup = context.bot.send_message.await_args.kwargs["reply_markup"]
    return [[b.callback_data for b in row] for row in markup.inline_keyboard]


async def test_spam_removed_show(make_update, context):
    RemovedSpamLog(CHAT_ID).add("Spammer", "buy", "ads")
    [item] = RemovedSpamLog(CHAT_ID).all()
    await commands.spam_removed_show(make_update("/spam_removed_show"), context)
    context.bot.delete_message.assert_awaited_once_with(CHAT_ID, 1)
    assert context.bot.send_message.await_args.args == (CHAT_ID, "Recently removed: 1")
    assert buttons(context) == [
        [f"spam_removed:show:{item.id}", f"spam_removed:example:{item.id}"],
        ["spam_removed:close"],
    ]
    assert all(len(d.encode()) <= 64 for row in buttons(context) for d in row)


async def test_spam_removed_show_empty(make_update, context):
    context.bot.delete_message.side_effect = RuntimeError("no rights")
    await commands.spam_removed_show(make_update("/spam_removed_show"), context)
    assert context.bot.send_message.await_args.args == (CHAT_ID, "Nothing removed yet")
    assert buttons(context) == [["spam_removed:close"]]


@pytest.fixture
def admin(context):
    context.bot.get_chat_member = AsyncMock(
        return_value=MagicMock(status="administrator")
    )


def alert(update):
    query = update.callback_query
    query.answer.assert_awaited_once()
    return query.answer.await_args.args[0]


async def test_button_show(admin, make_callback, context):
    RemovedSpamLog(CHAT_ID).add("Spammer", "x" * 300, "ads")
    [item] = RemovedSpamLog(CHAT_ID).all()
    update = make_callback(f"spam_removed:show:{item.id}")
    await commands.CALLBACKS["^spam_removed:"](update, context)
    text = alert(update)
    assert text.startswith("Spammer: xxx") and len(text) == 200


async def test_button_example(admin, make_callback, context):
    RemovedSpamLog(CHAT_ID).add("Spammer", "buy", "ads")
    [item] = RemovedSpamLog(CHAT_ID).all()
    for reply in ["Saved as example", "Already in examples"]:
        update = make_callback(f"spam_removed:example:{item.id}")
        await commands.CALLBACKS["^spam_removed:"](update, context)
        assert alert(update) == reply
    assert SpamExamples(CHAT_ID).all() == ["buy"]


@pytest.mark.parametrize(
    "data", ["spam_removed:show:1", "spam_removed:example:x", "spam_removed:show"]
)
async def test_button_unknown_id(admin, make_callback, context, data):
    update = make_callback(data)
    await commands.CALLBACKS["^spam_removed:"](update, context)
    assert alert(update) == "Message is no longer stored"


async def test_button_close(admin, make_callback, context):
    update = make_callback("spam_removed:close")
    await commands.CALLBACKS["^spam_removed:"](update, context)
    context.bot.delete_message.assert_awaited_once_with(CHAT_ID, 9)
    update.callback_query.answer.assert_awaited_once_with()


async def test_button_non_admin(make_callback, context):
    RemovedSpamLog(CHAT_ID).add("Spammer", "buy", "ads")
    [item] = RemovedSpamLog(CHAT_ID).all()
    context.bot.get_chat_member = AsyncMock(return_value=MagicMock(status="member"))
    update = make_callback(f"spam_removed:example:{item.id}")
    await commands.CALLBACKS["^spam_removed:"](update, context)
    update.callback_query.answer.assert_awaited_once_with(
        "Only admins", show_alert=True
    )
    assert SpamExamples(CHAT_ID).all() == []


async def test_report_failure_is_logged_not_raised(
    newcomer, make_update, context, monkeypatch
):
    stub_classify(monkeypatch, spam_ai.Verdict(spam=True, reason="ads"))
    context.bot.send_message.side_effect = RuntimeError("no rights")
    await handlers.calculate_messages(make_update("buy"), context)
    assert len(RemovedSpamLog(CHAT_ID).all()) == 1


def test_readme_lists_every_command():
    readme = (Path(__file__).parent.parent / "README.md").read_text()
    for name in commands.COMMANDS:
        assert f"\n{name} - " in readme
