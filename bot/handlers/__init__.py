from telegram import Update
from telegram.ext import CallbackContext

from bot.handlers.members import check_and_ban_new_members
from bot.handlers.messages import calculate_messages, check_spam


async def filter_by_name_and_messages(update: Update, context: CallbackContext) -> None:
    if update.effective_message.new_chat_members:
        await check_and_ban_new_members(update, context)
    else:
        await calculate_messages(update, context)
