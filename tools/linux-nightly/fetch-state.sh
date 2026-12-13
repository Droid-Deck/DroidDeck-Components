#!/usr/bin/env bash
set -euo pipefail
repo=$1 out=$2
if ! err=$(gh release download linux-nightly -R "$repo" -p state.json -O "$out" --clobber 2>&1); then
  if grep -qiE 'release not found|no assets match' <<<"$err"; then
    echo '{}' > "$out"
    exit 0
  fi
  echo "$err" >&2
  exit 1
fi
