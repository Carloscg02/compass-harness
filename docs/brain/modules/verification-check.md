# Ficha de Módulo: `verification-check`

- **Ubicación**:
  - `src/compass_harness/core/verifier.py`
  - `src/compass_harness/cli.py` (`@app.command("status")`, `@app.command("check")`)
- **Specs asociadas**:
  - [`specs/05-verification-check/spec.md`](../../../specs/05-verification-check/spec.md)
  - [`specs/09-task-verification-and-criteria/spec.md`](../../../specs/09-task-verification-and-criteria/spec.md)
- **Tests**: [`tests/test_verification_check.py`](../../../tests/test_verification_check.py) (`18 passed`)

---

## 1. Responsabilidad
Auditar de manera determinista (100 % offline, sin red, sin Docker ni llamadas LLM) las invariantes del Meta-Harness Compass sobre cualquier proyecto objetivo para prevenir el deterioro de contexto (*Context Rot*) y los falsos cierres de tareas (*False Completion*):
1. Existencia de los 5 archivos núcleo del Cerebro (`MISSING_BRAIN_FILE`).
2. Presupuesto de líneas en `AGENTS.md` (`< 100` líneas), `docs/brain/handoff.md` (`<= 30` líneas) y `docs/brain/design.md` (`<= 80` líneas) (`BUDGET_EXCEEDED`).
3. Aislamiento $O(1)$ del índice de ADRs en `docs/brain/index.md` (`ADR_INDEX_BLOAT`).
4. Salud de enlaces simbólicos en `.agents/skills`, `.claude/skills`, `.cursor/skills` (`BROKEN_SYMLINK`).
5. Auditoría de tareas en `specs/*/tasks.md` (`_parse_tasks_with_diagnostics` + `_parse_tasks_file`):
   - Reconocimiento de listas (`- [x]`, `* [x]`) y encabezados Markdown (`#{1,6} [x]`), con aislamiento estricto de cuerpo entre tareas.
   - Exclusión de ejemplos dentro de bloques de código cercados (```` ``` ```` y `~~~`).
   - Rechazo explícito de marcas de cierre no reconocidas (`1. [x]`, `+ [x]`, `####### [x]`, `[x]`) mediante `UNPARSED_TASK_MARKER` con ruta, línea 1-based y ejemplo de corrección.
   - Evidencia real de **Prueba Observada** fuera de cercas en toda tarea completada (`MISSING_OBSERVED_PROOF`), rechazando bloques cercados vacíos y marcadores `(pendiente)` / `(pending)`.

---

## 2. API Pública (Seams)
- **Nivel Core (`compass_harness.core.verifier`)**:
  - `SpecProgress`, `CheckIssue`, `HarnessReport`
  - `verify_harness(root: Path) -> HarnessReport`
- **Nivel CLI**:
  - `compass status [--path <dir>]` (`COMPASS_STATUS`, código de salida `0`).
  - `compass check [--path <dir>]` (`COMPASS_CHECK_PASSED` con código `0`, o `COMPASS_CHECK_FAILED` con código `1`).
