"""Check the product shipped to the Ubuntu guest and its corresponding sources."""
import io
from pathlib import Path
import stat
import sys
from zipfile import ZipFile


def verify(bundle, app):
    mesa = "linuxfs/usr/local/lib/droiddeck-x11-mesa-26.0.8/"
    server = "linuxfs/usr/local/libexec/droiddeck-panvk-x11/Xwayland"
    binaries = {mesa + name for name in ("libEGL_mesa.so.0", "libGLX_mesa.so.0", "libgbm.so.1",
                "libgallium-26.0.8.so", "dri/zink_dri.so", "gbm/dri_gbm.so", "libdroiddeck-server-env.so")}
    binaries.add(server)
    notices = {"licenses/mesa-26.0.8-dri3.zip": {"docs/license.rst", "licenses/MIT", "mesa-26.0.8.patch", "mesa-server-env.c"},
               "licenses/xwayland-panvk.zip": {"COPYING", "debian/copyright", "xwayland-24.1.10.patch"}}
    with ZipFile(bundle) as archive:
        if sorted(archive.namelist()) != sorted(binaries | notices.keys()):
            raise ValueError("Unexpected APK asset layout")
        for name in binaries:
            mode = archive.getinfo(name).external_attr >> 16
            data = archive.read(name)
            if not stat.S_ISREG(mode) or data[:6] != b"\x7fELF\x02\x01" or data[18:20] != b"\xb7\0":
                raise ValueError(f"Expected an AArch64 ELF: {name}")
            if name == server and not mode & 0o111:
                raise ValueError("Xwayland must be executable")
        for name, expected in notices.items():
            with ZipFile(io.BytesIO(archive.read(name))) as notice:
                if not expected.issubset(notice.namelist()) or notice.testzip():
                    raise ValueError(f"Missing or invalid license material in {name}")
                for source in expected:
                    if source.endswith(".patch"):
                        path = app / "tools/mali-xwayland" / source
                    elif source == "mesa-server-env.c":
                        path = app / "tools/linuxfs/desktop" / source
                    else:
                        continue
                    if notice.read(source) != path.read_bytes():
                        raise ValueError(f"The archived source differs from the build input: {source}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
