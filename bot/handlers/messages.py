import logging
import re

from telegram import Update
from telegram.ext import CallbackContext

from bot.ai import spam as spam_ai
from bot.storage import ChatUser, Greylist, RemovedSpamLog, SpamFilter, UserScore

logger = logging.getLogger(__name__)


async def check_spam(update: Update, context: CallbackContext) -> None:
    message = update.effective_message
    user = message.from_user
    spam_filter = SpamFilter(message.chat_id)
    pending = spam_filter.pending_check(user.id)
    if pending is None:
        return
    verdict = await spam_ai.classify(message.text or "", *pending)
    if verdict is None:
        return
    spam_filter.use_check(user.id)
    if not verdict.spam:
        return
    logger.info("Spam from %s: %s", user.id, verdict.reason)
    try:
        await context.bot.delete_message(message.chat_id, message.message_id)
    except Exception:
        logger.exception("Failed to delete spam message")
        return
    RemovedSpamLog(message.chat_id).add(
        user.full_name, message.text or "", verdict.reason
    )
    try:
        await context.bot.send_message(
            message.chat_id, f"Removed a spam message from {user.full_name}"
        )
    except Exception:
        logger.exception("Failed to report removed spam")


async def calculate_messages(update: Update, context: CallbackContext) -> None:
    text = update.effective_message.text or ""
    chat_id = update.effective_message.chat_id
    user_id = update.effective_message.from_user.id
    user = ChatUser(chat_id, user_id)

    text_like_pattern = False
    score = user.score()
    latest_pattern, count = score.phrase, score.count
    grey_phrases_limits = Greylist(chat_id).limits()

    for pattern, specific_limit in sorted(grey_phrases_limits.items()):
        if re.fullmatch(pattern, text, re.IGNORECASE):
            text_like_pattern = True
            if latest_pattern != pattern:
                count = 1
            else:
                count += 1

            if specific_limit <= count:
                await context.bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
                await update.effective_message.reply_text(
                    f"I'm sorry (not). Your behaviour similar to spam-accounts, ban!"
                )
            user.set_score(UserScore(phrase=pattern, count=count))
            break
    if not text_like_pattern:
        user.reset_score()
        await check_spam(update, context)
