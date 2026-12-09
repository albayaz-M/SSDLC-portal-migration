FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY Sync-SSDLC/ssdlc_portal/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY Sync-SSDLC/ssdlc_portal/ ./
RUN DEBUG=false \
    SECRET_KEY=build-only-not-for-runtime \
    DB_NAME=build-only \
    DB_USER=build-only \
    DB_PASSWORD=build-only \
    DB_HOST=127.0.0.1 \
    DISABLE_SCHEDULER=true \
    python manage.py collectstatic --noinput \
    && groupadd --system app \
    && useradd --system --gid app --create-home app \
    && chown -R app:app /app

USER app
EXPOSE 8000

CMD ["gunicorn", "ssdlc_project.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--timeout", "60", "--access-logfile", "-", "--error-logfile", "-"]
