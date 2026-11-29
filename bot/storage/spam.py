import time

from bot.storage.base import ChatItem, Newcomer, RemovedSpam, TextList

MAX_SPAM_RULES = 20
MAX_SPAM_RULE_LEN = 500
MAX_SPAM_EXAMPLES = 20
NEWCOMER_CHECKS = 3
MAX_NEWCOMERS = 1000
MAX_REMOVED_SPAM = 20


class SpamRules(TextList):
    field = "spam_rules"


class SpamExamples(TextList):
    field = "spam_examples"
    limit = MAX_SPAM_EXAMPLES


class SpamFilter(ChatItem):
    def enabled(self) -> bool:
        return self.load().spam_filter_enabled

    def set_enabled(self, enabled: bool) -> None:
        info = self.load()
        info.spam_filter_enabled = enabled
        self.save(info)

    def add_newcomers(self, user_ids: list[int]) -> None:
        if not user_ids:
            return
        info = self.load()
        if not info.spam_filter_enabled:
            return
        now = int(time.time())
        for user_id in user_ids:
            info.newcomers[str(user_id)] = Newcomer(
                joined_at=now, checks_left=NEWCOMER_CHECKS
            )
        by_age = sorted(info.newcomers, key=lambda k: info.newcomers[k].joined_at)
        for user_id in by_age[:-MAX_NEWCOMERS]:
            del info.newcomers[user_id]
        self.save(info)

    def pending_check(self, user_id: int) -> tuple[list[str], list[str]] | None:
        info = self.load()
        if (
            info.spam_filter_enabled
            and str(user_id) in info.newcomers
            and (info.spam_rules or info.spam_examples)
        ):
            return info.spam_rules, info.spam_examples
        return None

    def use_check(self, user_id: int) -> None:
        info = self.load()
        newcomer = info.newcomers.get(str(user_id))
        if newcomer is None:
            return
        newcomer.checks_left -= 1
        if newcomer.checks_left <= 0:
            del info.newcomers[str(user_id)]
        self.save(info)


class RemovedSpamLog(ChatItem):
    def all(self) -> list[RemovedSpam]:
        return self.load().removed_spam

    def add(self, user_name: str, text: str, reason: str) -> None:
        info = self.load()
        items = info.removed_spam
        ids = {item.id for item in items}
        spam_id = int(time.time())
        while spam_id in ids:
            spam_id += 1
        items.append(
            RemovedSpam(id=spam_id, user_name=user_name, text=text, reason=reason)
        )
        del items[:-MAX_REMOVED_SPAM]
        self.save(info)

    def get(self, spam_id: int) -> RemovedSpam | None:
        return next((item for item in self.all() if item.id == spam_id), None)
