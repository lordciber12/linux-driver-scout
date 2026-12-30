"""Command line interface: ``python3 -m driver_scout scan``."""
import argparse
import json
import os
import sys
from typing import Dict, List, Optional

from . import __version__, collectors, matcher, plan, recommend, report_html, safe_exec
from .model import Finding
from .redact import REDACTED, redact_text  # noqa: F401  (re-exported)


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
        "os_release": osr,
        "hostname": collectors.read_hostname(root),
        "findings": findings,
    }


def analyze(result: Dict[str, object], family_override: Optional[str] = None,
            lookup: bool = False) -> Dict[str, object]:
    """Add recommendations (kept separate from the facts) to a scan result."""
    family = family_override or recommend.distro_family(result["os_release"])
    entries = recommend.load_entries()
    per_device = [recommend.recommend_for(f, family, entries) for f in result["findings"]]
    system_recs = recommend.system_recommendations(family, entries)
    if lookup and family:
        recommend.attach_lookups([r for recs in per_device for r in recs] + system_recs)
    return {"family": family, "per_device": per_device, "system": system_recs}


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
    scan_p.add_argument("--html", metavar="FILE", help="also write a self-contained HTML report")
    gui_p = sub.add_parser("gui", help="open the read-only desktop viewer (needs tkinter and a display)")
    gui_p.add_argument("--root", default="/", help="filesystem root to read (default /)")
    gui_p.add_argument("--dmesg", help="text file with kernel log")
    gui_p.add_argument("--family", choices=recommend.FAMILIES,
                       help="distro family to use instead of detecting it")
    sub.add_parser("selftest", help="check the packaged data and the command allow-list")
    plan_p = sub.add_parser("plan", help="print a text-only action plan for one device")
    plan_p.add_argument("device_id", help="PCI/USB address (0000:01:00.0, 1-2), "
                        "vendor:device (10de:1c82), or a system-level entry id (fwupd-lvfs)")
    plan_p.add_argument("--root", default="/", help="filesystem root to read (default /)")
    plan_p.add_argument("--dmesg", help="text file with kernel log")
    for p in (scan_p, plan_p):
        p.add_argument("--family", choices=recommend.FAMILIES,
                       help="distro family to use instead of detecting it")
        p.add_argument("--lookup", action="store_true",
                       help="read-only check of the local package cache for version and origin")
    return parser


def _public_recs(recs: List[recommend.Recommendation]) -> List[dict]:
    return [r.to_dict() for r in recs]


def _print_recommendations(items: List[dict], recs: List[List[dict]], system_recs: List[dict]) -> None:
    lines = []
    for item, rlist in zip(items, recs):
        for rec in rlist:
            lines.append("  %s  %s: %s" % (item["device"]["address"], rec["title"], rec["summary"]))
    for rec in system_recs:
        lines.append("  (system)  %s: %s" % (rec["title"], rec["summary"]))
    if lines:
        print("")
        print("RECOMMENDATIONS (%s; separate from the facts above):" % recommend.LABEL)
        print("\n".join(lines))
        print("Run `plan <device-id>` for a text-only plan. Nothing is executed by Driver Scout.")


def _load(args: argparse.Namespace):
    if not os.path.isdir(args.root):
        print("error: root is not a directory: %s" % args.root, file=sys.stderr)
        return None
    dmesg_text = collectors.read_text(args.dmesg) if args.dmesg else None
    return scan(args.root, dmesg_text)


def _plan_command(args: argparse.Namespace) -> int:
    result = _load(args)
    if result is None:
        return 2
    extra = analyze(result, args.family, args.lookup)
    hostname = result["hostname"]
    target = args.device_id.strip().lower()
    chosen = None
    for index, f in enumerate(result["findings"]):
        dev = f.device
        if target in (dev.address.lower(), "%s:%s" % (dev.vendor_id, dev.device_id)):
            chosen = index
            break
    if chosen is not None:
        text = plan.build_plan(result["findings"][chosen], extra["per_device"][chosen],
                               extra["family"], result["system"])
    else:
        system_recs = [r for r in extra["system"] if r.entry_id == target]
        if not system_recs:
            print("error: no device or system entry matches %r" % args.device_id, file=sys.stderr)
            return 2
        text = plan.build_plan(None, system_recs, extra["family"], result["system"])
    print(redact_text(text, hostname))
    return 0


def selftest() -> int:
    """Check the packaged data loads and the allow-list rejects forbidden commands."""
    problems = []
    entries = []
    try:
        entries = recommend.load_entries()
        problems += recommend.validate_entries(entries)
        if not entries:
            problems.append("knowledge base is empty")
    except Exception as exc:  # the point of a self-test is to report any failure
        problems.append("cannot load recommendations.json: %s" % exc)
    problems += safe_exec.self_check()
    if problems:
        for problem in problems:
            print("selftest FAILED: %s" % problem, file=sys.stderr)
        return 1
    print("selftest ok: Driver Scout %s, %d knowledge-base entries, allow-list rejects "
          "forbidden commands." % (__version__, len(entries)))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "plan":
        return _plan_command(args)
    if args.command == "gui":
        from . import gui
        return gui.run_gui(args.root, args.dmesg, args.family)
    if args.command == "selftest":
        return selftest()
    if args.command != "scan":
        parser.print_help()
        return 2
    result = _load(args)
    if result is None:
        return 2
    extra = analyze(result, args.family, args.lookup)
    hostname = result["hostname"]
    items = [finding_to_public(f, hostname, args.include_serials) for f in result["findings"]]
    recs = [_public_recs(r) for r in extra["per_device"]]
    system_recs = _public_recs(extra["system"])
    if args.html:
        plans = [redact_text(plan.build_plan(f, r, extra["family"], result["system"]), hostname)
                 for f, r in zip(result["findings"], extra["per_device"])]
        system_plan = redact_text(
            plan.build_plan(None, extra["system"], extra["family"], result["system"]), hostname)
        page = report_html.render_report(result["system"], items, recs, plans, system_recs,
                                         system_plan, extra["family"])
        try:
            with open(args.html, "w", encoding="utf-8") as handle:
                handle.write(page)
        except OSError as exc:
            print("error: cannot write %s: %s" % (args.html, exc), file=sys.stderr)
            return 2
    if args.json:
        for item, rlist in zip(items, recs):
            item["recommendations"] = rlist
        payload = {"version": __version__, "system": result["system"], "family": extra["family"],
                   "findings": items, "system_recommendations": system_recs}
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        system = result["system"]
        print("Linux Driver Scout %s | distro: %s | kernel: %s"
              % (__version__, system["distro"] or "unknown", system["kernel"] or "unknown"))
        print(render_table(items))
        print("%d device(s). Read-only scan; nothing was changed." % len(items))
        _print_recommendations(items, recs, system_recs)
        if args.html:
            print("HTML report written to %s" % args.html)
    return 0
