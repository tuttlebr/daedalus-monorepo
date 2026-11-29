#!/usr/bin/env bash
# Initial inventory only. Follow owner-specific access instructions before use.
set -euo pipefail

if [[ $# -ne 1 || -z ${EXPECTED_CONTEXT:-} || ! $1 =~ ^[a-z0-9]([-a-z0-9]*[a-z0-9])?$ ]]; then
    echo 'Supply EXPECTED_CONTEXT and one namespace.' >&2
    exit 2
fi
if ! active_context=$(kubectl config current-context 2>/dev/null); then
    echo 'Could not read the active context.' >&2
    exit 2
fi
if [[ "$active_context" != "$EXPECTED_CONTEXT" ]]; then
    echo 'The active context differs from the approved context.' >&2
    exit 2
fi

if ! kubectl --context "$EXPECTED_CONTEXT" --namespace "$1" --request-timeout=10s get \
    deployments.apps,statefulsets.apps,daemonsets.apps,cronjobs.batch,services \
    -o 'custom-columns=KIND:.kind,NAME:.metadata.name,READY_REPLICAS:.status.readyReplicas,READY_DAEMON_PODS:.status.numberReady,SERVICE_TYPE:.spec.type' 2>/dev/null; then
    echo 'Namespace inventory incomplete. Check access and connectivity locally.' >&2
    exit 1
fi
