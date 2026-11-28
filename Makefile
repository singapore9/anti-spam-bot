SHELL = /bin/bash

build:
	docker build -t anti-spam-bot .

# curl -XPOST localhost:9000/2015-03-31/functions/function/invocations -d '{"body": "{}", "headers": {"x-telegram-bot-api-secret-token": "<WEBHOOK_SECRET>"}}'
run: build
	docker run --rm -p 9000:8080 -e TELEGRAM_TOKEN -e TABLE_NAME -e WEBHOOK_SECRET -e AWS_REGION \
		-e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY -e AWS_SESSION_TOKEN anti-spam-bot

# don't forget to remove orjson library (for deploy with deta.sh) from requirements.txt
freeze:
	source ./.venv/bin/activate && pip list --format=freeze > requirements.txt
