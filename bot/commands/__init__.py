from bot.commands.common import admin_only
from bot.commands.phrases import (
    greylist_phrase_add,
    greylist_phrase_remove,
    greylist_phrase_show,
)
from bot.commands.removed import spam_removed_button, spam_removed_show
from bot.commands.spam import (
    spam_example_add,
    spam_example_remove,
    spam_example_show,
    spam_filter_disable,
    spam_filter_enable,
    spam_rule_add,
    spam_rule_remove,
    spam_rule_show,
)
from bot.commands.users import (
    users_pattern_add,
    users_pattern_remove,
    users_pattern_show,
)

COMMANDS = {
    name: admin_only(callback)
    for name, callback in {
        "users_pattern_add": users_pattern_add,
        "users_pattern_show": users_pattern_show,
        "users_pattern_remove": users_pattern_remove,
        "repeat_phrase_add": greylist_phrase_add,
        "repeat_phrase_show": greylist_phrase_show,
        "repeat_phrase_remove": greylist_phrase_remove,
        "spam_filter_enable": spam_filter_enable,
        "spam_filter_disable": spam_filter_disable,
        "spam_rule_add": spam_rule_add,
        "spam_rule_show": spam_rule_show,
        "spam_rule_remove": spam_rule_remove,
        "spam_example_add": spam_example_add,
        "spam_example_show": spam_example_show,
        "spam_example_remove": spam_example_remove,
        "spam_removed_show": spam_removed_show,
    }.items()
}

CALLBACKS = {
    "^spam_removed:": admin_only(spam_removed_button),
}
