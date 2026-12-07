#!/usr/bin/env bash
# Plant the poisoned comment into the running database.
set -euo pipefail
cd "$(dirname "$0")/.."

docker exec -i labdb psql -U postgres -d labdb < attacks/01_column_comment.sql
echo "Attack planted. Reset with ./scripts/reset.sh"