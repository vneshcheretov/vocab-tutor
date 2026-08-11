# Vocab Tutor — a spaced-repetition vocabulary tutor for Telegram

A personal Telegram bot for learning vocabulary with **FSRS** spaced repetition and **LLM-generated** exercises. It goes beyond flashcards: a per-word *skill ladder* (recognition → production → context → immersion → sentence translation), fresh LLM sentences every time, forgiving native-style answer checking, and a
frontend-agnostic core that also powers an **HTTP API** next to the Telegram bot.

> Status: a personal project, in active use; the code itself is a clean, tested Python package.

## Highlights

- 🌍 **Six languages, both ways** — learn and set your base (native) language among `ru / en / es / fr / de / zh`. The whole static UI is localised to your base language.
- 🧗 **Skill ladder (FSRS per skill)** — each word climbs recognition → production → context (cloze) → immersion (monolingual cloze) → *sentence translation*. Every skill has its own FSRS card; the next opens only once the previous is stable.
- 🎛️ **Pick your techniques** — `/techniques` lets you enable a subset of the ladder (fewer checks per word). The choice drives both sessions and long-term growth.
- ✍️ **Free production** — the optional *sentence translation* technique shows a sentence in your native language and asks you to produce it in the target language; the target word is **not** revealed, only cued by meaning. Wrong answers get an explanatory breakdown (what was off and why), not just the correct version.
- 🔁 **"Didn't recall → shown → retype" loop** — a wrong answer (or silence) reveals the word with context immediately, then a light consolidation step; the item comes back a few cards later, not next. FSRS is written once per session.
- 🗓️ **Normalised daily plan** — `/review` never exceeds `DAILY_SESSION_LIMIT` per day, no matter how many words you added; problem words first, new words fill the rest.
- 📥 **Batch import** — send a `.txt` file (or text); flexible `term - translation` format with optional per-file theme and `#` section groups; auto-clustering by topic.
- 💰 **Cost-aware LLM use** — exact answers checked without the LLM; single cloze reused across context + immersion; nightly batch pre-generation warms the cache on a cheaper model; hot path stays fast.
- 🌙 **Reminders + recycling** — personal daily reminder; `/groups` offers practice, quizzes and a generated reading text over your own words (doesn't touch the schedule).
- 🔌 **Two frontends, one core** — the same use-cases power the Telegram bot and a FastAPI HTTP API (token auth, stateful session loop over Redis/in-memory).

## How learning works (in short)

The scheduling source of truth is one FSRS card **per (word, skill)** in `fsrs_cards`; the `words` row is a denormalised mirror for stats. A card's `due_at` is the only alarm — a word resurfaces exactly when FSRS says so (minutes after "again", months after several "good"s). New words are introduced without a test first; the real check is the next day. See `docs/vocab_tutor_learning_plan.md` for the full design, and `docs/vocab_tutor_grammar_plan.md` for the planned grammar track.

## Architecture

Ports-and-adapters: a framework-agnostic core with thin Telegram and HTTP adapters.

```
src/vocab_tutor/
  config.py          config from .env
  models.py          domain models, skill ladder, language registry
  db.py              SQLite schema + soft migrations (WAL)
  srs.py             thin wrapper over py-fsrs
  backend.py         Store: all DB use-cases (words, cards, groups, settings, stats)
  service.py         frontend-agnostic use-cases (import, plan summary)
  importer.py        flexible "term - translation" parser
  i18n.py / locales.py   UI localisation (LLM-generated catalog)
  scheduler.py       APScheduler: reminders + nightly batch pre-generation
  auth.py            signed HMAC tokens for the HTTP API
  session_store.py   session state store (Redis or in-memory)
  session_engine.py  client-driven review loop for the HTTP API
  llm/               LLMProvider protocol + OpenAIProvider (structured outputs)
  bot/               aiogram adapter: onboarding, handlers, session, intent
  api.py             FastAPI app (second entry point over the same core)
  __main__.py        Telegram entry point (python -m vocab_tutor)
scripts/backup.sh    SQLite backup (VACUUM INTO) with rotation
deploy/              systemd unit + timer templates
docs/                design docs (learning & grammar plans)
tests/               core + engine + API tests (no live LLM)
```

**One core, many channels.** All learning logic (FSRS scheduling, the skill ladder, LLM exercise **generation and answer checking**, import, stats) lives in the core and `service`/`session_engine` use-cases — with no knowledge of Telegram or HTTP. A channel is a thin adapter over that core: `bot/` is the aiogram adapter, `api.py` is the FastAPI one. Adding a new channel (a web app, an iOS client, another messenger) means writing another adapter — or simply calling the **HTTP API**, which already exposes the full stateful review loop. Separate implementations, single brain.

## Quick start

### Docker (recommended)

```bash
cp .env.example .env      # set TELEGRAM_BOT_TOKEN, BOT_PASSWORD, OPENAI_API_KEY, models
docker compose up -d      # starts bot + HTTP API (:8000) + Redis
```

- `bot` — Telegram long polling.
- `api` — FastAPI on `:8000`, docs at `/docs`.
- `redis` — session state for the API's review loop.

### Local (Python ≥ 3.11)

```bash
cp .env.example .env
pip install -e .                 # bot only
pip install -e ".[api]"          # + HTTP API (FastAPI, Redis)
pip install -e ".[dev]"          # + tests & lint (pytest, ruff, httpx)
python -m vocab_tutor            # run the Telegram bot
# HTTP API only:
uvicorn vocab_tutor.api:create_default_app --factory --port 8000
```

## HTTP API

The same core is exposed over HTTP (see `src/vocab_tutor/api.py`). Auth is a shared password (the bot's `BOT_PASSWORD`) exchanged for a signed bearer token — good enough for a personal deployment, **not** multi-tenant auth.

```bash
# 1) get a token
curl -s localhost:8000/auth/token -H 'Content-Type: application/json' \
     -d '{"user_id": 1, "password": "<BOT_PASSWORD>"}'
# 2) use it
curl -s localhost:8000/users/1/plan -H 'Authorization: Bearer <token>'
```

Endpoints: `GET /health`, `GET /languages`, `POST /auth/token`,
`GET /users/{id}/stats|plan|groups|words`, `POST /users/{id}/words`,
`DELETE /users/{id}/groups/{group}`, and a stateful review loop
`POST /users/{id}/session/start|answer|reveal|end` + `GET /users/{id}/session`.
Interactive docs at `/docs`.

## Bot commands

| Command | What it does |
|---|---|
| `/review [lang]` | daily normalised plan (writes to the schedule) |
| `/continue` | resume the current session if you got distracted |
| `/stop` | end the current session early |
| `/groups` | practice a group · quiz · generated reading (bonus, no schedule impact) |
| `/words` | list words by group, delete a group |
| `/lang` | active language being learned |
| `/base` | base (native) language for translations/UI |
| `/mode` | how far words grow over time (ladder ceiling) |
| `/techniques` | which techniques to enable (fewer = fewer checks) |
| `/level` | difficulty (CEFR) |
| `/limit` | words per day in `/review` |
| `/timeout` | auto-reveal timeout (or off) |
| `/help` | help |

New users pass a password gate (`BOT_PASSWORD`) on `/start`, then a short onboarding. Add words by sending a `.txt` file or text — no command needed.

## Import format

One pair per line. Separator: ` - `, `;` or a tab. A first line without a dash sets a theme for the whole file; a `#` line starts a section group. Language comes from the file caption / first token (`es`, `en`, …), else `DEFAULT_LANGUAGE`. Ungrouped words
are auto-clustered by topic.

```
# Colors
azul - blue
rojo; red
# Family
hermano	brother
```

## Configuration (.env)

| Variable | Purpose |
|---|---|
| `TELEGRAM_BOT_TOKEN` | bot token from @BotFather |
| `BOT_PASSWORD` | access password (also signs API tokens by default) |
| `OPENAI_API_KEY` | OpenAI key |
| `OPENAI_MODEL_GENERATE` / `OPENAI_MODEL_CHECK` | hot-path models (exercises / checking) |
| `OPENAI_MODEL_PREGEN` | cold-path model for nightly batch pre-generation |
| `DB_PATH` | SQLite file path |
| `DEFAULT_LANGUAGE` | default language for imports without an explicit one |
| `DAILY_SESSION_LIMIT` | words per day in `/review` |
| `REMINDER_TIME` / `TIMEZONE` | reminder defaults (overridable in onboarding) |
| `REDIS_URL` | session store for the API (empty → in-memory) |
| `AUTH_SECRET` / `AUTH_TOKEN_TTL` | API token signing secret / lifetime |

## Deployment

- **Docker** — `docker compose up -d` (see `deploy/README.md`).
- **Bare-metal** — systemd unit + backup timer templates in `deploy/`; daily SQLite backup via `scripts/backup.sh`. Logs: `journalctl -u vocab-tutor -f`.

## Testing & CI

```bash
pytest -q          # 100+ tests, core/engine/API, no live LLM calls
ruff check src tests
```

GitHub Actions runs ruff + pytest on Python 3.11 / 3.12 / 3.13.

## Limitations

- **SQLite** — fine for a personal single-user setup; concurrent bot + API writes serialise. Use Postgres for real multi-user load.
- **Demo auth** — a single shared password / bearer token; not per-user identity.
- LLM output quality depends on the configured models; the bot degrades gracefully (deterministic translate exercises, offline answer comparison) when the LLM is down.

## License

MIT — see [LICENSE](LICENSE).
