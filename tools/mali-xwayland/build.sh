#!/usr/bin/env bash
# Cross-build for the Ubuntu 26.04 arm64 guest. Run in a fresh build directory.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
app=$(realpath "${1:?usage: build.sh DROIDDECK_CHECKOUT OUTPUT}")
mkdir -p "${2:?missing output directory}"
output=$(realpath "$2")
inputs="$app/tools/mali-xwayland"
cache=${SOURCE_CACHE:-$PWD/downloads}
mkdir -p "$cache"
export LC_ALL=C.UTF-8 SOURCE_DATE_EPOCH=1777593600
export CFLAGS="-ffile-prefix-map=$PWD=/build/mali-xwayland"
export CXXFLAGS="$CFLAGS"
jobs=${JOBS:-$(nproc)}
fetch() {
    local url=$1 digest=$2 target="$cache/${1##*/}"
    if ! printf '%s  %s\n' "$digest" "$target" | sha256sum --check --status; then
        curl --fail --location --retry 3 --proto '=https' --proto-redir '=https' "$url" -o "$target.part"
        printf '%s  %s\n' "$digest" "$target.part" | sha256sum -c -
        mv "$target.part" "$target"
    fi
}
ubuntu=https://archive.ubuntu.com/ubuntu/pool/main/x/xwayland
fetch https://archive.mesa3d.org/mesa-26.0.8.tar.xz caf1c0061a68e88dfa74967a7e780c0e85d65b6c4e334cd69095a5dc54ad78bc
fetch "$ubuntu/xwayland_24.1.10.orig.tar.xz" 459762be8ea046c94386687d77a87add6073868bee14f02913eafebb945b7aa0
fetch "$ubuntu/xwayland_24.1.10-1.debian.tar.xz" c9bd8b8b54ea0b808717dbcbb5c63eb7eb1db3308f0a71bf7f965d2ded77a384
tar -xf "$cache/mesa-26.0.8.tar.xz"
tar -xf "$cache/xwayland_24.1.10.orig.tar.xz"
tar -xf "$cache/xwayland_24.1.10-1.debian.tar.xz" debian/copyright
patch --fuzz=0 -d mesa-26.0.8 -p1 < "$inputs/mesa-26.0.8.patch"
patch --fuzz=0 -d xwayland-24.1.10 -p1 < "$inputs/xwayland-24.1.10.patch"

private=/usr/local/lib/droiddeck-x11-mesa-26.0.8
meson setup build-mesa mesa-26.0.8 --cross-file "$inputs/arm64.ini" \
    --buildtype=release --prefix=/usr --libdir=lib/aarch64-linux-gnu -Db_ndebug=true -Db_lto=false \
    -Dgallium-drivers=zink -Dvulkan-drivers= -Dplatforms=x11,wayland -Dglx=dri -Degl=enabled \
    -Dgbm=enabled -Dllvm=disabled -Dgallium-va=disabled -Dglvnd=enabled -Dbuild-tests=false \
    -Dvalgrind=disabled -Dlibunwind=disabled -Dvideo-codecs= \
    -Ddri-drivers-path="$private/dri" -Dgbm-backends-path="$private/gbm"
ninja -C build-mesa -j "$jobs"
DESTDIR="$PWD/installed" meson install -C build-mesa --no-rebuild
aarch64-linux-gnu-gcc -O2 -shared -fPIC "$app/tools/linuxfs/desktop/mesa-server-env.c" \
    -o libdroiddeck-server-env.so -ldl
meson setup build-xwayland xwayland-24.1.10 --cross-file "$inputs/arm64.ini" \
    --prefix=/usr --buildtype=release -Dglamor=true -Dglx=true -Ddri3=true -Dxwayland_ei=portal \
    -Dxkb_bin_dir=/usr/bin -Dxkb_dir=/usr/share/X11/xkb -Dxvfb=false -Ddocs=false -Ddevel-docs=false
ninja -C build-xwayland -j "$jobs" hw/xwayland/Xwayland
python3 "$here/package.py" "$app" "$output"
