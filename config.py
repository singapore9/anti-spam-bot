import os

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]
if not WEBHOOK_SECRET:
    raise RuntimeError("WEBHOOK_SECRET must not be empty")
TABLE_NAME = os.environ.get("TABLE_NAME", "anti-spam-bot")
SPAM_MODEL = os.environ.get("SPAM_MODEL", "anthropic.claude-haiku-5-5")
