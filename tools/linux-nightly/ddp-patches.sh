#!/usr/bin/env bash
set -euo pipefail
ref=$1 dir=$2 source=$3 fixup=$4
shift 4
git init -q ddp
git -C ddp remote add origin https://github.com/Droid-Deck/DroidDeck-Proton.git
git -C ddp sparse-checkout set "$dir"
git -C ddp fetch -q --depth 1 --filter=blob:none origin "$ref"
git -C ddp checkout -q --detach FETCH_HEAD
[ "$fixup" = - ] || git -C ddp apply "$fixup"
if [ "$#" -eq 0 ]; then
  set -- ddp/"$dir"/*.patch
  [ -e "$1" ] || { echo "no patches in $dir" >&2; exit 1; }
else
  set -- "${@/#/ddp/$dir/}"
fi
for p in "$@"; do
  echo "$dir patch: $(basename "$p")"
  patch -d "$source" -Np1 --forward < "$p"
done
