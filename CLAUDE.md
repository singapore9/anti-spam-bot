# anti-spam-bot

Telegram anti-spam bot (@SilenceKeeperBot). FastAPI webhook + python-telegram-bot + Firebase Realtime DB.
Setup/config steps for humans: see README.md.

## Stack
- Python 3.9 (keep code 3.9-compatible: no `match`, no `X | Y` types).
- python-telegram-bot 20.0a2 (pre-release, async API). Check APIs against 20.0a2, not latest docs.
- FastAPI, firebase-admin 5.x. Deps managed by poetry; requirements.txt is generated.

## Commands
- Install: `poetry install`
- Run locally: `make uvicorn` (uvicorn main:app, 5 workers)
- Docker: `make run`
- Regenerate requirements.txt: `make freeze`, then remove `orjson` line.
- Tests: `poetry run pytest` (tests/, external deps stubbed in tests/conftest.py). No linter yet.

## Layout
- main.py: FastAPI app, `/webhook` endpoint, handlers (ban new members by name regex; count repeated phrases).
- commands.py: admin commands (/users_pattern_*, /greylist_phrase_*).
- firebase.py: all DB access. DB tree: `/{bot_id}/{chat_id}/{greylist|block_user_patterns|users}`.
- constants.py: secrets (TELEGRAM_TOKEN, FIREBASE_CERTIFICATE, DATABASE_URL). Gitignored. Template: constants.base.py.

## Gotchas
- Importing firebase.py initializes Firebase at import time; needs real constants.py.
- Several uvicorn workers: never keep state in memory, always in Firebase.
- Settings are per chat; always key by bot_id + chat_id.
- Phrase match = whole message, case-insensitive; other message resets counter.

## Rules
- Never read, print, or commit constants.py or Firebase certificate.
- Keep DB access inside firebase.py.
- Update README.md command list when adding/changing bot commands.

## Deploy (AWS EC2 or own server, Docker)
Same on EC2 and any host with Docker. Uses Makefile:
1. `git clone`, put real `constants.py` in repo root.
2. `make run`: builds image, opens bash inside container (port 8000 published).
3. Inside container: `make uvicorn` (starts server from in-container .venv).
4. Detach without stopping: Ctrl-P Ctrl-Q.
5. Public HTTPS + setWebhook: see README "How to Run" step 6. EC2: open port in security group.
- `make run` has no `-d`/`--restart`: server stops if container exits or host reboots.
- `COPY . .` bakes constants.py into image. Never push image to a public registry.

## Commit messages
- English, one line, imperative mood, capitalized, no trailing period, max ~50 chars.
  Good: `Add greylist phrase limit check`, `Fix args check in remove command`.
  Bad: `added commands`, `more info in output`.
- No Conventional Commits prefixes (`feat:`, `fix:`), no ticket ids.
- Body only when the reason is not obvious: blank line, then why, wrapped at 72.
- One logical change per commit.
