import logging

from telegram import Update
from telegram.ext import CallbackContext

from bot.commands.common import command_arg, numbered, remove_numbered
from bot.storage import (
    MAX_SPAM_RULE_LEN,
    MAX_SPAM_RULES,
    SpamExamples,
    SpamFilter,
    SpamRules,
)

logger = logging.getLogger(__name__)


async def spam_rule_add(update: Update, context: CallbackContext) -> None:
    rules = SpamRules(update.effective_message.chat_id)
    text = command_arg(update)
    if not text:
        await update.message.reply_text("This command requires rule text")
    elif len(text) > MAX_SPAM_RULE_LEN:
        await update.message.reply_text(
            f"Rule is too long (max {MAX_SPAM_RULE_LEN} chars)"
        )
    elif len(rules.all()) >= MAX_SPAM_RULES:
        await update.message.reply_text(f"Too many rules (max {MAX_SPAM_RULES})")
    else:
        rules.add(text)
        await update.message.reply_text("Rule saved")


async def spam_filter_enable(update: Update, context: CallbackContext) -> None:
    SpamFilter(update.effective_message.chat_id).set_enabled(True)
    await update.message.reply_text("Spam filter: on")


async def spam_filter_disable(update: Update, context: CallbackContext) -> None:
    SpamFilter(update.effective_message.chat_id).set_enabled(False)
    await update.message.reply_text("Spam filter: off")


async def spam_rule_show(update: Update, context: CallbackContext) -> None:
    chat_id = update.effective_message.chat_id
    state = "on" if SpamFilter(chat_id).enabled() else "off"
    rules = numbered(SpamRules(chat_id).all())
    await update.message.reply_text(f"Spam filter: {state}\nRules are:\n{rules}")


async def spam_rule_remove(update: Update, context: CallbackContext) -> None:
    await remove_numbered(update, SpamRules(update.effective_message.chat_id), "rule")


async def spam_example_add(update: Update, context: CallbackContext) -> None:
    message = update.effective_message
    replied = message.reply_to_message
    text = replied and (replied.text or replied.caption)
    if not text:
        await update.message.reply_text(
            "Reply to a message with text to save it as a spam example"
        )
        return
    SpamExamples(message.chat_id).add(text)
    try:
        await context.bot.delete_message(message.chat_id, replied.message_id)
    except Exception:
        logger.exception("Failed to delete spam example message")
    await update.message.reply_text("Example saved")


async def spam_example_show(update: Update, context: CallbackContext) -> None:
    examples = SpamExamples(update.effective_message.chat_id).all()
    await update.message.reply_text(f"Examples are:\n{numbered(examples, 100)}")


async def spam_example_remove(update: Update, context: CallbackContext) -> None:
    await remove_numbered(
        update, SpamExamples(update.effective_message.chat_id), "example"
    )
