import unittest

from driver_scout import cli, collectors, matcher
from driver_scout.model import CERTAINTIES, STATUSES, Finding
from tests import helpers


class MatcherTests(unittest.TestCase):
    def setUp(self):
        self.root, cleanup = helpers.materialize_system()
        self.addCleanup(cleanup)

    def findings(self, dmesg=None):
        result = cli.scan(self.root, dmesg)
        return {f.device.address: f for f in result["findings"]}

    def test_candidate_modules_by_alias(self):
        aliases = collectors.read_module_aliases(self.root)
        alias = "pci:v000010ECd00008168sv00001043sd00008677bc02sc00i00"
        self.assertEqual(matcher.find_candidate_modules(alias, aliases), ["r8169"])
        self.assertEqual(matcher.find_candidate_modules("pci:v0000FFFFd0000FFFF", aliases), [])

    def test_intel_wifi_bound(self):
        f = self.findings()["0000:00:14.3"]
        self.assertEqual((f.status, f.certainty), ("bound", "confirmed"))
        self.assertEqual(f.version, "1.0-synthetic")
        self.assertIsNone(f.compatibility)
        self.assertIsNone(f.origin)

    def test_broadcom_no_driver(self):
        f = self.findings()["0000:03:00.0"]
        self.assertEqual((f.status, f.certainty), ("no_driver", "confirmed"))
        self.assertEqual(f.candidate_modules, [])
        self.assertIsNone(f.version)

    def test_nvidia_bound_to_nouveau(self):
        f = self.findings()["0000:01:00.0"]
        self.assertEqual((f.status, f.certainty), ("bound", "confirmed"))

    def test_usb_without_driver(self):
        f = self.findings()["1-2"]
        self.assertEqual((f.status, f.certainty), ("no_driver", "confirmed"))

    def test_module_exists_but_not_loaded(self):
        f = self.findings()["0000:04:00.0"]
        self.assertEqual((f.status, f.certainty), ("module_available_not_loaded", "inferred"))
        self.assertEqual(f.candidate_modules, ["r8169"])

    def test_blacklisted_candidate_is_reported(self):
        aliases = [("pci:v000010EC*", "r8169")]
        device = collectors.collect_pci_devices(self.root)
        dev = [d for d in device if d.address == "0000:04:00.0"][0]
        f = matcher.evaluate_device(dev, aliases, True, set(), {"r8169"})
        self.assertEqual(f.status, "module_available_not_loaded")
        self.assertIn("blacklisted", " ".join(e["detail"] for e in f.evidence))

    def test_alternative_available(self):
        dev = [d for d in collectors.collect_pci_devices(self.root)
               if d.address == "0000:01:00.0"][0]
        aliases = [("pci:v000010DE*", "nouveau"), ("pci:v000010DE*", "nvidia")]
        f = matcher.evaluate_device(dev, aliases, True, {"nouveau"}, set())
        self.assertEqual((f.status, f.certainty), ("alternative_available", "inferred"))

    def test_unknown_without_alias_file(self):
        dev = collectors.collect_pci_devices(self.root)[0]
        dev.driver = None
        f = matcher.evaluate_device(dev, [], False, set(), set())
        self.assertEqual(f.status, "unknown")

    def test_firmware_failures_parsed(self):
        failures = matcher.parse_firmware_failures(helpers.read(helpers.DMESG))
        self.assertEqual([(f.driver, f.address, f.firmware, f.error) for f in failures], [
            ("iwlwifi", "0000:00:14.3", "iwlwifi-so-a0-gf-a0-72.ucode", "-2"),
            ("ath9k_htc", "1-2:1.0", "htc_9271.fw", "-2"),
        ])
        self.assertEqual(matcher.parse_firmware_failures(""), [])

    def test_firmware_missing_status(self):
        found = self.findings(helpers.read(helpers.DMESG))
        for address in ("0000:00:14.3", "1-2"):
            self.assertEqual((found[address].status, found[address].certainty),
                             ("firmware_missing", "confirmed"))
        self.assertEqual(found["0000:03:00.0"].status, "no_driver")

    def test_certainty_values_are_valid(self):
        for f in self.findings(helpers.read(helpers.DMESG)).values():
            self.assertIn(f.status, STATUSES)
            self.assertIn(f.certainty, CERTAINTIES)
        with self.assertRaises(ValueError):
            Finding(collectors.collect_pci_devices(self.root)[0], "bound", "guess")

    def test_alias_match_is_inferred_never_confirmed(self):
        for f in self.findings().values():
            if f.status == "module_available_not_loaded":
                self.assertEqual(f.certainty, "inferred")


if __name__ == "__main__":
    unittest.main()
