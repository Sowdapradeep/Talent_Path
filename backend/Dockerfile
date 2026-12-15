# One image for both the API (default command) and the agent worker (python -m app.agents.worker).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# Dependencies first, from pyproject.toml alone: this layer is reused until the dependency list changes, so a
# code-only update rebuilds in seconds instead of reinstalling every package (which slowed the small server).
COPY pyproject.toml ./
RUN python -c "import tomllib; p = tomllib.load(open('pyproject.toml', 'rb'))['project']; \
print('\n'.join(p['dependencies'] + p.get('optional-dependencies', {}).get('production', [])))" > /tmp/requirements.txt \
    && pip install --no-cache-dir -r /tmp/requirements.txt
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./
RUN pip install --no-cache-dir --no-deps . \
    && useradd --create-home --uid 10001 talentpath
USER talentpath
EXPOSE 8000
# Render (and similar hosts) set $PORT; 8000 otherwise.
CMD ["sh", "-c", "uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
