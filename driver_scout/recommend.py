"""Small knowledge base of official driver and firmware packages.

Everything produced here has certainty "recommendation" and the label
"recommendation, not a guarantee". It is kept apart from the confirmed or
inferred facts that the matcher produces. Nothing here installs anything.
"""
import fnmatch
import json
import os
import pkgutil
import re
from dataclasses import asdict, dataclass, field
from typing import Callable, Dict, List, Optional
from urllib.parse import urlparse

from . import safe_exec
from .model import Finding

CERTAINTY = "recommendation"
LABEL = "recommendation, not a guarantee"
FAMILIES = ("debian", "ubuntu", "fedora", "arch", "opensuse")
SOURCE_KINDS = ("distro", "vendor")
ALLOWED_SOURCE_DOMAINS = (
    "nvidia.com", "intel.com", "amd.com", "ubuntu.com", "debian.org",
    "fedoraproject.org", "archlinux.org", "opensuse.org", "kernel.org",
    "fwupd.org", "lvfs.org",
)
FAMILY_NAMES = {"debian": "Debian", "ubuntu": "Ubuntu", "fedora": "Fedora",
                "arch": "Arch Linux", "opensuse": "openSUSE"}
_FIRMWARE_RE = re.compile(r"firmware (\S+) failed to load")
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "recommendations.json")


def host_allowed(url: str) -> bool:
    parts = urlparse(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not host:
        return False
    return any(host == d or host.endswith("." + d) for d in ALLOWED_SOURCE_DOMAINS)


def load_entries(path: Optional[str] = None) -> List[dict]:
    if path:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)["entries"]
    # pkgutil also works when the package runs from a .pyz (zip) archive.
    raw = pkgutil.get_data("driver_scout", "data/recommendations.json")
    return json.loads(raw.decode("utf-8"))["entries"]


def validate_entries(entries: List[dict]) -> List[str]:
    """Return a list of problems (empty when the knowledge base is well formed)."""
    problems = []
    seen = set()
    for entry in entries:
        eid = entry.get("id")
        if not eid or eid in seen:
            problems.append("missing or duplicate id: %r" % (eid,))
        seen.add(eid)
        if entry.get("scope") not in ("device", "system"):
            problems.append("%s: bad scope" % eid)
        packages = entry.get("packages")
        if not isinstance(packages, dict) or set(packages) != set(FAMILIES):
            problems.append("%s: packages must list every family" % eid)
        else:
            for fam, names in packages.items():
                if names is not None and not (isinstance(names, list) and names
                                              and all(isinstance(n, str) for n in names)):
                    problems.append("%s: bad package list for %s" % (eid, fam))
        urls = [(entry.get("source_url"), entry.get("source_kind"))]
        for fam, item in (entry.get("sources") or {}).items():
            if fam not in FAMILIES:
                problems.append("%s: unknown family %s in sources" % (eid, fam))
            urls.append((item.get("url"), item.get("kind")))
        for url, kind in urls:
            if not url or not host_allowed(url):
                problems.append("%s: source url not https on an allowed host: %r" % (eid, url))
            if kind not in SOURCE_KINDS:
                problems.append("%s: bad source_kind %r" % (eid, kind))
        if entry.get("last_reviewed") != "2026-12-30":
            problems.append("%s: last_reviewed" % eid)
        if entry.get("tested") is not False:
            problems.append("%s: tested must be false until tested on real hardware" % eid)
        if not isinstance(entry.get("caveats"), list):
            problems.append("%s: caveats must be a list" % eid)
        match = entry.get("match")
        if not isinstance(match, dict):
            problems.append("%s: match must be an object" % eid)
        else:
            for pattern in match.get("firmware", []):
                try:
                    re.compile(pattern)
                except re.error:
                    problems.append("%s: bad firmware regexp %r" % (eid, pattern))
            if entry.get("scope") == "device" and not match:
                problems.append("%s: device entry without match" % eid)
    return problems


def distro_family(os_release: Dict[str, str]) -> Optional[str]:
    """Map os-release ID / ID_LIKE to a family, or None when not sure.

    Only exact distributions and the Debian/Ubuntu derivative convention are
    mapped; other derivatives (for example Manjaro) have their own
    repositories, so they are not guessed.
    """
    ident = (os_release.get("ID") or "").lower()
    like = (os_release.get("ID_LIKE") or "").lower().split()
    if ident in ("debian", "ubuntu", "fedora", "arch"):
        return ident
    if ident.startswith("opensuse") or ident == "suse":
        return "opensuse"
    if "ubuntu" in like:
        return "ubuntu"
    if "debian" in like:
        return "debian"
    return None


def firmware_names(finding: Finding) -> List[str]:
    names = []
    for item in finding.evidence:
        if item.get("source") == "dmesg":
            found = _FIRMWARE_RE.search(item.get("detail", ""))
            if found and found.group(1) not in names:
                names.append(found.group(1))
    return names


def entry_matches(entry: dict, finding: Finding) -> bool:
    if entry.get("scope") != "device":
        return False
    if entry.get("statuses") and finding.status not in entry["statuses"]:
        return False
    device = finding.device
    bound = (device.driver or "").replace("-", "_")
    if bound in [m.replace("-", "_") for m in entry.get("skip_if_bound", [])]:
        return False
    match = entry["match"]
    prefixes = match.get("class_prefix")
    if prefixes and not any((device.class_code or "").startswith(p) for p in prefixes):
        return False
    ident = "%s:%s" % (device.vendor_id or "", device.device_id or "")
    if device.vendor_id and device.device_id:
        globs = match.get(device.bus, [])
        if any(fnmatch.fnmatchcase(ident, g.lower()) for g in globs):
            return True
    drivers = [bound] + list(finding.candidate_modules)
    if any(fnmatch.fnmatchcase(d, g) for g in match.get("driver", []) for d in drivers if d):
        return True
    names = firmware_names(finding)
    return any(re.search(p, n) for p in match.get("firmware", []) for n in names)


@dataclass
class Recommendation:
    entry_id: str
    title: str
    family: Optional[str]
    packages: Optional[List[str]]  # None = no official package known
    summary: str
    install_commands: List[str] = field(default_factory=list)
    source_url: Optional[str] = None
    source_kind: Optional[str] = None
    last_reviewed: str = ""
    caveats: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    modules: List[str] = field(default_factory=list)
    read_only_checks: List[str] = field(default_factory=list)
    tested: bool = False
    certainty: str = CERTAINTY
    label: str = LABEL
    lookups: List[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def build_recommendation(entry: dict, family: Optional[str]) -> Recommendation:
    packages = entry["packages"].get(family) if family else None
    source = (entry.get("sources") or {}).get(family) if family else None
    url, kind = (source["url"], source["kind"]) if source else (None, None)
    if url is None and (family is None or packages is not None):
        url, kind = entry["source_url"], entry["source_kind"]
    if family is None:
        summary = "distro family not recognised; no package is suggested (use --family to choose one)"
    elif packages is None:
        summary = "no official %s package known" % FAMILY_NAMES[family]
    else:
        summary = "official %s package(s): %s" % (FAMILY_NAMES[family], ", ".join(packages))
    caveats = list(entry.get("caveats", []))
    if family:
        caveats += entry.get("family_caveats", {}).get(family, [])
    return Recommendation(
        entry_id=entry["id"], title=entry["title"], family=family, packages=packages,
        summary=summary,
        install_commands=list(entry.get("install_commands", {}).get(family, [])) if packages else [],
        source_url=url, source_kind=kind, last_reviewed=entry["last_reviewed"],
        caveats=caveats, risks=list(entry.get("risks", [])) if packages else [],
        modules=list(entry.get("modules", [])),
        read_only_checks=list(entry.get("read_only_checks", [])), tested=bool(entry["tested"]),
    )


def recommend_for(finding: Finding, family: Optional[str],
                  entries: Optional[List[dict]] = None) -> List[Recommendation]:
    entries = load_entries() if entries is None else entries
    specific = [e for e in entries if not e.get("fallback") and entry_matches(e, finding)]
    chosen = specific or [e for e in entries if e.get("fallback") and entry_matches(e, finding)]
    return [build_recommendation(e, family) for e in chosen]


def system_recommendations(family: Optional[str],
                           entries: Optional[List[dict]] = None) -> List[Recommendation]:
    entries = load_entries() if entries is None else entries
    return [build_recommendation(e, family) for e in entries if e.get("scope") == "system"]


# ---- optional read-only repository lookup (local caches only) ----

OFFICIAL_APT_HOSTS = (
    "archive.ubuntu.com", "security.ubuntu.com", "ports.ubuntu.com", "deb.debian.org",
    "ftp.debian.org", "security.debian.org", "httpredir.debian.org",
)
OFFICIAL_DNF_REPOS = ("fedora", "updates", "updates-testing")
OFFICIAL_PACMAN_REPOS = ("core", "extra", "multilib", "core-testing", "extra-testing",
                         "multilib-testing")
OFFICIAL_ZYPPER_REPOS = (
    "main repository (oss)", "main repository (non-oss)", "main update repository",
    "update repository (non-oss)", "repo-oss", "repo-non-oss", "repo-update",
    "repo-update-non-oss", "opensuse-tumbleweed-oss", "opensuse-tumbleweed-non-oss",
)
THIRD_PARTY = "third-party repo: not recommended by Driver Scout"
OFFICIAL = "official"


def _apt_host_official(host: str) -> bool:
    host = host.lower()
    if host in OFFICIAL_APT_HOSTS:
        return True
    return host.endswith(".archive.ubuntu.com") and host.count(".") == 3


def parse_apt_policy(text: str) -> dict:
    candidate = None
    for line in text.splitlines():
        found = re.match(r"\s*Candidate:\s*(\S+)", line)
        if found:
            candidate = found.group(1)
    if candidate in (None, "(none)"):
        return {"version": None, "origin": None, "official": False,
                "detail": "no candidate version in the local apt cache"}
    sources, current = [], False
    for line in text.splitlines():
        head = re.match(r"^\s+(?:\*\*\* )?(\S+) (\d+)\s*$", line)
        if head:
            current = head.group(1) == candidate
            continue
        src = re.match(r"^\s+\d+ (\S+)", line)
        if current and src and src.group(1) != "":
            sources.append(src.group(1))
    remote = [s for s in sources if "://" in s]
    hosts = [urlparse(s).hostname or "" for s in remote]
    if not hosts:
        return {"version": candidate, "origin": None, "official": False,
                "detail": "candidate is not from a remote repository"}
    official = all(_apt_host_official(h) for h in hosts)
    return {"version": candidate, "origin": ", ".join(sorted(set(hosts))),
            "official": official, "detail": ""}


def _parse_key_value(text: str, repo_keys, repo_official) -> dict:
    version = release = repo = None
    for line in text.splitlines():
        found = re.match(r"^\s*([A-Za-z ]+?)\s*:\s*(.*\S)\s*$", line)
        if not found:
            continue
        key, value = found.group(1), found.group(2)
        if key == "Version" and version is None:
            version = value
        elif key == "Release" and release is None:
            release = value
        elif key in repo_keys and repo is None:
            repo = value
    if version and release:
        version = "%s-%s" % (version, release)
    if repo is None:
        return {"version": version, "origin": None, "official": False,
                "detail": "repository not shown in the local cache"}
    return {"version": version, "origin": repo, "official": repo_official(repo), "detail": ""}


def parse_lookup(family: str, text: str) -> dict:
    if family in ("debian", "ubuntu"):
        return parse_apt_policy(text)
    if family == "fedora":
        return _parse_key_value(text, ("Repository", "From repo"),
                                lambda r: r in OFFICIAL_DNF_REPOS)
    if family == "arch":
        return _parse_key_value(text, ("Repository",), lambda r: r in OFFICIAL_PACMAN_REPOS)
    return _parse_key_value(text, ("Repository",),
                            lambda r: r.lower() in OFFICIAL_ZYPPER_REPOS)


def lookup_argv(family: str, package: str) -> List[str]:
    if family in ("debian", "ubuntu"):
        return ["apt-cache", "policy", package]
    if family == "fedora":
        return ["dnf", "--cacheonly", "info", package]
    if family == "arch":
        return ["pacman", "-Si", package]
    return ["zypper", "--no-refresh", "info", package]


def lookup_package(family: str, package: str, runner: Optional[Callable] = None) -> dict:
    """Read-only look-up in the local package cache; never installs anything."""
    argv = lookup_argv(family, package)
    result = (runner or safe_exec.run)(argv)
    info = {"package": package, "command": " ".join(argv), "version": None,
            "origin": None, "official": False, "status": "", "detail": ""}
    if not result.found:
        info["detail"] = "%s is not available on this system" % argv[0]
    elif result.timed_out:
        info["detail"] = "lookup timed out"
    elif result.returncode != 0:
        info["detail"] = "package not found in the local cache"
    else:
        info.update(parse_lookup(family, result.stdout))
    info["status"] = OFFICIAL if info["official"] else (
        THIRD_PARTY if info["origin"] else "unknown")
    return info


def attach_lookups(recs: List[Recommendation], runner: Optional[Callable] = None) -> None:
    cache: Dict[tuple, dict] = {}
    for rec in recs:
        if not rec.family or not rec.packages:
            continue
        for package in rec.packages:
            if "<" in package:
                continue  # template such as nvidia-driver-<N>
            key = (rec.family, package)
            if key not in cache:
                cache[key] = lookup_package(rec.family, package, runner)
            rec.lookups.append(cache[key])
