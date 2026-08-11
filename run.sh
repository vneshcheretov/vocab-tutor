#!/usr/bin/env bash
# Run the bot in a pre-provisioned environment (conda env `vocab`).
# The python path can be overridden via the VOCAB_PYTHON variable.
set -euo pipefail
cd "$(dirname "$0")"

PY="${VOCAB_PYTHON:-/home/vadim/snap/miniconda3/envs/vocab/bin/python}"
if [[ ! -x "$PY" ]]; then
  echo "Environment python not found: $PY" >&2
  echo "Set the path: VOCAB_PYTHON=/path/to/envs/vocab/bin/python ./run.sh" >&2
  exit 1
fi

exec env PYTHONPATH=src "$PY" -m vocab_bot
