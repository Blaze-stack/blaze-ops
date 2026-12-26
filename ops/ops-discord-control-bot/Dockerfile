FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml README.md ./
COPY ops_discord_control_bot ./ops_discord_control_bot

RUN pip install --no-cache-dir .

CMD ["ops-discord-control-bot"]
