# Linux Driver Scout

**EN** — A free, open-source (MIT) Linux hardware and driver inventory. It lists PCI and USB devices, shows whether a driver is bound, and explains why with evidence. Python 3.8+, standard library only; no network access, no telemetry.

**ES** — Inventario libre y de código abierto (MIT) de hardware y controladores en Linux. Lista dispositivos PCI y USB, indica si tienen controlador asignado y explica el motivo con evidencias. Python 3.8+, solo biblioteca estándar; sin red ni telemetría.

## Safety / Seguridad

- **Read-only / Solo lectura:** it only reads `/sys`, `/proc`, `/lib/modules`, `/etc` and an optional kernel-log text file. It spawns no processes.
- **Nothing is installed or changed automatically / No instala ni cambia nada automáticamente.**
- **Recommendations only from official distro or vendor sources (coming in the next change) / Las recomendaciones vendrán solo de fuentes oficiales de la distro o del fabricante (próximo cambio).**
- Serial numbers, MAC addresses and the hostname are redacted by default; use `--include-serials` to show serials.
  Los números de serie, MAC y el nombre del equipo se ocultan por defecto.

## Run / Uso

```
python3 -m driver_scout scan                  # plain-text table
python3 -m driver_scout scan --json
python3 -m driver_scout scan --root PATH      # read another filesystem tree
python3 -m driver_scout scan --dmesg FILE     # look for firmware-load failures
python3 -m unittest discover -s tests         # run tests
```

Status: `bound`, `no_driver`, `module_available_not_loaded`, `firmware_missing`, `alternative_available`, `unknown`.
Certainty: `confirmed` (read directly), `inferred` (e.g. a `modules.alias` match), `recommendation` (not produced yet).

## Limitations / Limitaciones

- **Tested on synthetic fixtures only / Probado solo con datos sintéticos.**
- Drivers built into the kernel may not appear in `modules.alias`; such devices can be reported as `no_driver` or `unknown` wrongly when no driver link is present.
- `compatibility` and `origin` stay empty until something actually reads them.

## License

MIT, see `LICENSE`.
