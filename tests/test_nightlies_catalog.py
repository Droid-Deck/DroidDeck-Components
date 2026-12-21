import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAGS = {"Dxvk-Linux", "Dxvk-arm64ec-Linux", "Dxvk-gplasync-Linux", "Vkd3d-proton-Linux", "FexCore-Linux", "FEXCore-2611.1"}


class NightliesCatalogTest(unittest.TestCase):
    def test_every_package_is_pinned_and_each_release_verifies(self):
        packages = json.loads((ROOT / "nightlies.json").read_text())["packages"]
        prefix = "https://github.com/The412Banner/Nightlies/releases/download/"
        seen = set()
        for p in packages:
            self.assertTrue(p["url"].startswith(prefix), p["url"])
            self.assertRegex(p["sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(p["size"], 0)
            seen.add(p["url"][len(prefix):].split("/")[0])
        self.assertEqual(seen, TAGS)
        for tag in TAGS:
            out = subprocess.run(["python3", str(ROOT / "tools/mirror/expectations.py"), tag, str(ROOT / "nightlies.json")],
                                 check=True, capture_output=True, text=True).stdout
            expect = json.loads(out)
            self.assertEqual(len(expect), sum(1 for p in packages if f"/download/{tag}/" in p["url"]))
            self.assertTrue(all(c and "sha256" in c[0] for c in expect.values()))


if __name__ == "__main__":
    unittest.main()
