#!/usr/bin/env bash
# Downloads the Wyscout open dataset (about 80 MB) into a directory: download-wyscout.sh <directory>
set -euo pipefail

mkdir -p "$1"
cd "$1"

while read -r checksum file id; do
  [[ -f $file ]] && md5sum --check --status <<<"$checksum  $file" && continue
  curl --fail --location --silent --show-error --output "$file" \
    "https://ndownloader.figshare.com/files/$id"
  md5sum --check <<<"$checksum  $file"
done <<'FILES'
f28ddf6326281efeda6488b2169f5609 players.json 15073721
1381ff9449f21105090729cf0e086b5b teams.json 15073697
51d80beb17480919f69a53a0152c2d71 matches.zip 14464622
7c20e8647e7eda58d7838a0c7b1ec6ab events.zip 14464685
FILES
