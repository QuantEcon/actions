#!/usr/bin/env bash
#
# For the harness jobs that expect an exact hit of the LaTeX package cache.
# On a runner with the seed job's image and host hash, point apt's http and
# https proxy at apt-proxy.py in refuse mode, show that apt-get update's
# requests reach it, then clear its log: an empty log after the action means
# it made no request to any mirror. On another image, as during a runner
# image rollout, or on the same image with other packages installed, as on
# another cloud's runner (#368), change nothing and say so: the key hashes
# the installed packages, so the job can only check a fallback install there.
#
# Usage: refuse-mirrors.sh <the seed's ImageOS/ImageVersion> <the seed's host hash>
# The host hash is host-hash.sh's. Writes same=true or same=false to
# $GITHUB_OUTPUT. The log is $RUNNER_TEMP/apt-proxy.log.

set -euo pipefail

seed_image=${1:?usage: refuse-mirrors.sh SEED_IMAGE SEED_HOST_HASH}
seed_hash=${2:?usage: refuse-mirrors.sh SEED_IMAGE SEED_HOST_HASH, the host hash from host-hash.sh}
image="${ImageOS:-unknown}/${ImageVersion:-unknown}"
if [ "$image" != "$seed_image" ]; then
  echo "::notice::This job runs on $image and the seed ran on $seed_image, as during a runner image rollout, so the installed packages and the key differ: an exact hit cannot be tested on this run, and the job checks the fallback install instead"
  echo "same=false" >> "$GITHUB_OUTPUT"
  exit 0
fi
hash=$(bash "$(dirname "${BASH_SOURCE[0]}")/host-hash.sh")
if [ "$hash" != "$seed_hash" ]; then
  echo "::notice::This job and the seed both run on $image, but with other packages installed (host hash $hash here, $seed_hash on the seed's runner), as when GitHub runs the image on another cloud with its own kernel and agents (#368). So the key differs: an exact hit cannot be tested on this run, and the job checks the fallback install instead"
  echo "same=false" >> "$GITHUB_OUTPUT"
  exit 0
fi

log="$RUNNER_TEMP/apt-proxy.log"
python3 "$(dirname "${BASH_SOURCE[0]}")/apt-proxy.py" refuse 3128 "$log" > "$RUNNER_TEMP/apt-proxy.out" 2>&1 &
up=false
for _ in $(seq 50); do
  curl -s -o /dev/null http://127.0.0.1:3128/ && { up=true; break; }
  sleep 0.2
done
if [ "$up" != true ]; then
  cat "$RUNNER_TEMP/apt-proxy.out"
  echo "::error::apt-proxy.py was not listening on 127.0.0.1:3128 after 10 s (its output is above), so the job cannot test the hit"
  exit 1
fi
printf '%s\n' 'Acquire::http::Proxy "http://127.0.0.1:3128";' 'Acquire::https::Proxy "http://127.0.0.1:3128";' \
  | sudo tee /etc/apt/apt.conf.d/zzz-harness-proxy
: > "$log"
sudo apt-get update -qq > /dev/null 2>&1 || true
[ -s "$log" ] || { echo "::error::apt-get update reached no mirror through the stand-in, so it cannot show the action made no request"; exit 1; }
echo "apt-get update went through the stand-in: $(wc -l < "$log") requests, all refused"
: > "$log"
echo "same=true" >> "$GITHUB_OUTPUT"
