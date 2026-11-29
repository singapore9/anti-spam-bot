import re

from telegram import Update
from telegram.ext import CallbackContext

from bot.commands.common import command_arg
from bot.storage import Greylist


async def greylist_phrase_show(update: Update, context: CallbackContext) -> None:
    limits = Greylist(update.effective_message.chat_id).limits()
    lines = "\n".join(
        f"...({phrase}) for {limit} times..." for phrase, limit in limits.items()
    )
    await update.message.reply_text(f"Phrases are:\n{lines}")


async def greylist_phrase_remove(update: Update, context: CallbackContext) -> None:
    phrase = command_arg(update)
    if not phrase:
        await update.message.reply_text("This command requires 1 argument")
        return
    Greylist(update.effective_message.chat_id).remove(phrase)
    await update.message.reply_text(
        f'Phrase "{phrase}" was removed from repeat phrases'
    )


async def greylist_phrase_add(update: Update, context: CallbackContext) -> None:
    count, _, phrase = command_arg(update).partition(" ")
    phrase = phrase.strip()
    if not phrase:
        await update.message.reply_text(
            "Command should be called with NUMBER and PHRASE.\n"
            "For example: /command 12 buy crypto"
        )
        return
    limit = int(count) if count.isdecimal() else 0
    if limit < 1:
        await update.message.reply_text(
            "1st argument of command is not a positive number"
        )
        return
    try:
        re.compile(phrase)
    except re.error as e:
        await update.message.reply_text(f"Invalid regex: {e}")
        return
    Greylist(update.effective_message.chat_id).add(phrase, limit)
    await update.message.reply_text(
        f'Phrase "{phrase}" was added into repeat phrases with limit as {limit} repeats.'
    )
