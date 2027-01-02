#!/usr/bin/env bash
# Use the same Kubernetes client settings as the cluster inventory commands.
set -eo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ -f submodules/daedalus-context/.env ]]; then
    set -a
    source submodules/daedalus-context/.env
    set +a
fi
# The owner review and provider calls never need a personal access token.
exec env -i HOME="$HOME" PATH="$PATH" KUBECONFIG="${KUBECONFIG:-$HOME/.kube/config}" \
    XDG_STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}" CANDIDATE="${CANDIDATE:-}" \
    python3 -I -B scripts/connector_deploy.py "$1"
