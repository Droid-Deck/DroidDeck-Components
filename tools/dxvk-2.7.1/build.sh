#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
umask 022

script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
out=$(realpath -m -- "${1:?Usage: build.sh OUTPUT_DIRECTORY}")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"

dxvk_ref=c3dd74be6baec53786d4e064a572185b70347a17
llvm_tag=20261202
llvm=llvm-mingw-$llvm_tag-ucrt-ubuntu-22.04-x86_64
glslang=glslang-16.6.0-linux-x86_64-release
donor=dxvk-arm64ec-2.7.1-linux.wcp
name=DD-dxvk-2.7.1-arm64x-linux.wcp

fetch() {
  curl --fail --silent --show-error --location --retry 3 "$1" -o "$2"
  printf '%s  %s\n' "$3" "$2" | sha256sum --check --strict
}

fetch "https://github.com/mstorsjo/llvm-mingw/releases/download/$llvm_tag/$llvm.tar.xz" \
  "$llvm.tar.xz" a6e2251b0e80035795726afe6b8f5be7c095826ff28434188ce18c4b82f0802b
fetch "https://github.com/KhronosGroup/glslang/releases/download/16.6.0/$glslang.tar.gz" \
  "$glslang.tar.gz" 2c34071f56ecf39d16233294d3739cf43f981fd39080f2fd9dccb782101191ce
fetch "https://github.com/The412Banner/Nightlies/releases/download/Dxvk-arm64ec-Linux/$donor" \
  "$donor" 66f2e15aa81f537a41ba1ef7cc693309b321fca3f6ba89e0173266a54083aebf
tar -xf "$llvm.tar.xz"
mkdir shader-tools donor
tar -xf "$glslang.tar.gz" -C shader-tools
tar -xf "$donor" -C donor
export PATH="$work/$llvm/bin:$work/shader-tools/bin:$PATH"

git clone --depth 1 --branch v2.7.1 https://github.com/doitsujin/dxvk.git dxvk
test "$(git -C dxvk rev-parse HEAD)" = "$dxvk_ref"
git -C dxvk submodule update --init --recursive --depth 1
git -C dxvk apply "$script_dir"/000*.patch
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git -C dxvk show -s --format=%ct HEAD)
meson setup build dxvk --cross-file "$script_dir/arm64x.ini" --buildtype release -Db_ndebug=true
ninja -C build -j "${BUILD_JOBS:-$(nproc)}"

pkg="$work/package"
wine="$pkg/files/lib/wine/dxvk"
mkdir -p "$wine/aarch64-windows" "$wine/i386-windows" "$pkg/licenses"
for dll in d3d10/d3d10core d3d11/d3d11 d3d8/d3d8 d3d9/d3d9 dxgi/dxgi; do
  cp "build/src/$dll.dll" "$wine/aarch64-windows/"
  cp "donor/files/lib/wine/dxvk/i386-windows/${dll##*/}.dll" "$wine/i386-windows/"
done
bash "$script_dir/../linux-nightly/require-arm64x.sh" "$wine/aarch64-windows/"*.dll
cp dxvk/LICENSE "$pkg/LICENSE"
cp dxvk/subprojects/libdisplay-info/LICENSE "$pkg/licenses/libdisplay-info.txt"
cp dxvk/include/spirv/LICENSE "$pkg/licenses/SPIRV-Headers.txt"
cp dxvk/include/openvr/LICENSE "$pkg/licenses/OpenVR.txt"
cp dxvk/include/native/directx/COPYING.MinGW-w64.txt "$pkg/licenses/MinGW-w64.txt"
cp -R dxvk/include/vulkan/LICENSES "$pkg/licenses/Vulkan-Headers"
cp dxvk/include/vulkan/LICENSE.md "$pkg/licenses/Vulkan-Headers.md"
printf '%s\n' "DXVK v2.7.1 ($dxvk_ref), Philip Rebohle and contributors." \
  "i386 binaries: The412Banner/Nightlies, $donor (SHA-256 verified at build)." \
  "ARM64X compiler: LLVM-MinGW $llvm_tag, bundled runtime notices below." > "$pkg/NOTICE.txt"
if [[ -f "$llvm/LICENSE.TXT" ]]; then
  cp "$llvm/LICENSE.TXT" "$pkg/licenses/LLVM-MinGW.txt"
elif [[ -d "$llvm/licenses" ]]; then
  cp -R "$llvm/licenses" "$pkg/licenses/LLVM-MinGW"
else
  echo "LLVM-MinGW archive contains no recognized licenses" >&2
  exit 1
fi

cd "$pkg"
files=$(find files -type f | sort | jq -R '{source: ., target: ("${proton}/" + .)}' | jq -cs .)
jq -n --argjson files "$files" --arg ref "$dxvk_ref" \
  '{type:"DXVK-Linux",versionName:"DD-2.7.1-arm64x",versionCode:0,
    description:("DXVK v2.7.1 ARM64X (" + $ref + "). Upstream: Philip Rebohle."),files:$files}' > profile.json
find files -type f | sort | xargs sha256sum > SHA256SUMS.txt
mkdir -p "$out"
tar --format=gnu --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner --mode='u=rwX,go=rX' -cf - . |
  zstd -q -T1 -19 -o "$out/$name"
(cd "$out" && sha256sum "$name" > "$name.sha256")
