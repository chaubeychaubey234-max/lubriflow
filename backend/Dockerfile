FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client clamav clamav-freshclam && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.12.19 && useradd --create-home --uid 10001 app
RUN install -d -o app -g app -m 0755 /var/lib/clamav && chown -R app:app /var/lib/clamav
COPY deploy/freshclam.conf /etc/clamav/freshclam.conf
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend ./backend
COPY alembic.ini ./
RUN mkdir -p /app/var/documents /app/var/recovery /app/var/backup-status && chown -R app:app /app
ENV PYTHONPATH=/app/backend PYTHONUNBUFFERED=1
USER app
EXPOSE 8000
