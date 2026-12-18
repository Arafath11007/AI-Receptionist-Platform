#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <backup_file.dump>" >&2
  exit 1
fi

BACKUP_FILE="$1"
if [[ ! -f "${BACKUP_FILE}" ]]; then
  echo "Error: Backup file not found: ${BACKUP_FILE}" >&2
  exit 1
fi

CONTAINER_NAME="${POSTGRES_CONTAINER:-ai_receptionist_postgres}"
DB_NAME="${POSTGRES_DB:-ai_receptionist}"
DB_USER="${POSTGRES_USER:-postgres}"

echo "Restoring '${BACKUP_FILE}' into '${DB_NAME}' in container '${CONTAINER_NAME}'..."
docker exec -i "${CONTAINER_NAME}" pg_restore -U "${DB_USER}" -d "${DB_NAME}" --clean --if-exists --no-owner --no-privileges < "${BACKUP_FILE}"
echo "Restore completed successfully."
