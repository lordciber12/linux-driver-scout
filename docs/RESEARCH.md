# Prior art

Notes written from general knowledge of these tools, **not** re-verified against
their current source or documentation from this repository's sandbox (no
network). Treat details as approximate and check upstream before relying on them.

| Tool | What it does (honestly) | What it does not do |
| --- | --- | --- |
| `ubuntu-drivers` (ubuntu-drivers-common) | Detects devices and looks for packages whose metadata carries a `Modaliases:` header that matches the device's modalias; lists them (`devices`) and can install the recommended one. Ubuntu only. | It trusts whatever repositories are configured; it is an installer, not a read-only inventory. |
| Kernel `modules.alias` | Every kernel module exports aliases (PCI/USB id patterns); `depmod` collects them in `/lib/modules/<release>/modules.alias`. This is how udev/modprobe pick a module, and how Driver Scout infers candidate modules. | It says which module *could* bind, not whether it works, nor which package or firmware is needed. Built-in drivers may be absent. |
| fwupd / LVFS | Updates *firmware* of devices (UEFI/BIOS, SSDs, docks, ...) from the Linux Vendor Firmware Service, for vendors that publish there. | It is not a general driver installer and does not cover most devices. Metadata comes from the network. |
| hw-probe | Probes hardware and logs and uploads an anonymised probe to linux-hardware.org, building a public database of what works. | Uploading is its point; Driver Scout has no network code. It does not tell you what package to install. |
| Manjaro `mhwd` | Manjaro's hardware detection tool that installs driver configuration packages from Manjaro's own repositories. | Manjaro-specific. |
| Linux Mint Driver Manager | A GUI on top of Ubuntu's mechanism to pick proprietary drivers and firmware/microcode. | A GUI installer; relies on Ubuntu-style metadata. |
| `hwinfo` | Detailed hardware probing (SUSE). Reports hardware and, for many devices, the suggested kernel module. | Inventory, not an installation advisor. |
| `inxi` | Readable system and hardware summary, including the driver in use. | Summarises; does not diagnose missing drivers or recommend packages. |
| `lshw` | Hardware tree from DMI, PCI, USB and more; shows `driver=` and `configuration`. | Inventory only. |

## What Driver Scout adds

- It keeps **facts** (read from `/sys`, `/proc`, `/lib/modules`, kernel log) apart
  from **inferences** (a `modules.alias` match) and **recommendations** (from a
  small hand-reviewed knowledge base that only names official distribution or
  vendor packages).
- It never installs anything. It produces a text plan with a revert section.

## Knowledge base

`driver_scout/data/recommendations.json` has about ten entries. Each has a
`last_reviewed` date and `tested: false`: nobody has run these recommendations on
real hardware, and the package names and source URLs were written from memory and
**not opened** from the sandbox. Third-party repositories (PPAs, RPM Fusion, AUR,
GitHub projects) are deliberately never recommended.
