#!/usr/bin/env bash
set -euo pipefail
comp=$1 dd=$2 state=$3
case "$comp" in
  dxvk)  dir=tools/dxvk/patches         url=https://github.com/doitsujin/dxvk          pkg=dxvk ;;
  vkd3d) dir=tools/vkd3d-proton/patches url=https://github.com/HansKristian-Work/vkd3d-proton pkg=vkd3d-proton ;;
  *) echo "no patch series for $comp" >&2; exit 1 ;;
esac
tag=$(tr -d '[:space:]' < "$dd/$dir/release")
[ -n "$tag" ] || { echo "$dd/$dir/release is empty" >&2; exit 1; }
commit=$(git ls-remote "$url" "refs/tags/$tag^{}" | cut -f1)
[ -n "$commit" ] || commit=$(git ls-remote "$url" "refs/tags/$tag" | cut -f1)
[ -n "$commit" ] || { echo "$url has no tag $tag" >&2; exit 1; }
series=$(git -C "$dd" rev-parse "HEAD:$dir")
version=${tag#v}
last=$(jq -r --arg p "$pkg" --arg v "$version+" '[(.packages // {}) | to_entries[]
  | select(.key | startswith($p)) | .value.version // empty | ltrimstr("DD-") | select(startswith($v))
  | ltrimstr($v) | split("-")[0] | tonumber? ] | max // 0' "$state")
echo "$tag $commit $series $((last + 1))"
