import firebase
import main


def test_counter_grows_on_repeats(store, ids, run):
    firebase.set_chat_info(ids.bot, ids.chat, {firebase.GREYLIST_KEY: {"spam": 10}})
    run(main.calculate_messages, "SPAM")
    run(main.calculate_messages, "spam")
    assert firebase.get_user_info(ids.bot, ids.chat, ids.user) == ["spam", 2]


def test_other_message_resets_counter(store, ids, run):
    firebase.set_chat_info(ids.bot, ids.chat, {firebase.GREYLIST_KEY: {"spam": 10}})
    run(main.calculate_messages, "spam")
    run(main.calculate_messages, "hello")
    assert firebase.get_user_info(ids.bot, ids.chat, ids.user) == [None, 0]
