import unittest
from unittest import mock

from driver_scout import safe_exec


class SafeExecTests(unittest.TestCase):
    def test_runs_allowed_read_only_command(self):
        result = safe_exec.run(["uname", "-s"])
        self.assertTrue(result.ok)
        self.assertEqual(result.stdout.strip(), "Linux")

    def test_non_listed_command_raises(self):
        for argv in (["ls"], ["cat", "/etc/passwd"], ["rm", "-rf", "x"], ["sh", "-c", "id"],
                     ["bash"], ["python3", "-c", "1"], ["/bin/uname", "-r"], ["./uname", "-r"]):
            with self.assertRaises(safe_exec.SafeExecError, msg=str(argv)):
                safe_exec.run(argv)

    def test_escalation_tools_raise(self):
        for tool in ("sudo", "pkexec", "doas", "su", "run0"):
            with self.assertRaises(safe_exec.SafeExecError):
                safe_exec.run([tool, "uname", "-r"])

    def test_bad_arguments_raise(self):
        bad = [
            ["uname"], ["uname", "-a", "-r"], ["uname", "--help"],
            ["apt-cache", "policy"], ["apt-cache", "policy", "-oDir=/x"],
            ["apt-cache", "policy", "a;b"], ["apt-cache", "policy", "a b"],
            ["apt-cache", "policy", "$(id)"], ["apt-cache", "policy", "a\nb"],
            ["apt-cache", "policy", "a", "b"], ["apt-cache", "install", "x"],
            ["dnf", "info", "x"], ["dnf", "install", "x"], ["dnf", "--cacheonly", "install", "x"],
            ["pacman", "-S", "x"], ["pacman", "-Syu"], ["pacman", "-Si"], ["pacman", "-R", "x"],
            ["zypper", "install", "x"], ["zypper", "info", "x"],
            ["fwupdmgr", "update"], ["fwupdmgr", "install", "f.cab"], ["fwupdmgr", "refresh"],
            ["ubuntu-drivers", "install"], ["ubuntu-drivers", "autoinstall"],
            ["journalctl", "-k", "--vacuum-size=1M"], ["dmesg", "-C"], ["dmesg", "--clear"],
            ["lspci", "-s", "x"], [], "uname -r", None, ["uname", 5], ["uname", "-r\x00"],
        ]
        for argv in bad:
            with self.assertRaises(safe_exec.SafeExecError, msg=repr(argv)):
                safe_exec.validate(argv)

    def test_spec_commands_validate(self):
        good = [
            ["uname", "-r"], ["lspci"], ["lspci", "-nnk"], ["lsusb"], ["lsmod"], ["dmesg"],
            ["journalctl", "-k"], ["apt-cache", "policy", "linux-firmware"],
            ["apt-cache", "show", "nvidia-driver"], ["dnf", "--cacheonly", "info", "linux-firmware"],
            ["pacman", "-Si", "linux-firmware"], ["pacman", "-Q", "nvidia"],
            ["zypper", "--no-refresh", "info", "kernel-firmware"],
            ["fwupdmgr", "get-devices"], ["fwupdmgr", "get-updates"],
            ["ubuntu-drivers", "devices"],
        ]
        for argv in good:
            self.assertEqual(safe_exec.validate(argv), argv)

    def test_missing_program_is_reported_not_raised(self):
        with mock.patch.object(safe_exec.shutil, "which", return_value=None):
            result = safe_exec.run(["lspci"])
        self.assertFalse(result.found)
        self.assertFalse(result.ok)

    def test_timeout(self):
        shapes = dict(safe_exec.ALLOWED)
        shapes["sleep"] = (("5",),)
        with mock.patch.dict(safe_exec.ALLOWED, shapes, clear=True):
            result = safe_exec.run(["sleep", "5"], timeout=0.2)
        self.assertTrue(result.timed_out)
        self.assertFalse(result.ok)

    def test_no_shell_and_no_stdin(self):
        with mock.patch.object(safe_exec.subprocess, "run") as fake:
            fake.return_value = mock.Mock(returncode=0, stdout="x", stderr="")
            safe_exec.run(["uname", "-r"])
        kwargs = fake.call_args[1]
        self.assertIs(kwargs["shell"], False)
        self.assertIn("timeout", kwargs)
        self.assertIsInstance(fake.call_args[0][0], list)
        self.assertNotIn("HOME", kwargs["env"])


if __name__ == "__main__":
    unittest.main()
