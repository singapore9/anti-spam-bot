import asyncio
import base64
import json
import logging
import re

from pydantic import BaseModel, Field
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackContext,
    MessageHandler,
    CommandHandler,
)
from telegram.ext.filters import TEXT, COMMAND

from config import TELEGRAM_TOKEN
from commands import (
    users_pattern_add,
    users_pattern_show,
    users_pattern_remove,
    greylist_phrase_add,
    greylist_phrase_show,
    greylist_phrase_remove,
)
from storage import DEFAULT_LIMIT, ChatUser, Greylist, UserPatterns, UserScore

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

# Enable logging
logger = logging.getLogger(__name__)


async def check_and_ban_new_members(update: Update, context: CallbackContext) -> None:
    chat_id = update.effective_message.chat_id
    new_chat_members = update.effective_message.new_chat_members
    block_user_patterns = UserPatterns(chat_id).all()
    for new_chat_member in new_chat_members:
        member_id = new_chat_member.id
        full_name = new_chat_member.full_name
        try:
            for pattern in block_user_patterns:
                if re.fullmatch(pattern, full_name):
                    await update.effective_message.reply_text(
                        f"ban for you: {full_name}"
                    )
                    await context.bot.ban_chat_member(
                        chat_id=chat_id, user_id=member_id
                    )
                    break
        except Exception as e:
            await update.effective_message.reply_text(f"failed: {e}")


async def calculate_messages(update: Update, context: CallbackContext) -> None:
    text = update.effective_message.text
    text_lower = (text or "").lower()
    chat_id = update.effective_message.chat_id
    user_id = update.effective_message.from_user.id
    user = ChatUser(chat_id, user_id)

    text_like_pattern = False
    score = user.score()
    latest_pattern, count = score.phrase, score.count
    grey_phrases_limits = Greylist(chat_id).limits()
    grey_phrases = list(grey_phrases_limits)

    for pattern in grey_phrases:
        pattern_lower = pattern.lower()
        await update.effective_message.reply_text(
            f"We are checking this message ({text_lower}) with pattern: {pattern_lower}"
        )
        if text_lower == pattern_lower:
            text_like_pattern = True
            specific_limit = grey_phrases_limits.get(pattern_lower, DEFAULT_LIMIT)

            await update.effective_message.reply_text(
                f"Limits: {grey_phrases_limits} ({specific_limit}), your score was: {count} ({type(count)}). Be careful!"
            )
            await update.effective_message.reply_text(
                f"Latest phrase: {latest_pattern}, pattern: {pattern_lower}"
            )

            if latest_pattern != pattern_lower:
                count = 1
            else:
                count += 1

            if count > 1:
                await update.effective_message.reply_text(
                    f"1st step of refreshing info about you"
                )
                user.reset_score()

            if specific_limit <= count:
                await context.bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
                await update.effective_message.reply_text(
                    f"I'm sorry (not). Your behaviour similar to spam-accounts, ban!"
                )
            user.set_score(UserScore(phrase=pattern_lower, count=count))
            break
    if not text_like_pattern:
        user.reset_score()


async def filter_by_name_and_messages(update: Update, context: CallbackContext) -> None:
    await check_and_ban_new_members(update, context)
    await calculate_messages(update, context)


def get_tg_application():
    tg_application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    tg_application.add_handler(
        MessageHandler(filters=TEXT & ~COMMAND, callback=filter_by_name_and_messages)
    )
    tg_application.add_handler(CommandHandler("users_pattern_add", users_pattern_add))
    tg_application.add_handler(CommandHandler("users_pattern_show", users_pattern_show))
    tg_application.add_handler(
        CommandHandler("users_pattern_remove", users_pattern_remove)
    )
    tg_application.add_handler(
        CommandHandler("greylist_phrase_add", greylist_phrase_add)
    )
    tg_application.add_handler(
        CommandHandler("greylist_phrase_show", greylist_phrase_show)
    )
    tg_application.add_handler(
        CommandHandler("greylist_phrase_remove", greylist_phrase_remove)
    )
    # users_pattern_add "\s*\w\("
    # users_pattern_show
    # users_pattern_remove "\s*\w\s("
    # greylist_phrase_add 5 hello
    # greylist_phrase_show
    # greylist_phrase_remove hello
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
    is_base64_encoded: bool = Field(False, alias="isBase64Encoded")

    @property
    def payload(self) -> dict:
        raw = base64.b64decode(self.body) if self.is_base64_encoded else self.body
        return json.loads(raw)


def lambda_handler(event, context):
    try:
        loop.run_until_complete(process(WebhookEvent.model_validate(event).payload))
    except Exception:
        # Always answer 200: Telegram retries non-2xx and would redeliver the same update.
        logger.exception("Webhook error")
    return {"statusCode": 200}
