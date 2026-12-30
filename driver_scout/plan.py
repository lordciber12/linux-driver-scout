"""Text-only action plan. This module only builds a string; it never runs
anything. The user decides whether to type the commands, as root, themselves."""
from typing import List, Optional, Sequence

from .model import Finding
from .recommend import FAMILY_NAMES, LABEL, Recommendation

CONSENT = "I run this myself, on my machine, as root, and I can revert."
PLAN_HEADER = "DRIVER SCOUT ACTION PLAN (text only: Driver Scout never runs these commands)"

_INSTALL = {
    "debian": "apt install %s",
    "ubuntu": "apt install %s",
    "fedora": "dnf install %s",
    "arch": "pacman -S %s",
    "opensuse": "zypper install %s",
}
_REMOVE = {
    "debian": "apt remove %s",
    "ubuntu": "apt remove %s",
    "fedora": "dnf remove %s",
    "arch": "pacman -R %s",
    "opensuse": "zypper remove %s",
}
_RECORD = {
    "debian": "dpkg-query -W > driver-scout-packages-before.txt",
    "ubuntu": "dpkg-query -W > driver-scout-packages-before.txt",
    "fedora": "rpm -qa | sort > driver-scout-packages-before.txt",
    "arch": "pacman -Q > driver-scout-packages-before.txt",
    "opensuse": "rpm -qa | sort > driver-scout-packages-before.txt",
}
_RISKS = {
    "secure_boot": ("Secure Boot / MOK: with Secure Boot on, a kernel module built on this machine "
                    "(DKMS) is rejected unless it is signed with a key you enrol (MOK). "
                    "`mokutil --sb-state` shows whether Secure Boot is on; the package tools may "
                    "ask you for a one-time password and a reboot to enrol the key."),
    "dkms": ("DKMS: the module is compiled against your kernel headers. A kernel update can "
             "fail to rebuild it, and the driver then stops loading."),
    "reboot": "Reboot: the change normally takes effect only after a reboot or a module reload.",
    "display": "Display: a wrong or failed graphics driver can leave you with no desktop; know how to reach a text console.",
    "network_loss": "Network: if this is your only network device, you may lose connectivity until it works; have another way to reach the internet or a local copy of the packages.",
    "firmware_update": "Firmware updates can fail half-way and leave a device unusable; keep power connected.",
}


def _fmt_cmd(text: str) -> str:
    return "    " + text


def _evidence_lines(finding: Optional[Finding]) -> List[str]:
    if finding is None:
        return ["  - (system-level suggestion; not tied to one device)"]
    dev = finding.device
    lines = [("  Device: %s %s:%s %s" % (dev.bus, dev.vendor_id or "????",
                                      dev.device_id or "????", dev.name or "")).rstrip(),
             "  Address: %s | status: %s | certainty: %s"
             % (dev.address, finding.status, finding.certainty)]
    for item in finding.evidence:
        lines.append("  - [%s] %s" % (item["source"], item["detail"]))
    return lines


def _one_option(rec: Recommendation, index: int, total: int, finding: Optional[Finding],
                device_driver: Optional[str]) -> List[str]:
    family = rec.family
    lines = ["", "=" * 72,
             "OPTION %d of %d: %s" % (index, total, rec.title),
             "Certainty: %s (%s)" % (rec.certainty, LABEL),
             "Not tested on real hardware." if not rec.tested else "Tested.",
             "Reviewed: %s" % rec.last_reviewed]
    if rec.source_url:
        lines.append("Source (%s): %s   [not opened by Driver Scout]" % (rec.source_kind, rec.source_url))
    lines += ["", "WHY / EVIDENCE"] + _evidence_lines(finding)
    lines += ["  - [knowledge base] %s" % rec.summary]
    for caveat in rec.caveats:
        lines.append("  - caveat: %s" % caveat)

    if not rec.packages:
        lines += ["", "COMMAND", "  No official package is known to Driver Scout for %s, so no command is offered."
                  % (FAMILY_NAMES.get(family, "this system") if family else "this system"),
                  "  Check your distribution's and the vendor's own documentation yourself; Driver Scout does not suggest third-party repositories, PPAs, AUR or downloaded scripts.",
                  "", "REVERT", "  Nothing is installed by this option, so there is nothing to revert."]
        return lines

    lines += ["", "BEFORE YOU START (record the state so you can revert)",
              _fmt_cmd("uname -r > driver-scout-kernel-before.txt"),
              _fmt_cmd(_RECORD[family]),
              "  Keep both files; they list your kernel and every installed package."]
    lines += ["", "COMMAND (run as root, yourself)"]
    templated = any("<" in p for p in rec.packages)
    if rec.read_only_checks:
        lines.append("  Read-only checks first:")
        lines += [_fmt_cmd(c) for c in rec.read_only_checks]
    if rec.install_commands:
        lines += [_fmt_cmd(c) for c in rec.install_commands]
    if not templated:
        lines.append(_fmt_cmd(_INSTALL[family] % " ".join(rec.packages)))
    elif not rec.install_commands:
        lines.append("  (the package name contains a placeholder; no exact command can be given)")

    lines += ["", "RISKS"]
    for tag in rec.risks or ["reboot"]:
        lines.append("  - " + _RISKS.get(tag, tag))

    lines += ["", "REVERT"]
    if templated:
        lines.append("  1. Find what was added by comparing `%s` output with driver-scout-packages-before.txt," % _RECORD[family].split(" > ")[0])
        lines.append("     then remove it: " + (_REMOVE[family] % " ".join(rec.packages)) + "   (replace <N> with the number that was installed)")
    else:
        lines.append("  1. Remove the package(s):")
        lines.append(_fmt_cmd(_REMOVE[family] % " ".join(rec.packages)))
    modules = rec.modules or ([device_driver] if device_driver else [])
    if modules:
        lines.append("  2. Unload the module(s) if still loaded (this can disconnect the device and, for graphics, your desktop):")
        lines += [_fmt_cmd("modprobe -r %s" % m) for m in modules]
    else:
        lines.append("  2. No module to unload is known for this option.")
    lines += ["  3. Reboot. If the system does not start properly, choose the previous kernel in the boot menu and compare",
              "     `uname -r` and the package list with the files you saved above."]
    return lines


def build_plan(finding: Optional[Finding], recs: Sequence[Recommendation],
               family: Optional[str], system: Optional[dict] = None) -> str:
    """Return the plan as text. ``finding`` is None for system-level options."""
    lines = [PLAN_HEADER]
    if system:
        lines.append("System: distro %s | kernel %s | family %s"
                     % (system.get("distro") or "unknown", system.get("kernel") or "unknown",
                        FAMILY_NAMES.get(family, "not recognised") if family else "not recognised"))
    if not recs:
        lines += ["", "No recommendation in the Driver Scout knowledge base matches this device.",
                  "No command is offered and nothing needs to be reverted."]
    driver = finding.device.driver if finding else None
    for number, rec in enumerate(recs, 1):
        lines += _one_option(rec, number, len(recs), finding, driver)
    lines += ["", "=" * 72, "CONSENT CHECKLIST (all must be true before you run anything)",
              "  [ ] " + CONSENT,
              "  [ ] I read the source page (if one is listed) and the caveats.",
              "  [ ] I saved the kernel version and package list.",
              "  [ ] I have a way to boot and reach the internet if something breaks.",
              "", "Driver Scout has not run, and will not run, any of the commands above."]
    return "\n".join(lines)
