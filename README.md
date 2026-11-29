# Telegram bot @SilenceKeeperBot

Main idea of this bot:
save groups/chats from spam-accounts.

## How bot does it:
1. Has list of regex patterns for full name (first name + last name).
   New members whose full name fully matches a pattern are banned.
2. Has list of suspicious phrase regex patterns with limit for each of them.
   When account sends messages fully matching the same pattern (case-insensitive) the specified number of times in a row, it is banned.
   Any other message resets the counter.

Settings are stored per chat.

## Technical info:
1. Database - AWS DynamoDB
2. Telegram API Client - `python-telegram-bot` 22.8
3. Runtime - AWS Lambda (container image), Python 3.14

## How to configure:
1. Telegram:
- 1.1. Make your own bot via @BotFather in Telegram.
- 1.2. Save its token (i'll call it TELEGRAM_TOKEN).
- 1.3. Add commands (they work only for chat admins, including anonymous admins):

```
users_pattern_add - Add full name pattern which will be blocked by bot. Example: /users_pattern_add \s*\w(\s+\w)?\s*
users_pattern_show - Show already configured patterns which will be blocked by bot
users_pattern_remove - Remove full name pattern from list of blocked patterns. Example: /users_pattern_remove \s*\w(\s+\w)?\s*
greylist_phrase_add - Add phrase regex with its limit which will be blocked by bot. Example: /greylist_phrase_add 5 visit my .*channel
greylist_phrase_show - Show already configured phrases with set limits which will be blocked by bot
greylist_phrase_remove - Remove phrase from list of checked phrases. Example: /greylist_phrase_remove visit my .*channel
```

2. AWS:
- 2.1. Create DynamoDB table (default name `anti-spam-bot`, i'll call it TABLE_NAME) with partition key `chat` (String).
- 2.2. Create ECR repository for the bot image.
- 2.3. Create Lambda function from container image with env vars **TELEGRAM_TOKEN**, **TABLE_NAME** and **WEBHOOK_SECRET**
  (1-256 chars `A-Za-z0-9_-`, e.g. `openssl rand -hex 32`).
  Its execution role needs `dynamodb:GetItem` and `dynamodb:PutItem` on the table.
- 2.4. Add Function URL to the Lambda (auth type `NONE`), or put API Gateway HTTP API in front of it.

## How to Run:
1. Add your bot into your group as administrator with permission to ban users.
2. Clone this repo to your machine.
3. Install dependencies: `poetry install`.
4. Build image: `make build`. Push it to ECR and point the Lambda to it.
   Local test with Lambda emulator: `make run` (needs TELEGRAM_TOKEN, TABLE_NAME, WEBHOOK_SECRET, AWS_* in env).
5. Set the webhook to the Function URL:
   `https://api.telegram.org/bot<TELEGRAM_TOKEN>/setWebhook?url=<function-url>&secret_token=<WEBHOOK_SECRET>`
6. Enjoy!
