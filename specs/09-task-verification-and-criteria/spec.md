# Especificación: 09-task-verification-and-criteria (Verificación de Cierre y Contrato de Criterios)

## 1. Contexto y Justificación
En diciembre de 2026 se reprodujo un falso positivo en `compass check` (documentado en `docs/brain/verification-gaps.md`): las tareas escritas como encabezados Markdown (`### [x] ...`) eran omitidas por `TASK_HEADER_PATTERN` en `src/compass_harness/core/verifier.py`. Esto provocaba dos fallos silenciosos:
1. Un archivo `tasks.md` con tareas completadas sin **Prueba Observada** podía devolver `exit 0` (`PASS`) con `0` tareas auditadas.
2. La evidencia de una tarea escrita como encabezado podía quedar absorbida dentro del cuerpo de la tarea anterior, enmascarando tareas sin prueba.
3. Ejemplos de checkboxes dentro de bloques de código cercados (```` ``` ```` o `~~~`) no se ignoraban.

En paralelo, el acuerdo de arquitectura del Bloque 2 con `compass-factory` requiere que `compass-harness` actúe como **fuente única de verdad** del contrato ligero de criterios de aceptación binarios observables, vehículos de verificación explícitos, registro de cobertura pendiente y convención opcional de capturas selectivas vía `COMPASS_ARTIFACTS_DIR`, manteniendo `compass check` 100 % offline (sin red, sin Docker y sin llamadas LLM) y sin romper proyectos ya instalados.

---

## 2. Requerimientos Funcionales y Criterios de Aceptación (CA)

### CA-1: Soporte de listas y encabezados Markdown en el parser de tareas (`verifier.py`)
- `_parse_tasks_file` debe reconocer tanto tareas en lista (`- [ ]`, `- [x]`, `- [X]`, `* [ ]`, `* [x]`, `* [X]`) como tareas en encabezados Markdown (`#{1,6} [ ]`, `#{1,6} [x]`, `#{1,6} [X]`).
- Tanto `compass status` como `compass check` deben contabilizar correctamente el total de tareas y las tareas completadas en ambos formatos y en documentos con formatos mezclados.
- Cada cabecera de tarea reconocida (abierta o cerrada) delimita estrictamente el final del cuerpo de la tarea anterior, evitando que la **Prueba Observada** de una tarea siguiente sea atribuida a la tarea anterior.
- Las tareas completadas sin **Prueba Observada** válida (ausente, vacía o marcada como `(pendiente)` / `(pending)`) deben reportar `MISSING_OBSERVED_PROOF` en ambos formatos.

### CA-2: Exclusión de bloques de código cercados
- El parser de `tasks.md` debe ignorar cualquier línea contenida dentro de bloques de código cercados con ```` ``` ```` o `~~~` (respetando apertura y cierre de la valla).
- Los ejemplos de `- [x] ...`, `### [x] ...` o `Prueba Observada:` dentro de bloques de código no deben contarse como tareas ni como cabecera válida de evidencia para una tarea real.

### CA-3: Guardarraíl contra falso `PASS` con 0 tareas ante marcas de cierre no estándar
- Si un `tasks.md` contiene fuera de bloques de código una marca de cierre de tarea no reconocida por los formatos soportados (por ejemplo, listas numeradas `1. [x] Demo`, `+ [x] Demo`, `####### [x] Demo` o checkboxes sin marcador `[x] Demo`), `verify_harness` no debe devolver `PASS` ignorándola silenciosamente.
- En ese caso debe emitir un `CheckIssue` con código `UNPARSED_TASK_MARKER` que incluya:
  - Ruta relativa del archivo (`specs/<spec_id>/tasks.md`).
  - Número de línea (1-based).
  - Ejemplo explícito de corrección (p. ej. `- [x] Titulo de tarea` o `### [x] Titulo de tarea`).

### CA-4: Contrato único mínimo de criterios observables y vehículos de verificación en skills
- Actualizar las plantillas de skills renderizadas por `compass init` y `compass update` (`src/compass_harness/templates/compass_skills_assets.py` y `tdd_skill_assets.py`):
  1. **`sdd-workflow`**:
     - Incorporar la plantilla mínima de **Criterios Binarios Observables** con **Vehículo de Verificación** explícito usando exactamente este vocabulario cerrado:
       - `existing-test`: cubierto por un test ya existente del proyecto.
       - `new-seam-test`: requiere crear/ampliar un test nativo del proyecto en una costura pública (*seam*).
       - `invariant:<id>`: verificado por un invariante externo duradero declarado.
       - `visual-check`: verificado mediante comprobación visual / DOM en vivo.
       - `manual-only`: criterio no automatizable en este ciclo (requiere justificación breve).
     - Incluir sección explícita de **Cobertura Pendiente** para registrar todo criterio `manual-only` o hueco no cubierto automáticamente.
     - Documentar la **alineación con trackers ODD** (mismo vocabulario de criterios y vehículos en flujos ligeros) para que `compass-factory` reutilice el contrato sin duplicarlo.
     - Alinear la **Rúbrica del Auditor Subagent** (Punto 1: Trazabilidad) para verificar que cada criterio tiene vehículo válido, que las aserciones prueban el resultado observable (sin acoplarse a texto no fijado) y que toda cobertura pendiente está declarada.
     - Documentar el formato canónico de tareas (`- [ ]` / `- [x]` + `- **Prueba Observada**: ...`) e indicar el soporte de encabezados y el rechazo de marcas malformadas en `compass check`.
  2. **`tdd`**:
     - Conservar íntegra la referencia oficial de Matt Pocock y añadir una nota breve de mapeo con el contrato de vehículos de Compass (`existing-test`, `new-seam-test`) reforzando aserciones sobre resultados observables.
  3. **`ui-design`**:
     - Añadir en la sección de *Agent Eyes* la convención opcional de **capturas selectivas para `visual-check` vía `COMPASS_ARTIFACTS_DIR`**: cuando la variable exista, guardar 1–2 capturas selectivas del estado solicitado sin información privada; cuando no exista, mantener el flujo normal sin error ni directorios residuales.

### CA-5: Compatibilidad hacia atrás y ejecución 100 % offline
- `compass check` y `compass status` siguen ejecutándose 100 % offline (sin red, sin Docker, sin llamadas LLM).
- Los repositorios y `specs/*/tasks.md` válidos existentes (incluido el propio `compass-harness`) siguen pasando `compass check` sin cambios forzosos ni falsos negativos.
- `compass update` propaga las skills actualizadas sin modificar ningún archivo de `docs/brain/`, `specs/` ni `guides/`.

### CA-6: Regresiones automatizadas (TDD)
- Añadir regresiones de `verify_harness` y de CLI (`compass status` y `compass check`) en `tests/test_verification_check.py` cubriendo:
  1. Tareas abiertas y cerradas en lista (`- [ ]`, `- [x]`) y en encabezados (`### [x]`, `## [ ]`).
  2. Formatos mezclados en un mismo `tasks.md`.
  3. Evidencia vacía o `(pendiente)` / `(pending)` en ambos formatos.
  4. Evidencia de una tarea siguiente (encabezado o lista) que no satisface la tarea anterior sin prueba.
  5. Ejemplos dentro de bloques de código cercados (```` ``` ```` y `~~~`) ignorados.
  6. Marca de cierre no estándar (`1. [x] ...`, `[x] ...`) produciendo `UNPARSED_TASK_MARKER` con archivo, línea y ejemplo de corrección.
  7. Preservación de documentos válidos existentes.
- Añadir pruebas en `tests/test_templates_and_skills.py` verificando la presencia del vocabulario exacto de vehículos, registro de cobertura pendiente, alineación ODD, rúbrica actualizada y convención `COMPASS_ARTIFACTS_DIR` en las skills generadas.

---

## 3. Costuras Públicas de Prueba (*Seams*)
- `compass_harness.core.verifier.verify_harness(root: Path) -> HarnessReport`
- CLI: `compass check --path <dir>` y `compass status --path <dir>`
- `compass_harness.core.renderer.render_project_bundle(config: ProjectConfig) -> dict[str, str]`
- `compass_harness.core.updater.apply_update(root: Path, config: ProjectConfig, force: bool = False) -> UpdateResult`

## 4. Registro de Cobertura Pendiente
- Ningún criterio `manual-only` en esta especificación; todos los criterios CA-1..CA-6 quedan cubiertos por tests deterministas en `pytest` y dogfooding CLI.
