#!/usr/bin/env bash
# Copies a release to the server over SSH and deploys it there. Runs in GitHub Actions.
#
# Usage: ship.sh <commit>
# Needs: DEPLOY_HOST, DEPLOY_USER, DEPLOY_SSH_KEY, DEPLOY_KNOWN_HOSTS
# Optional: DEPLOY_PORT, and REGISTRY_USER with REGISTRY_TOKEN for private images
set -euo pipefail

release=$1
target="$DEPLOY_USER@$DEPLOY_HOST"
source_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

umask 077
keys=$(mktemp -d)
trap 'rm -r "$keys"' EXIT
printf '%s\n' "$DEPLOY_SSH_KEY" >"$keys/id"
printf '%s\n' "$DEPLOY_KNOWN_HOSTS" >"$keys/known_hosts"

remote() {
  # Quoted on purpose: the arguments are a command line for the server's shell.
  ssh -p "${DEPLOY_PORT:-22}" -i "$keys/id" \
    -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes \
    -o UserKnownHostsFile="$keys/known_hosts" -o ServerAliveInterval=15 \
    "$target" "$@"
}

release_dir="scouting-search/releases/$release"
tar -C "$source_dir" -cf - compose.yaml -C deploy deploy.sh |
  remote "mkdir -p $release_dir && tar -C $release_dir -xf -"

if [[ -z ${REGISTRY_TOKEN:-} ]]; then
  remote "$release_dir/deploy.sh"
else
  # The token expires with the workflow run, and is only kept on the server while deploying.
  printf '%s' "$REGISTRY_TOKEN" | remote "
    export DOCKER_CONFIG=\$(mktemp -d)
    trap 'rm -r \"\$DOCKER_CONFIG\"' EXIT
    docker login ghcr.io --username '$REGISTRY_USER' --password-stdin && $release_dir/deploy.sh"
fi
