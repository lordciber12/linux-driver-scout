# Security policy / Política de seguridad

**EN** — Driver Scout is read-only by design: it reads system files, runs only allow-listed read-only commands (and only with `--lookup`), never uses `sudo`, has no network code and no telemetry. If you find a way to make it execute something it should not, write to a file path or leak data (serials, MAC addresses, hostname), please report it privately through GitHub's "Report a vulnerability" feature on this repository (Security tab) instead of opening a public issue. Include the version (`python3 -m driver_scout --version`), your distribution and the steps to reproduce.

**ES** — Driver Scout es de solo lectura por diseño: lee archivos del sistema, ejecuta solo comandos de solo lectura de una lista permitida (y solo con `--lookup`), nunca usa `sudo`, no tiene código de red ni telemetría. Si encuentras una forma de hacer que ejecute algo indebido, escriba en una ruta o filtre datos (números de serie, MAC, nombre del equipo), repórtalo en privado con la función "Report a vulnerability" de GitHub (pestaña Security) en lugar de abrir un issue público. Indica la versión, tu distribución y los pasos para reproducirlo.

See `docs/SAFETY.md` for the safety model.
