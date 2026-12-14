# Lista de Tareas: 10-operational-context-contract

- [x] **Tarea 1: Plantillas puras de fichas operativas y reglas bajo demanda en skills (`brain_assets`, `renderer`, `compass_skills_assets`)**
  - **Criterio cubierto**: CA-1, CA-2, CA-5, CA-6 (`new-seam-test`).
  - **RED**: Crear `tests/test_operational_context.py` con tests para `render_operations_index_md`, `render_operation_sheet_md` (reexportadas desde `compass_harness.core` y `core.renderer`), preservación de los 13 archivos de `render_project_bundle`, y directrices de consulta selectiva/vigencia/ODD/handoff en `sdd-workflow` y `project-architect`. Verificar fallo inicial.
  - **GREEN**: Implementar `render_operations_index_md` y `render_operation_sheet_md` en `src/compass_harness/templates/brain_assets.py`, reexportarlas en `renderer.py` y `core/__init__.py`, y actualizar `render_sdd_workflow_skill` y `render_project_architect_skill` en `compass_skills_assets.py`.
  - **REFACTOR**: Ejecutar `.venv/bin/pytest tests/test_operational_context.py tests/test_templates_and_skills.py` y verificar verde completo.
  - **Prueba Observada**: `RED: .venv/bin/pytest tests/test_operational_context.py -> exit 2 (ImportError: cannot import name 'render_operation_sheet_md' from 'compass_harness.core'). GREEN: .venv/bin/pytest tests/test_operational_context.py tests/test_templates_and_skills.py -> 17 passed in 0.03s (exit 0).`

- [x] **Tarea 2: Preservación de `docs/brain/operations/` en `compass update` y `compass init`, más aislamiento de dos entornos**
  - **Criterio cubierto**: CA-3, CA-5, CA-6 (`new-seam-test`).
  - **RED**: Añadir tests en `tests/test_operational_context.py` para `plan_update`, doble ejecución de `compass update --apply` (incluyendo `--force`), `compass init --apply` (sin `--force`) sobre proyecto Brownfield con `docs/brain/operations/`, y escenario de dos entornos + worktree limpio sin secretos ni volcado en `handoff.md`. Verificar fallo inicial.
  - **GREEN**: Incorporar `"docs/brain/operations"` a los directorios preservados en `src/compass_harness/core/updater.py::plan_update`.
  - **REFACTOR**: Ejecutar `.venv/bin/pytest tests/test_operational_context.py tests/test_updater.py tests/test_agent_onboarding.py` y verificar verde completo.
  - **Prueba Observada**: `RED: .venv/bin/pytest tests/test_operational_context.py -> 1 failed, 6 passed (AssertionError: 'docs/brain/operations/index.md' not in plan.preserved_files). GREEN: .venv/bin/pytest tests/test_operational_context.py tests/test_updater.py tests/test_agent_onboarding.py -> 29 passed in 0.18s (exit 0).`

- [x] **Tarea 3: Validación determinista offline en `verifier.py` y reporte en `compass status` / `compass check`**
  - **Criterio cubierto**: CA-4, CA-5, CA-6 (`new-seam-test`).
  - **RED**: Añadir tests en `tests/test_operational_context.py` cubriendo proyecto sin `operations/`, proyecto válido con `operations/`, `OPS_INDEX_BLOAT`, `OPS_INDEX_UNLINKED`, `BUDGET_EXCEEDED` en `operations/index.md`, `BROKEN_OPS_LINK`, `INVALID_OPS_SHEET` y `OPS_SECRET_OR_PRIVATE_PATH` (credenciales literales, claves privadas y rutas `/home/...` o `/Users/...`), además de pruebas CLI de `compass status` y `compass check`. Verificar fallo inicial.
  - **GREEN**: Añadir `OPERATIONS_INDEX_MAX_LINES = 80`, `HarnessReport.has_operations_context`, `_verify_operations_context` en `src/compass_harness/core/verifier.py`, y la línea informativa en `src/compass_harness/cli.py::status`.
  - **REFACTOR**: Revisar la claridad y ausencia de duplicación reutilizando `_open_fence_marker` / `_is_fence_close` y ejecutar toda la suite `.venv/bin/pytest -v`.
  - **Prueba Observada**: `RED: .venv/bin/pytest tests/test_operational_context.py -> exit 2 (ImportError: cannot import name 'OPERATIONS_INDEX_MAX_LINES' from 'compass_harness.core.verifier'). GREEN + REFACTOR: .venv/bin/pytest -v -> 86 passed in 0.39s (exit 0).`

- [x] **Tarea 4: Verificación integral de compatibilidad y dogfooding local**
  - **Criterio cubierto**: CA-5, CA-6 (`existing-test`).
  - Ejecutar `.venv/bin/pytest -v`, `.venv/bin/compass check --path /home/carlos/compass-harness` y `.venv/bin/compass status --path /home/carlos/compass-harness` comprobando 0 incidencias y ejecución 100 % offline.
  - **Prueba Observada**: `.venv/bin/pytest -v -> 86 passed in 0.39s (exit 0); .venv/bin/compass check --path /home/carlos/compass-harness -> COMPASS_CHECK_PASSED (exit 0); .venv/bin/compass status --path /home/carlos/compass-harness -> Estado general: HEALTHY, Contexto operativo (operations/): No configurado / Opcional, 10-operational-context-contract: 4/4 tareas completadas (exit 0).`
