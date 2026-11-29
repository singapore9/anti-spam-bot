# Telegram bot @SilenceKeeperBot

Main idea of this bot:
save groups/chats from spam-accounts.

## How bot does it:
1. Has list of regex patterns for full name (first name + last name).
   New members whose full name fully matches a pattern are banned.
2. Has list of suspicious phrase regex patterns with limit for each of them.
   When account sends messages fully matching the same pattern (case-insensitive) the specified number of times in a row, it is banned.
   Any other message resets the counter.
3. Optional spam filter (off by default): admins describe spam with free-text rules and examples.
   The first messages of members who joined while the filter was on are checked by Claude on Amazon Bedrock.
   Spam messages are deleted (no ban, to be safe with false positives).
   Privacy: when the filter is on, newcomers' message text is sent to Amazon Bedrock.
   `/spam_removed_show` lists the last removed messages: admins can view each one with the model's reason or save it as an example.

Settings are stored per chat.

## Technical info:
1. Database - AWS DynamoDB
2. Telegram API Client - `python-telegram-bot` 22.8
3. Runtime - AWS Lambda (container image), Python 3.14
4. AI (spam filter) - Claude on Amazon Bedrock via `pydantic-ai-slim` (Converse API), default model Claude Haiku 5.5

## How to configure:
1. Telegram:
- 1.1. Make your own bot via @BotFather in Telegram.
- 1.2. Save its token (i'll call it TELEGRAM_TOKEN).
- 1.3. Add commands (they work only for chat admins, including anonymous admins):

```
users_pattern_add - Add full name pattern which will be blocked by bot. Example: /users_pattern_add \s*\w(\s+\w)?\s*
users_pattern_show - Show already configured patterns which will be blocked by bot
users_pattern_remove - Remove full name pattern from list of blocked patterns. Example: /users_pattern_remove \s*\w(\s+\w)?\s*
repeat_phrase_add - Add phrase regex with its limit which will be blocked by bot. Example: /repeat_phrase_add 5 visit my .*channel
repeat_phrase_show - Show already configured phrases with set limits which will be blocked by bot
repeat_phrase_remove - Remove phrase from list of checked phrases. Example: /repeat_phrase_remove visit my .*channel
spam_filter_enable - Turn on the spam filter for newcomers' first messages
spam_filter_disable - Turn off the spam filter
spam_rule_add - Add a spam rule in free text. Example: /spam_rule_add offers of paid work or crypto
spam_rule_show - Show spam filter state and numbered spam rules
spam_rule_remove - Remove spam rule by its number. Example: /spam_rule_remove 2
spam_example_add - Reply to a spam message to save it as an example (the message is deleted)
spam_example_show - Show numbered spam examples
spam_example_remove - Remove spam example by its number. Example: /spam_example_remove 1
spam_removed_show - Show recently removed spam messages with buttons
```

2. AWS:
- 2.1. Create DynamoDB table (default name `anti-spam-bot`, i'll call it TABLE_NAME) with partition key `chat` (String).
- 2.2. Create ECR repository for the bot image.
- 2.3. Create Lambda function from container image with env vars **TELEGRAM_TOKEN**, **TABLE_NAME** and **WEBHOOK_SECRET**
  (1-256 chars `A-Za-z0-9_-`, e.g. `openssl rand -hex 32`).
  Its execution role needs `dynamodb:GetItem` and `dynamodb:PutItem` on the table.
  Optional env **SPAM_MODEL** (default `anthropic.claude-haiku-5-5`). Some regions need an inference profile id
  as SPAM_MODEL, e.g. `us.anthropic.claude-haiku-5-5`.
  For the spam filter the role also needs `bedrock:InvokeModel` on the model (and on the inference profile if used).
  Set the Lambda timeout to at least 30s.
- 2.4. Add Function URL to the Lambda (auth type `NONE`), or put API Gateway HTTP API in front of it.
- 2.5. Auto-deploy from GitHub: every push to `master` runs all pre-commit hooks then updates the Lambda.

## How to Run:
1. Add your bot into your group as administrator with permission to ban users and delete messages.
2. Clone this repo to your machine.
3. Install dependencies: `poetry install`.
4. Push to `master`: GitHub Actions deploys it (see 2.5). Manual way: `make build`, push the image to ECR and point the Lambda to it.
   Local test with Lambda emulator: `make run` (needs TELEGRAM_TOKEN, TABLE_NAME, WEBHOOK_SECRET, AWS_* in env).
5. Set the webhook to the Function URL:
   `https://api.telegram.org/bot<TELEGRAM_TOKEN>/setWebhook?url=<function-url>&secret_token=<WEBHOOK_SECRET>`
6. Enjoy!
