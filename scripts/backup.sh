#!/usr/bin/env bash
# Консистентный бэкап SQLite-базы бота с ротацией — через Python stdlib
# (VACUUM INTO + gzip). Без внешних CLI: на сервере нет `sqlite3`.
# VACUUM INTO снимает целостный снапшот БД с учётом данных в -wal и безопасен
# при работающем боте (в отличие от сырого cp или backup() на «холодном» коннекте).
#
# Интерфейс через окружение (задаётся в vocab-backup.service):
#   DB_PATH       путь к базе      (по умолчанию /opt/vocab_bot/vocab.db)
#   BACKUP_DIR    куда складывать   (по умолчанию /opt/vocab_bot/backups)
#   KEEP          сколько хранить   (по умолчанию 14)
#   VOCAB_PYTHON  интерпретатор     (по умолчанию python окружения бота)
set -euo pipefail

DB_PATH="${DB_PATH:-/opt/vocab_bot/vocab.db}"
BACKUP_DIR="${BACKUP_DIR:-/opt/vocab_bot/backups}"
KEEP="${KEEP:-14}"
PY="${VOCAB_PYTHON:-/opt/vocab_bot/envs/vocab/bin/python}"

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
tmp = os.path.join(backup_dir, f".vocab-{ts}.tmp.db")  # VACUUM INTO требует, чтобы файла не было
if os.path.exists(tmp):
    os.remove(tmp)

try:
    con = sqlite3.connect(db_path)
    con.execute("VACUUM INTO ?", (tmp,))  # целостный снапшот (учитывает WAL)
    con.close()
    with open(tmp, "rb") as f_in, gzip.open(out, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
finally:
    if os.path.exists(tmp):
        os.remove(tmp)
print(f"backup: {out}")

# Ротация: оставить последние `keep` архивов.
archives = sorted(
    glob.glob(os.path.join(backup_dir, "vocab-*.db.gz")),
    key=os.path.getmtime, reverse=True,
)
for old in archives[keep:]:
    os.remove(old)
    print(f"removed old: {old}")
PY
