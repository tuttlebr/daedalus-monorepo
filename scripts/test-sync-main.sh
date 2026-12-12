#!/bin/sh
# Exercise real Git transitions using only disposable local repositories.
set -eu

hook=$(cd "$(dirname "$0")" && pwd)/sync-main.sh
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_COUNT=0
export GIT_ALLOW_PROTOCOL=file GIT_AUTHOR_NAME=Test GIT_AUTHOR_EMAIL=test@example.invalid
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"

git init -q -b main component
git -C component commit -q --allow-empty -m first
git init -q -b main parent
git -C parent submodule add -q -b main ../component submodules/test
git -C parent commit -qm first
git clone -q --recurse-submodules parent client
git -C client config fetch.recurseSubmodules true
cp "$hook" client/.git/hooks/post-merge
child=client/submodules/test
git -C "$child" switch -q main
initial=$(git -C "$child" rev-parse HEAD)

git -C component commit -q --allow-empty -m pinned
pin=$(git -C component rev-parse HEAD)
git -C parent submodule update --remote --merge
git -C parent commit -qam pinned
git -C client fetch
test "$(git -C "$child" rev-parse origin/main)" = "$pin"
test "$(git -C "$child" rev-parse HEAD)" = "$initial"

git -C component commit -q --allow-empty -m newer
latest=$(git -C component rev-parse HEAD)
git -C client pull --ff-only
test "$(git -C "$child" rev-parse origin/main)" = "$latest"
test "$(git -C "$child" branch --show-current)" = main
test "$(git -C "$child" rev-parse HEAD)" = "$pin"
test -z "$(git -C client status --porcelain)"

touch "$child/local"
(cd client && "$hook" --latest)
test "$(git -C "$child" rev-parse HEAD)" = "$pin"
rm "$child/local"
git -C "$child" switch -qc topic
(cd client && "$hook" --latest)
test "$(git -C "$child" branch --show-current)" = topic
test "$(git -C "$child" rev-parse HEAD)" = "$pin"
git -C "$child" switch -q main
(cd client && "$hook" --latest)
test "$(git -C "$child" rev-parse HEAD)" = "$latest"
test "$(git -C client rev-parse :submodules/test)" = "$pin"

git -C "$child" commit -q --allow-empty -m local
local_head=$(git -C "$child" rev-parse HEAD)
git -C component commit -q --allow-empty -m divergent
(cd client && "$hook" --latest)
test "$(git -C "$child" rev-parse HEAD)" = "$local_head"
