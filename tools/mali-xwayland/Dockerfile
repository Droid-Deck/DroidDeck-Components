FROM ubuntu:26.04

RUN dpkg --add-architecture arm64 \
    && printf '%s\n' 'Types: deb' 'URIs: http://archive.ubuntu.com/ubuntu' \
        'Suites: resolute resolute-updates' 'Components: main universe' 'Architectures: amd64' \
        'Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg' '' 'Types: deb' \
        'URIs: http://security.ubuntu.com/ubuntu' 'Suites: resolute-security' 'Components: main universe' \
        'Architectures: amd64' 'Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg' \
        > /etc/apt/sources.list.d/ubuntu.sources \
    && printf '%s\n' 'deb [arch=arm64] http://ports.ubuntu.com/ubuntu-ports resolute main universe' \
        'deb [arch=arm64] http://ports.ubuntu.com/ubuntu-ports resolute-updates main universe' \
        'deb [arch=arm64] http://ports.ubuntu.com/ubuntu-ports resolute-security main universe' \
        > /etc/apt/sources.list.d/arm64.list

# The host and ports mirrors can briefly disagree on versions of multiarch libraries.
RUN set -eu; \
    set -- \
        ca-certificates curl xz-utils patch gcc g++ g++-aarch64-linux-gnu meson ninja-build pkgconf \
        python3-mako python3-yaml python3-ply python3-packaging bison flex glslang-tools \
        libdrm-dev:arm64 libexpat1-dev:arm64 zlib1g-dev:arm64 libzstd-dev:arm64 libelf-dev:arm64 \
        libudev-dev:arm64 libsystemd-dev:arm64 libglvnd-dev:arm64 libx11-xcb-dev:arm64 libxext-dev:arm64 \
        libxcb-dri3-dev:arm64 libxcb-present-dev:arm64 libxcb-sync-dev:arm64 libxcb-xfixes0-dev:arm64 \
        libxcb-glx0-dev:arm64 libxcb-shm0-dev:arm64 libxcb-randr0-dev:arm64 libxcb-keysyms1-dev:arm64 \
        libxshmfence-dev:arm64 libxxf86vm-dev:arm64 libwayland-dev:arm64 libwayland-egl-backend-dev:arm64 \
        libwayland-bin wayland-protocols \
        libxrandr-dev:arm64 libx11-dev:arm64 libdecor-0-dev:arm64 libei-dev:arm64 libepoxy-dev:arm64 \
        libepoxy-dev:amd64 libgcrypt20-dev:arm64 libgbm-dev:arm64 libnvidia-egl-wayland-dev:arm64 \
        liboeffis-dev:arm64 libpixman-1-dev:arm64 libtirpc-dev:arm64 libxcvt-dev:arm64 libxfont-dev:arm64 \
        libxkbfile-dev:arm64 libxv-dev:arm64 libxdmcp-dev:arm64 x11proto-dev xtrans-dev xfonts-utils \
        x11-xkb-utils mesa-common-dev:arm64; \
    apt-get -o Acquire::Retries=3 --error-on=any update; \
    if ! apt-get -s --no-install-recommends install "$@" >/dev/null; then \
        apt-cache policy libgcc-s1:amd64 libgcc-s1:arm64; \
        sleep 30; \
        apt-get -o Acquire::Retries=3 -o Acquire::http::No-Cache=true --error-on=any update; \
    fi; \
    DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=3 install -y --no-install-recommends "$@"; \
    PKG_CONFIG_LIBDIR=/usr/lib/aarch64-linux-gnu/pkgconfig:/usr/share/pkgconfig \
        pkg-config --atleast-version=3 wayland-egl-backend; \
    apt-get clean
