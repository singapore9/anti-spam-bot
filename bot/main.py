import asyncio
import base64
import hmac
import json
import logging

from pydantic import BaseModel, Field
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
)
from telegram.ext.filters import COMMAND, TEXT, StatusUpdate

from bot.commands import CALLBACKS, COMMANDS
from bot.config import TELEGRAM_TOKEN, WEBHOOK_SECRET
from bot.handlers import filter_by_name_and_messages

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

# Enable logging
logger = logging.getLogger(__name__)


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
