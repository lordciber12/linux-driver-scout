"""Match devices to modules and build findings. Pure functions; no I/O."""
import fnmatch
import re
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .model import Device, Finding, make_evidence

_WILDCARDS = re.compile(r"[*?\[]")

_FW_RE = re.compile(
    r"(?P<driver>[\w.-]+) (?P<addr>[\w:.-]+): "
    r"(?:Direct firmware load for (?P<f1>\S+) failed with error (?P<e1>-?\d+)"
    r"|firmware: failed to load (?P<f2>\S+) \((?P<e2>-?\d+)\))"
)


class FirmwareFailure:
    def __init__(self, driver: str, address: str, firmware: str, error: str, line: str):
        self.driver = driver
        self.address = address
        self.firmware = firmware
        self.error = error
        self.line = line


def parse_firmware_failures(dmesg_text: str) -> List[FirmwareFailure]:
    failures = []
    for line in (dmesg_text or "").splitlines():
        found = _FW_RE.search(line)
        if found:
            failures.append(
                FirmwareFailure(
                    found.group("driver"),
                    found.group("addr"),
                    found.group("f1") or found.group("f2"),
                    found.group("e1") or found.group("e2"),
                    line.strip(),
                )
            )
    return failures


def find_candidate_modules(modalias: str, aliases: Iterable[Tuple[str, str]]) -> List[str]:
    """Modules whose alias pattern matches the modalias (fnmatch, case-sensitive)."""
    found = []
    for pattern, module in aliases:
        literal = _WILDCARDS.split(pattern, 1)[0]
        if not modalias.startswith(literal):
            continue  # cheap prefilter; the literal head must match
        if fnmatch.fnmatchcase(modalias, pattern) and module not in found:
            found.append(module)
    return found


def evaluate_device(
    device: Device,
    aliases: Sequence[Tuple[str, str]],
    aliases_available: bool,
    loaded: Set[str],
    blacklist: Set[str],
    failures: Sequence[FirmwareFailure] = (),
    versions: Optional[Dict[str, str]] = None,
) -> Finding:
    versions = versions or {}
    evidence = []
    candidates: List[str] = []
    for modalias in device.modaliases:
        for module in find_candidate_modules(modalias, aliases):
            if module not in candidates:
                candidates.append(module)
    if candidates:
        evidence.append(
            make_evidence("modules.alias", "modalias matches module(s): " + ", ".join(candidates))
        )

    if device.driver:
        evidence.insert(0, make_evidence("sysfs driver link", "bound to " + device.driver))
    else:
        evidence.insert(0, make_evidence("sysfs driver link", "no driver bound"))

    own_failures = [
        f
        for f in failures
        if f.address == device.address or f.address.startswith(device.address + ":")
    ]
    for failure in own_failures:
        evidence.append(
            make_evidence("dmesg", "firmware %s failed to load (error %s): %s"
                          % (failure.firmware, failure.error, failure.line))
        )

    status, certainty = "unknown", "inferred"
    if own_failures:
        status, certainty = "firmware_missing", "confirmed"
    elif device.driver:
        others = [m for m in candidates if m != device.driver.replace("-", "_")]
        if others:
            evidence.append(
                make_evidence("modules.alias", "other module(s) also match: " + ", ".join(others))
            )
            status, certainty = "alternative_available", "inferred"
        else:
            status, certainty = "bound", "confirmed"
    elif not aliases_available:
        evidence.append(make_evidence("modules.alias", "file missing or unreadable"))
    elif not candidates:
        evidence.append(make_evidence("modules.alias", "no module alias matches this device"))
        status, certainty = "no_driver", "confirmed"
    else:
        status, certainty = "module_available_not_loaded", "inferred"
        for module in candidates:
            if module in blacklist:
                evidence.append(make_evidence("modprobe.d", module + " is blacklisted"))
            if module in loaded:
                evidence.append(
                    make_evidence("/proc/modules", module + " is loaded but not bound to this device")
                )
        if all(m in loaded for m in candidates):
            status = "unknown"
        else:
            for module in candidates:
                if module not in loaded and module not in blacklist:
                    evidence.append(make_evidence("/proc/modules", module + " is not loaded"))

    version = None
    if device.driver and device.driver.replace("-", "_") in versions:
        version = versions[device.driver.replace("-", "_")]
        evidence.append(make_evidence("sysfs module", "version " + version))
    return Finding(device, status, certainty, evidence, candidates, version=version)
