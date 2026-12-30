"""Data model shared by collectors, matcher and CLI."""
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

STATUSES = (
    "bound",
    "no_driver",
    "module_available_not_loaded",
    "firmware_missing",
    "alternative_available",
    "unknown",
)

# confirmed: read directly from the system.
# inferred: derived, for example from a modules.alias match.
# recommendation: advice from an official source (not produced yet).
CERTAINTIES = ("confirmed", "inferred", "recommendation")


def make_evidence(source: str, detail: str) -> Dict[str, str]:
    return {"source": source, "detail": detail}


@dataclass
class Device:
    bus: str  # "pci" or "usb"
    address: str  # sysfs name, for example 0000:00:14.3 or 1-2
    vendor_id: Optional[str] = None  # lower-case hex without 0x
    device_id: Optional[str] = None
    class_code: Optional[str] = None
    name: Optional[str] = None
    serial: Optional[str] = None
    modaliases: List[str] = field(default_factory=list)
    driver: Optional[str] = None  # bound driver, read from the driver symlink

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Finding:
    device: Device
    status: str
    certainty: str
    evidence: List[Dict[str, str]] = field(default_factory=list)
    candidate_modules: List[str] = field(default_factory=list)
    # Filled only when the value was actually read from the system.
    compatibility: Optional[str] = None
    origin: Optional[str] = None
    version: Optional[str] = None

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError("invalid status: %r" % (self.status,))
        if self.certainty not in CERTAINTIES:
            raise ValueError("invalid certainty: %r" % (self.certainty,))

    def to_dict(self) -> dict:
        return asdict(self)
