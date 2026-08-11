#!/usr/bin/env bash
# Run the bot with the project installed in the current environment.
# Defaults to python3 on PATH; override with VOCAB_PYTHON to pick a specific env.
set -euo pipefail
cd "$(dirname "$0")"

PY="${VOCAB_PYTHON:-$(command -v python3 || true)}"
if [[ -z "$PY" || ! -x "$PY" ]]; then
  echo "Python not found${PY:+: $PY}" >&2
  echo "Set the path: VOCAB_PYTHON=/path/to/python ./run.sh" >&2
  exit 1
fi

exec env PYTHONPATH=src "$PY" -m vocab_tutor
