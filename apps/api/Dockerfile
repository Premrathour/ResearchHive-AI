FROM ghcr.io/astral-sh/uv:0.13.9 AS uv
FROM python:3.11-slim-bookworm
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /opt/hive/apps/api
ENV UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PATH="/opt/hive/apps/api/.venv/bin:$PATH" HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
RUN useradd -m -u 10001 hive && mkdir /data && chown hive:hive /data
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --extra bge --no-cache
COPY --chown=hive:hive app ./app
COPY --chown=hive:hive migrations ./migrations
COPY --chown=hive:hive alembic.ini ./
USER hive
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log"]
