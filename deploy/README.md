# Деплой

Приложение не знает, как его деплоят — способ выбирается снаружи. Секреты всегда
в `.env` (в `.gitignore`, в образ/репозиторий не попадают).

## Портируемо (рекомендуется) — Docker

```bash
cp .env.example .env && nano .env      # токены + OPENAI_API_KEY + модели
docker compose build
docker compose up -d                   # поднимет бота и HTTP-API
```

- `bot` — Telegram-бот (long polling).
- `api` — HTTP-API (FastAPI) на `:8000`, документация на `/docs`.
- `redis` — хранилище состояния учебных сессий API (`/session/*`). Без него
  (`REDIS_URL` пуст) сессии живут in-memory — ок для одного воркера, но не
  переживают рестарт и не масштабируются.
- Оба процесса используют один образ и один volume `vocab-data` (SQLite). Для реальной
  многопользовательской нагрузки замените SQLite на Postgres (одновременная запись
  из двух процессов в один SQLite-файл сериализуется и может упираться в блокировки).

Аутентификация API: `POST /auth/token` (тело `{user_id, password}`, пароль =
`BOT_PASSWORD`) → `access_token`; дальше заголовок `Authorization: Bearer <token>`.
Подпись токенов — `AUTH_SECRET` (по умолчанию производный от `BOT_PASSWORD`).

Только API: `uvicorn vocab_bot.api:create_default_app --factory`.

## Bare-metal VPS (пример) — systemd + timers

Юниты в этой папке — шаблоны (пути `/opt/vocab_bot` — конвенция, секретов нет):

- `vocab-bot.service` — бот (polling) через `run.sh`.
- `vocab-backup.service` + `vocab-backup.timer` — ежедневный бэкап SQLite (`scripts/backup.sh`).

```bash
sudo cp deploy/vocab-bot.service deploy/vocab-backup.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now vocab-bot.service vocab-backup.timer
```

Личный флоу выката на конкретный сервер (rsync + restart) держится в `deploy.sh`
вне репозитория (в `.gitignore`) — host-специфика отделена от кода.
