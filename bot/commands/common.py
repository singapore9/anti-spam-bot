from telegram import ChatMember, Update
from telegram.ext import CallbackContext

from bot.storage import TextList


def command_arg(update: Update) -> str:
    parts = (update.effective_message.text or "").split(maxsplit=1)
    return parts[1].strip() if len(parts) == 2 else ""


def truncate(text: str, width: int | None) -> str:
    if width is None or len(text) <= width:
        return text
    return text[: width - 3] + "..."


def numbered(items: list[str], width: int | None = None) -> str:
    return "\n".join(f"{i}. {truncate(item, width)}" for i, item in enumerate(items, 1))


async def remove_numbered(update: Update, items: TextList, name: str) -> None:
    try:
        number = int(command_arg(update))
    except ValueError:
        await update.message.reply_text("This command requires a number")
        return
    removed = items.remove(number)
    if removed is None:
        await update.message.reply_text(f"No {name} #{number}")
    else:
        await update.message.reply_text(f"Removed {name} #{number}: {removed}")


def admin_only(callback):
    async def wrapper(update: Update, context: CallbackContext) -> None:
        chat_id = update.effective_chat.id
        query = update.callback_query
        sender_chat = None if query else update.effective_message.sender_chat
        if sender_chat:
            allowed = sender_chat.id == chat_id
        else:
            member = await context.bot.get_chat_member(
                chat_id, update.effective_user.id
            )
            allowed = member.status in (ChatMember.ADMINISTRATOR, ChatMember.OWNER)
        if allowed:
            await callback(update, context)
        elif query:
            await query.answer("Only admins", show_alert=True)

    return wrapper
