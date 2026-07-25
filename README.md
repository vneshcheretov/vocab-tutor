# Vocab bot — Telegram SRS для лексики (EN + ES)

Персональный Telegram-бот интервального повторения слов на английском и испанском.
LLM-упражнения на каждый раз новых предложениях, свободная проверка ответа,
алгоритм FSRS. Полное ТЗ — `spec_telegram_srs_bot.md`.

## Стек
Python + aiogram · OpenAI API (structured outputs) · py-fsrs · APScheduler · SQLite.

## Возможности
- 🔒 **Пароль-гейт**: новый пользователь вводит пароль (`BOT_PASSWORD`) на `/start`.
- 🧭 **Онбординг**: выбор изучаемого языка, основного (родного) языка, времени
  напоминаний; в конце — похвала с оригинальным комплиментом от LLM.
- 📥 **Импорт пачкой**: .txt файлом или текстом; гибкий формат, авто-группировка.
- 📚 **Группы**: слова кластеризуются по темам (вручную или LLM). `/groups` —
  тренировка выбранной группы; это **бонус, который НЕ влияет** на план и напоминания.
- 🗓️ **Нормированный дневной план**: `/review` выдаёт не больше `DAILY_SESSION_LIMIT`
  слов в день (по умолчанию 25), сколько бы слов ни было добавлено.
- 🔁 **Разнообразие + работа над ошибками**: упражнения чередуются (контекстный
  пропуск / перевод); неверные слова переспрашиваются в той же сессии, пока урок
  не закроется без ошибок. FSRS-оценка пишется один раз за сессию (по первой попытке).
- 📊 **Статистика**: прогресс по языкам, разбивка по группам с %, прогноз повторений.
- 🛟 **Fallback**: если LLM недоступен — перевод-упражнения строятся без него,
  а в крайнем случае показывается карточка с кнопками самооценки.

## Структура
```
src/vocab_bot/
  config.py        конфиг из .env
  db.py            схема SQLite + миграции
  models.py        доменные модели
  srs.py           обёртка над py-fsrs
  backend.py       методы над БД (add_word, add_many, get_due_words, группы, auth…)
  importer.py      гибкий парсер «слово - перевод»
  cache.py         кэш предгенерированных упражнений
  scheduler.py     персональные напоминания + предгенерация
  llm/             LLMProvider + OpenAIProvider (упражнения, проверка,
                   авто-кластеризация, комплименты)
  bot/
    onboarding.py  /start: пароль + опрос (FSM)
    handlers.py    команды: add, import, review, groups, mode, stats
    session.py     состояние сессии повторения
  __main__.py      точка входа (python -m vocab_bot)
scripts/backup.sh  бэкап SQLite с ротацией
deploy/            systemd unit + timer
tests/             тесты ядра (без LLM)
```

## Запуск
Проект работает в подготовленном окружении (conda-env `vocab`, все зависимости
из `requirements.txt` уже установлены) — отдельный `.venv` не используется.
```bash
cp .env.example .env        # вписать TELEGRAM_BOT_TOKEN, BOT_PASSWORD, OPENAI_API_KEY
./run.sh                    # запуск через окружение vocab
```
`run.sh` берёт python из `VOCAB_PYTHON` (по умолчанию локальный путь к env `vocab`).

## Тесты
```bash
PYTHONPATH=src <vocab-python> -m pytest -q
```
Покрыто ядро: БД, FSRS, группы, статистика, парсер импорта, логика сессии,
translate-упражнения — без обращений к OpenAI.

## Команды бота
- `/start` — вход (пароль) и первичная настройка
- `/add [es|en] слово - перевод` — добавить слово (многострочно = пачка)
- `/import` — как загрузить слова пачкой (формат ниже)
- `/review [es|en]` — ежедневный план (нормированный, влияет на расписание)
- `/groups` — тренировка выбранной группы (бонус, не влияет на план)
- `/mode` — направление проверки по языкам (узнавание/воспроизводство/погружение)
- `/stats` — прогресс, группы, прогноз повторений
- `/help`

## Формат импорта
Одна пара на строку. Разделитель — ` - `, `;` или табуляция. Строка с `#` задаёт
группу для последующих слов. Язык — из подписи к файлу/первого токена (`es`/`en`),
иначе `DEFAULT_LANGUAGE`. Слова без группы бот распределит по темам автоматически.
```
# Цвета
azul - синий
rojo; красный
# Семья
hermano	брат
```
Загрузка: пришли .txt (подпись, например `es Цвета`) или `/import` + список текстом.

## Деплой на CherryServer (тот же, что vpn2)
```bash
ssh cherry
sudo mkdir -p /opt/vocab_bot && cd /opt/vocab_bot   # скопировать проект (rsync/scp)
# подготовить окружение vocab (conda/venv) и поставить requirements, затем указать
# путь к его python в Environment=VOCAB_PYTHON внутри vocab-bot.service
cp .env.example .env && nano .env                    # токены + BOT_PASSWORD
sudo cp deploy/vocab-bot.service /etc/systemd/system/
sudo cp deploy/vocab-backup.service deploy/vocab-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now vocab-bot.service
sudo systemctl enable --now vocab-backup.timer
```
Логи: `journalctl -u vocab-bot -f`.

## Настройки (.env)
| Переменная | Назначение |
|---|---|
| `TELEGRAM_BOT_TOKEN` | токен бота от @BotFather |
| `BOT_PASSWORD` | пароль доступа (новый пользователь вводит на /start) |
| `OPENAI_API_KEY` | ключ OpenAI |
| `OPENAI_MODEL_GENERATE` / `OPENAI_MODEL_CHECK` | модели (по умолчанию `gpt-4o-mini`) |
| `DEFAULT_LANGUAGE` | язык слова при `/add`/импорте без явного указания |
| `DAILY_SESSION_LIMIT` | сколько слов в день выдаёт `/review` (нормирует нагрузку) |
| `REMINDER_TIME` / `TIMEZONE` | дефолты напоминаний (переопределяются в онбординге) |
