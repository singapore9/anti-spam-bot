import re

from telegram import ChatMember, Update
from telegram.ext import CallbackContext

from storage import Greylist, UserPatterns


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
    }.items()
}
