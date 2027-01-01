FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PYTHON_DOWNLOADS=never \
    CHAT_DB_PATH=/data/chat.db

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

RUN adduser --disabled-password --gecos "" --no-create-home --uid 10001 appuser \
    && install -d -o appuser -g appuser /data
COPY src/ ./src/
USER appuser

EXPOSE 6969

CMD ["/app/.venv/bin/uvicorn", "--app-dir", "src", "chat_api:app", "--host", "0.0.0.0", "--port", "6969"]
