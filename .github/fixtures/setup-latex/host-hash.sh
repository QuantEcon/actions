#!/usr/bin/env bash
#
# For the harness jobs that expect an exact hit of the LaTeX package cache.
# Prints this runner's host hash: the last part of the cache key, which
# scripts/latex-packages.sh prepare makes from every installed package at its
# version and from apt's architectures. It runs prepare itself, with an empty
# list and a throwaway cache-version, so the hash is the action's own and
# cannot drift from it.
#
# prepare also empties the action's archive directory,
# /var/cache/quantecon-actions/latex-apt: it makes the directory and deletes
# any .deb in it. So run this before the action, never after a restore.
#
# Two runners of one image can hash differently: GitHub runs each image on
# more than one cloud, and each cloud's runners carry their own kernel and
# agents (#368). So a hit job compares this with the seed's, as well as the
# image, before it expects an exact hit.
#
# Usage: host-hash.sh

set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
: > "$tmp/list"
# prepare's own output goes to stderr, so that its ::error:: lines reach the
# log, and stdout carries the hash alone.
LIST_FILE="$tmp/list" CACHE_VERSION=harness GITHUB_OUTPUT="$tmp/out" \
  bash "$here/../../../scripts/latex-packages.sh" prepare >&2
key=$(sed -n 's/^key=//p' "$tmp/out")
hash=${key##*-}
if ! [[ "$hash" =~ ^[0-9a-f]{16}$ ]]; then
  echo "::error::latex-packages.sh prepare gave the key [$key], which does not end in a 16-digit host hash" >&2
  exit 1
fi
echo "$hash"
