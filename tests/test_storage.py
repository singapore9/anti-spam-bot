import pytest
from pydantic import ValidationError

import storage
from conftest import CHAT_ID, USER_ID
from storage import ChatItem, Greylist, UserScore


def test_empty_chat_reads_and_deletes_are_safe(greylist, patterns, user, table):
    assert greylist.limits() == {}
    assert patterns.all() == []
    assert user.score() == UserScore()
    user.reset_score()
    greylist.remove("nope")
    patterns.remove("nope")
    assert table.items == {}


def test_greylist_roundtrip(greylist):
    greylist.add("buy crypto", 3)
    greylist.add("hello", 2)
    assert greylist.limits() == {"buy crypto": 3, "hello": 2}
    greylist.remove("hello")
    assert greylist.limits() == {"buy crypto": 3}


def test_user_patterns_roundtrip(patterns):
    patterns.add(r"\w+bot")
    assert patterns.all() == [r"\w+bot"]
    patterns.remove(r"\w+bot")
    assert patterns.all() == []


def test_user_score_roundtrip(user):
    user.set_score(UserScore(phrase="buy crypto", count=2))
    assert user.score() == UserScore(phrase="buy crypto", count=2)
    user.reset_score()
    assert user.score() == UserScore()


def test_sections_share_one_chat_item(greylist, patterns, user, table):
    greylist.add("hello", 2)
    patterns.add(r"\w+bot")
    user.set_score(UserScore(phrase="hello", count=1))
    assert len(table.items) == 1
    assert greylist.limits() == {"hello": 2}
    assert patterns.all() == [r"\w+bot"]


def test_dynamodb_decimals_come_back_as_int(greylist, user):
    greylist.add("hello", 2)
    user.set_score(UserScore(phrase="hello", count=1))
    info = ChatItem(CHAT_ID).load()
    assert type(info.greylist["hello"]) is int
    assert type(info.users[str(USER_ID)].count) is int


@pytest.mark.parametrize(
    "item",
    [
        {"greylist": {"hello": "many"}},
        {"users": {"42": ["hello", 1]}},
        {"block_user_patterns": ["\\w+"]},
    ],
    ids=["non-int-limit", "old-list-score", "patterns-not-map"],
)
def test_malformed_item_fails_on_read(table, item):
    chat = ChatItem(CHAT_ID)
    table.put_item(Item={**item, **chat.key})
    with pytest.raises(ValidationError):
        chat.load()


def test_chats_are_isolated(greylist):
    greylist.add("hello", 2)
    assert Greylist(CHAT_ID + 1).limits() == {}


@pytest.mark.xfail(
    strict=True,
    reason="BUG: key is time in seconds, 2nd pattern in same second overwrites 1st",
)
def test_two_patterns_same_second(patterns, monkeypatch):
    monkeypatch.setattr(storage.time, "time", lambda: 1)
    patterns.add("a")
    patterns.add("b")
    assert sorted(patterns.all()) == ["a", "b"]
