import json
import re
import sys

TAG = re.compile(r"FEX-(\d{4})(?:\.\d+)?")
VERSION = re.compile(r"(\d+)-r(\d+)")
COMMIT = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
RELEASES = "https://github.com/Droid-Deck/DroidDeck-Components/releases/download/"
NOTE = ("FEX built for the Linux runtime from tools/fex of Droid-Deck/DroidDeck %s by build-fex.yml (host thunks, "
        "libraries the runtime lacks bundled). The app reads this file and installs the build only once its "
        "archive matches this sha256 and its programs load; the archive on the fex release is replaced with "
        "each build.")


def release_of(tag):
    match = TAG.fullmatch(tag or "")
    if not match:
        raise ValueError("not a FEX release tag: %r" % tag)
    return match.group(1)


def next_version(current, tag):
    match = VERSION.fullmatch(current or "")
    build = int(match.group(2)) if match else 0
    return "%s-r%d" % (release_of(tag), build + 1)


def reasons(recorded, tag, source):
    release_of(tag)
    found = []
    if recorded.get("fex") != tag:
        found.append("FEX %s -> %s" % (recorded.get("fex") or "unrecorded", tag))
    if recorded.get("source") != source:
        found.append("tools/fex %s -> %s" % ((recorded.get("source") or "unrecorded")[:12], source[:12]))
    return found


def series_of(tag, commit):
    release_of(tag)
    if not COMMIT.fullmatch(commit or ""):
        raise ValueError("not a source commit: %r" % commit)
    return "%s-%s" % (tag[len("FEX-"):], commit[:9])


def windows_name(tag, commit):
    return "DD-FEXCore-%s.wcp" % series_of(tag, commit)


def asset(release, name, sha, size):
    if not SHA256.fullmatch(sha or ""):
        raise ValueError("not a sha256: %r" % sha)
    return {"url": RELEASES + release + "/" + name, "sha256": sha, "size": int(size)}


def record(recorded, version, sha, size, commit, tag, windows=None):
    if not VERSION.fullmatch(version or ""):
        raise ValueError("version must look like 2610-r6: %r" % version)
    release = "fex-" + version
    entry = {
        "version": version,
        "release": release,
        "fex": tag,
        "source": commit,
        "series": series_of(tag, commit),
        "linux": asset(release, "fex.tzst", sha, size),
    }
    if windows:
        name, wsha, wsize = windows
        if name != windows_name(tag, commit):
            raise ValueError("the Windows build %s is not from series %s" % (name, entry["series"]))
        entry["windows"] = dict(file=name, **asset(release, name, wsha, wsize))
    out = dict(recorded)
    out.update({
        "release": "fex",
        "version": version,
        "fex": tag,
        "source": commit,
        "series": entry["series"],
        "url": RELEASES + "fex/fex.tzst",
        "sha256": sha,
        "size": int(size),
        "file_size": int(size),
        "note": NOTE % commit,
    })
    out["builds"] = [entry] + [b for b in recorded.get("builds", []) if b.get("release") != release]
    return out


def main(argv):
    action, path = argv[1], argv[2]
    with open(path, encoding="utf-8") as f:
        recorded = json.load(f)
    if action == "next-version":
        print(next_version(recorded.get("version"), argv[3]))
    elif action == "changed":
        print("; ".join(reasons(recorded, argv[3], argv[4])))
    elif action == "series":
        print(series_of(argv[3], argv[4]))
    elif action == "record":
        version, sha, size, commit, tag = argv[3:8]
        windows = tuple(argv[8:11]) if len(argv) >= 11 else None
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(record(recorded, version, sha, size, commit, tag, windows), indent=2, ensure_ascii=False) + "\n")
    else:
        raise SystemExit("usage: plan.py next-version FEX_JSON TAG | changed FEX_JSON TAG COMMIT | series FEX_JSON TAG COMMIT"
                         " | record FEX_JSON VERSION SHA256 SIZE COMMIT TAG [WCP SHA256 SIZE]")


if __name__ == "__main__":
    main(sys.argv)
