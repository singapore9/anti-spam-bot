import re

from telegram import Update
from telegram.ext import CallbackContext

from bot.commands.common import command_arg
from bot.storage import UserPatterns


async def users_pattern_show(update: Update, context: CallbackContext) -> None:
    patterns = UserPatterns(update.effective_message.chat_id).all()
    lines = "\n".join(f"...({pattern})..." for pattern in patterns)
    await update.message.reply_text(f"Patterns are:\n{lines}")


async def users_pattern_remove(update: Update, context: CallbackContext) -> None:
    pattern = command_arg(update)
    if not pattern:
        await update.message.reply_text("This command requires 1 argument")
        return
    UserPatterns(update.effective_message.chat_id).remove(pattern)
    await update.message.reply_text(
        f'Pattern "{pattern}" was removed from list of blocked usernames'
    )


async def users_pattern_add(update: Update, context: CallbackContext) -> None:
    pattern = command_arg(update)
    if not pattern:
        await update.message.reply_text("This command requires 1 argument")
        return
    try:
        re.compile(pattern)
    except re.error as e:
        await update.message.reply_text(f"Invalid regex: {e}")
        return
    patterns = UserPatterns(update.effective_message.chat_id)
    if pattern in patterns.all():
        await update.message.reply_text(
            f'Pattern "{pattern}" is already in list of blocked usernames'
        )
        return
    patterns.add(pattern)
    await update.message.reply_text(
        f'Pattern "{pattern}" was added in list of blocked usernames'
    )
