import boto3
from pydantic import BaseModel

from bot.config import TABLE_NAME

type AddedAt = str
type NameRegex = str


class UserScore(BaseModel):
    phrase: str | None = None
    count: int = 0


class Newcomer(BaseModel):
    joined_at: int
    checks_left: int


class RemovedSpam(BaseModel):
    id: int
    user_name: str
    text: str
    reason: str


class ChatInfo(BaseModel):
    greylist: dict[str, int] = {}
    block_user_patterns: dict[AddedAt, NameRegex] = {}
    users: dict[str, UserScore] = {}
    spam_rules: list[str] = []
    spam_examples: list[str] = []
    spam_filter_enabled: bool = False
    newcomers: dict[str, Newcomer] = {}
    removed_spam: list[RemovedSpam] = []


class ChatItem:
    table = boto3.resource("dynamodb").Table(TABLE_NAME)

    def __init__(self, chat_id):
        self.key = {"chat": str(chat_id)}

    def load(self) -> ChatInfo:
        item = self.table.get_item(Key=self.key).get("Item", {})
        return ChatInfo.model_validate(item)

    # ponytail: read-modify-write of the whole chat item, last writer wins.
    # Switch to UpdateExpression on nested paths if concurrent updates start losing data.
    def save(self, info: ChatInfo) -> None:
        self.table.put_item(Item={**info.model_dump(), **self.key})


class TextList(ChatItem):
    field: str
    limit: int | None = None

    def all(self) -> list[str]:
        return getattr(self.load(), self.field)

    def add(self, text: str) -> None:
        info = self.load()
        items = getattr(info, self.field)
        items.append(text)
        if self.limit:
            del items[: -self.limit]
        self.save(info)

    def remove(self, number: int) -> str | None:
        info = self.load()
        items = getattr(info, self.field)
        if not 1 <= number <= len(items):
            return None
        removed = items.pop(number - 1)
        self.save(info)
        return removed
