# Safety

## What Driver Scout reads

- `/sys/bus/pci/devices`, `/sys/bus/usb/devices`, `/sys/module/*/version`
- `/proc/modules`, `/proc/sys/kernel/osrelease`
- `/lib/modules/<release>/modules.alias`, `/etc/modprobe.d` (and the `lib`/`usr/lib` equivalents)
- `/etc/os-release`, `/etc/hostname` (the hostname is only used to redact it)
- an optional kernel-log text file given with `--dmesg`
- the bundled `driver_scout/data/recommendations.json`

## Processes

`driver_scout/safe_exec.py` is the only module that starts processes. It accepts
an allow-list of read-only commands with validated argument shapes:
`uname`, `lspci`, `lsusb`, `lsmod`, `dmesg`, `journalctl -k`,
`apt-cache policy|show`, `dnf --cacheonly info`, `pacman -Si|-Q`,
`zypper --no-refresh info`, `fwupdmgr get-devices|get-updates`,
`ubuntu-drivers devices`. There is no shell (`shell=False`), a minimal fixed
environment and `PATH`, a timeout on every call, and anything else raises
`SafeExecError`. `sudo`, `pkexec` and similar are never allowed. A test scans
the package so nothing else imports `subprocess`, and no other module mentions
privilege-escalation tools.

Only `scan --lookup` and `plan --lookup` run processes (package-cache lookups).
They read the **local** package cache (`apt-cache policy`, `dnf --cacheonly`,
`pacman -Si`, `zypper --no-refresh`); they do not refresh metadata, so they can
be stale or empty. Origins are marked `official` only if the origin (apt host,
or dnf/pacman/zypper repository name) is on a built-in allow-list; otherwise the
output says "third-party repo: not recommended by Driver Scout". Repository
names are chosen by the local configuration, so a deliberately misnamed
repository can look official: this is a hint, not a security check.
`fwupdmgr get-updates` is allowed in `safe_exec` but not run by the CLI, because
it may offer to download metadata.

## What is never done

- Nothing is installed, removed, loaded, unloaded, enabled or edited.
- No network access, telemetry or uploads. No third-party repositories are
  recommended. Source URLs are only printed or shown as plain links; they are
  never fetched by Driver Scout.
- The HTML report has no external scripts, styles, fonts, images or CDN. It
  contains a small inline script for filters and expanding rows.
- Serial numbers, MAC addresses and the hostname are redacted by default
  (`--include-serials` shows serials).

## Plans

`plan <device-id>` prints text. The user runs commands, as root, on their own
machine. The plan asks them to record the kernel version and package list first
and always includes a REVERT section. If no official package is known it says so
and offers no command.

## What could not be verified

The sandbox used to develop this had no network and no real PCI/USB devices.
Therefore:

- The source URLs and package names in the knowledge base were **not opened or
  checked** against the distributions' package indexes.
- Recommendations were **not tested** on real hardware (`tested` is `false`).
- Lookup parsers were written against remembered tool output formats and tested
  with synthetic text; they were not compared with real package-manager output
  (only `apt-cache` existed in the sandbox, with an empty cache).
- Scans were run against synthetic fixtures and the sandbox's own `/sys`, which
  listed no devices.

## The desktop viewer (`gui`)

`driver_scout/gui.py` imports no process or network module (a test checks the
source). It shows the same data as the report. The action plan opens behind a
consent screen ("I understand, show me the commands"); its Copy buttons only
put text on the clipboard. Nothing is run by the window. If `tkinter` or a
display is missing, it prints a message and suggests `scan --html report.html`.
