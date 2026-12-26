FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml README.md ./
COPY ops_briefing_ai ./ops_briefing_ai
RUN pip install --no-cache-dir .

EXPOSE 8000
CMD ["uvicorn", "ops_briefing_ai.service:app", "--host", "0.0.0.0", "--port", "8000"]

