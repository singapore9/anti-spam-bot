import time

from bot.storage.base import ChatItem, UserScore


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
