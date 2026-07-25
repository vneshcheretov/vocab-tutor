#!/usr/bin/env bash
# Консистентный бэкап SQLite-базы бота с ротацией.
# Использует `sqlite3 .backup` — безопасно при работающем боте (не сырое cp).
set -euo pipefail

DB_PATH="${DB_PATH:-/opt/vocab_bot/vocab.db}"
BACKUP_DIR="${BACKUP_DIR:-/opt/vocab_bot/backups}"
KEEP="${KEEP:-14}"   # сколько последних снапшотов хранить

mkdir -p "$BACKUP_DIR"
ts="$(date +%Y%m%d-%H%M%S)"
out="$BACKUP_DIR/vocab-$ts.db"

sqlite3 "$DB_PATH" ".backup '$out'"
gzip -f "$out"
echo "backup: $out.gz"

# Ротация: оставить последние $KEEP архивов.
ls -1t "$BACKUP_DIR"/vocab-*.db.gz 2>/dev/null | tail -n +"$((KEEP + 1))" | xargs -r rm -f
