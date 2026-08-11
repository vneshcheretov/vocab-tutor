#!/usr/bin/env bash
# Consistent SQLite backup of the bot's DB with rotation — via the Python stdlib
# (VACUUM INTO + gzip). No external CLI: the server has no `sqlite3`.
# VACUUM INTO takes a consistent DB snapshot including -wal data and is safe
# while the bot is running (unlike a raw cp or backup() on a "cold" connection).
#
# Interface via the environment (set in vocab-backup.service):
#   DB_PATH       path to the DB    (default /opt/vocab_tutor/vocab.db)
#   BACKUP_DIR    where to store     (default /opt/vocab_tutor/backups)
#   KEEP          how many to keep   (default 14)
#   VOCAB_PYTHON  interpreter        (default the bot env's python)
set -euo pipefail

DB_PATH="${DB_PATH:-/opt/vocab_tutor/vocab.db}"
BACKUP_DIR="${BACKUP_DIR:-/opt/vocab_tutor/backups}"
KEEP="${KEEP:-14}"
PY="${VOCAB_PYTHON:-/opt/vocab_tutor/envs/vocab/bin/python}"

exec "$PY" - "$DB_PATH" "$BACKUP_DIR" "$KEEP" <<'PY'
import glob
import gzip
import os
import shutil
import sqlite3
import sys
import time

db_path, backup_dir, keep = sys.argv[1], sys.argv[2], int(sys.argv[3])
os.makedirs(backup_dir, exist_ok=True)

ts = time.strftime("%Y%m%d-%H%M%S")
out = os.path.join(backup_dir, f"vocab-{ts}.db.gz")
tmp = os.path.join(backup_dir, f".vocab-{ts}.tmp.db")  # VACUUM INTO requires the file not to exist
if os.path.exists(tmp):
    os.remove(tmp)

try:
    con = sqlite3.connect(db_path)
    con.execute("VACUUM INTO ?", (tmp,))  # consistent snapshot (accounts for WAL)
    con.close()
    with open(tmp, "rb") as f_in, gzip.open(out, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
finally:
    if os.path.exists(tmp):
        os.remove(tmp)
print(f"backup: {out}")

# Rotation: keep the last `keep` archives.
archives = sorted(
    glob.glob(os.path.join(backup_dir, "vocab-*.db.gz")),
    key=os.path.getmtime, reverse=True,
)
for old in archives[keep:]:
    os.remove(old)
    print(f"removed old: {old}")
PY
