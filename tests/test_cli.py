import contextlib
import io
import json
import unittest

from driver_scout import cli
from tests import helpers


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self.root, cleanup = helpers.materialize_system()
        self.addCleanup(cleanup)

    def test_table_exit_zero(self):
        code, out, _ = run(["scan", "--root", self.root])
        self.assertEqual(code, 0)
        self.assertIn("STATUS", out)
        self.assertIn("CERTAINTY", out)
        self.assertIn("iwlwifi", out)
        self.assertIn("module_available_not_loaded", out)
        self.assertIn("Synthetic Linux 1", out)

    def test_json_output(self):
        code, out, _ = run(["scan", "--json", "--root", self.root])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(len(data["findings"]), 5)

    def test_serial_redacted_by_default(self):
        _, out, _ = run(["scan", "--json", "--root", self.root])
        self.assertNotIn("SYN123456", out)
        self.assertIn("[redacted]", out)
        _, out, _ = run(["scan", "--json", "--include-serials", "--root", self.root])
        self.assertIn("SYN123456", out)

    def test_mac_and_hostname_redacted(self):
        for flags in ([], ["--json"]):
            _, out, _ = run(["scan", "--root", self.root, "--dmesg", helpers.DMESG] + flags)
            self.assertNotIn("aa:bb:cc:dd:ee:ff", out)
        text = "link aa:bb:cc:dd:ee:ff on synthbox"
        self.assertEqual(cli.redact_text(text, "synthbox"),
                         "link xx:xx:xx:xx:xx:xx on <hostname>")

    def test_hostname_redacted_in_evidence(self):
        code, out, _ = run(["scan", "--json", "--root", self.root,
                            "--dmesg", helpers.DMESG])
        self.assertEqual(code, 0)
        self.assertIn("firmware_missing", out)
        self.assertNotIn("synthbox", out)

    def test_bad_root_nonzero(self):
        code, _, err = run(["scan", "--root", self.root + "/missing"])
        self.assertEqual(code, 2)
        self.assertIn("error", err)

    def test_recommendations_section_is_separate(self):
        code, out, _ = run(["scan", "--root", self.root, "--dmesg", helpers.DMESG,
                            "--family", "debian"])
        head, _, tail = out.partition("RECOMMENDATIONS")
        self.assertIn("recommendation, not a guarantee", tail)
        self.assertIn("firmware-iwlwifi", tail)
        self.assertNotIn("firmware-iwlwifi", head)
        self.assertIn("Nothing is executed", tail)

    def test_unrecognised_distro_suggests_no_packages(self):
        _, out, _ = run(["scan", "--root", self.root])
        self.assertIn("not recognised", out)
        self.assertNotIn("official Debian", out)

    def test_lookup_runs_only_through_safe_exec(self):
        from unittest import mock
        from driver_scout import safe_exec
        seen = []

        def fake_run(argv, timeout=15.0):
            safe_exec.validate(argv)
            seen.append(argv)
            return safe_exec.Result(argv, 1, "", "")

        with mock.patch.object(safe_exec, "run", fake_run):
            code, out, _ = run(["scan", "--json", "--root", self.root, "--family", "arch",
                                "--lookup"])
        self.assertEqual(code, 0)
        self.assertTrue(seen)
        self.assertTrue(all(a[:2] == ["pacman", "-Si"] for a in seen))
        self.assertIn("lookups", out)

    def test_empty_root_ok(self):
        import tempfile
        with tempfile.TemporaryDirectory() as empty:
            code, out, _ = run(["scan", "--root", empty])
        self.assertEqual(code, 0)
        self.assertIn("0 device(s)", out)


if __name__ == "__main__":
    unittest.main()
