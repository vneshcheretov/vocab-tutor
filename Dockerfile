# Образ бота: устанавливаем пакет и запускаем polling.
FROM python:3.12-slim

WORKDIR /app

# Сначала зависимости — лучше кэшируется при изменении только кода.
COPY requirements.txt pyproject.toml README.md ./
COPY src ./src
# [api] — чтобы из одного образа поднимать и бота, и HTTP-API (разными командами).
RUN pip install --no-cache-dir ".[api]"

# БД и бэкапы — на volume, а не в образе.
ENV DB_PATH=/data/vocab.db
VOLUME ["/data"]

# Креды и настройки передаются через окружение (docker compose env_file / -e).
CMD ["python", "-m", "vocab_bot"]
