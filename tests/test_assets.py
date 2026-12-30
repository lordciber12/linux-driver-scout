import os
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG_NS = "{http://www.w3.org/2000/svg}"


def svg_files():
    found = []
    for folder in ("assets", os.path.join("docs", "images")):
        path = os.path.join(ROOT, folder)
        if os.path.isdir(path):
            found += [os.path.join(path, n) for n in sorted(os.listdir(path)) if n.endswith(".svg")]
    return found


class AssetTests(unittest.TestCase):
    def test_required_svgs_exist(self):
        for name in ("logo.svg", "banner.svg", "social-preview.svg"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "assets", name)), name)

    def test_svgs_are_well_formed_and_safe(self):
        for path in svg_files():
            tree = ET.parse(path)
            self.assertEqual(tree.getroot().tag, SVG_NS + "svg", path)
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            self.assertNotIn("<script", text, path)
            self.assertNotIn("http://", text.replace("http://www.w3.org/2000/svg", ""), path)
            self.assertNotIn("https://", text, path)

    def test_social_preview_size(self):
        root = ET.parse(os.path.join(ROOT, "assets", "social-preview.svg")).getroot()
        self.assertEqual((root.get("width"), root.get("height")), ("1280", "640"))

    def test_mockups_are_labelled(self):
        for path in svg_files():
            if os.path.basename(path).startswith("mockup"):
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
                self.assertIn("illustrative mockup, not a real screenshot", text)
                self.assertIn("mockup ilustrativo, no captura real", text)


class ZipappTests(unittest.TestCase):
    def test_build_and_selftest(self):
        out = os.path.join(tempfile.mkdtemp(prefix="scout-pyz-"), "driver-scout.pyz")
        build = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_zipapp.py"),
                                "-o", out], capture_output=True, text=True)
        self.assertEqual(build.returncode, 0, build.stderr)
        run = subprocess.run([sys.executable, out, "selftest"], capture_output=True, text=True,
                             cwd=tempfile.gettempdir())
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("selftest ok", run.stdout)

    def test_gitignore_has_dist(self):
        with open(os.path.join(ROOT, ".gitignore")) as handle:
            self.assertIn("dist/", handle.read().split())


class SelftestCliTests(unittest.TestCase):
    def test_selftest_in_process(self):
        from driver_scout import cli, safe_exec
        self.assertEqual(cli.main(["selftest"]), 0)
        self.assertEqual(safe_exec.self_check(), [])


class RepoTextTests(unittest.TestCase):
    def _texts(self):
        for name in ("README.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md"):
            path = os.path.join(ROOT, name)
            if os.path.isfile(path):
                with open(path, encoding="utf-8") as handle:
                    yield name, handle.read()
        pkg = os.path.join(ROOT, "driver_scout")
        for name in os.listdir(pkg):
            if name.endswith(".py"):
                with open(os.path.join(pkg, name), encoding="utf-8") as handle:
                    yield name, handle.read()

    def test_no_placeholders_or_funding_text(self):
        banned = re.compile(r"\b(TODO|TBD|FIXME)\b|donat|sponsor|paypal|patreon|buy me a coffee",
                            re.IGNORECASE)
        for name, text in self._texts():
            self.assertIsNone(banned.search(text), name)

    def test_readme_download_links(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
            readme = handle.read()
        self.assertIn("https://github.com/lordciber12/linux-driver-scout/archive/refs/heads/main.zip",
                      readme)
        self.assertIn("git clone https://github.com/lordciber12/linux-driver-scout.git", readme)
        self.assertNotIn("releases/latest", readme)
        self.assertNotRegex(readme, r"\b[0-9a-f]{64}\b")


if __name__ == "__main__":
    unittest.main()
