# Telegram bot @SilenceKeeperBot

Main idea of this bot:
save groups/chats from spam-accounts.

## How bot does it:
1. Has list of regex patterns for full name (first name + last name).
   New members whose full name fully matches a pattern are banned.
2. Has list of suspicious phrases with limit for each of them.
   When account sends the same phrase (whole message, case-insensitive) the specified number of times in a row, it is banned.
   Any other message resets the counter.

Settings are stored per chat.

## Technical info:
1. Database - Firebase Realtime Database
2. Telegram API Client - `python-telegram-bot` 20.0a2
3. Web server - FastAPI, Python 3.9
4. Python 3.9

## How to configure:
1. Telegram:
- 1.1. Make your own bot via @BotFather in Telegram.
- 1.2. Save its token (i'll call it TELEGRAM_TOKEN).
- 1.3. Add commands:

```
users_pattern_add - Add full name pattern which will be blocked by bot. Example: /users_pattern_add \s*\w(\s+\w)?\s*
users_pattern_show - Show already configured patterns which will be blocked by bot
users_pattern_remove - Remove full name pattern from list of blocked patterns. Example: /users_pattern_remove \s*\w(\s+\w)?\s*
greylist_phrase_add - Add phrase with its limit which will be blocked by bot. Example: /greylist_phrase_add 5 visit my channel
greylist_phrase_show - Show already configured phrases with set limits which will be blocked by bot
greylist_phrase_remove - Remove phrase from list of checked phrases. Example: /greylist_phrase_remove visit my channel
```

2. Firebase:
- 2.1. Create project on Firebase.
- 2.2. Add Realtime Database. Save its URL (i'll call it DATABASE_URL).
- 2.3. Configure Realtime Database **Rules** (tab) like this:
```
{
  "rules": {
    ".read": false,
    ".write": false
  }
}
```
- 2.4. On Firebase project settings page, open **Service accounts** and click **Generate new private key**.
- 2.5. The downloaded JSON is the service account certificate (i'll call it FIREBASE_CERTIFICATE). Keep it secret.

## How to Run:
1. Add your bot into your group as administrator with permission to ban users.
2. Clone this repo to your machine.
3. Create file `constants.py` in this folder with your **TELEGRAM_TOKEN**,
   **FIREBASE_CERTIFICATE** (as a dict) and **DATABASE_URL**. (examples are in `constants.base.py`)
4. Install dependencies: `poetry install` (or `pip install -r requirements.txt`).
5. Run server: `make uvicorn` (or `uvicorn main:app --host 0.0.0.0`).
   Docker: `make run`.
6. Expose the server over public HTTPS and set the webhook:
   `https://api.telegram.org/bot<TELEGRAM_TOKEN>/setWebhook?url=https://<your-host>/webhook`
7. Enjoy!
