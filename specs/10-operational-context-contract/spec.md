# Especificación: 10-operational-context-contract (Contrato Portable de Contexto Operativo Bajo Demanda)

## 1. Contexto y Justificación
En diciembre de 2026 (documentado en `docs/brain/operational-context.md`), la spec de CI/CD de `compass-factory` convirtió la URL de salud de una guía genérica de ejemplo en un requisito de producción porque el agente no tenía un índice operativo claro por entorno y la configuración local no viajaba con un worktree limpio de Git.

El objetivo de esta especificación es formalizar el **contrato portable de contexto operativo bajo demanda** en `compass-harness`, funcionando como fuente única de verdad tanto al abrir un proyecto en Antigravity/Codex/Claude/Cursor como al planificar tareas SDD u ODD desde `compass-factory`, manteniendo:
- `compass check` **100 % offline** (sin red, sin Docker, sin llamadas LLM).
- **Compatibilidad total** con proyectos que no tienen fichas operativas (`docs/brain/operations/`).
- **Cero credenciales ni rutas privadas en Git** y preservación estricta de los presupuestos de contexto.

---

## 2. Requerimientos Funcionales y Criterios de Aceptación (CA)

### CA-1: Convención Opcional y Plantillas Puras de Fichas Operativas (`brain_assets` / `renderer`)
- Formalizar la convención opcional:
  - Sub-índice: `docs/brain/operations/index.md` (enlazado en una sola línea desde `docs/brain/index.md` para mantener aislamiento $O(1)$).
  - Fichas temáticas por capacidad/entorno: `docs/brain/operations/<tema>.md` (o `docs/brain/operations/<entorno>/<tema>.md`).
- Exponer en `compass_harness.templates.brain_assets` y reexportar en `compass_harness.core.renderer` y `compass_harness.core`:
  - `render_operations_index_md(config: ProjectConfig) -> str`: genera la plantilla mínima de `docs/brain/operations/index.md` (`<= 80` líneas) listando tema, tareas aplicables, entorno y enlace relativo a cada ficha, junto a las reglas de uso bajo demanda.
  - `render_operation_sheet_md(topic: str, environment: str, authorized_source: str) -> str`: genera una ficha operativa mínima que incluye:
    - Metadatos explícitos: **Tema**, **Tareas aplicables**, **Entorno** (`environment`), **Fuente autorizada** (`authorized_source`).
    - Clasificación estricta de afirmaciones: **Ejemplo** (ilustrativo, nunca requisito), **Valor declarado** (configuración esperada sin verificación reciente) y **Hecho observado** (con **Fecha**, **Vigencia / TTL** y **Forma de comprobarla**).
    - Reglas de estado (**Ausente**, **Vencido**, **Contradictorio**) y política de seguridad: referencias por **nombre lógico** (`env:...` / `secret:...`), prohibición de credenciales y rutas privadas de usuario en Git, y regla explícita de que un documento del repositorio no concede acceso a una máquina ni autoriza ejecutar comandos.
- Mantener `render_project_bundle(config)` exactamente con los **13 archivos núcleo actuales** para preservar compatibilidad total con repositorios existentes.
- **Vehículo**: `new-seam-test`.

### CA-2: Consulta Selectiva Bajo Demanda y Reglas de Planificación / ODD en Skills
- Actualizar `render_sdd_workflow_skill` y `render_project_architect_skill` en `src/compass_harness/templates/compass_skills_assets.py`:
  1. En planificación SDD y exploración ODD, si existe `docs/brain/operations/index.md`, consultar **únicamente las fichas pertinentes** a la tarea y entorno (p. ej. una tarea de tipografía o copy no carga fichas de despliegue/salud).
  2. Nunca convertir un `ejemplo` en requisito frente a un `hecho observado` vigente del mismo entorno; si un dato decisivo está **ausente**, **vencido** o **contradictorio**, dejar constancia explícita de la incertidumbre y solicitar una comprobación autorizada o aclaración al usuario.
  3. Nunca volcar valores de entorno, secretos ni detalles operativos completos en `docs/brain/handoff.md`: dejar únicamente el estado y un enlace a la ficha cuando corresponda.
- **Vehículo**: `new-seam-test`.

### CA-3: Preservación de Ediciones de Usuario en `compass init` y `compass update`
- Incluir `"docs/brain/operations"` en la lista de carpetas de memoria viva protegidas en `src/compass_harness/core/updater.py::plan_update`.
- `compass update --apply` (incluyendo ejecuciones repetidas y `--force`) actualiza las skills y `AGENTS.md` sin alterar ni sobrescribir ningún archivo existente dentro de `docs/brain/operations/`.
- `compass init --apply` (sin `--force`) sobre un proyecto Brownfield que ya contenga `docs/brain/operations/` preserva íntegramente sus fichas existentes.
- **Vehículo**: `new-seam-test`.

### CA-4: Validación Local Offline en `compass check` y `compass status` (`verifier.py`)
- Añadir `OPERATIONS_INDEX_MAX_LINES = 80` y el campo `has_operations_context: bool = False` en `HarnessReport`.
- Proyectos sin `docs/brain/operations/` superan `compass check` sin cambios ni advertencias (`has_operations_context == False`).
- Cuando exista `docs/brain/operations/` (con `index.md` o fichas `.md`):
  1. `HarnessReport.has_operations_context == True`.
  2. **Aislamiento $O(1)$ en `docs/brain/index.md`**:
     - Si `docs/brain/index.md` contiene `> 1` línea referenciando `operations/`, emitir `CheckIssue(code="OPS_INDEX_BLOAT", path="docs/brain/index.md", ...)`.
     - Si existe `docs/brain/operations/index.md` (o fichas `.md` sin `index.md`) y `docs/brain/index.md` no referencia `operations/index.md`, emitir `CheckIssue(code="OPS_INDEX_UNLINKED", ...)`.
  3. **Presupuesto de líneas**: si `docs/brain/operations/index.md` supera `80` líneas, emitir `CheckIssue(code="BUDGET_EXCEEDED", path="docs/brain/operations/index.md", ...)`.
  4. **Integridad de enlaces locales**: todo enlace Markdown relativo hacia `.md` dentro de `docs/brain/operations/index.md` (fuera de bloques de código cercados y excluyendo URLs `http(s)://`, `mailto:` y anclas `#...`) debe apuntar a un fichero existente en disco; si falta, emitir `CheckIssue(code="BROKEN_OPS_LINK", path="docs/brain/operations/index.md", ...)`.
  5. **Formato mínimo de fichas (`docs/brain/operations/**/*.md` excluyendo `index.md`)**: cada ficha debe declarar entorno (`entorno`/`environment`), fuente autorizada (`fuente autorizada`/`authorized source`) y clasificación de datos (`ejemplo`/`example`, `declarado`/`declared`, `observado`/`observed`); además, si declara algún `observado`/`observed`, debe declarar fecha (`fecha`/`date`) y vigencia (`vigencia`/`ttl`/`validity`). Si falta alguno, emitir `CheckIssue(code="INVALID_OPS_SHEET", ...)`.
  6. **Escaneo offline de secretos y rutas privadas**: en todos los archivos `.md` bajo `docs/brain/operations/`, rechazar con `CheckIssue(code="OPS_SECRET_OR_PRIVATE_PATH", ...)` la presencia de claves privadas (`-----BEGIN ... PRIVATE KEY-----`), tokens reconocibles (`ghp_...`, `github_pat_...`, `sk-...`, `AKIA...`, `xox...`), credenciales literales no marcadas como placeholder lógico, y rutas privadas de usuario (`/home/<usuario>/`, `/Users/<usuario>/`, `C:\Users\<usuario>\`).
- Mostrar el estado `Contexto operativo (operations/)` en `compass status`.
- **Vehículo**: `new-seam-test`.

### CA-5: Compatibilidad, Presupuestos y Ejecución 100 % Offline
- `compass check` y `compass status` permanecen 100 % offline (sin red, sin Docker, sin llamadas LLM).
- Todos los proyectos existentes sin `docs/brain/operations/` y el propio repositorio `compass-harness` superan `compass check` y `pytest` sin regresiones.
- Mantener los presupuestos actuales (`AGENTS.md <= 99`, `handoff.md <= 30`, `design.md <= 80`, `operations/index.md <= 80`).
- **Vehículo**: `existing-test`.

### CA-6: Suite de Regresiones Automatizadas (`tests/test_operational_context.py`)
- Verificar plantillas puras (`render_operations_index_md`, `render_operation_sheet_md`), `render_project_bundle` en 13 rutas y reglas en skills (`sdd-workflow`, `project-architect`).
- Verificar aislamiento entre dos entornos distintos y un worktree limpio sin secretos ni volcado en `handoff.md`.
- Verificar preservación tras ejecutar `compass update --apply` dos veces seguidas y tras `compass init --apply` en proyecto Brownfield.
- Verificar todos los casos de `verify_harness`, `compass status` y `compass check` (proyecto sin fichas, proyecto válido con fichas, `OPS_INDEX_BLOAT`, `OPS_INDEX_UNLINKED`, `BUDGET_EXCEEDED`, `BROKEN_OPS_LINK`, `INVALID_OPS_SHEET`, `OPS_SECRET_OR_PRIVATE_PATH` por secreto y por ruta privada).
- **Vehículo**: `new-seam-test`.

---

## 3. Costuras Públicas de Prueba (*Seams*)
- `compass_harness.core.renderer.render_operations_index_md(config: ProjectConfig) -> str`
- `compass_harness.core.renderer.render_operation_sheet_md(topic: str, environment: str, authorized_source: str) -> str`
- `compass_harness.core.updater.plan_update` / `apply_update`
- `compass_harness.core.installer.apply_installation`
- `compass_harness.core.verifier.verify_harness(root: Path) -> HarnessReport`
- CLI: `compass check`, `compass status`, `compass update`, `compass init`

## 4. Registro de Cobertura Pendiente
- Ningún criterio `manual-only` en esta especificación; todos los criterios CA-1..CA-6 quedan cubiertos por pruebas deterministas en `pytest` y dogfooding CLI.
