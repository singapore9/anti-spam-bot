FROM python:3.14-bookworm
ARG POETRY_VERSION=2.5.2
RUN python -m venv /opt/poetry && /opt/poetry/bin/pip install -q poetry==$POETRY_VERSION
ENV POETRY_VIRTUALENVS_IN_PROJECT=true

RUN mkdir project
COPY pyproject.toml poetry.lock project/
WORKDIR ./project

RUN /opt/poetry/bin/poetry sync --only main

COPY . .

EXPOSE 8000
