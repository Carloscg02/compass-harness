# Ficha de Módulo: `operational-context` (Contexto Operativo Bajo Demanda)

- **Ubicación**:
  - `src/compass_harness/templates/brain_assets.py` (`render_operations_index_md`, `render_operation_sheet_md`)
  - `src/compass_harness/core/renderer.py` (reexportación pública, manteniendo `render_project_bundle` en 13 rutas)
  - `src/compass_harness/templates/compass_skills_assets.py` (`sdd-workflow`, `project-architect`)
  - `src/compass_harness/core/updater.py` (preservación de `docs/brain/operations` en `plan_update`)
  - `src/compass_harness/core/verifier.py` (`_verify_operations_context`, `OPERATIONS_INDEX_MAX_LINES = 80`)
- **Spec asociada**: [`specs/10-operational-context-contract/spec.md`](../../../specs/10-operational-context-contract/spec.md)
- **Tests**: [`tests/test_operational_context.py`](../../../tests/test_operational_context.py) (`13 passed`)

---

## 1. Responsabilidad
Proveer el contrato portable y opcional de contexto operativo bajo demanda (`docs/brain/operations/index.md` + `docs/brain/operations/<tema>.md`) sin cargarlo por defecto en cada conversación ni almacenar secretos o rutas privadas en Git:
1. **Plantillas puras opcionales**: `render_operations_index_md(config)` (`<= 80` líneas) y `render_operation_sheet_md(topic, environment, authorized_source)` distinguen **Ejemplo**, **Valor declarado** y **Hecho observado** (con `Fecha`, `Vigencia` y `Verificacion`), reglas de manejo para datos **Ausente**, **Vencido** y **Contradictorio**, y referencias por nombre lógico (`env:...`, `secret:...`).
2. **Consulta selectiva en skills**: `sdd-workflow` y `project-architect` instruyen consultar únicamente las fichas pertinentes en planificación SDD y exploración ODD, no promover un ejemplo sobre una observación vigente del mismo entorno y no volcar datos de entorno en `docs/brain/handoff.md`.
3. **Preservación y auditoría offline**: `compass init` (sin `--force`) y `compass update` preservan `docs/brain/operations/**`; `compass check` valida aislamiento $O(1)$ (`OPS_INDEX_BLOAT`, `OPS_INDEX_UNLINKED`), presupuesto de líneas (`BUDGET_EXCEEDED`), enlaces relativos (`BROKEN_OPS_LINK`), esquema de ficha (`INVALID_OPS_SHEET`) y ausencia de secretos o rutas privadas (`OPS_SECRET_OR_PRIVATE_PATH`).

---

## 2. API Pública (Seams)
- `compass_harness.core.renderer.render_operations_index_md(config: ProjectConfig) -> str`
- `compass_harness.core.renderer.render_operation_sheet_md(topic: str, environment: str, authorized_source: str) -> str`
- `HarnessReport.has_operations_context: bool` y `verify_harness(root: Path) -> HarnessReport`
