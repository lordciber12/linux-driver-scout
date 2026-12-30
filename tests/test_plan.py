import contextlib
import io
import unittest
from unittest import mock

from driver_scout import cli, plan, recommend, safe_exec
from tests import helpers


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.root, cleanup = helpers.materialize_system()
        self.addCleanup(cleanup)

    def plan(self, device, family, *extra):
        return run(["plan", device, "--root", self.root, "--family", family,
                    "--dmesg", helpers.DMESG] + list(extra))

    def test_install_command_per_family(self):
        expect = {
            "debian": "apt install nvidia-driver firmware-misc-nonfree",
            "arch": "pacman -S nvidia",
        }
        for fam, command in expect.items():
            code, out, _ = self.plan("0000:01:00.0", fam)
            self.assertEqual(code, 0)
            self.assertIn("    " + command, out)
        code, out, _ = self.plan("0000:01:00.0", "ubuntu")
        self.assertIn("    ubuntu-drivers install", out)
        code, out, _ = self.plan("0000:03:00.0", "ubuntu")
        self.assertIn("    apt install bcmwl-kernel-source", out)
        code, out, _ = self.plan("0000:00:14.3", "fedora")
        self.assertIn("    dnf install linux-firmware", out)
        code, out, _ = self.plan("0000:00:14.3", "opensuse")
        self.assertIn("    zypper install kernel-firmware", out)

    def test_required_sections(self):
        _, out, _ = self.plan("14e4:43a0", "debian")
        for needle in ("REVERT", "WHY / EVIDENCE", "RISKS", "CONSENT CHECKLIST",
                       "Secure Boot / MOK", "DKMS", "Reboot", "apt remove broadcom-sta-dkms",
                       "modprobe -r wl", "uname -r > ", "dpkg-query -W >",
                       "I run this myself, on my machine, as root, and I can revert.",
                       "recommendation, not a guarantee", "no driver bound"):
            self.assertIn(needle, out)
        self.assertIn("https://wiki.debian.org/wl", out)
        self.assertNotIn("sudo", out)
        self.assertNotIn("pkexec", out)

    def test_revert_for_each_family(self):
        expect = {"debian": "apt remove nvidia-driver", "fedora": None,
                  "arch": "pacman -R nvidia", "opensuse": None}
        for fam, needle in expect.items():
            _, out, _ = self.plan("0000:01:00.0", fam)
            self.assertIn("REVERT", out)
            if needle:
                self.assertIn(needle, out)
                self.assertIn("modprobe -r nvidia", out)

    def test_no_official_package_offers_no_command(self):
        for fam, dev in (("fedora", "0000:01:00.0"), ("opensuse", "0000:01:00.0"),
                         ("arch", "0000:03:00.0"), ("fedora", "0000:03:00.0")):
            code, out, _ = self.plan(dev, fam)
            self.assertEqual(code, 0)
            self.assertIn("no official", out)
            self.assertIn("no command is offered", out)
            self.assertNotIn("COMMAND (run as root", out)
            self.assertNotIn("install ", out.replace("Driver Scout does not suggest", ""))
            self.assertIn("REVERT", out)

    def test_no_package_family_does_not_show_another_distros_page(self):
        _, out, _ = self.plan("0000:03:00.0", "fedora")
        self.assertNotIn("wiki.debian.org", out)
        self.assertNotIn("Source (", out)

    def test_fedora_nvidia_points_to_nvidia(self):
        _, out, _ = self.plan("0000:01:00.0", "fedora")
        self.assertIn("no official Fedora package known", out)
        self.assertIn("https://www.nvidia.com/", out)
        self.assertNotIn("rpmfusion", out.lower())

    def test_system_entry_plan(self):
        code, out, _ = self.plan("fwupd-lvfs", "arch")
        self.assertEqual(code, 0)
        self.assertIn("pacman -S fwupd", out)
        self.assertIn("fwupdmgr get-updates", out)

    def test_unknown_target_is_error(self):
        code, _, err = self.plan("ffff:ffff", "debian")
        self.assertEqual(code, 2)
        self.assertIn("error", err)

    def test_device_without_recommendation(self):
        code, out, _ = self.plan("10ec:8168", "debian")
        self.assertEqual(code, 0)
        self.assertIn("No recommendation", out)
        self.assertNotIn("apt install", out)

    def test_redaction_in_plan(self):
        _, out, _ = self.plan("0000:00:14.3", "debian")
        self.assertNotIn("synthbox", out)
        self.assertNotIn("aa:bb:cc:dd:ee:ff", out)

    def test_plan_never_executes(self):
        with mock.patch.object(safe_exec.subprocess, "run") as fake, \
                mock.patch.object(safe_exec.subprocess, "Popen") as popen:
            for fam in recommend.FAMILIES:
                self.plan("0000:01:00.0", fam)
                self.plan("0000:03:00.0", fam)
            fake.assert_not_called()
            popen.assert_not_called()
        self.assertIn("never runs these commands", plan.PLAN_HEADER)

    def test_lookup_flag_runs_only_read_only_lookups(self):
        seen = []

        def fake_run(argv, timeout=15.0):
            seen.append(list(argv))
            return safe_exec.Result(argv, None, "", "", found=False)

        with mock.patch.object(safe_exec, "run", fake_run):
            code, _, _ = self.plan("0000:01:00.0", "debian", "--lookup")
        self.assertEqual(code, 0)
        self.assertTrue(seen)
        for argv in seen:
            safe_exec.validate(argv)
            self.assertEqual(argv[0], "apt-cache")


if __name__ == "__main__":
    unittest.main()
