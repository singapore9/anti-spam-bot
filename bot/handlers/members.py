import re

from telegram import Update
from telegram.ext import CallbackContext

from bot.storage import SpamFilter, UserPatterns


async def check_and_ban_new_members(update: Update, context: CallbackContext) -> None:
    chat_id = update.effective_message.chat_id
    new_chat_members = update.effective_message.new_chat_members
    block_user_patterns = UserPatterns(chat_id).all()
    newcomers = []
    for new_chat_member in new_chat_members:
        member_id = new_chat_member.id
        full_name = new_chat_member.full_name
        try:
            for pattern in block_user_patterns:
                if re.fullmatch(pattern, full_name):
                    await context.bot.ban_chat_member(
                        chat_id=chat_id, user_id=member_id
                    )
                    await update.effective_message.reply_text(
                        f"ban for you: {full_name}"
                    )
                    break
            else:
                if not new_chat_member.is_bot:
                    newcomers.append(member_id)
        except Exception as e:
            await update.effective_message.reply_text(f"failed: {e}")
    SpamFilter(chat_id).add_newcomers(newcomers)
