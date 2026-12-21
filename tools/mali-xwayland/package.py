"""Create the APK's arm64 payload and the corresponding source/license notices."""
import argparse
import hashlib
import io
from pathlib import Path
import stat
import subprocess
import tempfile
import zipfile


MESA = "linuxfs/usr/local/lib/droiddeck-x11-mesa-26.0.8/"
XWAYLAND = "linuxfs/usr/local/libexec/droiddeck-panvk-x11/Xwayland"
LIBRARIES = ("libEGL_mesa.so.0", "libGLX_mesa.so.0", "libgbm.so.1", "libgallium-26.0.8.so")
BUNDLE = "mali-xwayland-arm64.zip"


def archive(entries, executable=()):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as package:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | (0o755 if name in executable else 0o644)) << 16
            package.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def stripped(source):
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp, "stripped")
        subprocess.run(["aarch64-linux-gnu-strip", "--strip-unneeded", "-o", target, source], check=True)
        data = target.read_bytes()
    if data[:6] != b"\x7fELF\x02\x01" or int.from_bytes(data[18:20], "little") != 183:
        raise ValueError(f"Expected a little-endian AArch64 ELF: {source}")
    return data


def build(app, output):
    inputs = app / "tools/mali-xwayland"
    mesa = Path("mesa-26.0.8")
    mesa_notice = {str(p.relative_to(mesa)): p.read_bytes() for p in (mesa / "licenses").rglob("*") if p.is_file()}
    mesa_notice["docs/license.rst"] = (mesa / "docs/license.rst").read_bytes()
    mesa_notice["mesa-26.0.8.patch"] = (inputs / "mesa-26.0.8.patch").read_bytes()
    mesa_notice["mesa-server-env.c"] = (app / "tools/linuxfs/desktop/mesa-server-env.c").read_bytes()
    xwayland_notice = {"COPYING": Path("xwayland-24.1.10/COPYING").read_bytes(),
                      "debian/copyright": Path("debian/copyright").read_bytes(),
                      "xwayland-24.1.10.patch": (inputs / "xwayland-24.1.10.patch").read_bytes()}

    files = {"licenses/mesa-26.0.8-dri3.zip": archive(mesa_notice),
             "licenses/xwayland-panvk.zip": archive(xwayland_notice)}
    lib = Path("installed/usr/lib/aarch64-linux-gnu")
    for name in LIBRARIES:
        files[MESA + name] = stripped(lib / name)
    for name in ("dri/zink_dri.so", "gbm/dri_gbm.so"):
        # Mesa can install a backend under the configured private path.
        paths = [p for p in (lib / name, Path("installed/usr/local/lib/droiddeck-x11-mesa-26.0.8") / name)
                 if p.is_file()]
        if len(paths) != 1:
            raise ValueError(f"Expected one installed Mesa backend for {name}, found {paths}")
        files[MESA + name] = stripped(paths[0])
    files[MESA + "libdroiddeck-server-env.so"] = stripped("libdroiddeck-server-env.so")
    files[XWAYLAND] = stripped("build-xwayland/hw/xwayland/Xwayland")
    bundle = archive(files, executable={XWAYLAND})
    (output / BUNDLE).write_bytes(bundle)
    (output / "SHA256SUMS").write_text(f"{hashlib.sha256(bundle).hexdigest()}  {BUNDLE}\n", encoding="ascii")
    (output / "mali-xwayland.files.txt").write_text("".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())), encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.app, args.output)
