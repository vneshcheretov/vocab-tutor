# Deployment

The app doesn't know how it's deployed — the method is chosen from the outside. Secrets always
live in `.env` (in `.gitignore`; they never end up in the image/repository).

## Portable (recommended) — Docker

```bash
cp .env.example .env && nano .env      # tokens + OPENAI_API_KEY + models
docker compose build
docker compose up -d                   # brings up the bot and the HTTP API
```

- `bot` — the Telegram bot (long polling).
- `api` — the HTTP API (FastAPI) on `:8000`, docs at `/docs`.
- `redis` — state store for the API's learning sessions (`/session/*`). Without it
  (`REDIS_URL` empty) sessions live in-memory — fine for a single worker, but they don't
  survive a restart and don't scale.
- Both processes use one image and one `vocab-data` volume (SQLite). For real
  multi-user load, replace SQLite with Postgres (concurrent writes from two
  processes into a single SQLite file are serialised and can hit locks).

API authentication: `POST /auth/token` (body `{user_id, password}`, password =
`BOT_PASSWORD`) → `access_token`; then the `Authorization: Bearer <token>` header.
Tokens are signed with `AUTH_SECRET` (by default derived from `BOT_PASSWORD`).

API only: `uvicorn vocab_tutor.api:create_default_app --factory`.

## Bare-metal VPS (example) — systemd + timers

The units in this folder are templates (the `/opt/vocab_tutor` paths are a convention, no secrets):

- `vocab-tutor.service` — the bot (polling) via `run.sh`.
- `vocab-backup.service` + `vocab-backup.timer` — a daily SQLite backup (`scripts/backup.sh`).

```bash
sudo cp deploy/vocab-tutor.service deploy/vocab-backup.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now vocab-tutor.service vocab-backup.timer
```

The personal rollout flow for a specific server (rsync + restart) is kept in `deploy.sh`
outside the repository (in `.gitignore`) — host specifics are separated from the code.
