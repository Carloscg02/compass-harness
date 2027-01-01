# Ficha de Módulo: `verification-check`

- **Ubicación**:
  - `src/compass_harness/core/verifier.py`
  - `src/compass_harness/cli.py` (`@app.command("status")`, `@app.command("check")`)
- **Specs asociadas**:
  - [`specs/05-verification-check/spec.md`](../../../specs/05-verification-check/spec.md)
  - [`specs/09-task-verification-and-criteria/spec.md`](../../../specs/09-task-verification-and-criteria/spec.md)
  - [`specs/10-operational-context-contract/spec.md`](../../../specs/10-operational-context-contract/spec.md)
- **Tests**: [`tests/test_verification_check.py`](../../../tests/test_verification_check.py) (`18 passed`) y [`tests/test_operational_context.py`](../../../tests/test_operational_context.py) (`13 passed`)

---

## 1. Responsabilidad
Auditar de manera determinista (100 % offline, sin red, sin Docker ni llamadas LLM) las invariantes del Meta-Harness Compass sobre cualquier proyecto objetivo para prevenir el deterioro de contexto (*Context Rot*) y los falsos cierres de tareas (*False Completion*):
1. Existencia de los 5 archivos núcleo del Cerebro (`MISSING_BRAIN_FILE`).
2. Presupuesto de líneas en `AGENTS.md` (`< 100` líneas), `docs/brain/handoff.md` (`<= 30` líneas), `docs/brain/design.md` (`<= 80` líneas) y `docs/brain/operations/index.md` (`<= 80` líneas) (`BUDGET_EXCEEDED`).
3. Aislamiento $O(1)$ del índice de ADRs en `docs/brain/index.md` (`ADR_INDEX_BLOAT`).
4. Salud de enlaces simbólicos en `.agents/skills`, `.claude/skills`, `.cursor/skills` (`BROKEN_SYMLINK`).
5. Auditoría de tareas en `specs/*/tasks.md` (`_parse_tasks_with_diagnostics` + `_parse_tasks_file`):
   - Reconocimiento de listas (`- [x]`, `* [x]`) y encabezados Markdown (`#{1,6} [x]`), con aislamiento estricto de cuerpo entre tareas.
   - Exclusión de ejemplos dentro de bloques de código cercados (```` ``` ```` y `~~~`).
   - Rechazo explícito de marcas de cierre no reconocidas (`1. [x]`, `+ [x]`, `####### [x]`, `[x]`) mediante `UNPARSED_TASK_MARKER` con ruta, línea 1-based y ejemplo de corrección.
   - Evidencia real de **Prueba Observada** fuera de cercas en toda tarea completada (`MISSING_OBSERVED_PROOF`), rechazando bloques cercados vacíos y marcadores `(pendiente)` / `(pending)`.
6. Validación opcional de contexto operativo en `docs/brain/operations/` (`_verify_operations_context`, activo solo si existe `index.md` o fichas `.md`):
   - Aislamiento $O(1)$ y enlace desde `docs/brain/index.md` (`OPS_INDEX_BLOAT`, `OPS_INDEX_UNLINKED`).
   - Enlaces locales `.md` desde `operations/index.md` fuera de cercas (`BROKEN_OPS_LINK`).
   - Esquema mínimo de ficha operativa (`INVALID_OPS_SHEET`: entorno, fuente autorizada, clasificación y fecha/vigencia para hechos observados).
   - Escaneo offline de claves privadas, tokens, credenciales literales y rutas privadas de usuario (`OPS_SECRET_OR_PRIVATE_PATH`).

---

## 2. API Pública (Seams)
- **Nivel Core (`compass_harness.core.verifier`)**:
  - `SpecProgress`, `CheckIssue`, `HarnessReport`
  - `verify_harness(root: Path) -> HarnessReport`
- **Nivel CLI**:
  - `compass status [--path <dir>]` (`COMPASS_STATUS`, código de salida `0`).
  - `compass check [--path <dir>]` (`COMPASS_CHECK_PASSED` con código `0`, o `COMPASS_CHECK_FAILED` con código `1`).

## Preparación antes de delegar

[Spec 11](../../../specs/11-preparacion/spec.md) · [Pruebas](../../../tests/test_preparation.py)

Usar `compass check --path RUTA` con el CLI actualizado. Los avisos de `verify_harness(...).warnings` son independientes de los errores documentales. No alteran el código de salida. No hay que ejecutar `compass update` para verlos. No se ejecutan scripts ni se instala nada.

- **COMMAND_DRIFT**. Contrastar tests, lint o navegador de .compass/config.json con los declarados en docs/brain/architecture.md. Si uno declara N/A y el otro Playwright, decidir cuál refleja el proyecto antes de regenerar instrucciones.
- **NPM_MANIFEST_MISSING**, **NPM_SCRIPT_MISSING**, **NPM_PATH_UNCHECKED**. Revisar el manifiesto y scripts del directorio indicado. Se comprueban formas simples de npm test, npm run, npm --prefix relativo y cd inicial. No se interpreta shell general. Un monorepo puede requerir inspección manual.
- **CHECK_STACK_MISMATCH**. Revisar los valores Python heredados en proyectos Node. Es una heurística. No se obliga a usar una tecnología.
- **INVALID_PREPARATION_DATA**. Revisar si la fuente indicada se puede leer y tiene el formato esperado.

La ausencia de un aviso no demuestra que estén instalados los binarios, que se haya ejecutado la prueba ni que el plan del operador coincida con la documentación. En Factory 81, contrastar con `factory config --repo RUTA --checks` y después con los resultados reales de verificación.

## Análisis estático reutilizable

Una convención como «el dominio depende de puertos» se puede expresar en el código y comprobar con el linter del proyecto. La meta es poder trasladar el método a otros repositorios, aunque cambien el lenguaje, las capas y las herramientas.

- **Hoy, Harness 11** compara los comandos declarados. `compass check` no instala Ruff, no activa reglas hexagonales ni demuestra que se haya ejecutado el lint.
- **El producto** elige la frontera, las rutas y las reglas versionadas. En Factory, prohibir un import de adaptadores desde el dominio es un ejemplo. En el propio Harness la frontera relevante sería que la lógica de dominio no dependiera de la CLI.
- **Factory** puede devolver un diagnóstico al constructor tras una edición compatible. Verify ejecuta el comando del proyecto independientemente del aviso. Un resultado limpio solo acredita las reglas activas y los archivos cubiertos.

**Prueba previa a compartir una configuración.** Conservar un ejemplo permitido, otro prohibido y otro fuera del ámbito. Comprobar el resultado del linter con la regla apagada y encendida, inspeccionar qué recibe el modelo y repetir el comando final dejando el defecto presente. Al corregirlo debe pasar. Registrar versión de la herramienta, configuración, archivos cubiertos y límites de la prueba.

**Estado observado.** Factory `75e76d1` usaba Ruff general. Su ensayo aislado de TID251 funcionó con un modelo simulado. Falta validar la adopción en el producto y repetir el patrón en un segundo repositorio compatible antes de proponer una plantilla optativa. El estado operativo se mantiene en el [relevo de Factory](https://github.com/Carloscg02/compass-factory/blob/master/docs/brain/handoff.md).
