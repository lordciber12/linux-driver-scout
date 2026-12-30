<p align="center"><img src="assets/banner.svg" alt="Linux Driver Scout" width="100%"></p>

<p align="center">
  <img src="assets/logo.svg" alt="Linux Driver Scout logo" width="96" height="96">
</p>

<p align="center">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-3fb950">
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-d29922">
  <img alt="Platform: Linux" src="https://img.shields.io/badge/platform-Linux-22d3ee">
  <img alt="Free" src="https://img.shields.io/badge/price-free-8b5cf6">
</p>

# Linux Driver Scout

**EN** — A free, open-source (MIT) Linux hardware and driver inventory. It lists PCI and USB devices, shows whether a driver is bound, explains why with evidence, and, separately and clearly labelled, offers *recommendations* from official sources. It is **read-only**: it never installs, changes or runs anything for you. Python 3.8+, standard library only; no network access, no telemetry.

**ES** — Inventario libre y de código abierto (MIT) de hardware y controladores en Linux. Lista dispositivos PCI y USB, indica si tienen controlador asignado, explica el motivo con evidencias y, por separado y claramente etiquetadas, ofrece *recomendaciones* de fuentes oficiales. Es de **solo lectura**: no instala, cambia ni ejecuta nada por ti. Python 3.8+, solo biblioteca estándar; sin red ni telemetría.

## Download / Descargar

| | |
| --- | --- |
| **ZIP** | https://github.com/lordciber12/linux-driver-scout/archive/refs/heads/main.zip |
| **git** | `git clone https://github.com/lordciber12/linux-driver-scout.git` |
| **Run without installing / Ejecutar sin instalar** | `python3 -m driver_scout gui` (inside the folder / dentro de la carpeta) |
| **pipx (optional / opcional)** | `pipx install git+https://github.com/lordciber12/linux-driver-scout` then / luego `driver-scout gui` |
| **Single file / Un solo archivo** | `python3 scripts/build_zipapp.py` creates / crea `dist/driver-scout.pyz`; run / ejecutar `python3 dist/driver-scout.pyz scan` |

There is no published release yet, so there are no checksums to list. / Todavía no hay una versión publicada, así que no hay sumas de verificación que mostrar.

Quick start / Inicio rápido:

```
python3 -m driver_scout scan                  # plain-text table / tabla de texto
python3 -m driver_scout scan --html report.html
python3 -m driver_scout gui                   # desktop window / ventana de escritorio
python3 -m driver_scout selftest              # sanity check / comprobación interna
python3 -m driver_scout gui --root tests/fixtures/system   # read another tree / leer otro árbol
```

The window needs `tkinter` (Debian/Ubuntu: `python3-tk`) and a graphical session. Without them, `gui` prints a clear message and suggests `scan --html report.html`. / La ventana necesita `tkinter` y una sesión gráfica; si faltan, `gui` lo explica y sugiere `scan --html report.html`.

## Features / Características

- **Inventory with evidence / Inventario con evidencias:** PCI and USB devices; bound driver; candidate kernel modules from `modules.alias`; firmware-load failures from a kernel-log file.
- **Status + certainty / Estado + certeza:** `bound`, `no_driver`, `module_available_not_loaded`, `firmware_missing`, `alternative_available`, `unknown`; certainty `confirmed` (read directly) or `inferred`. Recommendations carry their own certainty, `recommendation`, and never change a device status.
- **Recommendations (not certain) / Recomendaciones (no seguras):** small built-in knowledge base of official distro or vendor packages for Debian, Ubuntu, Fedora, Arch and openSUSE families, labelled "recommendation, not a guarantee".
- **Manual action plans / Planes manuales:** text with record-the-state, risks (Secure Boot/MOK, DKMS, reboot...) and revert steps.
- **Three views / Tres vistas:** text table / JSON, self-contained dark HTML report, dark desktop window.
- **Redaction / Redacción:** serial numbers, MAC addresses and hostname are hidden by default.
- **Single file / Un archivo:** optional `.pyz` built with the standard `zipapp` module.

## Visual tour / Recorrido visual

Real screenshots, taken by `scripts/capture_gui_screenshot.py` (the real window under a virtual X server, Xvfb) on the **synthetic fixture tree** in `tests/fixtures`, with the distro family forced to Debian. They are not from a real machine and there is no window manager, so there are no title bars. / Capturas reales de la ventana real bajo un servidor X virtual (Xvfb) sobre el árbol **sintético** de `tests/fixtures`, con la familia Debian forzada. No son de una máquina real y no hay gestor de ventanas.

![Desktop window / Ventana de escritorio](docs/images/gui-real.png)

![Recommendation tab, labelled "recommendation, not a guarantee" / Pestaña de recomendación](docs/images/gui-recommendation-real.png)

![Consent screen / Pantalla de consentimiento](docs/images/gui-consent-real.png)

![Commands with Copy buttons / Comandos con botones Copiar](docs/images/gui-commands-real.png)

HTML report (`scan --html`), rendered once with headless Chromium from the same synthetic tree / Informe HTML, renderizado una vez con Chromium sin interfaz, del mismo árbol sintético:

![HTML report / Informe HTML](docs/images/report-real.png)

## How it works / Safety model

1. **Read-only.** It reads `/sys`, `/proc`, `/lib/modules`, `/etc` and an optional kernel-log text file. / Solo lee.
2. **Allow-listed commands.** Only `driver_scout/safe_exec.py` can start a process: fixed read-only commands with validated arguments, no shell, fixed environment, timeouts. Used only by `--lookup`. / Solo una lista cerrada de comandos de lectura.
3. **No `sudo`, ever.** Privilege-escalation tools are refused by the allow-list and a test scans the code for them. / Nunca se usa `sudo`.
4. **Plans are text.** The window and the CLI show commands for *you* to read and run yourself; the Copy buttons only fill the clipboard. / Los planes son texto.
5. **Revert steps.** Every plan says how to record the current state and how to undo the change. / Cada plan incluye cómo revertir.
6. **Official sources only.** Recommendations name official distro or vendor packages; third-party repositories, PPAs, AUR and downloaded scripts are never suggested. Source links are shown but never opened by the tool. / Solo fuentes oficiales.
7. **Redaction.** Serials, MACs and hostname are redacted unless you pass `--include-serials`. / Redacción por defecto.
8. **No network, no telemetry.** Tests fail if network modules are imported.

Details: [docs/SAFETY.md](docs/SAFETY.md).

## Prior art & how this differs / Trabajos previos y en qué se diferencia

Driver Scout stands on the shoulders of good tools and does not replace them. Descriptions are from general knowledge and were not re-checked against current documentation from the development sandbox; see [docs/RESEARCH.md](docs/RESEARCH.md) and check upstream. / Driver Scout complementa a estas herramientas; las descripciones son de conocimiento general y no se verificaron de nuevo contra su documentación actual.

| Tool | What it is good at | Where Driver Scout differs |
| --- | --- | --- |
| `ubuntu-drivers` | Finds and installs recommended drivers on Ubuntu | Read-only, several distro families, never installs |
| Manjaro `mhwd` | Hardware detection and driver packages on Manjaro | Not tied to one distro |
| Linux Mint Driver Manager | Friendly GUI to pick drivers on Mint/Ubuntu | Evidence and certainty first; no installer |
| `hw-probe` + linux-hardware.org | Community database of hardware probes | Fully offline; nothing is uploaded |
| `hwinfo` | Very detailed hardware probing | Explains *why* a driver is missing and what is uncertain |
| `inxi` | Readable system summaries | Per-device status, evidence and manual plan |
| `lshw` | Full hardware tree | Focus on driver state and next steps |
| fwupd / LVFS | Firmware updates from vendors | Only points to it as a system-level suggestion |

Driver Scout is read-only, multi-distro and evidence/certainty-first, and is meant to be used **alongside** these tools.

## Honest limitations / Limitaciones honestas

What **was** tested / Lo que **sí** se probó:

- The unit tests (`python3 -m unittest discover -s tests`) on **synthetic fixtures** only, with **Python 3.13** only.
- `selftest`, and building and running `dist/driver-scout.pyz`, in the same sandbox.
- The GUI under Xvfb (no window manager) on the synthetic fixture tree, and the view-model without Tk in unit tests.
- A local `pip install .` into a throw-away virtual environment.
- The HTML report rendered once with headless Chromium.

What was **not** tested / Lo que **no** se probó:

- Any real distribution, real hardware, or a real `/sys` tree.
- Python 3.8 to 3.12 (the code is written to be 3.8-compatible, but that was not run).
- The GUI on a real desktop (GNOME, KDE, Wayland, high-DPI), or on other themes.
- The package-cache lookups (`--lookup`) against real `apt`, `dnf`, `pacman` or `zypper`.
- `pipx install` from the git URL.
- That recommended package names exist and that the source links open or are still correct: the links were **not opened**.
- Recommendations on real hardware (all are marked `tested: false`).

Other limits: drivers built into the kernel may not appear in `modules.alias`, so such a device can be reported as `no_driver` or `unknown` wrongly; the knowledge base is small (about ten entries); `compatibility` and `origin` stay "not read" until something actually reads them. / Otros límites: los controladores integrados en el kernel pueden no aparecer en `modules.alias`; la base de conocimiento es pequeña; `compatibility` y `origin` quedan "no leído" hasta que algo los lea.

## Contributing / Security / License

- [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md) · [LICENSE](LICENSE) (MIT)
- Example CI workflow: [ci/github-workflows/tests.yml.example](ci/github-workflows/tests.yml.example)

---

© 2026 Anthony Atencio / Elementx Corporation. MIT License.

**EN** — Independent project, not affiliated with any third party mentioned here. Names of tools and distributions belong to their owners.
**ES** — Proyecto independiente, no afiliado a ningún tercero mencionado aquí. Los nombres de herramientas y distribuciones pertenecen a sus propietarios.
