"""The ONLY module that starts processes.

Only an allow-list of read-only commands is accepted, each with a fixed set
of argument shapes. Arguments are validated, there is never a shell, the
environment is minimal, every call has a timeout, and privilege escalation
tools are not on the list (asking for one raises ``SafeExecError``).
"""
import re
import shutil
import subprocess
from typing import Dict, List, Optional, Sequence, Tuple

DEFAULT_TIMEOUT = 15.0
MAX_OUTPUT = 2 * 1024 * 1024  # characters kept per stream
_SAFE_PATH = "/usr/sbin:/usr/bin:/sbin:/bin"
_ENV = {"PATH": _SAFE_PATH, "LC_ALL": "C", "LANG": "C"}

# A package name: no leading dash, no shell or option characters.
PKG = "<pkg>"
_PKG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+._:-]{0,99}$")

# command -> allowed argument shapes. PKG stands for one validated package name.
ALLOWED: Dict[str, Tuple[Tuple[str, ...], ...]] = {
    "uname": (("-r",), ("-m",), ("-s",)),
    "lspci": ((), ("-nn",), ("-k",), ("-nnk",)),
    "lsusb": ((), ("-t",)),
    "lsmod": ((),),
    "dmesg": ((), ("--kernel",)),
    "journalctl": (
        ("-k",), ("-k", "-b"), ("-k", "--no-pager"), ("-k", "-b", "--no-pager"),
    ),
    "apt-cache": (("policy", PKG), ("show", PKG)),
    # Cache-only: no metadata download is triggered by these lookups.
    "dnf": (("--cacheonly", "info", PKG),),
    "pacman": (("-Si", PKG), ("-Q", PKG), ("-Q",)),
    "zypper": (("--no-refresh", "info", PKG),),
    "fwupdmgr": (("get-devices",), ("get-updates",), ("get-updates", "--no-metadata-check")),
    "ubuntu-drivers": (("devices",),),
}

# Named only so that asking for them gives a clear error.
FORBIDDEN = frozenset({"sudo", "pkexec", "doas", "su", "run0"})


class SafeExecError(Exception):
    """The requested command or arguments are not on the allow-list."""


class Result:
    def __init__(self, argv: List[str], returncode: Optional[int], stdout: str, stderr: str,
                 found: bool = True, timed_out: bool = False):
        self.argv = argv
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        self.found = found  # False when the program is not installed
        self.timed_out = timed_out

    @property
    def ok(self) -> bool:
        return self.found and not self.timed_out and self.returncode == 0


def validate(argv: Sequence[str]) -> List[str]:
    """Return the argv as a list, or raise SafeExecError."""
    if isinstance(argv, (str, bytes)) or not isinstance(argv, (list, tuple)) or not argv:
        raise SafeExecError("argv must be a non-empty list of strings")
    argv = list(argv)
    for item in argv:
        if not isinstance(item, str) or "\x00" in item or "\n" in item or "\r" in item:
            raise SafeExecError("invalid argument")
    name = argv[0]
    if name in FORBIDDEN:
        raise SafeExecError("privilege escalation is never allowed: %s" % name)
    if name not in ALLOWED:
        raise SafeExecError("command is not on the allow-list: %s" % name)
    args = tuple(argv[1:])
    for shape in ALLOWED[name]:
        if len(shape) != len(args):
            continue
        if all((_PKG_RE.match(a) is not None) if s == PKG else (a == s)
               for s, a in zip(shape, args)):
            return argv
    raise SafeExecError("arguments are not allowed for %s" % name)


def run(argv: Sequence[str], timeout: float = DEFAULT_TIMEOUT) -> Result:
    """Run an allow-listed read-only command. Never uses a shell."""
    argv = validate(argv)
    program = shutil.which(argv[0], path=_SAFE_PATH)
    if program is None:
        return Result(argv, None, "", "", found=False)
    try:
        done = subprocess.run(
            [program] + argv[1:], shell=False, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
            env=dict(_ENV), universal_newlines=True, errors="replace",
        )
    except subprocess.TimeoutExpired:
        return Result(argv, None, "", "", timed_out=True)
    except OSError as exc:
        return Result(argv, None, "", str(exc), found=False)
    return Result(argv, done.returncode, done.stdout[:MAX_OUTPUT], done.stderr[:MAX_OUTPUT])


def self_check() -> List[str]:
    """Return problems found when probing the allow-list (empty list = fine).

    Forbidden commands and malformed arguments must be rejected; a plain
    read-only command must be accepted. Nothing is executed.
    """
    problems = []
    for argv in (["sudo", "ls"], ["pkexec", "ls"], ["rm", "-rf", "/"], ["lspci", "--evil"],
                 ["apt-cache", "policy", "-o"], "uname -r"):
        try:
            validate(argv)
            problems.append("allow-list accepted a forbidden request: %s" % (argv,))
        except SafeExecError:
            pass
    try:
        validate(["uname", "-r"])
    except SafeExecError:
        problems.append("allow-list rejected a read-only command: uname -r")
    return problems
