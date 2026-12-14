# Lista de Tareas: 09-task-verification-and-criteria

- [x] **Tarea 1: Soporte de encabezados Markdown y aislamiento estricto de cuerpo en `_parse_tasks_file` (`verifier.py`)**
  - **Criterio cubierto**: CA-1, CA-5, CA-6 (`new-seam-test`).
  - **RED**: Añadir tests en `tests/test_verification_check.py` para tareas `### [x]` / `## [ ]` (con y sin prueba observada), formatos mezclados (`- [x]` + `### [x]`), evidencia vacía/`(pendiente)`/`(pending)` y evidencia de tarea siguiente que no contamina la anterior, tanto en `verify_harness` como en `compass status` / `compass check`. Verificar que fallan antes del cambio.
  - **GREEN**: Actualizar `TASK_HEADER_PATTERN` en `src/compass_harness/core/verifier.py` para aceptar `-`, `*` y `#{1,6}`, manteniendo la delimitación exacta entre tareas.
  - **REFACTOR**: Confirmar que todos los tests de `tests/test_verification_check.py` pasan en verde.
  - **Prueba Observada**:
    ```bash
    /home/carlos/compass-harness/.venv/bin/pytest tests/test_verification_check.py -v
    ```
    - RED: `FAILED tests/test_verification_check.py::test_verify_harness_parses_markdown_heading_tasks_and_mixed_formats`, `test_verify_harness_detects_missing_or_empty_proof_in_heading_tasks`, `test_verify_harness_isolates_task_body_from_following_task_proof` (`3 failed, 13 passed in 0.14s`).
    - GREEN: `16 passed in 0.29s`.

- [x] **Tarea 2: Exclusión de bloques de código cercados y detección `UNPARSED_TASK_MARKER` (`verifier.py`)**
  - **Criterio cubierto**: CA-2, CA-3, CA-5, CA-6 (`new-seam-test`).
  - **RED**: Añadir tests en `tests/test_verification_check.py` para bloques de código cercados (```` ``` ```` y `~~~`) con ejemplos de `- [x]`, `### [x]` y `Prueba Observada:` falsa, más marcas no estándar (`1. [x] Demo`, `[x] Demo`, `+ [x] Demo`) esperando `UNPARSED_TASK_MARKER` con archivo, número de línea y ejemplo de corrección. Verificar que fallan antes del cambio.
  - **GREEN**: Implementar `_parse_tasks_with_diagnostics` con máquina de estados para cercas (```` ``` ```` y `~~~`), wrapper `_parse_tasks_file` compatible, validación de `Prueba Observada` no cercada y emisión de `UNPARSED_TASK_MARKER` en `verify_harness`.
  - **REFACTOR**: Verificar limpieza de helpers y regresión completa en `tests/test_verification_check.py`.
  - **Prueba Observada**:
    ```bash
    /home/carlos/compass-harness/.venv/bin/pytest tests/test_verification_check.py -v
    ```
    - RED: `FAILED tests/test_verification_check.py::test_verify_harness_ignores_fenced_code_blocks_in_tasks_md`, `test_verify_harness_reports_unparsed_closed_task_markers_with_line_and_example` (`2 failed, 16 passed in 0.15s`).
    - GREEN: `18 passed in 0.10s`.

- [x] **Tarea 3: Contrato mínimo de criterios, vehículos, cobertura pendiente, alineación ODD y `COMPASS_ARTIFACTS_DIR` en skills**
  - **Criterio cubierto**: CA-4, CA-5, CA-6 (`new-seam-test`).
  - **RED**: Añadir tests en `tests/test_templates_and_skills.py` comprobando en las skills renderizadas: vocabulario cerrado (`existing-test`, `new-seam-test`, `invariant:<id>`, `visual-check`, `manual-only`), registro de cobertura pendiente, alineación ODD, trazabilidad de vehículo y aserciones observables en la Rúbrica del Auditor, formato de `tasks.md` y convención opcional `COMPASS_ARTIFACTS_DIR` en `ui-design`. Verificar que fallan antes del cambio.
  - **GREEN**: Actualizar `render_sdd_workflow_skill`, `render_ui_design_skill` en `src/compass_harness/templates/compass_skills_assets.py` y `TDD_SKILL_MD` en `src/compass_harness/templates/tdd_skill_assets.py`.
  - **REFACTOR**: Verificar que `len(bundle) == 13`, el frontmatter YAML y todas las pruebas de `test_templates_and_skills.py` y `test_updater.py` pasan.
  - **Prueba Observada**:
    ```bash
    /home/carlos/compass-harness/.venv/bin/pytest tests/test_templates_and_skills.py tests/test_updater.py -v
    ```
    - RED (`test_templates_and_skills.py`): `FAILED test_sdd_workflow_skill_defines_criteria_vehicles_and_odd_alignment`, `test_tdd_and_ui_design_skills_map_vehicles_and_artifacts_dir` (`2 failed, 11 passed in 0.06s`).
    - GREEN (`test_templates_and_skills.py` + `test_updater.py`): `27 passed in 0.11s`.

- [x] **Tarea 4: Verificación integral de compatibilidad, CLI y dogfooding local**
  - **Criterio cubierto**: CA-5, CA-6 (`existing-test`).
  - Ejecutar `.venv/bin/pytest -v` sobre toda la suite y `.venv/bin/compass check --path /home/carlos/compass-harness` más `.venv/bin/compass status --path /home/carlos/compass-harness` y verificar que `compass update --apply` sobre un proyecto inicializado propaga las nuevas skills preservando `docs/brain/`.
  - **Prueba Observada**:
    ```bash
    /home/carlos/compass-harness/.venv/bin/pytest -v
    /home/carlos/compass-harness/.venv/bin/compass check --path /home/carlos/compass-harness
    /home/carlos/compass-harness/.venv/bin/compass status --path /home/carlos/compass-harness
    ```
    - `.venv/bin/pytest -v`: `73 passed in 0.27s`.
    - `.venv/bin/compass check --path /home/carlos/compass-harness`: `=== COMPASS_CHECK_PASSED ===` (`Tareas con Prueba Observada auditadas: 28 completadas validas`, exit code 0).
    - `.venv/bin/compass status --path /home/carlos/compass-harness`: `Estado general: HEALTHY`, todas las specs (`01`–`09`) contabilizadas correctamente.
    - `compass update --apply --force` sobre proyecto temporal inicializado: `UPDATE_PROPAGATION_OK` (`sdd-workflow` propagada con `existing-test` y `docs/brain/index.md` preservado intacto).
