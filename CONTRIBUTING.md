# Contributing / Contribuir

**EN**

- Python 3.8+, standard library only. Please do not add dependencies.
- Run the tests: `python3 -m unittest discover -s tests`, then `python3 scripts/build_zipapp.py && python3 dist/driver-scout.pyz selftest`.
- Only `driver_scout/safe_exec.py` may start processes, and only read-only allow-listed commands. No network code, no telemetry, no privilege escalation. `tests/test_static.py` enforces this.
- Recommendations must come from official distro or vendor pages, be labelled "recommendation, not a guarantee", and never mention third-party repositories or scripts. Add a `last_reviewed` date and say whether it was tested.
- Test data must be synthetic. Never commit output from a real machine (serials, MACs, hostnames).
- Keep the GUI logic in pure functions (`build_view_model`) so that it can be tested without a display; the GUI must never execute commands.

**ES**

- Python 3.8+, solo biblioteca estándar. No añadas dependencias.
- Ejecuta las pruebas: `python3 -m unittest discover -s tests`, y luego `python3 scripts/build_zipapp.py && python3 dist/driver-scout.pyz selftest`.
- Solo `driver_scout/safe_exec.py` puede iniciar procesos, y solo comandos de solo lectura de la lista permitida. Sin red, sin telemetría, sin escalada de privilegios.
- Las recomendaciones deben venir de páginas oficiales de la distro o del fabricante y llevar la etiqueta "recomendación, no una garantía".
- Los datos de prueba deben ser sintéticos; nunca subas salidas de una máquina real.
- La interfaz gráfica nunca ejecuta comandos.
