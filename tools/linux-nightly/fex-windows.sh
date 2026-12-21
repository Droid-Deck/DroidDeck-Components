#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$1" && pwd)
work=$PWD

build_arch() {
  local triple=$1 dest=$2 dir="$src/build-$1"
  rm -rf "$dir"
  cmake -S "$src" -B "$dir" -G Ninja -Wno-dev \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="$src/Data/CMake/toolchain_mingw.cmake" \
    -DMINGW_TRIPLE="${triple}-w64-mingw32" \
    -DCMAKE_INSTALL_PREFIX=/usr \
    -DCMAKE_INSTALL_LIBDIR=/usr/lib/wine/aarch64-windows \
    -DENABLE_JEMALLOC_GLIBC_ALLOC=False \
    -DENABLE_LTO=False -DENABLE_ASSERTIONS=False -DBUILD_TESTING=False \
    -DCMAKE_C_COMPILER_LAUNCHER=ccache -DCMAKE_CXX_COMPILER_LAUNCHER=ccache
  ninja -C "$dir" -j"$(nproc)"
  DESTDIR="$dest" ninja -C "$dir" install
}
build_arch arm64ec "$work/stage-ec"
build_arch aarch64 "$work/stage-wow"

[ -f "$src/Source/Windows/UnixLib/FEXUnixLib.cpp" ] || { echo "::error::no FEX unixlib source"; exit 1; }
cmake -S "$src/Source/Windows/UnixLib" -B "$work/build-unix" -G Ninja -Wno-dev \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=aarch64 \
  -DCMAKE_CXX_COMPILER=aarch64-linux-gnu-g++ -DCMAKE_CXX_COMPILER_LAUNCHER=ccache \
  -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_INSTALL_LIBDIR=lib/wine/aarch64-unix
ninja -C "$work/build-unix"
DESTDIR="$work/stage-unix" ninja -C "$work/build-unix" install

WIN=$work/stage/aarch64-windows UNIX=$work/stage/aarch64-unix
mkdir -p "$WIN" "$UNIX"
cp "$(find "$work/stage-ec" -type f -name '*.dll' | head -n1)" "$WIN/libarm64ecfex.dll"
cp "$(find "$work/stage-wow" -type f -name '*.dll' | head -n1)" "$WIN/libwow64fex.dll"
llvm-strip --strip-all "$WIN"/*.dll
for n in libarm64ecfex libwow64fex; do
  cp "$(find "$work/stage-unix" -type f -name "$n.so" | head -n1)" "$UNIX/$n.so"
done
aarch64-linux-gnu-strip --strip-unneeded "$UNIX"/*.so

# libwow64fex.dll is plain ARM64. libarm64ecfex.dll is ARM64EC, whose header carries the
# x86-64 machine type by design; its CHPE metadata is what makes it ARM64EC.
file "$WIN/libwow64fex.dll" | grep -q 'PE32+ executable.*Aarch64' \
  || { echo "::error::libwow64fex.dll is not an ARM64 PE DLL"; exit 1; }
loadcfg=$(llvm-readobj --coff-load-config "$WIN/libarm64ecfex.dll")
grep -q 'CHPEMetadata' <<<"$loadcfg" || { echo "::error::libarm64ecfex.dll has no ARM64EC (CHPE) metadata"; exit 1; }
if ! grep -aq FEX_DEBUGLOG "$WIN/libarm64ecfex.dll" || ! grep -aq compilefault "$WIN/libarm64ecfex.dll" \
  || ! grep -aq FEX_DEBUGLOG "$WIN/libwow64fex.dll"; then
  echo "::error::the FEX DLLs were built without DroidDeck-Proton's patches/fex"; exit 1
fi
for f in "$UNIX"/*.so; do
  file "$f" | grep -q 'ELF 64-bit LSB shared object, ARM aarch64' || { echo "::error::$f is not an aarch64 ELF shared object"; exit 1; }
  needed=$(aarch64-linux-gnu-readelf -d "$f" | grep NEEDED || true)
  echo "$needed"
  grep -q '\[libc\.so\.6\]' <<<"$needed" || { echo "::error::$f does not link glibc"; exit 1; }
  if grep -q '\[libc\.so\]' <<<"$needed"; then echo "::error::$f links bionic libc"; exit 1; fi
  echo "highest glibc symbol version: $(aarch64-linux-gnu-readelf -V "$f" | grep -o 'GLIBC_[0-9.]*' | sort -uV | tail -1)"
  syms=$(aarch64-linux-gnu-readelf --dyn-syms -W "$f")
  grep -q '__wine_unix_call_funcs' <<<"$syms" || { echo "::error::$f does not export __wine_unix_call_funcs"; exit 1; }
done
