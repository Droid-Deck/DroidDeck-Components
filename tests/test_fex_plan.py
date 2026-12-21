import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools/fex/plan.py"
PLAN = runpy.run_path(str(SCRIPT))


class FexPlanTest(unittest.TestCase):
    def test_the_build_number_grows_across_releases(self):
        self.assertEqual("2610-r7", PLAN["next_version"]("2610-r6", "FEX-2610"))
        self.assertEqual("2611-r7", PLAN["next_version"]("2610-r6", "FEX-2611"))

    def test_a_point_release_keeps_the_release_version(self):
        self.assertEqual("2611-r11", PLAN["next_version"]("2611-r10", "FEX-2611.1"))
        recorded = {"version": "2611-r10", "fex": "FEX-2611", "source": "a" * 40}
        self.assertEqual(["FEX FEX-2611 -> FEX-2611.1"], PLAN["reasons"](recorded, "FEX-2611.1", "a" * 40))
        with self.assertRaises(ValueError):
            PLAN["next_version"]("2611-r10", "FEX-2611.")

    def test_a_first_build_is_r1(self):
        self.assertEqual("2610-r1", PLAN["next_version"](None, "FEX-2610"))

    def test_only_release_tags_are_built(self):
        with self.assertRaises(ValueError):
            PLAN["next_version"]("2610-r6", "main")

    def test_a_new_release_or_source_commit_asks_for_a_build(self):
        recorded = {"version": "2610-r7", "fex": "FEX-2610", "source": "a" * 40}
        self.assertEqual([], PLAN["reasons"](recorded, "FEX-2610", "a" * 40))
        self.assertEqual(["FEX FEX-2610 -> FEX-2611"], PLAN["reasons"](recorded, "FEX-2611", "a" * 40))
        self.assertEqual(["tools/fex aaaaaaaaaaaa -> bbbbbbbbbbbb"], PLAN["reasons"](recorded, "FEX-2610", "b" * 40))

    def test_a_build_from_before_the_record_is_rebuilt(self):
        self.assertEqual(2, len(PLAN["reasons"]({"version": "2610-r6"}, "FEX-2610", "c" * 40)))

    def test_the_series_joins_the_fex_release_and_the_source_commit(self):
        self.assertEqual("2612.1-675335337", PLAN["series_of"]("FEX-2612.1", "675335337d04edf5a1bb751ca3b518e42d122f70"))
        self.assertEqual("DD-FEXCore-2612-abcdefabc.wcp", PLAN["windows_name"]("FEX-2612", "abcdefabc" + "0" * 31))
        with self.assertRaises(ValueError):
            PLAN["series_of"]("FEX-2612.1", "6753353")

    def test_a_build_keeps_the_old_pointer_and_lists_every_build_newest_first(self):
        old = {
            "release": "fex",
            "version": "2612-r22",
            "url": PLAN["RELEASES"] + "fex/fex.tzst",
            "sha256": "d" * 64,
            "size": 9,
            "builds": [{"release": "fex-2612-r22", "version": "2612-r22",
                        "linux": {"url": PLAN["RELEASES"] + "fex-2612-r22/fex.tzst",
                                  "sha256": "d" * 64, "size": 9}}],
            "extra": "preserve",
        }
        commit = "e" * 40
        first = PLAN["record"](old, "2612-r23", "a" * 64, 10, commit, "FEX-2612.1", ("DD-FEXCore-2612.1-eeeeeeeee.wcp", "b" * 64, 20))
        for key in old:
            self.assertIn(key, first)
        self.assertEqual("fex", first["release"])
        self.assertEqual("2612-r23", first["version"])
        self.assertEqual(PLAN["RELEASES"] + "fex/fex.tzst", first["url"])
        self.assertEqual("a" * 64, first["sha256"])
        self.assertEqual(10, first["size"])
        self.assertEqual("2612.1-eeeeeeeee", first["series"])
        build = first["builds"][0]
        self.assertEqual("fex-2612-r23", build["release"])
        self.assertEqual("2612.1-eeeeeeeee", build["series"])
        self.assertEqual(commit, build["source"])
        self.assertEqual(PLAN["RELEASES"] + "fex-2612-r23/fex.tzst", build["linux"]["url"])
        self.assertEqual("DD-FEXCore-2612.1-eeeeeeeee.wcp", build["windows"]["file"])
        self.assertEqual(PLAN["RELEASES"] + "fex-2612-r23/DD-FEXCore-2612.1-eeeeeeeee.wcp", build["windows"]["url"])
        self.assertEqual(20, build["windows"]["size"])
        second = PLAN["record"](first, "2612-r24", "c" * 64, 11, "f" * 40, "FEX-2612.1")
        self.assertEqual(["fex-2612-r24", "fex-2612-r23", "fex-2612-r22"], [b["release"] for b in second["builds"]])
        self.assertEqual(old["builds"][0], second["builds"][-1])
        self.assertEqual("preserve", second["extra"])
        self.assertNotIn("windows", second["builds"][0])
        again = PLAN["record"](second, "2612-r24", "c" * 64, 11, "f" * 40, "FEX-2612.1")
        self.assertEqual(second["builds"], again["builds"])

    def test_a_windows_build_of_another_series_is_refused(self):
        with self.assertRaises(ValueError):
            PLAN["record"]({}, "2612-r23", "a" * 64, 1, "e" * 40, "FEX-2612.1", ("DD-FEXCore-2612.1-ddddddddd.wcp", "b" * 64, 2))
        with self.assertRaises(ValueError):
            PLAN["record"]({}, "latest", "a" * 64, 1, "e" * 40, "FEX-2612.1")

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fex.json"
            path.write_text(json.dumps({"version": "2610-r6", "fex": "FEX-2610", "source": "d" * 40}))
            self.assertEqual("2610-r7", subprocess.run([sys.executable, str(SCRIPT), "next-version", str(path), "FEX-2610"],
                                                       capture_output=True, text=True, check=True).stdout.strip())
            subprocess.run([sys.executable, str(SCRIPT), "record", str(path), "2610-r7", "a" * 64, "5", "d" * 40, "FEX-2610",
                            "DD-FEXCore-2610-ddddddddd.wcp", "b" * 64, "6"], check=True)
            recorded = json.loads(path.read_text())
            self.assertEqual("2610-r7", recorded["version"])
            self.assertEqual("DD-FEXCore-2610-ddddddddd.wcp", recorded["builds"][0]["windows"]["file"])
            self.assertEqual("", subprocess.run([sys.executable, str(SCRIPT), "changed", str(path), "FEX-2610", "d" * 40],
                                                capture_output=True, text=True, check=True).stdout.strip())
            subprocess.run([sys.executable, str(SCRIPT), "record", str(path), "2610-r7", "a" * 64, "5", "d" * 40, "FEX-2610",
                            "DD-FEXCore-2610-ddddddddd.wcp", "b" * 64, "6"], check=True)
            recorded = json.loads(path.read_text())
            self.assertEqual("2610-r7", recorded["version"])
            self.assertEqual("DD-FEXCore-2610-ddddddddd.wcp", recorded["builds"][0]["windows"]["file"])


if __name__ == "__main__":
    unittest.main()
