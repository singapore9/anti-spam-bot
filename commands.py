import logging
import re

from telegram import ChatMember, Update
from telegram.ext import CallbackContext

from storage import (
    MAX_SPAM_RULE_LEN,
    MAX_SPAM_RULES,
    Greylist,
    SpamExamples,
    SpamFilter,
    SpamRules,
    TextList,
    UserPatterns,
)

logger = logging.getLogger(__name__)


async def users_pattern_show(update: Update, context: CallbackContext) -> None:
    patterns = UserPatterns(update.effective_message.chat_id)
    user_id = update.effective_message.from_user.id

    user_patterns = patterns.all()
    user_patterns_str = "\n".join(
        [f"...({user_pattern})..." for user_pattern in user_patterns]
    )

    await update.message.reply_text(f"Patterns are:\n{user_patterns_str}")


async def greylist_phrase_show(update: Update, context: CallbackContext) -> None:
    greylist = Greylist(update.effective_message.chat_id)
    user_id = update.effective_message.from_user.id

    greylist_phrases = greylist.limits()
    greylist_phrases_str = "\n".join(
        [
            f"...({greylist_phrase}) for {limit} times..."
            for greylist_phrase, limit in greylist_phrases.items()
        ]
    )

    await update.message.reply_text(f"Phrases are:\n{greylist_phrases_str}")


async def users_pattern_remove(update: Update, context: CallbackContext) -> None:
    patterns = UserPatterns(update.effective_message.chat_id)
    user_pattern = (
        (update.effective_message.text or "").strip().split(" ", maxsplit=1)[-1]
    )
    user_id = update.effective_message.from_user.id

    if user_pattern:
        user_patterns = patterns.all()
        if user_pattern in user_patterns:
            patterns.remove(user_pattern)

    await update.message.reply_text(
        f'Pattern "{user_pattern}" was removed from list of blocked usernames'
    )


async def greylist_phrase_remove(update: Update, context: CallbackContext) -> None:
    greylist = Greylist(update.effective_message.chat_id)
    phrase = (update.effective_message.text or "").strip().split(" ", maxsplit=1)[-1]
    user_id = update.effective_message.from_user.id

    if phrase:
        greylist_phrases_with_limits = greylist.limits()
        if phrase in greylist_phrases_with_limits:
            greylist.remove(phrase)

    await update.message.reply_text(
        f'Phrase "{phrase}" was removed from repeat phrases'
    )


async def users_pattern_add(update: Update, context: CallbackContext) -> None:
    patterns = UserPatterns(update.effective_message.chat_id)
    command_args = (update.effective_message.text or "").strip().split(" ", maxsplit=1)
    if len(command_args) == 1:
        await update.message.reply_text(f"This command requires 1 argument")
        return

    user_pattern = command_args[-1]
    try:
        re.compile(user_pattern)
    except re.error as e:
        await update.message.reply_text(f"Invalid regex: {e}")
        return
    user_id = update.effective_message.from_user.id

    if user_pattern:
        user_patterns = patterns.all()
        if user_pattern in user_patterns:
            await update.message.reply_text(
                f'Pattern "{user_pattern}" is already in list of blocked usernames'
            )
        else:
            patterns.add(user_pattern)
            await update.message.reply_text(
                f'Pattern "{user_pattern}" was added in list of blocked usernames'
            )
    else:
        await update.message.reply_text(f"Can't read pattern from command call")


async def greylist_phrase_add(update: Update, context: CallbackContext) -> None:
    greylist = Greylist(update.effective_message.chat_id)
    count_and_phrase = (
        (update.effective_message.text or "").strip().split(" ", maxsplit=1)[-1]
    )
    user_id = update.effective_message.from_user.id

    if count_and_phrase:
        if len(count_and_phrase.split(" ", maxsplit=1)) != 2:
            await update.message.reply_text(
                f"Command should be called with NUMBER and PHRASE.\n"
                f"For example: /command 12 buy crypto"
            )
        else:
            count, phrase = count_and_phrase.split(" ", maxsplit=1)
            try:
                count = int(count)
                if count < 1:
                    raise ValueError("...not positive ")
            except ValueError:
                count = -1
                await update.message.reply_text(
                    "1st argument of command is not a positive number"
                )
            phrase = phrase.strip()
            if not phrase:
                await update.message.reply_text("2nd argument of command is empty")
            if count > 0 and phrase:
                try:
                    re.compile(phrase)
                except re.error as e:
                    await update.message.reply_text(f"Invalid regex: {e}")
                    return
                greylist.add(phrase, count)
                await update.message.reply_text(
                    f'Phrase "{phrase}" was added into repeat phrases with limit as {count} repeats.'
                )


def command_arg(update: Update) -> str:
    parts = (update.effective_message.text or "").split(maxsplit=1)
    return parts[1].strip() if len(parts) == 2 else ""


def numbered(items: list[str], width: int | None = None) -> str:
    return "\n".join(
        f"{i}. {item[:width] + '...' if width and len(item) > width else item}"
        for i, item in enumerate(items, 1)
    )


async def remove_numbered(update: Update, items: TextList, name: str) -> None:
    try:
        number = int(command_arg(update))
    except ValueError:
        await update.message.reply_text("This command requires a number")
        return
    removed = items.remove(number)
    if removed is None:
        await update.message.reply_text(f"No {name} #{number}")
    else:
        await update.message.reply_text(f"Removed {name} #{number}: {removed}")


async def spam_rule_add(update: Update, context: CallbackContext) -> None:
    rules = SpamRules(update.effective_message.chat_id)
    text = command_arg(update)
    if not text:
        await update.message.reply_text("This command requires rule text")
    elif len(text) > MAX_SPAM_RULE_LEN:
        await update.message.reply_text(
            f"Rule is too long (max {MAX_SPAM_RULE_LEN} chars)"
        )
    elif len(rules.all()) >= MAX_SPAM_RULES:
        await update.message.reply_text(f"Too many rules (max {MAX_SPAM_RULES})")
    else:
        rules.add(text)
        await update.message.reply_text("Rule saved")


async def spam_filter_enable(update: Update, context: CallbackContext) -> None:
    SpamFilter(update.effective_message.chat_id).set_enabled(True)
    await update.message.reply_text("Spam filter: on")


async def spam_filter_disable(update: Update, context: CallbackContext) -> None:
    SpamFilter(update.effective_message.chat_id).set_enabled(False)
    await update.message.reply_text("Spam filter: off")


async def spam_rule_show(update: Update, context: CallbackContext) -> None:
    chat_id = update.effective_message.chat_id
    state = "on" if SpamFilter(chat_id).enabled() else "off"
    rules = numbered(SpamRules(chat_id).all())
    await update.message.reply_text(f"Spam filter: {state}\nRules are:\n{rules}")


async def spam_rule_remove(update: Update, context: CallbackContext) -> None:
    await remove_numbered(update, SpamRules(update.effective_message.chat_id), "rule")


async def spam_example_add(update: Update, context: CallbackContext) -> None:
    message = update.effective_message
    replied = message.reply_to_message
    text = replied and (replied.text or replied.caption)
    if not text:
        await update.message.reply_text(
            "Reply to a message with text to save it as a spam example"
        )
        return
    SpamExamples(message.chat_id).add(text)
    try:
        await context.bot.delete_message(message.chat_id, replied.message_id)
    except Exception:
        logger.exception("Failed to delete spam example message")
    await update.message.reply_text("Example saved")


async def spam_example_show(update: Update, context: CallbackContext) -> None:
    examples = SpamExamples(update.effective_message.chat_id).all()
    await update.message.reply_text(f"Examples are:\n{numbered(examples, 100)}")


async def spam_example_remove(update: Update, context: CallbackContext) -> None:
    await remove_numbered(
        update, SpamExamples(update.effective_message.chat_id), "example"
    )


def admin_only(callback):
    async def wrapper(update: Update, context: CallbackContext) -> None:
        message = update.effective_message
        if message.sender_chat:
            allowed = message.sender_chat.id == message.chat_id
        else:
            member = await context.bot.get_chat_member(
                message.chat_id, message.from_user.id
            )
            allowed = member.status in (ChatMember.ADMINISTRATOR, ChatMember.OWNER)
        if allowed:
            await callback(update, context)

    return wrapper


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
    }.items()
}
