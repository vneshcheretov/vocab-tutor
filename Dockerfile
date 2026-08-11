# Bot image: install the package and run polling.
FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
# [api] — so one image can run both the bot and the HTTP API (via different commands).
RUN pip install --no-cache-dir ".[api]"

# DB and backups live on a volume, not in the image.
ENV DB_PATH=/data/vocab.db
VOLUME ["/data"]

# Credentials and settings are passed via the environment (docker compose env_file / -e).
CMD ["python", "-m", "vocab_tutor"]
