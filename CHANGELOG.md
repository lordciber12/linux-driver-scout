# Changelog

## 0.1.0

First public version.

- Read-only inventory of PCI and USB devices from `/sys`, `/proc`, `/lib/modules` and `/etc`, with a status and a certainty (`confirmed` / `inferred`) for each device and the evidence behind it.
- Kernel-log check for firmware-load failures (`--dmesg FILE`).
- Separate recommendations from a small built-in knowledge base of official distro and vendor sources, always labelled "recommendation, not a guarantee" (`--family` to override distro detection).
- Text-only action plans with record-the-state, risks and revert steps (`plan`); Driver Scout never runs them.
- Allow-listed, read-only command runner (`safe_exec.py`, no shell, no privilege escalation) used only by `--lookup`.
- Self-contained dark HTML report (`scan --html FILE`).
- Dark desktop viewer (`gui`, tkinter): summary cards, filter chips, device table, detail tabs, and a consent screen with Copy buttons for the action plan. It executes nothing. `gui --root PATH` reads another tree.
- `selftest` command: checks that the packaged data loads and that the allow-list rejects forbidden commands.
- `scripts/build_zipapp.py`: builds a single-file `dist/driver-scout.pyz`.
- `pyproject.toml` (installable with pip/pipx; the `driver-scout` command).
- Original logo, banner and social-preview SVGs in `assets/`; real screenshots in `docs/images/`.
- Example CI workflow in `ci/github-workflows/tests.yml.example`.
- Knowledge base is now read with `pkgutil`, so it also works from inside the `.pyz`.
