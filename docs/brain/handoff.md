# Relevo de compass-harness

- **Rama actual**: `feat/bloque-2-v1.3` (desde `main`), implementando la entrega hermana del Bloque 2 en v1.3.
- **Spec 09 (`09-task-verification-and-criteria`)**: COMPLETADA y aprobada por Auditor independiente read-only (`VERDICT: APPROVED`).
  - `verifier.py` soporta listas (`- [x]`, `* [x]`) y encabezados (`#{1,6} [x]`), ignora bloques cercados (```` ``` ```` / `~~~`) y falla con `UNPARSED_TASK_MARKER` (ruta, línea 1-based, ejemplo) ante marcas no estándar.
  - Skills actualizadas con vocabulario cerrado (`existing-test`, `new-seam-test`, `invariant:<id>`, `visual-check`, `manual-only`), Cobertura Pendiente, alineación ODD y convención `COMPASS_ARTIFACTS_DIR` en `ui-design`.
- **Siguiente paso inmediato**: Ejecutar Spec 10 (`10-operational-context-contract`) en SDD (`spec -> plan -> tasks -> TDD -> Auditoría read-only -> consolidación`) y fusionar en `main`.
- **Verificación local**: `.venv/bin/pytest -v` (`73 passed`) y `.venv/bin/compass check` (`29 completadas validas`, `COMPASS_CHECK_PASSED`).
