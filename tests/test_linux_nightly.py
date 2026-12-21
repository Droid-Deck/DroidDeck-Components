import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "linux-nightly"

spec = importlib.util.spec_from_file_location("publish", TOOLS / "publish.py")
publish = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publish)

DXVK_OLD = "a" * 40
DXVK_NEW = "b" * 40
FEX = "c" * 40
NOW = "2026-10-21T20:00:00Z"
RUN = "https://github.com/Droid-Deck/DroidDeck-Components/actions/runs/1"


def built(pid, comp, file, version, commit, distance=21):
    return {"id": pid, "comp": comp, "status": "built", "file": file, "version": version, "commit": commit,
            "tag": "v3.1.1", "distance": distance, "subject": "a | b", "built_at": NOW, "sha256": "0" * 64}


class MergeTest(unittest.TestCase):
    def test_built_package_replaces_entry_and_component_commit_moves(self):
        state = {"components": {"dxvk": {"commit": DXVK_OLD}},
                 "packages": {"dxvk": built("dxvk", "dxvk", "DD-dxvk-3.1.1+20-nightly.wcp", "DD-3.1.1+20-nightly", DXVK_OLD, 20)}}
        metas = {"dxvk": built("dxvk", "dxvk", "DD-dxvk-3.1.1+21-nightly.wcp", "DD-3.1.1+21-nightly", DXVK_NEW)}
        ran = publish.merge(state, {"dxvk": DXVK_NEW}, metas, NOW, RUN)
        self.assertEqual(ran, [("dxvk", DXVK_OLD, DXVK_NEW)])
        self.assertEqual(state["packages"]["dxvk"]["file"], "DD-dxvk-3.1.1+21-nightly.wcp")
        self.assertEqual(state["components"]["dxvk"]["commit"], DXVK_NEW)

    def test_patch_series_tree_is_recorded_with_the_component(self):
        state = {}
        publish.merge(state, {"dxvk": DXVK_NEW, "fex": FEX}, {}, NOW, RUN, {"dxvk": "d" * 40})
        self.assertEqual(state["components"]["dxvk"]["series"], "d" * 40)
        self.assertNotIn("series", state["components"]["fex"])

    def test_gplasync_kept_keeps_previous_file_with_note(self):
        prev = built("dxvk-gplasync", "dxvk", "DD-dxvk-gplasync-3.1.1+20-nightly.wcp", "DD-3.1.1+20-gplasync-nightly", DXVK_OLD, 20)
        state = {"packages": {"dxvk-gplasync": prev}}
        metas = {"dxvk-gplasync": {"id": "dxvk-gplasync", "comp": "dxvk", "status": "kept",
                                   "reason": "the gplasync patch does not apply to this DXVK commit"}}
        publish.merge(state, {"dxvk": DXVK_NEW}, metas, NOW, RUN)
        p = state["packages"]["dxvk-gplasync"]
        self.assertEqual(p["file"], prev["file"])
        self.assertIn("does not apply", p["note"])
        self.assertIn("previous build", p["note"])
        # The component still counts as checked at the new commit, so the watcher does not retry it hourly.
        self.assertEqual(state["components"]["dxvk"]["commit"], DXVK_NEW)

    def test_failed_job_without_previous_build_leaves_only_a_note(self):
        state = {}
        publish.merge(state, {"fex": FEX}, {}, NOW, RUN)
        self.assertNotIn("file", state["packages"]["fex"])
        self.assertIn("the build failed", state["packages"]["fex"]["note"])

    def test_untouched_components_are_left_alone(self):
        vk = built("vkd3d-proton", "vkd3d", "DD-vkd3d-proton-3.0.1+5-nightly.wcp", "DD-3.0.1+5-nightly", "d" * 40, 5)
        state = {"components": {"vkd3d": {"commit": "d" * 40}}, "packages": {"vkd3d-proton": vk}}
        publish.merge(state, {"fex": FEX}, {"fex": built("fex", "fex", "DD-FEXCore-2610+54-nightly.wcp", "DD-2610+54-nightly", FEX)}, NOW, RUN)
        self.assertEqual(state["packages"]["vkd3d-proton"], vk)
        self.assertEqual(state["components"]["vkd3d"]["commit"], "d" * 40)


class NotesTest(unittest.TestCase):
    def test_notes_list_packages_with_commit_links_and_escape_pipes(self):
        state = {}
        metas = {"dxvk": built("dxvk", "dxvk", "DD-dxvk-3.1.1+21-nightly.wcp", "DD-3.1.1+21-nightly", DXVK_NEW),
                 "dxvk-arm64ec": built("dxvk-arm64ec", "dxvk", "DD-dxvk-arm64ec-3.1.1-nightly.wcp", "DD-3.1.1-arm64ec-nightly", DXVK_NEW, 0)}
        ran = publish.merge(state, {"dxvk": DXVK_NEW}, metas, NOW, RUN)
        text = publish.notes(state, ran)
        self.assertIn(f"https://github.com/doitsujin/dxvk/commit/{DXVK_NEW}", text)
        self.assertIn("`DD-dxvk-3.1.1+21-nightly.wcp`", text)
        self.assertIn("21 commits past v3.1.1", text)
        self.assertIn("a \\| b", text)
        self.assertIn("**DXVK gplasync:** Not updated", text)


class VersionTest(unittest.TestCase):
    def git(self, d, *args):
        subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       check=True, capture_output=True)

    def test_on_tag_is_plain_and_past_tag_counts_commits(self):
        with tempfile.TemporaryDirectory() as d:
            self.git(d, "init", "-q")
            self.git(d, "commit", "-q", "--allow-empty", "-m", "one")
            self.git(d, "tag", "-a", "v3.1.1", "-m", "v3.1.1")
            out = subprocess.run(["bash", str(TOOLS / "version.sh"), d, "v[0-9]*", "v"],
                                 check=True, capture_output=True, text=True).stdout.split()
            self.assertEqual(out, ["v3.1.1", "0", "3.1.1"])
            for n in range(3):
                self.git(d, "commit", "-q", "--allow-empty", "-m", f"c{n}")
            out = subprocess.run(["bash", str(TOOLS / "version.sh"), d, "v[0-9]*", "v"],
                                 check=True, capture_output=True, text=True).stdout.split()
            self.assertEqual(out, ["v3.1.1", "3", "3.1.1+3"])


class SeriesTest(unittest.TestCase):
    def run_series(self, comp, packages):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "bin").mkdir()
            git = d / "bin/git"
            git.write_text('#!/bin/sh\ncase "$*" in\n'
                           '  *ls-remote*"^{}") echo "%s\trefs/tags/v3.2.1^{}" ;;\n'
                           '  *rev-parse*) echo %s ;;\nesac\n' % (DXVK_NEW, "e" * 40))
            git.chmod(0o755)
            release = d / "dd/tools/dxvk/patches/release"
            release.parent.mkdir(parents=True)
            release.write_text("v3.2.1\n")
            (d / "state.json").write_text(json.dumps({"packages": packages}))
            out = subprocess.run(["bash", str(TOOLS / "series.sh"), comp, str(d / "dd"), str(d / "state.json")],
                                 env={"PATH": f"{d / 'bin'}:/usr/bin:/bin"}, text=True, capture_output=True, check=True)
            return out.stdout.split()

    def test_series_reports_the_pinned_tag_commit_tree_and_next_build(self):
        packages = {"dxvk": {"version": "DD-3.2.1+8-nightly"}, "dxvk-arm64ec": {"version": "DD-3.2.1+7-arm64ec-nightly"},
                    "vkd3d-proton": {"version": "DD-3.2+5-nightly"}, "fex": {"version": "DD-2612+51-nightly"}}
        self.assertEqual(self.run_series("dxvk", packages), ["v3.2.1", DXVK_NEW, "e" * 40, "9"])

    def test_a_new_release_starts_its_builds_at_one(self):
        self.assertEqual(self.run_series("dxvk", {"dxvk": {"version": "DD-3.2.0+14-nightly"}})[3], "1")


class FetchStateTest(unittest.TestCase):
    def fetch(self, gh_body):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "bin").mkdir()
            gh = d / "bin/gh"
            gh.write_text("#!/bin/sh\n" + gh_body)
            gh.chmod(0o755)
            out = d / "state.json"
            run = subprocess.run(["bash", str(TOOLS / "fetch-state.sh"), "o/r", str(out)],
                                 env={"PATH": f"{d / 'bin'}:/usr/bin:/bin"}, text=True, capture_output=True)
            return run.returncode, out.read_text() if out.exists() else None

    def test_a_missing_release_or_asset_starts_from_empty_state(self):
        for message in ("release not found", "no assets match the file pattern"):
            self.assertEqual(self.fetch(f'echo "{message}" >&2\nexit 1\n'), (0, "{}\n"))

    def test_any_other_download_failure_stops_the_run(self):
        code, state = self.fetch('echo "HTTP 502: Bad Gateway" >&2\nexit 1\n')
        self.assertNotEqual(code, 0)
        self.assertIsNone(state)

    def test_the_published_state_is_kept(self):
        body = 'while [ "$1" != "-O" ]; do shift; done\necho \'{"components":{}}\' > "$2"\n'
        self.assertEqual(self.fetch(body), (0, '{"components":{}}\n'))


class WorkflowTest(unittest.TestCase):
    def test_only_main_publishes_and_watcher_avoids_the_top_of_the_hour(self):
        build = yaml.safe_load((ROOT / ".github/workflows/linux-nightly.yml").read_text())
        step = build["jobs"]["publish"]["steps"][-1]
        self.assertIn("github.ref == 'refs/heads/main'", step["env"]["PUBLISH"])
        watch = yaml.safe_load((ROOT / ".github/workflows/watch-linux-nightly.yml").read_text())
        cron = watch[True]["schedule"][0]["cron"]
        self.assertNotEqual(cron.split()[0], "0")

    def test_every_dxvk_patch_comes_from_the_droiddeck_series(self):
        text = (ROOT / ".github/workflows/linux-nightly.yml").read_text()
        self.assertNotIn("githubusercontent.com/The412Banner/Nightlies", text)
        self.assertIn("dd/tools/dxvk/patches/gplasync", text)


if __name__ == "__main__":
    unittest.main()
