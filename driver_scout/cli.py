"""Command line interface: ``python3 -m driver_scout scan``."""
import argparse
import json
import os
import re
import sys
from typing import Dict, List, Optional

from . import __version__, collectors, matcher
from .model import Finding

REDACTED = "[redacted]"
_MAC_RE = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")


def redact_text(text: str, hostname: Optional[str]) -> str:
    text = _MAC_RE.sub("xx:xx:xx:xx:xx:xx", text)
    if hostname:
        text = re.sub(re.escape(hostname), "<hostname>", text, flags=re.IGNORECASE)
    return text


def scan(root: str, dmesg_text: Optional[str] = None) -> Dict[str, object]:
    """Collect everything under ``root`` and return findings (read-only)."""
    devices = collectors.collect_pci_devices(root) + collectors.collect_usb_devices(root)
    aliases = collectors.read_module_aliases(root)
    loaded = collectors.read_loaded_modules(root)
    blacklist = collectors.read_blacklist(root)
    if dmesg_text is None:
        dmesg_text = collectors.read_text(os.path.join(str(root), "var", "log", "dmesg")) or ""
    failures = matcher.parse_firmware_failures(dmesg_text)
    versions = {}
    for device in devices:
        if device.driver:
            name = collectors.normalize_module(device.driver)
            version = collectors.read_module_version(root, name)
            if version:
                versions[name] = version
    available = collectors.has_module_aliases(root)
    findings = [
        matcher.evaluate_device(d, aliases, available, loaded, blacklist, failures, versions)
        for d in devices
    ]
    osr = collectors.read_os_release(root)
    return {
        "system": {
            "distro": osr.get("PRETTY_NAME") or osr.get("NAME"),
            "kernel": collectors.kernel_release(root),
        },
        "hostname": collectors.read_hostname(root),
        "findings": findings,
    }


def finding_to_public(finding: Finding, hostname: Optional[str], include_serials: bool) -> dict:
    data = finding.to_dict()
    if data["device"].get("serial") and not include_serials:
        data["device"]["serial"] = REDACTED
    for item in data["evidence"]:
        item["detail"] = redact_text(item["detail"], hostname)
    if data["device"].get("name"):
        data["device"]["name"] = redact_text(data["device"]["name"], hostname)
    return data


def render_table(items: List[dict]) -> str:
    headers = ["BUS", "ADDRESS", "ID", "NAME", "DRIVER", "STATUS", "CERTAINTY"]
    rows = []
    for item in items:
        dev = item["device"]
        ident = "%s:%s" % (dev["vendor_id"] or "????", dev["device_id"] or "????")
        rows.append(
            [dev["bus"], dev["address"], ident, dev["name"] or "-",
             dev["driver"] or "-", item["status"], item["certainty"]]
        )
    widths = [max(len(str(r[i])) for r in [headers] + rows) for i in range(len(headers))]
    lines = ["  ".join(str(c).ljust(widths[i]) for i, c in enumerate(r)).rstrip()
             for r in [headers] + rows]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="driver_scout", description="Read-only Linux hardware and driver inventory."
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command")
    scan_p = sub.add_parser("scan", help="scan PCI and USB devices")
    scan_p.add_argument("--json", action="store_true", help="print JSON")
    scan_p.add_argument("--root", default="/", help="filesystem root to read (default /)")
    scan_p.add_argument("--dmesg", help="text file with kernel log to look for firmware failures")
    scan_p.add_argument("--include-serials", action="store_true",
                        help="do not redact serial numbers")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command != "scan":
        parser.print_help()
        return 2
    if not os.path.isdir(args.root):
        print("error: root is not a directory: %s" % args.root, file=sys.stderr)
        return 2
    dmesg_text = collectors.read_text(args.dmesg) if args.dmesg else None
    result = scan(args.root, dmesg_text)
    hostname = result["hostname"]
    items = [finding_to_public(f, hostname, args.include_serials) for f in result["findings"]]
    if args.json:
        payload = {"version": __version__, "system": result["system"], "findings": items}
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        system = result["system"]
        print("Linux Driver Scout %s | distro: %s | kernel: %s"
              % (__version__, system["distro"] or "unknown", system["kernel"] or "unknown"))
        print(render_table(items))
        print("%d device(s). Read-only scan; nothing was changed." % len(items))
    return 0
