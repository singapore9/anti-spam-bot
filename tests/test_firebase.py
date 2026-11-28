import pytest

import firebase


@pytest.mark.parametrize(
    "getter",
    [
        firebase.get_chat_info,
        firebase.get_chat_limits,
        firebase.get_chat_users_patterns,
    ],
)
def test_get_no_chat(store, ids, getter):
    assert getter(ids.bot, ids.chat) is None


def test_set_and_get_chat_info(store, ids):
    firebase.set_chat_info(ids.bot, ids.chat, {"a": 1})
    firebase.set_chat_info(ids.bot, 7, {"b": 2})
    assert firebase.get_chat_info(ids.bot, ids.chat) == {"a": 1}
    assert firebase.get_chat_info(ids.bot, "7") == {"b": 2}


def test_set_get_del_limits(store, ids):
    firebase.set_chat_limits(ids.bot, ids.chat, "spam", 3)
    firebase.set_chat_limits(ids.bot, ids.chat, "buy", 2)
    assert firebase.get_chat_limits(ids.bot, ids.chat) == {"spam": 3, "buy": 2}
    firebase.del_chat_limits(ids.bot, ids.chat, "spam")
    assert firebase.get_chat_limits(ids.bot, ids.chat) == {"buy": 2}


def test_set_limits_overwrites_count(store, ids):
    firebase.set_chat_limits(ids.bot, ids.chat, "spam", 3)
    firebase.set_chat_limits(ids.bot, ids.chat, "spam", 9)
    assert firebase.get_chat_limits(ids.bot, ids.chat) == {"spam": 9}


def test_set_limits_keeps_patterns(store, ids):
    firebase.set_chat_users_patterns(ids.bot, ids.chat, "x")
    firebase.set_chat_limits(ids.bot, ids.chat, "spam", 3)
    assert list(firebase.get_chat_users_patterns(ids.bot, ids.chat).values()) == ["x"]


@pytest.mark.xfail(
    raises=KeyError, strict=True, reason="BUG: chat has patterns but no greylist"
)
def test_get_limits_chat_without_greylist(store, ids):
    firebase.set_chat_users_patterns(ids.bot, ids.chat, "x")
    assert firebase.get_chat_limits(ids.bot, ids.chat) is None


def test_set_get_del_patterns(store, monkeypatch, ids):
    ticks = iter([1, 2])
    monkeypatch.setattr(firebase.time, "time", lambda: next(ticks))
    firebase.set_chat_users_patterns(ids.bot, ids.chat, "a")
    firebase.set_chat_users_patterns(ids.bot, ids.chat, "b")
    assert firebase.get_chat_users_patterns(ids.bot, ids.chat) == {"1": "a", "2": "b"}
    firebase.del_chat_users_patterns(ids.bot, ids.chat, "a")
    assert firebase.get_chat_users_patterns(ids.bot, ids.chat) == {"2": "b"}


@pytest.mark.xfail(
    strict=True,
    reason="BUG: key is time in seconds, 2nd pattern in same second overwrites 1st",
)
def test_two_patterns_same_second(store, monkeypatch, ids):
    monkeypatch.setattr(firebase.time, "time", lambda: 1)
    firebase.set_chat_users_patterns(ids.bot, ids.chat, "a")
    firebase.set_chat_users_patterns(ids.bot, ids.chat, "b")
    assert sorted(firebase.get_chat_users_patterns(ids.bot, ids.chat).values()) == [
        "a",
        "b",
    ]


def test_get_user_info_no_chat(store, ids):
    assert firebase.get_user_info(ids.bot, ids.chat, ids.user) == [None, 0]


def test_set_user_info_new_chat_creates_default_greylist(store, ids):
    firebase.set_user_info(ids.bot, ids.chat, ids.user, ["spam", 1])
    assert firebase.get_user_info(ids.bot, ids.chat, ids.user) == ["spam", 1]
    assert firebase.get_chat_limits(ids.bot, ids.chat) == {
        "phrase for test bot": firebase.DEFAULT_LIMIT
    }


def test_set_get_del_user_info(store, ids):
    firebase.set_chat_info(ids.bot, ids.chat, {firebase.GREYLIST_KEY: {"spam": 3}})
    firebase.set_user_info(ids.bot, ids.chat, ids.user, ["spam", 2])
    firebase.set_user_info(ids.bot, ids.chat, 7, ["spam", 1])
    assert firebase.get_user_info(ids.bot, ids.chat, ids.user) == ["spam", 2]
    firebase.del_user_info(ids.bot, ids.chat, ids.user)
    assert firebase.get_user_info(ids.bot, ids.chat, ids.user) == [None, 0]
    assert firebase.get_user_info(ids.bot, ids.chat, 7) == ["spam", 1]


def test_del_last_user_removes_users_key(store, ids):
    firebase.set_user_info(ids.bot, ids.chat, ids.user, ["spam", 1])
    firebase.del_user_info(ids.bot, ids.chat, ids.user)
    assert firebase.USERS_KEY not in firebase.get_chat_info(ids.bot, ids.chat)


@pytest.mark.xfail(
    raises=KeyError, strict=True, reason="BUG: chat exists but has no users key"
)
def test_del_user_info_chat_without_users(store, ids):
    firebase.set_chat_info(ids.bot, ids.chat, {firebase.GREYLIST_KEY: {"spam": 3}})
    firebase.del_user_info(ids.bot, ids.chat, ids.user)


@pytest.mark.xfail(
    strict=True,
    reason="BUG: set_chat_limits stores users=None, get_user_info returns None",
)
def test_get_user_info_after_set_limits(store, ids):
    firebase.set_chat_limits(ids.bot, ids.chat, "spam", 3)
    assert firebase.get_user_info(ids.bot, ids.chat, ids.user) == [None, 0]
