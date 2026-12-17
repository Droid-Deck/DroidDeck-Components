# DroidDeck Components

Prebuilt pieces that [DroidDeck](https://github.com/Droid-Deck/DroidDeck) downloads, and the
pipelines that build and publish them. Keeping them here keeps the app repository's releases to
the app itself.

## droiddeck-esync packs

Patched `ntdll.so` and `wineserver` pairs that add eventfd sync (droiddeck-esync) to stock Proton
11 builds, one pack per Proton release.

| Release | Contents |
| --- | --- |
| `droiddeck-esync-valve` | packs for Valve's Proton and Proton Experimental (ARM64) |
| `droiddeck-esync-ge` | packs for GE-Proton (aarch64) |
| `droiddeck-esync-cachyos` | packs for proton-cachyos (arm64) |
| `droiddeck-esync-index` | `index.json` and `index.json.sig` (signed), the apk bundles, `watch-state.json` |

The app reads the signed index and fetches only the pack built for the Proton release a user has
installed. A pack carries the sha256 of the stock binaries it replaces, so it is never applied
to another release. The apk ships the bundle that `tools/droiddeck-esync/release.env` in the app
repository pins by name and sha256.

- `droiddeck-esync/`: patch series, pack and index tools, flavor list, revocations, signing
  public key. [PATCHES.md](droiddeck-esync/PATCHES.md) explains the backends, matching, the build
  and publish steps, signing setup and revocation.
- `.github/workflows/watch-proton-releases.yml`: checks every 20 minutes for new Proton builds and
  starts the pack build when one appears.
- `.github/workflows/build-droiddeck-esync-packs.yml`: builds, smoke-tests and publishes packs, then
  signs a new index (environment `droiddeck-esync-signing`, `main` only).
- `tests/`: unit tests for the tools and workflows.

## VR module

`vr.tar.zst` holds what DroidDeck's VR features need beyond the apk: the SteamVR driver, Vulkan
layer and hand render models staged into the Linux runtime, the camera hand tracking and pose
models, the Luma Ultra base calibration, and the OpenCV and MediaPipe native libraries their
Java classes in the apk load. Users download it on request and can uninstall it.

| Release | Contents |
| --- | --- |
| `vr-rN` | `vr.tar.zst`, `vr.sha256` and `vr.files.txt` (every file with its sha256) |

`.github/workflows/build-vr.yml` builds `tools/vr/module` of DroidDeck at the given ref and
publishes it under a new tag; a published tag is never replaced. The apk pins one release by tag,
sha256 and size in `tools/vr/module/release.env` of the app repository.

## Linux components nightly

Nightly DXVK, VKD3D-Proton and FEX for the Linux Steam client, whose games run on glibc Protons,
all on one release that is kept up to date.

| Release | Contents |
| --- | --- |
| `linux-nightly` | `DD-dxvk-`, `DD-dxvk-arm64ec-`, `DD-dxvk-gplasync-`, `DD-vkd3d-proton-`, `DD-vkd3d-proton-arm64ec-` and `DD-FEXCore-<version>-nightly.wcp`, and `state.json` |

`<version>` is the last upstream tag (`3.1.1`) or the commits past it (`3.1.1+151`). The profile's
`versionName` follows the stable `-Linux` packages: `DD-3.1.1+151-nightly`,
`DD-3.1.1+151-arm64ec-nightly`, `DD-3.1.1+151-gplasync-nightly`, `DD-2610+54-nightly`. Packages are laid out as a Proton tree under
`files/lib/wine/` with profile type `DXVK-Linux`, `VKD3D-Linux` or `FEXCore-Linux`.

- `.github/workflows/watch-linux-nightly.yml`: every hour compares upstream with `state.json` and
  starts the build for the components that moved: DXVK and VKD3D-Proton when the upstream tag pinned
  in DroidDeck's `tools/dxvk/patches/release` or `tools/vkd3d-proton/patches/release` or that patch
  series changes on DroidDeck's `main`.
- `.github/workflows/linux-nightly.yml`: builds those components at the pinned tag with DroidDeck's
  patch series on top (FEX's unixlibs against glibc), replaces their files on the release and rewrites
  its notes. The gplasync package adds DroidDeck's `tools/dxvk/patches/gplasync` series
  ([Ph42oN](https://gitlab.com/Ph42oN/dxvk-gplasync)'s patch). If it no longer applies or builds on the
  pinned DXVK, the previous gplasync file stays.
  FEX gets [DroidDeck-Proton](https://github.com/Droid-Deck/DroidDeck-Proton)'s `patches/fex`
  ([Dmage22](https://github.com/Dmage22/FEX-D2)'s fixes for Blizzard's protected loaders) on top of
  FEX main. The patch source is pinned by `DDP_FEX_PATCHES_REF`; `tools/linux-nightly/fex-patches.patch`
  rebases that series for upstream's exact fetch-fault address and renamed `EmitJITCode` entry point.
  Package descriptions record the source commit and rebase hash. If patches stop applying, the FEX
  build fails and the previous file stays.
  Only `main` publishes. Helpers in `tools/linux-nightly/`.

## DXVK 2.7.1 ARM64X

[Build DXVK 2.7.1 ARM64X](.github/workflows/dxvk-2.7.1-arm64x.yml) produces a manual-import
`DXVK-Linux` WCP and checksum as workflow artifacts. It uses a pinned DXVK 2.7.1 tree and keeps
both the native ARM64 and ARM64EC views so Windows ARM64 games can use it on a Vulkan driver
that meets DXVK 2.7.1's requirements. The workflow does not publish to `linux-nightly` or
change which package DroidDeck selects.

For a local build on Linux x86-64 with Git, curl, pkg-config, jq, GNU tar, xz and zstd installed:

```sh
python3 -m venv .venv
.venv/bin/pip install meson==1.12.1 ninja==1.13.2
PATH="$PWD/.venv/bin:$PATH" tools/dxvk-2.7.1/build.sh out
```

The build script checks the pinned toolchain, shader compiler and i386 donor archive hashes.
It applies two LLVM 23 compilation fixes to DXVK 2.7.1, builds the ARM64X DLLs, checks their
architecture and packages them with the unmodified i386 DLLs from [The412Banner/Nightlies](https://github.com/The412Banner/Nightlies).
The WCP includes the source attribution, license notices, manifest and DLL checksums.

## License

GPL-3.0, the same as DroidDeck. See [LICENSE](LICENSE). The patch series modifies Wine, which is
LGPL-2.1-or-later.

## Catalogs and mirrored releases

DroidDeck reads its package catalogs from this repository's `main`: `components.json` (Windows
components), `desktop.json` (desktop and emulator packages), `linuxfs.json` (the Linux runtime) and
`steam-seed.json` (the Steam seed). `nightlies.json` pins, by sha256 and size, the earlier DXVK,
VKD3D-Proton and FEX packages of [The412Banner/Nightlies](https://github.com/The412Banner/Nightlies)
that are mirrored here under the same release tags (`Dxvk-Linux`, `Dxvk-arm64ec-Linux`,
`Dxvk-gplasync-Linux`, `Vkd3d-proton-Linux`, `FexCore-Linux`, `FEXCore-2611.1`). `fex.json` records the FEX build x86 programs run on (the app follows it
and installs it in every session) and `fex-rootfs.json` the x86-64 system it runs in (FEX-Emu's Ubuntu 24.04
rootfs, whose sha256 `droiddeck-steam-x64` pins). Every file they point at lives on a
release here, produced by a workflow in `.github/workflows/`:
`mirror-release.yml` brings an existing release in with every
asset checked against the catalog (and leaves `SHA256SUMS` + `MIRROR.md` naming the run),
`mirror-upstream.yml` does the same for a file its upstream publishes outside GitHub,
`build-fex.yml` builds Linux FEX and the matching Windows DLLs (`DD-FEXCore-<series>.wcp`, series
`<FEX release>-<short source commit>`) from DroidDeck's `tools/fex`, keeps both on their own `fex-<version>`
release, replaces `fex.tzst` on the moving `fex` release that older app versions read, and records the new
version, FEX release, source commit and series in `fex.json` (its `builds` list holds every build, newest
first, with both files' url and sha256), and `watch-fex.yml` starts it every
six hours when FEX has a newer release or `tools/fex` changed on DroidDeck's `main`,
`component-snapshots.yml` records what a Windows component's installer leaves behind,
`build-vr.yml` builds the VR module (above),
`build-desktop.yml`, `build-emulator-source.yml`, `mirror-appimages.yml` and `build-linuxfs.yml`
build the rest. Nothing on a release is uploaded by hand.
