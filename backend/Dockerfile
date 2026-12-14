# One image for both the API (default command) and the agent worker (python -m app.agents.worker).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./
RUN pip install --no-cache-dir ".[production]" \
    && useradd --create-home --uid 10001 talentpath
USER talentpath
EXPOSE 8000
# Render (and similar hosts) set $PORT; 8000 otherwise.
CMD ["sh", "-c", "uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
