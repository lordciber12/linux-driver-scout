import contextlib
import io
import os
import re
import tempfile
import unittest
from html.parser import HTMLParser

from driver_scout import cli, recommend
from tests import helpers


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.attrs = []
        self.scripts = []
        self.styles = []
        self._in = None

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        for k, v in attrs:
            self.attrs.append((tag, k, v or ""))
        self._in = tag if tag in ("script", "style") else None

    def handle_endtag(self, tag):
        self._in = None

    def handle_data(self, data):
        if self._in == "script":
            self.scripts.append(data)
        elif self._in == "style":
            self.styles.append(data)


def make_report(root, *extra):
    path = os.path.join(tempfile.mkdtemp(prefix="scout-html-"), "out.html")
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(["scan", "--root", root, "--dmesg", helpers.DMESG, "--html", path] + list(extra))
    with open(path, encoding="utf-8") as handle:
        return code, handle.read(), out.getvalue()


class HtmlTests(unittest.TestCase):
    def setUp(self):
        self.root, cleanup = helpers.materialize_system()
        self.addCleanup(cleanup)
        self.code, self.page, self.stdout = make_report(self.root, "--family", "debian")
        self.parsed = Collector()
        self.parsed.feed(self.page)

    def test_generates_from_fixtures(self):
        self.assertEqual(self.code, 0)
        self.assertTrue(self.page.startswith("<!DOCTYPE html>"))
        self.assertIn("HTML report written", self.stdout)
        for needle in ("Devices", "Bound", "No driver", "Firmware missing", "Recommendations",
                       "Evidence", "Compatibility &amp; origin", "Recommendation (not certain)",
                       "Manual action plan", "recommendation, not a guarantee", "color-scheme:dark",
                       "viewport", "data-filter=\"firmware_missing\"", "0000:03:00.0", "iwlwifi"):
            self.assertIn(needle, self.page)
        self.assertEqual(self.page.count('<tr class="row"'), 5)

    def test_no_external_resources(self):
        for tag in ("link", "img", "iframe", "object", "embed", "video", "audio", "source", "form"):
            self.assertNotIn(tag, self.parsed.tags)
        self.assertNotIn("base", self.parsed.tags)
        for tag, key, value in self.parsed.attrs:
            self.assertNotEqual(key, "src", (tag, value))
            self.assertFalse(key.startswith("on"), (tag, key))
            if key in ("href", "action", "data", "poster", "srcset"):
                self.assertEqual((tag, key), ("a", "href"))
        for script in self.parsed.scripts + self.parsed.styles:
            for bad in ("http:", "https:", "@import", "url(", "fetch(", "XMLHttpRequest",
                        "WebSocket", "sendBeacon", "import("):
                self.assertNotIn(bad, script)
        self.assertNotIn("//cdn", self.page)

    def test_links_are_only_documented_https_sources(self):
        known = set()
        for entry in recommend.load_entries():
            known.add(entry["source_url"])
            known.update(s["url"] for s in entry.get("sources", {}).values())
        hrefs = [v for t, k, v in self.parsed.attrs if k == "href"]
        self.assertTrue(hrefs)
        for href in hrefs:
            self.assertIn(href, known)
            self.assertTrue(recommend.host_allowed(href))
        rels = [v for t, k, v in self.parsed.attrs if (t, k) == ("a", "rel")]
        self.assertEqual(len(rels), len(hrefs))
        for rel in rels:
            self.assertIn("noopener", rel)
        # plain text outside anchors never carries an http(s) scheme except inside the plan text
        stripped = re.sub(r"<a [^>]*>.*?</a>", "", self.page)
        stripped = re.sub(r"<pre>.*?</pre>", "", stripped, flags=re.S)
        self.assertNotIn("http://", stripped)

    def test_redaction_by_default(self):
        self.assertNotIn("SYN123456", self.page)
        self.assertIn("[redacted]", self.page)
        self.assertNotIn("synthbox", self.page)
        self.assertNotIn("aa:bb:cc:dd:ee:ff", self.page)
        _, page, _ = make_report(self.root, "--include-serials")
        self.assertIn("SYN123456", page)

    def test_recommendation_block_is_separate_and_labelled(self):
        self.assertIn('class="panel recblock"', self.page)
        self.assertIn("b-rec", self.page)
        for block in re.findall(r'<div class="panel recblock">.*?</div>', self.page, flags=re.S):
            self.assertNotIn("b-ok", block)
            self.assertIn("recommendation, not a guarantee", block)

    def test_escaping(self):
        from driver_scout.model import Device, Finding
        from driver_scout.report_html import render_report
        item = Finding(Device("usb", "1-9", "1", "2", name="<script>alert(1)</script>"),
                       "unknown", "inferred").to_dict()
        page = render_report({"distro": "<b>x</b>", "kernel": "1"}, [item], [[]], [""], [], "", None)
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<b>x</b>", page)

    def test_empty_root(self):
        with tempfile.TemporaryDirectory() as empty:
            code, page, _ = make_report(empty)
        self.assertEqual(code, 0)
        self.assertIn("No driver", page)

    def test_unwritable_path_is_error(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["scan", "--root", self.root, "--html", "/nonexistent-dir/x.html"])
        self.assertEqual(code, 2)
        self.assertIn("error", err.getvalue())


if __name__ == "__main__":
    unittest.main()
