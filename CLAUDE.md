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
- Tests: `poetry run pytest` (tests/, external deps stubbed in tests/conftest.py). Monkeypatch module constants in the submodule that reads them (e.g. `bot.storage.spam.MAX_NEWCOMERS`), not the `bot.storage` re-export.
- Format: `poetry run black .`. Hooks: `poetry run pre-commit install` once; `poetry run pre-commit run --all-files` to check all.

## Layout
All code lives in the `bot/` package (Lambda handler `bot.main.lambda_handler`).
- bot/main.py: `lambda_handler` (Function URL / API Gateway event) and wiring only: registers the message handler, `COMMANDS` and `CALLBACKS`.
- bot/handlers/: non-command updates. `members.py` bans new members by name regex and records newcomers; `messages.py` counts repeated phrases and runs `check_spam` for newcomers; `__init__.py` dispatches between them.
- bot/commands/: admin commands, one module per group (`users`, `phrases`, `spam`, `removed`), shared helpers in `common.py`. `__init__.py` holds the registries: `COMMANDS` (command name -> callback) and `CALLBACKS` (callback_data regex -> callback); `admin_only` is applied there to every entry, so new commands and buttons are admin-only by default. Command names exist only as `COMMANDS` keys.
- bot/storage/: all DB access. `base.py`: `ChatItem` loads/saves the chat item, `TextList` is the base for numbered text lists, models. One DynamoDB item per chat, key `chat` = `<chat_id>`, typed as `ChatInfo` (greylist, block_user_patterns, users: `UserScore`, spam_rules, spam_examples, spam_filter_enabled, newcomers: `Newcomer`, removed_spam: `RemovedSpam`). `chat.py`: `Greylist`, `UserPatterns`, `ChatUser`. `spam.py`: `SpamRules`, `SpamExamples`, `SpamFilter`, `RemovedSpamLog` and their limits. `__init__.py` re-exports everything; import from `bot.storage`.
- bot/ai/spam.py: `classify` newcomer messages with Claude on Bedrock (PydanticAI `Agent` over a boto3 `bedrock-runtime` client, Converse API, output typed as `Verdict`); fails open (returns None). Import it as a module (`from bot.ai import spam as spam_ai`, call `spam_ai.classify`) so tests can stub it.
- bot/config.py: all env vars (TELEGRAM_TOKEN, TABLE_NAME, WEBHOOK_SECRET, SPAM_MODEL). Read env only here.

## Gotchas
- Importing bot.storage creates boto3 table at import time; needs AWS region in env.
- Many Lambda containers run in parallel: never keep state in memory, always in DynamoDB.
- Chat item is read-modify-write, last writer wins.
- lambda_handler always returns 200, else Telegram redelivers the update.
- Settings are per chat; key is chat_id only. One bot per table: never point two bots at one TABLE_NAME.
- Phrase match = `re.fullmatch` of the phrase regex, case-insensitive; other message resets counter.

## Rules
- Never read, print, or commit secrets (TELEGRAM_TOKEN, WEBHOOK_SECRET, AWS keys).
- Keep DB access inside bot/storage/.
- Update README.md command list when adding/changing bot commands.

## Deploy (AWS Lambda)
1. `make build`, push image to ECR, update Lambda to new image. Handler comes from Dockerfile CMD (`bot.main.lambda_handler`); an `ImageConfig.Command` override on the function wins over it.
2. Lambda env: TELEGRAM_TOKEN, TABLE_NAME, WEBHOOK_SECRET (also setWebhook secret_token), optional SPAM_MODEL. Role: dynamodb GetItem/PutItem on table, bedrock:InvokeModel on the model. Timeout >= 30s.
3. Webhook URL = Lambda Function URL. See README "How to Run".

## Commit messages
- English, one line, imperative mood, capitalized, no trailing period, max ~50 chars.
  Good: `Add greylist phrase limit check`, `Fix args check in remove command`.
  Bad: `added commands`, `more info in output`.
- No Conventional Commits prefixes (`feat:`, `fix:`), no ticket ids.
- Body only when the reason is not obvious: blank line, then why, wrapped at 72.
- One logical change per commit.
