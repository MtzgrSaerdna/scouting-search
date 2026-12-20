#!/usr/bin/env bash
# Writes the finished data of the local database to a file, as SQL that replaces the same data in
# another database: export-data.sh <file>. docs/deployment.md shows how to load it on the server.
#
# The file only exists if the export succeeded. Loading it changes nothing if a part is missing.
set -euo pipefail
file=${1:?Usage: export-data.sh <file>}
[[ $file == /* ]] || file=$PWD/$file
cd "$(dirname "${BASH_SOURCE[0]}")/.."

tables=(player player_profile synthetic_report trait_extraction player_trait)

rm -f "$file" # or an older export could be loaded by mistake
trap 'rm -f "$file.unfinished"' EXIT
{
  # The last line of the file adds what the row in export_start refers to. Without that line, the
  # commit fails. Outside a transaction, the INSERT fails at once, before anything is deleted.
  cat <<SQL
\\set ON_ERROR_STOP on
CREATE TEMPORARY TABLE export_end (complete boolean PRIMARY KEY);
CREATE TEMPORARY TABLE export_start (
  complete boolean REFERENCES export_end DEFERRABLE INITIALLY DEFERRED
);
INSERT INTO export_start VALUES (true);
TRUNCATE $(IFS=, && echo "${tables[*]}");
SQL
  docker compose exec -T db \
    pg_dump --username scouting --data-only "${tables[@]/#/--table=}" scouting
  echo "INSERT INTO pg_temp.export_end VALUES (true);"
} >"$file.unfinished"
mv "$file.unfinished" "$file"
