from unittest.mock import MagicMock
from types import SimpleNamespace

import pytest

import commands


@pytest.fixture
def db(monkeypatch):
    mocks = SimpleNamespace()
    for name in (
        "get_chat_limits",
        "set_chat_limits",
        "del_chat_limits",
        "get_chat_users_patterns",
        "set_chat_users_patterns",
        "del_chat_users_patterns",
    ):
        mock = MagicMock(return_value=None)
        monkeypatch.setattr(commands, name, mock)
        setattr(mocks, name, mock)
    return mocks


def test_users_pattern_show_empty(db, run):
    assert run(commands.users_pattern_show, "/users_pattern_show") == [
        "Patterns are:\n"
    ]


def test_users_pattern_show(db, run):
    db.get_chat_users_patterns.return_value = {"1": "a", "2": "b"}
    assert run(commands.users_pattern_show, "/users_pattern_show") == [
        "Patterns are:\n...(a)...\n...(b)..."
    ]


def test_users_pattern_add_without_arg(db, run):
    assert run(commands.users_pattern_add, "/users_pattern_add") == [
        "This command requires 1 argument"
    ]
    db.set_chat_users_patterns.assert_not_called()


def test_users_pattern_add_new(db, ids, run):
    replies = run(commands.users_pattern_add, r"/users_pattern_add \w+ \w+")
    db.set_chat_users_patterns.assert_called_once_with(ids.bot, ids.chat, r"\w+ \w+")
    assert "was added" in replies[0]


def test_users_pattern_add_existing(db, run):
    db.get_chat_users_patterns.return_value = {"1": "abc"}
    replies = run(commands.users_pattern_add, "/users_pattern_add abc")
    db.set_chat_users_patterns.assert_not_called()
    assert "already in list" in replies[0]


def test_users_pattern_remove_existing(db, ids, run):
    db.get_chat_users_patterns.return_value = {"1": "abc"}
    run(commands.users_pattern_remove, "/users_pattern_remove abc")
    db.del_chat_users_patterns.assert_called_once_with(ids.bot, ids.chat, "abc")


@pytest.mark.parametrize(
    "handler, text, delete",
    [
        (
            commands.users_pattern_remove,
            "/users_pattern_remove abc",
            "del_chat_users_patterns",
        ),
        (
            commands.greylist_phrase_remove,
            "/greylist_phrase_remove spam",
            "del_chat_limits",
        ),
    ],
)
def test_remove_missing(db, run, handler, text, delete):
    run(handler, text)
    getattr(db, delete).assert_not_called()


def test_greylist_phrase_show(db, run):
    db.get_chat_limits.return_value = {"spam": 3}
    assert run(commands.greylist_phrase_show, "/greylist_phrase_show") == [
        "Phrases are:\n...(spam) for 3 times..."
    ]


def test_greylist_phrase_add(db, ids, run):
    run(commands.greylist_phrase_add, "/greylist_phrase_add 3 buy crypto now")
    db.set_chat_limits.assert_called_once_with(ids.bot, ids.chat, "buy crypto now", 3)


def test_greylist_phrase_add_missing_phrase(db, run):
    replies = run(commands.greylist_phrase_add, "/greylist_phrase_add 3")
    db.set_chat_limits.assert_not_called()
    assert "NUMBER and PHRASE" in replies[0]


@pytest.mark.parametrize("count", ["abc", "0", "-2"])
def test_greylist_phrase_add_bad_count(db, count, run):
    replies = run(commands.greylist_phrase_add, f"/greylist_phrase_add {count} spam")
    assert replies == ["1st argument of command is not a positive number"]
    db.set_chat_limits.assert_not_called()


def test_greylist_phrase_remove_existing(db, ids, run):
    db.get_chat_limits.return_value = {"buy crypto": 3}
    run(commands.greylist_phrase_remove, "/greylist_phrase_remove buy crypto")
    db.del_chat_limits.assert_called_once_with(ids.bot, ids.chat, "buy crypto")
