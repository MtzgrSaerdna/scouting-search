#!/usr/bin/env bash
# Tests deploy.sh with real containers: a throwaway registry, releases that work and releases that
# are broken in different ways. Uses random ports and removes everything it creates.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

export COMPOSE_PROJECT_NAME="scouting-deploy-test-$$"
registry="$COMPOSE_PROJECT_NAME-registry"
server=$(mktemp -d)
passed=0

cleanup() {
  local status=$?
  docker compose --env-file .env.example -f compose.yaml down --volumes --timeout 1 >/dev/null 2>&1 || true
  docker rm --force --volumes "$registry" >/dev/null 2>&1 || true
  docker image ls --quiet --filter "reference=${IMAGE_PREFIX:-none}-*" | sort -u |
    xargs --no-run-if-empty docker image rm --force >/dev/null 2>&1 || true
  rm -r "$server"
  if ((status == 0)); then echo "All $passed checks passed"; else echo "FAILED" >&2; fi
}
trap cleanup EXIT

# On the host network, because that is where the Docker daemon looks for 127.0.0.1, also when it
# runs in the virtual machine of Docker Desktop. Its debug server also needs a free port there, or
# two of these tests could not run at the same time.
registry_address="127.0.0.1:$((20000 + RANDOM % 10000))"
docker run --detach --name "$registry" --network host \
  --env REGISTRY_HTTP_ADDR="$registry_address" --env REGISTRY_HTTP_DEBUG_ADDR=127.0.0.1:0 \
  registry:3 >/dev/null
IMAGE_PREFIX="$registry_address/scouting"
export IMAGE_PREFIX HTTP_PORT=0 HTTPS_PORT=0 DEPLOY_WAIT_SECONDS=40
sed '/_PORT=/d' .env.example >"$server/.env"

# Caddy signs certificates for localhost itself, which curl cannot verify.
echo insecure >"$server/.curlrc"
export CURL_HOME=$server

# Publishes a release made from the working one. The arguments after the tag are the Dockerfile
# lines that change each image.
publish() {
  local tag=$1 backend=$2 proxy=$3
  printf 'FROM %s-backend:good\n%s\n' "$IMAGE_PREFIX" "$backend" |
    docker build --quiet --tag "$IMAGE_PREFIX-backend:$tag" - >/dev/null
  printf 'FROM %s-proxy:good\n%s\n' "$IMAGE_PREFIX" "$proxy" |
    docker build --quiet --tag "$IMAGE_PREFIX-proxy:$tag" - >/dev/null
  docker push --quiet "$IMAGE_PREFIX-backend:$tag" >/dev/null
  docker push --quiet "$IMAGE_PREFIX-proxy:$tag" >/dev/null
}

# Like ship.sh, but without SSH.
deploy() {
  mkdir -p "$server/releases/$1"
  cp compose.yaml deploy/deploy.sh "$server/releases/$1/"
  "$server/releases/$1/deploy.sh" >"$server/log" 2>&1
}

check() {
  local description=$1
  shift
  if "$@"; then
    echo "ok: $description"
    passed=$((passed + 1))
  else
    echo "not ok: $description" >&2
    cat "$server/log" >&2
    exit 1
  fi
}

fails() { ! "$@"; }
logged() { grep --quiet -- "$1" "$server/log"; }

in_project() { docker compose --env-file "$server/.env" -f compose.yaml "$@"; }

running_version_is() {
  local url
  url="https://localhost:$(in_project port proxy 443 | sed 's/.*://')/api/health"
  curl --silent --fail --user scout:scout "$url" | grep --quiet "\"version\":\"$1\""
}

sql() { in_project exec -T db psql --quiet --tuples-only --no-align -U scouting -c "$1"; }
data_is_kept() { [[ $(sql 'SELECT * FROM kept') == 42 ]]; }
has_image() { docker image inspect "$IMAGE_PREFIX-backend:$1" >/dev/null 2>&1; }

only_web_ports_are_published() {
  local published
  published=$(docker ps --filter "label=com.docker.compose.project=$COMPOSE_PROJECT_NAME" \
    --format '{{.Ports}}' | grep --only-matching -- '->[0-9]*' | sort -u | xargs)
  [[ $published == "->443 ->80" ]]
}

export_data() { COMPOSE_ENV_FILES=$server/.env scripts/export-data.sh "$server/data.sql" >"$server/log" 2>&1; }
export_from_missing_database() { COMPOSE_PROJECT_NAME=$COMPOSE_PROJECT_NAME-missing export_data; }
no_export_is_left() { ! compgen -G "$server/data.sql*" >/dev/null; }
# As described in docs/deployment.md.
load_data() {
  docker compose --project-name "$COMPOSE_PROJECT_NAME" exec -T db \
    psql --username scouting --single-transaction --set ON_ERROR_STOP=1 \
    <"${1:-$server/data.sql}" >"$server/log" 2>&1
}
# Cuts the export off after the first line that matches.
load_data_until() {
  sed "/$1/q" "$server/data.sql" >"$server/incomplete.sql"
  load_data "$server/incomplete.sql"
}
players_are() { [[ $(sql 'SELECT name FROM player ORDER BY name' | xargs) == "$1" ]]; }

# Searches from this machine, claiming to be a different client each time. Prints the status codes.
search_as_many_clients() {
  local url client
  url="https://localhost:$(in_project port proxy 443 | sed 's/.*://')/api/search"
  for client in {1..11}; do
    curl --silent --output /dev/null --write-out '%{http_code}\n' --user scout:scout \
      --header "X-Forwarded-For: 192.0.2.$client" --json '{"query": "left-back"}' "$url"
  done
}
only_the_last_search_is_refused() {
  [[ $(search_as_many_clients | uniq --count | xargs) == "10 503 1 429" ]]
}
# From inside the proxy, and so from another address. There is no API key, hence the 503.
another_client_may_search() {
  local answer
  answer=$(in_project exec -T proxy wget --no-check-certificate -S -O /dev/null \
    --header "Authorization: Basic $(printf scout:scout | base64)" \
    --header 'Content-Type: application/json' --post-data '{"query": "left-back"}' \
    https://localhost/api/search 2>&1) || true # wget fails because of the 503
  [[ $answer == *"HTTP/1.1 503"* ]]
}

deploy_again() { "$server/current/deploy.sh" >"$server/log" 2>&1; }

IMAGE_TAG=good docker compose --env-file .env.example build --quiet
publish one "ENV APP_VERSION=one" ""
publish two "ENV APP_VERSION=two" ""
publish three "ENV APP_VERSION=three" ""
publish crashing 'CMD ["false"]' ""
publish open "ENV APP_VERSION=open" "RUN sed -i '/basic_auth {/,/^\t}\$/d' /etc/caddy/Caddyfile"

check "a first release that is broken fails" fails deploy crashing
check "... and says that there is nothing to return to" logged "no previous release"
check "the first working release is deployed" deploy one
check "... and is running" running_version_is one
sql 'CREATE TABLE kept AS SELECT 42' >/dev/null
schema=$(sql 'SELECT version_num FROM alembic_version')
check "... and has created the schema" test -n "$schema"
check "the next release is deployed" deploy two
check "... and is running" running_version_is two
sql "UPDATE alembic_version SET version_num = 'newer'" # as if the next release migrated first
check "a release with a crashing backend fails" fails deploy crashing
check "... and the previous release is running again, despite the newer schema" running_version_is two
sql "UPDATE alembic_version SET version_num = '$schema'"
check "a release that forgets the login fails" fails deploy open
check "... and the previous release is running again" running_version_is two
check "a release without published images fails" fails deploy unpublished
check "... and the running release is not touched" running_version_is two
check "a working release is deployed after failed ones" deploy three
check "... and is running" running_version_is three
check "the data survived all of this" data_is_kept
check "the images of the previous release are kept" has_image two
check "older images are removed" fails has_image one
check "only HTTP and HTTPS are published, not Postgres" only_web_ports_are_published
check "a client cannot avoid the rate limit by claiming other addresses" only_the_last_search_is_refused
check "... and does not use up the limit of others" another_client_may_search
check "the running release can be deployed again to apply a changed .env" deploy_again
check "... and the previous release is still available" has_image two

sql "INSERT INTO player VALUES (1, 'exported', '', '1990-01-01', '')"
check "data can be exported" export_data
sql "UPDATE player SET name = 'outdated'; INSERT INTO player VALUES (2, 'outdated', '', '1990-01-01', '')"
check "exported data can be loaded" load_data
check "... and replaces what was there" players_are exported
check "... and can be loaded again" load_data
for last_line in "^TRUNCATE" "^COPY public.player " "exported" "^COPY public.player_trait" "dump complete"; do
  check "an export that ends after '$last_line' cannot be loaded" fails load_data_until "$last_line"
  check "... and leaves the data untouched" players_are exported
done
check "an export that fails says so" fails export_from_missing_database
check "... and leaves no file, not even the previous one" no_export_is_left
