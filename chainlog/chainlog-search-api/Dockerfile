FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY pyproject.toml README.md ./
RUN pip install --no-cache-dir .

RUN mkdir -p /data
ENV SQLITE_PATH=/data/chainlog-search.sqlite3

EXPOSE 8000
CMD ["uvicorn", "chainlog_search_api.api:app", "--host", "0.0.0.0", "--port", "8000"]
