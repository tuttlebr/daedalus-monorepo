#!/usr/bin/env bash
# Run from any directory. Signing and verification stay on the owner's machine.
set -euo pipefail
umask 077
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
options=()
if [[ ${1-} == --renew ]]; then
    options+=(--renew)
    shift
fi
if [[ ${1-} == -* || $# -gt 1 ]]; then
    echo "Usage: $0 [--renew] [candidate-directory]"
    echo "Review tests.md and bundle/ interactively. Run again to resume or verify."
    echo "Use --renew to start a separate review or extend a signed release's expiry."
    [[ ${1-} == --help || ${1-} == -h ]] || exit 2
    exit 0
fi
if [[ ! -t 0 || ! -t 1 ]]; then
    echo "Open a terminal to review and sign the connector release." >&2
    exit 1
fi
if (( $# )); then
    work=$1
else
    shopt -s nullglob
    candidates=("${XDG_STATE_HOME:-$HOME/.local/state}"/daedalus-co-design/connector-owner-*/tests.md)
    case ${#candidates[@]} in
        0) read -r -p "Candidate directory containing tests.md and bundle/ > " work ;;
        1) work=$(dirname -- "${candidates[0]}") ;;
        *)
            echo "Choose the test report for the release to review."
            PS3='Report number > '
            select report in "${candidates[@]}"; do
                if [[ -n $report ]]; then
                    work=$(dirname -- "$report")
                    break
                fi
            done
            ;;
    esac
fi
[[ -n ${work-} ]] || exit 1
exec python3 -I -B "$here/connector_review.py" "${options[@]}" -- "$work"
