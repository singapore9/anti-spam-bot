import base64
import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from telegram import Chat, Message, Update, User

from bot import handlers, main
from bot.storage import UserScore
from conftest import CHAT_ID, USER_ID


async def send(make_update, context, *texts):
    for text in texts:
        await handlers.calculate_messages(make_update(text), context)


async def test_ban_when_phrase_repeats_up_to_limit(greylist, make_update, context):
    greylist.add("buy crypto", 3)

    await send(make_update, context, "buy crypto", "Buy Crypto")
    context.bot.ban_chat_member.assert_not_awaited()

    await send(make_update, context, "BUY CRYPTO")
    context.bot.ban_chat_member.assert_awaited_once_with(
        chat_id=CHAT_ID, user_id=USER_ID
    )


async def test_mixed_case_phrase_uses_its_limit(greylist, make_update, context):
    greylist.add("Buy Crypto", 2)

    await send(make_update, context, "buy crypto", "buy crypto")
    context.bot.ban_chat_member.assert_awaited_once_with(
        chat_id=CHAT_ID, user_id=USER_ID
    )


async def test_regex_phrase_bans(greylist, make_update, context):
    greylist.add(r"buy.*crypto", 2)

    await send(make_update, context, "Buy cheap crypto", "buy more crypto")
    context.bot.ban_chat_member.assert_awaited_once_with(
        chat_id=CHAT_ID, user_id=USER_ID
    )


async def test_switching_phrase_resets_count(greylist, user, make_update, context):
    greylist.add("a", 2)
    greylist.add("b", 2)

    await send(make_update, context, "a", "b", "a")
    context.bot.ban_chat_member.assert_not_awaited()
    assert user.score() == UserScore(phrase="a", count=1)


async def test_unrelated_message_clears_count(greylist, user, make_update, context):
    greylist.add("spam", 2)

    await send(make_update, context, "spam", "hi there", "spam")
    context.bot.ban_chat_member.assert_not_awaited()
    assert user.score() == UserScore(phrase="spam", count=1)


async def test_counting_phrase_sends_no_replies(greylist, make_update, context):
    greylist.add("spam", 3)

    for update in (make_update("spam"), make_update("spam")):
        await handlers.calculate_messages(update, context)
        update.message.reply_text.assert_not_awaited()


async def test_new_member_matching_pattern_is_banned(patterns, make_update, context):
    patterns.add(r"Spam.*")
    members = [
        MagicMock(id=7, full_name="Spam Bot"),
        MagicMock(id=8, full_name="Alice"),
    ]

    await handlers.check_and_ban_new_members(
        make_update(new_chat_members=members), context
    )
    context.bot.ban_chat_member.assert_awaited_once_with(chat_id=CHAT_ID, user_id=7)


async def test_new_member_is_banned_even_if_reply_fails(patterns, make_update, context):
    patterns.add(r"Spam.*")
    update = make_update(new_chat_members=[MagicMock(id=7, full_name="Spam Bot")])
    update.effective_message.reply_text.side_effect = RuntimeError("flood")

    with pytest.raises(RuntimeError):
        await handlers.check_and_ban_new_members(update, context)
    context.bot.ban_chat_member.assert_awaited_once_with(chat_id=CHAT_ID, user_id=7)


def test_join_message_reaches_message_handler():
    message = Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=CHAT_ID, type="supergroup"),
        new_chat_members=(User(id=7, first_name="Spam", is_bot=False),),
    )
    handler = main.tg_application.handlers[0][0]
    assert handler.check_update(Update(update_id=1, message=message))


async def test_join_does_not_reset_phrase_count(greylist, make_update, context):
    greylist.add("spam", 2)
    join = make_update(new_chat_members=[MagicMock(id=7, full_name="Alice")])
    for update in (make_update("spam"), join, make_update("spam")):
        await handlers.filter_by_name_and_messages(update, context)
    context.bot.ban_chat_member.assert_awaited_once_with(
        chat_id=CHAT_ID, user_id=USER_ID
    )


@pytest.fixture
def process(monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr(main, "process", mock)
    return mock


PAYLOAD = {"update_id": 1}
HEADERS = {"x-telegram-bot-api-secret-token": "secret"}


@pytest.mark.parametrize(
    "event",
    [
        {"body": json.dumps(PAYLOAD), "headers": HEADERS},
        {
            "body": base64.b64encode(json.dumps(PAYLOAD).encode()).decode(),
            "isBase64Encoded": True,
            "headers": HEADERS,
        },
    ],
    ids=["plain", "base64"],
)
def test_handler_decodes_body(process, event):
    assert main.lambda_handler(event, None) == {"statusCode": 200}
    process.assert_awaited_once_with(PAYLOAD)


@pytest.mark.parametrize(
    "event",
    [
        {"body": "not json", "headers": HEADERS},
        {"body": 123, "headers": HEADERS},
        {"body": "e30=", "isBase64Encoded": "maybe", "headers": HEADERS},
    ],
    ids=["bad-json", "non-string-body", "bad-flag"],
)
def test_handler_answers_200_on_malformed_event(process, event):
    assert main.lambda_handler(event, None) == {"statusCode": 200}
    process.assert_not_awaited()


def test_handler_ignores_unrelated_event_fields(process):
    main.lambda_handler(
        {"body": "{}", "headers": {**HEADERS, "x": "y"}, "requestContext": {}}, None
    )
    process.assert_awaited_once_with({})


def test_handler_answers_200_when_processing_fails(process):
    process.side_effect = RuntimeError("telegram down")
    assert main.lambda_handler({"body": "{}", "headers": HEADERS}, None) == {
        "statusCode": 200
    }


@pytest.mark.parametrize(
    "headers",
    [{}, {"x-telegram-bot-api-secret-token": "wrong"}],
    ids=["missing", "wrong"],
)
def test_handler_rejects_bad_secret_token(process, headers):
    assert main.lambda_handler({"body": "{}", "headers": headers}, None) == {
        "statusCode": 200
    }
    process.assert_not_awaited()
