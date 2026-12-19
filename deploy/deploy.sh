#!/usr/bin/env bash
# Runs on the server. Starts one release, checks it, and returns to the previous release if the
# check fails. It expects this layout, which ship.sh creates:
#
#   ~/scouting-search/.env                      written by the maintainer
#   ~/scouting-search/releases/<commit>/        compose.yaml and deploy.sh of that release
#   ~/scouting-search/current                   link to the release that is running
#
# Usage: ~/scouting-search/releases/<commit>/deploy.sh
# Running ~/scouting-search/current/deploy.sh applies a changed .env.
set -euo pipefail

release_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
release=$(basename "$release_dir")
root=$(cd "$release_dir/../.." && pwd)
wait_seconds=${DEPLOY_WAIT_SECONDS:-180}

compose() {
  local tag=$1
  shift
  IMAGE_TAG=$tag docker compose --env-file "$root/.env" -f "$root/releases/$tag/compose.yaml" "$@"
}

# The containers report healthy once proxy, backend and database work together. This adds what
# only a visitor sees: a valid certificate, and a login in front of the site and the API.
check_public_site() {
  local tag=$1 site port path code attempt
  site=$(compose "$tag" exec -T proxy printenv SITE_ADDRESS)
  port=$(compose "$tag" port proxy 443)
  port=${port##*:}
  for path in / /api/health; do
    for attempt in {1..20}; do # a first certificate can take a while
      code=$(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 5 \
        --resolve "$site:$port:127.0.0.1" "https://$site:$port$path") || true
      [[ $code == 401 ]] && break
      [[ $code != 000 || $attempt == 20 ]] && {
        echo "https://$site$path answered $code instead of asking for a login" >&2
        return 1
      }
      sleep 3
    done
  done
}

start() {
  compose "$1" up --detach --no-build --remove-orphans --wait --wait-timeout "$wait_seconds" &&
    check_public_site "$1"
}

# Keeps the running and the previous release, so that a rollback needs no download.
remove_old_releases() {
  local dir tag
  for dir in "$root"/releases/*/; do
    tag=$(basename "$dir")
    [[ $tag == "$release" || $tag == "$previous" ]] && continue
    compose "$tag" config --images | { grep -- ":$tag\$" || true; } |
      xargs --no-run-if-empty docker image rm >/dev/null 2>&1 || true
    rm -r "$dir"
  done
}

previous=""
[[ -L $root/current ]] && previous=$(basename "$(readlink "$root/current")")

echo "Deploying $release (running: ${previous:-nothing})"
if ! compose "$release" pull --quiet --policy missing; then
  echo "Could not download the images of $release. The running release was not touched." >&2
  exit 1
fi

if start "$release"; then
  ln -sfn "releases/$release" "$root/current"
  [[ $previous == "$release" ]] || remove_old_releases
  echo "Deployed $release"
  exit 0
fi

echo "$release failed its health check" >&2
compose "$release" logs --no-color --tail 50 proxy backend >&2 || true

if [[ -z $previous || $previous == "$release" ]]; then
  echo "There is no previous release to return to" >&2
elif start "$previous"; then
  echo "Returned to $previous" >&2
else
  echo "Returning to $previous failed as well: the site may be down" >&2
fi
exit 1
