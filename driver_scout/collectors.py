"""Read-only collectors. Every function takes a ``root`` directory so tests
can point it at a synthetic tree; use "/" for the real system."""
import os
from typing import Dict, List, Optional, Set, Tuple

from .model import Device


def _path(root: str, *parts: str) -> str:
    return os.path.join(str(root), *parts)


def read_text(path: str) -> Optional[str]:
    """Return stripped file text, or None if missing or unreadable."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read().strip()
    except OSError:
        return None


def _listdir(path: str) -> List[str]:
    try:
        return sorted(os.listdir(path))
    except OSError:
        return []


def normalize_module(name: str) -> str:
    return name.strip().replace("-", "_")


def _hex(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    value = value.strip().lower()
    return value[2:] if value.startswith("0x") else value


def _driver_name(dev_path: str) -> Optional[str]:
    link = os.path.join(dev_path, "driver")
    try:
        return os.path.basename(os.readlink(link))
    except OSError:
        return None


def collect_pci_devices(root: str) -> List[Device]:
    base = _path(root, "sys", "bus", "pci", "devices")
    devices = []
    for name in _listdir(base):
        path = os.path.join(base, name)
        modalias = read_text(os.path.join(path, "modalias"))
        devices.append(
            Device(
                bus="pci",
                address=name,
                vendor_id=_hex(read_text(os.path.join(path, "vendor"))),
                device_id=_hex(read_text(os.path.join(path, "device"))),
                class_code=_hex(read_text(os.path.join(path, "class"))),
                modaliases=[modalias] if modalias else [],
                driver=_driver_name(path),
            )
        )
    return devices


def collect_usb_devices(root: str) -> List[Device]:
    """USB devices are the entries without ':'; entries such as ``1-2:1.0``
    are interfaces and carry the driver link and modalias."""
    base = _path(root, "sys", "bus", "usb", "devices")
    names = _listdir(base)
    devices = []
    for name in names:
        if ":" in name:
            continue
        path = os.path.join(base, name)
        if read_text(os.path.join(path, "idVendor")) is None:
            continue  # root hubs without ids, or unreadable entries
        driver = _driver_name(path)
        modaliases = []
        for other in names:
            if not other.startswith(name + ":"):
                continue
            ipath = os.path.join(base, other)
            alias = read_text(os.path.join(ipath, "modalias"))
            if alias:
                modaliases.append(alias)
            idriver = _driver_name(ipath)
            if idriver and (driver in (None, "usb")):
                driver = idriver
        own = read_text(os.path.join(path, "modalias"))
        if own:
            modaliases.insert(0, own)
        devices.append(
            Device(
                bus="usb",
                address=name,
                vendor_id=_hex(read_text(os.path.join(path, "idVendor"))),
                device_id=_hex(read_text(os.path.join(path, "idProduct"))),
                class_code=_hex(read_text(os.path.join(path, "bDeviceClass"))),
                name=read_text(os.path.join(path, "product")),
                serial=read_text(os.path.join(path, "serial")),
                modaliases=modaliases,
                driver=driver,
            )
        )
    return devices


def read_loaded_modules(root: str) -> Set[str]:
    text = read_text(_path(root, "proc", "modules"))
    loaded = set()
    for line in (text or "").splitlines():
        parts = line.split()
        if parts:
            loaded.add(normalize_module(parts[0]))
    return loaded


def kernel_release(root: str) -> Optional[str]:
    release = read_text(_path(root, "proc", "sys", "kernel", "osrelease"))
    if release:
        return release
    candidates = _listdir(_path(root, "lib", "modules"))
    return candidates[-1] if candidates else None


def read_module_aliases(root: str) -> List[Tuple[str, str]]:
    """Return (pattern, module) pairs from modules.alias."""
    release = kernel_release(root)
    if not release:
        return []
    text = read_text(_path(root, "lib", "modules", release, "modules.alias"))
    pairs = []
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "alias":
            pairs.append((parts[1], normalize_module(parts[2])))
    return pairs


def has_module_aliases(root: str) -> bool:
    release = kernel_release(root)
    if not release:
        return False
    return read_text(_path(root, "lib", "modules", release, "modules.alias")) is not None


def read_os_release(root: str) -> Dict[str, str]:
    text = read_text(_path(root, "etc", "os-release"))
    if text is None:
        text = read_text(_path(root, "usr", "lib", "os-release"))
    data = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key] = value.strip().strip('"').strip("'")
    return data


def read_blacklist(root: str) -> Set[str]:
    blacklisted = set()
    for folder in (("etc", "modprobe.d"), ("lib", "modprobe.d"), ("usr", "lib", "modprobe.d")):
        base = _path(root, *folder)
        for name in _listdir(base):
            if not name.endswith(".conf"):
                continue
            text = read_text(os.path.join(base, name))
            for line in (text or "").splitlines():
                parts = line.split()
                if len(parts) == 2 and parts[0] == "blacklist":
                    blacklisted.add(normalize_module(parts[1]))
    return blacklisted


def read_hostname(root: str) -> Optional[str]:
    return read_text(_path(root, "etc", "hostname"))


def read_module_version(root: str, module: str) -> Optional[str]:
    return read_text(_path(root, "sys", "module", module, "version"))
