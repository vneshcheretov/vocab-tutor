#!/usr/bin/env bash
# Запуск бота в заранее подготовленном окружении (conda-env `vocab`).
# Путь к python можно переопределить переменной VOCAB_PYTHON.
set -euo pipefail
cd "$(dirname "$0")"

PY="${VOCAB_PYTHON:-/home/vadim/snap/miniconda3/envs/vocab/bin/python}"
if [[ ! -x "$PY" ]]; then
  echo "Не найден python окружения: $PY" >&2
  echo "Задай путь: VOCAB_PYTHON=/path/to/envs/vocab/bin/python ./run.sh" >&2
  exit 1
fi

exec env PYTHONPATH=src "$PY" -m vocab_bot
