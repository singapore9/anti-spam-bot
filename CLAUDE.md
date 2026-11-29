# anti-spam-bot

Telegram anti-spam bot (@SilenceKeeperBot). AWS Lambda webhook + python-telegram-bot + DynamoDB.
Setup/config steps for humans: see README.md.

## Stack
- Python 3.14
- python-telegram-bot 22.x (async API).
- boto3, pydantic, pydantic-ai-slim (Bedrock). Deps managed by poetry; requirements.txt is generated (Lambda image installs from it).

## Commands
- Install: `poetry install`
- Build Lambda image: `make build`
- Run locally in Lambda emulator: `make run` (env: TELEGRAM_TOKEN, TABLE_NAME, WEBHOOK_SECRET, AWS_*)
- Regenerate requirements.txt: `make freeze`, then remove `orjson` line.
- Tests: `poetry run pytest` (tests/, external deps stubbed in tests/conftest.py).
- Format: `poetry run black .`. Hooks: `poetry run pre-commit install` once; `poetry run pre-commit run --all-files` to check all.

## Layout
- main.py: `lambda_handler` (Function URL / API Gateway event), handlers (ban new members by name regex; count repeated phrases; `check_spam` for newcomers).
- commands.py: admin commands; names only in `COMMANDS` dict (main.py registers from it). `spam_removed_button` handles `spam_removed:` inline buttons (main.py registers it as `CallbackQueryHandler`); `admin_only` covers commands and callbacks.
- storage.py: all DB access via `Greylist`, `UserPatterns`, `ChatUser`, `SpamRules`, `SpamExamples`, `SpamFilter`, `RemovedSpamLog` (base `ChatItem` loads/saves the chat item; `TextList` is the base for numbered text lists). One DynamoDB item per chat, key `chat` = `<chat_id>`, typed as `ChatInfo` (greylist, block_user_patterns, users: `UserScore`, spam_rules, spam_examples, spam_filter_enabled, newcomers: `Newcomer`, removed_spam: `RemovedSpam`).
- spam_ai.py: `classify` newcomer messages with Claude on Bedrock (PydanticAI `Agent` over a boto3 `bedrock-runtime` client, Converse API, output typed as `Verdict`); fails open (returns None).
- config.py: all env vars (TELEGRAM_TOKEN, TABLE_NAME, WEBHOOK_SECRET, SPAM_MODEL). Read env only here.

## Gotchas
- Importing storage.py creates boto3 table at import time; needs AWS region in env.
- Many Lambda containers run in parallel: never keep state in memory, always in DynamoDB.
- Chat item is read-modify-write, last writer wins.
- lambda_handler always returns 200, else Telegram redelivers the update.
- Settings are per chat; key is chat_id only. One bot per table: never point two bots at one TABLE_NAME.
- Phrase match = `re.fullmatch` of the phrase regex, case-insensitive; other message resets counter.

## Rules
- Never read, print, or commit secrets (TELEGRAM_TOKEN, WEBHOOK_SECRET, AWS keys).
- Keep DB access inside storage.py.
- Update README.md command list when adding/changing bot commands.

## Deploy (AWS Lambda)
1. `make build`, push image to ECR, update Lambda to new image.
2. Lambda env: TELEGRAM_TOKEN, TABLE_NAME, WEBHOOK_SECRET (also setWebhook secret_token), optional SPAM_MODEL. Role: dynamodb GetItem/PutItem on table, bedrock:InvokeModel on the model. Timeout >= 30s.
3. Webhook URL = Lambda Function URL. See README "How to Run".

## Commit messages
- English, one line, imperative mood, capitalized, no trailing period, max ~50 chars.
  Good: `Add greylist phrase limit check`, `Fix args check in remove command`.
  Bad: `added commands`, `more info in output`.
- No Conventional Commits prefixes (`feat:`, `fix:`), no ticket ids.
- Body only when the reason is not obvious: blank line, then why, wrapped at 72.
- One logical change per commit.
