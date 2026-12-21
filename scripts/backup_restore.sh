#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   ./scripts/backup_restore.sh backup [db_name] [user] [host] [port]
#   ./scripts/backup_restore.sh restore <backup_file.sql> [db_name] [user] [host] [port]

MODE="${1:-}"
mkdir -p backups

if [ "$MODE" = "backup" ]; then
  DB_NAME="${2:-delivery_ledger_db}"
  DB_USER="${3:-root}"
  DB_HOST="${4:-127.0.0.1}"
  DB_PORT="${5:-3306}"
  OUTFILE="backups/${DB_NAME}_$(date +%Y%m%d_%H%M%S).sql"
  mysqldump --host="$DB_HOST" --port="$DB_PORT" --user="$DB_USER" --password \
    --single-transaction --routines --triggers "$DB_NAME" > "$OUTFILE"
  echo "Backup saved to $OUTFILE"
elif [ "$MODE" = "restore" ]; then
  BACKUP_FILE="${2:-}"
  DB_NAME="${3:-delivery_ledger_db}"
  DB_USER="${4:-root}"
  DB_HOST="${5:-127.0.0.1}"
  DB_PORT="${6:-3306}"
  if [ ! -f "$BACKUP_FILE" ]; then
    echo "File not found: $BACKUP_FILE"
    exit 1
  fi
  mysql --host="$DB_HOST" --port="$DB_PORT" --user="$DB_USER" --password \
    -e "CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
  mysql --host="$DB_HOST" --port="$DB_PORT" --user="$DB_USER" --password "$DB_NAME" < "$BACKUP_FILE"
  echo "Restored $DB_NAME from $BACKUP_FILE"
else
  echo "Usage: $0 backup [db_name] [user] [host] [port]"
  echo "       $0 restore <file.sql> [db_name] [user] [host] [port]"
  exit 1
fi
