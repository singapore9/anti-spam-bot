import asyncio
import base64
import hmac
import json
import logging
import re

from pydantic import BaseModel, Field
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackContext,
    CallbackQueryHandler,
    MessageHandler,
    CommandHandler,
)
from telegram.ext.filters import COMMAND, TEXT, StatusUpdate

from bot.config import TELEGRAM_TOKEN, WEBHOOK_SECRET
from bot.commands import CALLBACKS, COMMANDS
from bot.storage import (
    ChatUser,
    Greylist,
    RemovedSpamLog,
    SpamFilter,
    UserPatterns,
    UserScore,
)
from bot import spam_ai

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

# Enable logging
logger = logging.getLogger(__name__)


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


async def filter_by_name_and_messages(update: Update, context: CallbackContext) -> None:
    if update.effective_message.new_chat_members:
        await check_and_ban_new_members(update, context)
    else:
        await calculate_messages(update, context)


def get_tg_application():
    tg_application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    tg_application.add_handler(
        MessageHandler(
            filters=(TEXT & ~COMMAND) | StatusUpdate.NEW_CHAT_MEMBERS,
            callback=filter_by_name_and_messages,
        )
    )
    for name, callback in COMMANDS.items():
        tg_application.add_handler(CommandHandler(name, callback))
    for pattern, callback in CALLBACKS.items():
        tg_application.add_handler(CallbackQueryHandler(callback, pattern=pattern))
    return tg_application


tg_application = get_tg_application()
# One loop for the whole Lambda container: the bot's HTTP client is bound to it
# and is reused across warm invocations.
loop = asyncio.new_event_loop()


async def process(data: dict) -> None:
    await tg_application.initialize()
    await tg_application.process_update(Update.de_json(data, tg_application.bot))


class WebhookEvent(BaseModel):
    body: str = "{}"
    headers: dict[str, str] = {}
    is_base64_encoded: bool = Field(False, alias="isBase64Encoded")

    @property
    def payload(self) -> dict:
        raw = base64.b64decode(self.body) if self.is_base64_encoded else self.body
        return json.loads(raw)


def lambda_handler(event, context):
    try:
        webhook = WebhookEvent.model_validate(event)
        token = webhook.headers.get("x-telegram-bot-api-secret-token", "")
        if not hmac.compare_digest(token, WEBHOOK_SECRET):
            raise PermissionError("Invalid webhook secret token")
        loop.run_until_complete(process(webhook.payload))
    except Exception:
        # Always answer 200: Telegram retries non-2xx and would redeliver the same update.
        logger.exception("Webhook error")
    return {"statusCode": 200}
