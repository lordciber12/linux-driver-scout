import os
import tempfile
import unittest

from driver_scout import collectors
from tests import helpers


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.root, cleanup = helpers.materialize_system()
        self.addCleanup(cleanup)

    def test_pci_devices(self):
        devices = {d.address: d for d in collectors.collect_pci_devices(self.root)}
        self.assertEqual(len(devices), 4)
        intel = devices["0000:00:14.3"]
        self.assertEqual((intel.vendor_id, intel.device_id, intel.class_code),
                         ("8086", "51f0", "028000"))
        self.assertEqual(intel.driver, "iwlwifi")
        self.assertTrue(intel.modaliases[0].startswith("pci:v00008086d000051F0"))
        self.assertIsNone(devices["0000:03:00.0"].driver)
        self.assertEqual(devices["0000:01:00.0"].driver, "nouveau")

    def test_usb_devices(self):
        devices = collectors.collect_usb_devices(self.root)
        self.assertEqual(len(devices), 1)
        usb = devices[0]
        self.assertEqual((usb.vendor_id, usb.device_id), ("1234", "abcd"))
        self.assertEqual(usb.name, "Synthetic Gadget")
        self.assertEqual(usb.serial, "SYN123456")
        self.assertIsNone(usb.driver)
        self.assertTrue(usb.modaliases[0].startswith("usb:v1234pABCD"))

    def test_modules_aliases_blacklist_os_release(self):
        self.assertEqual(collectors.read_loaded_modules(self.root),
                         {"iwlwifi", "nouveau", "cfg80211"})
        self.assertEqual(collectors.kernel_release(self.root), "6.1.0-synthetic")
        aliases = collectors.read_module_aliases(self.root)
        self.assertIn(("pci:v00008086d000051F0sv*sd*bc*sc*i*", "iwlwifi"), aliases)
        self.assertEqual(collectors.read_blacklist(self.root), {"bcm_unused"})
        self.assertEqual(collectors.read_os_release(self.root)["ID"], "synthlinux")
        self.assertEqual(collectors.read_module_version(self.root, "iwlwifi"), "1.0-synthetic")
        self.assertIsNone(collectors.read_module_version(self.root, "nouveau"))

    def test_missing_root_is_graceful(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(collectors.collect_pci_devices(empty), [])
            self.assertEqual(collectors.collect_usb_devices(empty), [])
            self.assertEqual(collectors.read_loaded_modules(empty), set())
            self.assertEqual(collectors.read_module_aliases(empty), [])
            self.assertFalse(collectors.has_module_aliases(empty))
            self.assertEqual(collectors.read_os_release(empty), {})
            self.assertEqual(collectors.read_blacklist(empty), set())
            self.assertIsNone(collectors.kernel_release(empty))
        self.assertEqual(collectors.collect_pci_devices("/nonexistent/path"), [])

    def test_unreadable_file_is_graceful(self):
        path = os.path.join(self.root, "proc", "modules")
        os.remove(path)
        os.mkdir(path)  # reading a directory raises OSError
        self.assertEqual(collectors.read_loaded_modules(self.root), set())


if __name__ == "__main__":
    unittest.main()
