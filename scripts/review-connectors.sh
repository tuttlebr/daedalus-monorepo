#!/usr/bin/env bash
# Run from any directory. Signing and verification stay on the owner's machine.
set -euo pipefail
umask 077
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
options=()
if [[ ${1-} == --renew || ${1-} == --resume ]]; then
    options+=("$1")
    shift
fi
if [[ ${1-} == -* || $# -gt 1 ]]; then
    echo "Usage: $0 [--resume | --renew] [candidate-directory]"
    echo "Use --resume to open the most recent unsigned review and type ALL to accept all results."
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
    if [[ ${options[0]-} == --resume ]]; then
        work=""
        for report in "${candidates[@]}"; do
            dir=${report%/tests.md}
            [[ -f $dir/bundle/review.json && ! -e $dir/bundle/signatures.json ]] || continue
            if [[ -z $work || $dir/bundle/review.json -nt $work/bundle/review.json ]]; then
                work=$dir
            fi
        done
        if [[ -z $work ]]; then
            echo "No unsigned review to resume. Use --renew to revise a signed release." >&2
            exit 1
        fi
    else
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
fi
[[ -n ${work-} ]] || exit 1
exec python3 -I -B "$here/connector_review.py" "${options[@]}" -- "$work"
