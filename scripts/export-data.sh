#!/usr/bin/env bash
# Writes the finished data of the local database to standard output, as SQL that replaces the same
# data in another database. The README shows how to load it on the server.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

tables=(player player_profile synthetic_report trait_extraction player_trait)

echo "TRUNCATE $(IFS=, && echo "${tables[*]}");"
docker compose exec -T db \
  pg_dump --username scouting --data-only "${tables[@]/#/--table=}" scouting
