#!/usr/bin/env python3
"""Build a single-file ``dist/driver-scout.pyz`` with the standard-library zipapp module.

    python3 scripts/build_zipapp.py            # writes dist/driver-scout.pyz
    python3 dist/driver-scout.pyz selftest     # checks the packaged data and the allow-list
    python3 dist/driver-scout.pyz scan

Only the ``driver_scout`` package (including its data file) is packed; no
dependencies are needed or downloaded.
"""
import argparse
import os
import shutil
import sys
import tempfile
import zipapp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY = "import sys\nfrom driver_scout.cli import main\n\nsys.exit(main())\n"


def build(target: str) -> str:
    source = os.path.join(ROOT, "driver_scout")
    if not os.path.isfile(os.path.join(source, "data", "recommendations.json")):
        raise SystemExit("error: driver_scout/data/recommendations.json is missing")
    stage = tempfile.mkdtemp(prefix="scout-zipapp-")
    try:
        shutil.copytree(source, os.path.join(stage, "driver_scout"),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        with open(os.path.join(stage, "__main__.py"), "w", encoding="utf-8") as handle:
            handle.write(ENTRY)  # own entry point so the exit code of main() is kept
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        zipapp.create_archive(stage, target, interpreter="/usr/bin/env python3", compressed=True)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-o", "--output", default=os.path.join(ROOT, "dist", "driver-scout.pyz"))
    args = parser.parse_args()
    path = build(args.output)
    print("built %s (%d bytes)" % (path, os.path.getsize(path)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
