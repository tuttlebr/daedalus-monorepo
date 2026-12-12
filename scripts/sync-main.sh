#!/bin/sh
# Run from the parent checkout, or install a reviewed copy as its post-merge hook.
set -eu

case "${1:-}" in
    1) exit 0 ;;  # Git passes 1 after a squash merge. HEAD hasn't moved.
    0|"") target=pin ;;
    --latest) target=latest ;;
    *) echo "Usage: scripts/sync-main.sh [--latest]" >&2; exit 2 ;;
esac

[ "$(git branch --show-current)" = main ] || exit 0
if [ "$target" = latest ]; then
    git fetch --recurse-submodules=yes origin
fi

# foreach enters only initialized checkouts and supplies the recorded gitlink.
export target
# shellcheck disable=SC2016  # Expand Git variables inside each submodule.
git submodule foreach --quiet '
    set -eu
    skip() { echo "$displaypath: skipped ($1)" >&2; exit 0; }
    [ "$(git branch --show-current)" = main ] || skip "not on main"
    upstream=$(git rev-parse --abbrev-ref --symbolic-full-name "@{upstream}" 2>/dev/null) ||
        skip "no upstream"
    [ "$upstream" = origin/main ] || skip "main tracks $upstream"

    next=$sha1
    if [ "$target" = latest ]; then
        next=$(git rev-parse origin/main)
    fi
    [ "$(git rev-parse HEAD)" != "$next" ] || exit 0
    changes=$(git status --porcelain)
    [ -z "$changes" ] || skip "local changes"
    git merge-base --is-ancestor "$next" origin/main ||
        skip "target is outside the fetched main history"
    git merge-base --is-ancestor HEAD "$next" ||
        skip "cannot fast-forward to $next"
    echo "$displaypath: fast-forwarding main to $next"
    git merge --ff-only "$next"
'
