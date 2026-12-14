# Relevo de compass-harness

- **Estado**: Entrega hermana del **Bloque 2 (v1.3)** completada e integrada en `main` (`Spec 09` y `Spec 10` con Auditoría independiente read-only `APPROVED`).
- **Spec 09 (`09-task-verification-and-criteria`)**: `verifier.py` soporta listas (`- [x]`, `* [x]`) y encabezados (`#{1,6} [x]`), ignora bloques cercados y rechaza marcas no estándar (`UNPARSED_TASK_MARKER`); skills unifican el contrato mínimo de criterios, 5 vehículos, Cobertura Pendiente, ODD y `COMPASS_ARTIFACTS_DIR`.
- **Spec 10 (`10-operational-context-contract`)**: Plantillas opcionales `docs/brain/operations/`, reglas selectivas en skills, preservación en `init`/`update` y validación offline en `compass check` (enlaces, formato, presupuesto y detección de secretos/rutas privadas).
- **Siguiente paso sugerido**: Sincronizar `compass-factory` con las nuevas skills/verificaciones (`phase-bloque-2-verificacion-criterio` y `contexto-operativo-bajo-demanda`) o abordar la propuesta futura ODD + RDD.
- **Verificación local**: `.venv/bin/pytest -v` (`86 passed`) y `.venv/bin/compass check` (`33 completadas validas`, `COMPASS_CHECK_PASSED`).
