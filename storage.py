import time

import boto3
from pydantic import BaseModel

from config import TABLE_NAME

type AddedAt = str
type NameRegex = str

MAX_SPAM_RULES = 20
MAX_SPAM_RULE_LEN = 500
MAX_SPAM_EXAMPLES = 20


class UserScore(BaseModel):
    phrase: str | None = None
    count: int = 0


class ChatInfo(BaseModel):
    greylist: dict[str, int] = {}
    block_user_patterns: dict[AddedAt, NameRegex] = {}
    users: dict[str, UserScore] = {}
    spam_rules: list[str] = []
    spam_examples: list[str] = []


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


class Greylist(ChatItem):
    def limits(self) -> dict[str, int]:
        return self.load().greylist

    def add(self, phrase, limit):
        info = self.load()
        info.greylist[phrase] = limit
        self.save(info)

    def remove(self, phrase):
        info = self.load()
        if info.greylist.pop(phrase, None) is not None:
            self.save(info)


class UserPatterns(ChatItem):
    def all(self) -> list[str]:
        return list(self.load().block_user_patterns.values())

    def add(self, pattern):
        info = self.load()
        patterns = info.block_user_patterns
        added_at = int(time.time())
        while str(added_at) in patterns:
            added_at += 1
        patterns[str(added_at)] = pattern
        self.save(info)

    def remove(self, pattern):
        info = self.load()
        patterns = info.block_user_patterns
        timestamps = [ts for ts, p in patterns.items() if p == pattern]
        for ts in timestamps:
            del patterns[ts]
        if timestamps:
            self.save(info)


class ChatUser(ChatItem):
    def __init__(self, chat_id, user_id):
        super().__init__(chat_id)
        self.user_id = str(user_id)

    def score(self) -> UserScore:
        return self.load().users.get(self.user_id, UserScore())

    def set_score(self, score: UserScore):
        info = self.load()
        info.users[self.user_id] = score
        self.save(info)

    def reset_score(self):
        info = self.load()
        if info.users.pop(self.user_id, None) is not None:
            self.save(info)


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


class SpamRules(TextList):
    field = "spam_rules"


class SpamExamples(TextList):
    field = "spam_examples"
    limit = MAX_SPAM_EXAMPLES
