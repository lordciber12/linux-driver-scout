import os
import shutil
import tempfile

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
SYSTEM = os.path.join(FIXTURES, "system")
DMESG = os.path.join(FIXTURES, "dmesg_firmware.txt")


def materialize_system():
    """Copy the synthetic tree to a temp dir, turning driver_name files into
    driver symlinks. Returns (root, cleanup)."""
    tmp = tempfile.mkdtemp(prefix="scout-fixture-")
    root = os.path.join(tmp, "root")
    shutil.copytree(SYSTEM, root)
    for current, _dirs, files in os.walk(root):
        if "driver_name" in files:
            name_path = os.path.join(current, "driver_name")
            with open(name_path) as handle:
                name = handle.read().strip()
            os.remove(name_path)
            os.symlink("../../../../bus/pci/drivers/" + name, os.path.join(current, "driver"))
    return root, lambda: shutil.rmtree(tmp, ignore_errors=True)


def read(path):
    with open(path) as handle:
        return handle.read()
