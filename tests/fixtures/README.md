# Fixtures

Everything here is **synthetic**: invented devices, IDs, serials, MACs and
hostnames written by hand. Nothing was copied from a real machine.

- `system/` is a fake filesystem root (`sys/`, `proc/`, `lib/`, `etc/`) with an
  Intel Wi-Fi bound to iwlwifi, a Broadcom Wi-Fi with no driver, an NVIDIA GPU
  bound to nouveau, a Realtek Ethernet whose module (r8169) exists but is not
  loaded, and a USB device without a driver.
- `dmesg_firmware.txt` is a sample kernel log with firmware-load failures.
- A PCI/USB entry may contain a `driver_name` file. Git trees should not depend
  on symlinks, so the tests copy the tree to a temporary directory and turn each
  `driver_name` file into the `driver` symlink that sysfs really uses.
