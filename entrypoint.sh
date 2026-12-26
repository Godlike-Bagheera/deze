#!/usr/bin/env bash
set -euo pipefail

echo "==> Ждём Postgres ${DB_HOST:-db}:${DB_PORT:-5432}..."
python - <<'PY'
import os
import socket
import time

host = os.environ.get("DB_HOST", "db")
port = int(os.environ.get("DB_PORT", "5432"))
for _ in range(60):
    try:
        with socket.create_connection((host, port), timeout=2):
            print("Postgres доступен")
            break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit("Postgres недоступен за 60 секунд")
PY

echo "==> Миграции"
python manage.py migrate --noinput

if [ "${SEED_ON_START:-1}" = "1" ]; then
    echo "==> Демо-данные (идемпотентно)"
    python manage.py seed_demo
fi

echo "==> Суперпользователь Django (если ещё нет)"
python manage.py createsuperuser --noinput || true

echo "==> Gunicorn на 0.0.0.0:8000"
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --access-logfile -
