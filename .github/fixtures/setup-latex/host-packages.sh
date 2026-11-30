#!/usr/bin/env bash
#
# For the harness jobs that expect an exact hit of the LaTeX package cache.
# Writes this runner's installed packages, at their versions, and apt's
# architecture variants and foreign architectures to <out-file>, and prints
# a hash of them: the fixture's own fingerprint of what the host has.
#
# It reads the same things the action's host hash is meant to cover, but
# computes them here, apart from scripts/latex-packages.sh, on purpose. So
# when two runners' host hashes differ, refuse-mirrors.sh can tell a real
# difference in packages (the fingerprints differ too, as across GitHub's
# clouds, #368) from a key that has come to depend on something else, such
# as the machine, which no two runners would share (they match).
#
# Usage: host-packages.sh <out-file>

set -euo pipefail

out=${1:?usage: host-packages.sh OUT_FILE}
{
  echo '# installed packages'
  dpkg-query -W -f='${db:Status-Abbrev}${binary:Package}=${Version}\n' | grep '^ii' | LC_ALL=C sort
  echo '# APT::Architecture-Variants'
  apt-config dump APT::Architecture-Variants || true
  echo '# foreign architectures'
  dpkg --print-foreign-architectures
} > "$out"
sha256sum < "$out" | cut -c1-16
