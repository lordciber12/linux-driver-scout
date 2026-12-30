# Linux Driver Scout

**EN** — A free, open-source (MIT) Linux hardware and driver inventory. It lists PCI and USB devices, shows whether a driver is bound, and explains why with evidence. Python 3.8+, standard library only; no network access, no telemetry.

**ES** — Inventario libre y de código abierto (MIT) de hardware y controladores en Linux. Lista dispositivos PCI y USB, indica si tienen controlador asignado y explica el motivo con evidencias. Python 3.8+, solo biblioteca estándar; sin red ni telemetría.

## Safety / Seguridad

- **Read-only / Solo lectura:** it reads `/sys`, `/proc`, `/lib/modules`, `/etc` and an optional kernel-log text file. Only `safe_exec.py` may start processes (an allow-list of read-only commands, never `sudo`); they run only with `--lookup`. See `docs/SAFETY.md`.
- **Nothing is installed or changed automatically / No instala ni cambia nada automáticamente.**
- **Recommendations only from official distro or vendor sources, always labelled "recommendation, not a guarantee" / Las recomendaciones vienen solo de fuentes oficiales de la distro o del fabricante y se etiquetan como "recomendación, no una garantía".** They are not tested on real hardware.
- Serial numbers, MAC addresses and the hostname are redacted by default; use `--include-serials` to show serials.
  Los números de serie, MAC y el nombre del equipo se ocultan por defecto.

## Run / Uso

```
python3 -m driver_scout scan                  # plain-text table
python3 -m driver_scout scan --json
python3 -m driver_scout scan --root PATH      # read another filesystem tree
python3 -m driver_scout scan --dmesg FILE     # look for firmware-load failures
python3 -m driver_scout scan --html out.html  # self-contained dark HTML report
python3 -m driver_scout scan --lookup         # read-only check of the local package cache
python3 -m driver_scout scan --family debian  # override distro detection (debian|ubuntu|fedora|arch|opensuse)
python3 -m driver_scout plan 0000:01:00.0     # text-only action plan (also vendor:device, or fwupd-lvfs)
python3 -m unittest discover -s tests         # run tests
```

Status: `bound`, `no_driver`, `module_available_not_loaded`, `firmware_missing`, `alternative_available`, `unknown`.
Certainty: `confirmed` (read directly), `inferred` (e.g. a `modules.alias` match), `recommendation` (only on separate recommendation entries, never on a device status).

## Limitations / Limitaciones

- **Tested on synthetic fixtures only / Probado solo con datos sintéticos.**
- Drivers built into the kernel may not appear in `modules.alias`; such devices can be reported as `no_driver` or `unknown` wrongly when no driver link is present.
- The knowledge base is small (about ten entries); package names and source URLs were not opened from the development sandbox. See `docs/RESEARCH.md`.
- `compatibility` and `origin` stay empty until something actually reads them.

## License

MIT, see `LICENSE`.
