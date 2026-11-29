import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import CallbackContext

from bot.commands.common import truncate
from bot.storage import RemovedSpamLog, SpamExamples

logger = logging.getLogger(__name__)


async def spam_removed_show(update: Update, context: CallbackContext) -> None:
    message = update.effective_message
    try:
        await context.bot.delete_message(message.chat_id, message.message_id)
    except Exception:
        logger.exception("Failed to delete spam_removed_show command")
    items = RemovedSpamLog(message.chat_id).all()
    rows = [
        [
            InlineKeyboardButton(
                f"#{n} {item.user_name}", callback_data=f"spam_removed:show:{item.id}"
            ),
            InlineKeyboardButton(
                "To examples", callback_data=f"spam_removed:example:{item.id}"
            ),
        ]
        for n, item in enumerate(items, 1)
    ]
    rows.append([InlineKeyboardButton("Close", callback_data="spam_removed:close")])
    text = f"Recently removed: {len(items)}" if items else "Nothing removed yet"
    await context.bot.send_message(
        message.chat_id, text, reply_markup=InlineKeyboardMarkup(rows)
    )


def save_example(chat_id: int, text: str) -> str:
    examples = SpamExamples(chat_id)
    if text in examples.all():
        return "Already in examples"
    examples.add(text)
    return "Saved as example"


async def spam_removed_button(update: Update, context: CallbackContext) -> None:
    query = update.callback_query
    chat_id = update.effective_chat.id
    action, _, spam_id = query.data.removeprefix("spam_removed:").partition(":")
    if action == "close":
        try:
            await context.bot.delete_message(chat_id, query.message.message_id)
        except Exception:
            logger.exception("Failed to delete removed spam list")
        await query.answer()
        return
    item = RemovedSpamLog(chat_id).get(int(spam_id)) if spam_id.isdigit() else None
    if item is None:
        text = "Message is no longer stored"
    elif action == "example":
        text = save_example(chat_id, item.text)
    else:
        text = truncate(f"{item.user_name}: {item.text}\nReason: {item.reason}", 200)
    await query.answer(text, show_alert=True)
