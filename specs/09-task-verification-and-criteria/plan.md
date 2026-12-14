# Plan Técnico: 09-task-verification-and-criteria

## 1. Alineación con la Arquitectura
El diseño respeta estrictamente la arquitectura en 3 capas de `compass-harness` ([`docs/brain/architecture.md`](../../docs/brain/architecture.md)):
- **Capa Core (`src/compass_harness/core/verifier.py`)**: Lógica pura determinista para parseo de `tasks.md`, detección de vallas de código, diagnóstico de marcadores no soportados y auditoría de *Prueba Observada*. Sin impresión por consola ni red.
- **Capa CLI (`src/compass_harness/cli.py`)**: Mantiene los contratos existentes de `compass status` y `compass check`, consumiendo `HarnessReport` sin cambios de firma.
- **Capa Templates (`src/compass_harness/templates/compass_skills_assets.py`, `tdd_skill_assets.py`)**: Fuente única de verdad del contrato mínimo de criterios, vehículos de verificación y convención opcional `COMPASS_ARTIFACTS_DIR`. Se mantiene intacto el diccionario de 13 archivos de `render_project_bundle(config)` para preservar compatibilidad total con repositorios existentes y con la suite `test_templates_and_skills.py`.

---

## 2. Consulta de ADRs (ADR Gate)
- Consultado [`docs/brain/decisions/index.md`](../../docs/brain/decisions/index.md).
- No se introduce ninguna decisión arquitectónica nueva ni se contradice ningún ADR previo (0001–0005).

---

## 3. Diseño Detallado de Componentes

### 3.1. Parser de Tareas y Diagnósticos en `src/compass_harness/core/verifier.py`

#### Patrones:
- `TASK_HEADER_PATTERN = re.compile(r"^(?:[-*]|#{1,6})\s*\[([ xX])\]\s*(.*)$")`
  - Reconoce tareas en lista (`- [ ]`, `- [x]`, `- [X]`, `* [ ]`, `* [x]`, `* [X]`) y encabezados Markdown de niveles 1 a 6 (`# [x]`, `### [x]`, `###### [ ]`, etc.).
- `UNPARSED_CLOSED_TASK_PATTERN = re.compile(r"^(?:(?:\d+[.)]|#{7,}|\+)\s*)?\[([xX])\]\s*(.*)$")`
  - Detecta marcas de cierre `[x]` / `[X]` fuera de bloques de código que no encajan en `TASK_HEADER_PATTERN` (listas numeradas `1. [x] ...`, `1) [x] ...`, viñeta `+ [x] ...`, encabezados de nivel >= 7 `####### [x] ...`, o checkbox sin marcador `[x] ...`).
- `CODE_FENCE_OPEN_PATTERN = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")`

#### Manejo de Bloques de Código Cercados:
- Al iterar `enumerate(content.splitlines(), start=1)`:
  - Mantener `active_fence: tuple[str, int] | None` (`(char, length)`).
  - Si `active_fence is None`:
    - Si `CODE_FENCE_OPEN_PATTERN` coincide (`fence = match.group(1)`): si `fence[0] == "`"` verificar que `"`"` no aparece en el *info string* (`match.group(2)`); abrir `active_fence = (fence[0], len(fence))`. Si la línea pertenece a una tarea abierta (`current_task is not None`), añadir `(line, True)` al cuerpo. Continuar.
  - Si `active_fence is not None`:
    - Verificar cierre con `^\s*{re.escape(fence_char)}{{{fence_len},}}\s*$`.
    - Añadir `(line, True)` al cuerpo si hay `current_task`.
    - Si cierra, poner `active_fence = None`. Continuar.
  - Fuera de bloques de código (`in_fence == False`):
    - Primero probar `TASK_HEADER_PATTERN.match(stripped)`: si coincide, cerrar `current_task` anterior e iniciar nueva tarea `(is_done, title, [])`.
    - Si no coincide y `UNPARSED_CLOSED_TASK_PATTERN.match(stripped)`: registrar diagnóstico `(line_no, stripped)`. Si hay `current_task`, no cortar ni ocultar el error (el error `UNPARSED_TASK_MARKER` hará fallar `verify_harness`).
    - En otro caso, si `current_task is not None`: añadir `(line, False)` al cuerpo.

#### Verificación de `Prueba Observada`:
- `_has_valid_observed_proof(body_entries: list[tuple[str, bool]] | list[str]) -> bool`:
  - Aceptar tanto `list[tuple[str, bool]]` como `list[str]` (compatibilidad con llamadas directas o tests).
  - Buscar la primera entrada donde `not in_fence` y `OBSERVED_PROOF_HEADER_PATTERN.match(line)` coincida.
  - Si no se encuentra fuera de fence -> `False`.
  - Tomar `proof_lines = [line for line, _ in entries[found_idx:]]`: así, si una tarea tiene un header real `- **Prueba Observada**:` seguido de un bloque ```bash ... ``` con salida real, las líneas posteriores siguen evaluándose igual que antes.
  - Mantener `cleaned = all_content.strip(" \t\r\n*:_`~")` (comprueba que tras quitar delimitadores vacíos queda contenido real y no es `*(pendiente)*` / `*(pending)*` / `(pendiente)` / `(pending)`).

#### Wrapper de Compatibilidad y Emisión de `CheckIssue`:
- `_parse_tasks_with_diagnostics(content: str) -> tuple[list[tuple[bool, str, list[tuple[str, bool]]]], list[tuple[int, str]]]`
- `_parse_tasks_file(content: str) -> list[tuple[bool, str, list[str]]]` delega en `_parse_tasks_with_diagnostics` devolviendo `[(done, title, [line for line, _ in body]) ...]`.
- En `verify_harness`:
  - Para cada `(line_no, raw_line)` en `unparsed_markers`:
    ```python
    issues.append(
        CheckIssue(
            code="UNPARSED_TASK_MARKER",
            path=f"specs/{spec_id}/tasks.md",
            message=(
                f"Linea {line_no}: marca de cierre de tarea no reconocida ('{raw_line}'). "
                "Usa '- [x] Titulo de tarea' o '### [x] Titulo de tarea'."
            ),
        )
    )
    ```

---

### 3.2. Contrato Único en Plantillas de Skills

1. **`src/compass_harness/templates/compass_skills_assets.py` — `render_sdd_workflow_skill`**:
   - Añadir sección `## 2. Contrato Minimo de Criterios, Vehiculos y Tareas` (renumerando o integrando limpiamente las secciones existentes sin romper las aserciones de `test_sdd_workflow_skill_content` y `test_sdd_workflow_skill_includes_auditor_gate_and_rubric`):
     - Plantilla mínima de **Criterios Binarios Observables** (`CA-N`) con **Vehículo de Verificación** usando el vocabulario cerrado exacto:
       - `existing-test`
       - `new-seam-test`
       - `invariant:<id>`
       - `visual-check`
       - `manual-only`
     - Sección obligatoria **Registro de Cobertura Pendiente** (listar todo criterio `manual-only` o hueco sin prueba automatizada con motivo breve).
     - Nota explícita de **Alineacion ODD (Organic-Driven Development)**: los trackers ODD usan este mismo vocabulario de criterios observables, vehículos y cobertura pendiente para mantener una única fuente de verdad entre `compass-harness` y `compass-factory`.
     - Formato de `tasks.md`: formato canónico `- [ ]` / `- [x]` + `- **Prueba Observada**: ...`, soporte en `compass check` / `compass status` para encabezados (`### [x] ...`), exclusión de bloques de código cercados y error `UNPARSED_TASK_MARKER` con archivo, línea y ejemplo ante marcas no estándar.
   - En **Rubrica de 4 Puntos de Auditoria -> Punto 1 (`Trazabilidad de Criterios de Aceptacion (CA-X)`)**:
     - Exigir verificación de que cada criterio tiene un vehículo válido del vocabulario cerrado, las aserciones prueban el resultado observable (sin acoplarse a texto literal no fijado por el requisito) y toda cobertura pendiente (`manual-only`) está declarada explícitamente.

2. **`src/compass_harness/templates/compass_skills_assets.py` — `render_ui_design_skill`**:
   - Bajo `## 5. Semantic DOM & Live UI Inspection ("Agent Eyes")`, añadir subsección `### 5.3 Capturas Selectivas para visual-check (COMPASS_ARTIFACTS_DIR)`:
     - Cuando un criterio use el vehículo `visual-check` y exista la variable de entorno `COMPASS_ARTIFACTS_DIR`, guardar 1–2 capturas selectivas del estado solicitado evitando información privada.
     - Cuando `COMPASS_ARTIFACTS_DIR` no esté definida, omitir el guardado de capturas sin error ni creación de directorios residuales.

3. **`src/compass_harness/templates/tdd_skill_assets.py` — `TDD_SKILL_MD`**:
   - Mantener intactas todas las secciones originales de Matt Pocock.
   - Añadir al final una sección breve `## Compass Verification Vehicle Mapping` que conecte `existing-test` y `new-seam-test` con los tests en costuras públicas (*seams*) verificando resultados observables en lugar de copias literales no fijadas.

---

## 4. Plan de Pruebas (Seams)
- **Unit & Integration (`tests/test_verification_check.py`)**:
  - Tareas en encabezados (`### [x]`, `## [ ]`) con y sin `Prueba Observada`.
  - Formatos mezclados (`- [x]` y `### [x]`).
  - Evidencia vacía, `*(Pendiente)*`, `(pending)`.
  - Evidencia de una tarea siguiente (en lista o encabezado) que no satisface la tarea anterior.
  - Bloques de código cercados (```` ``` ```` y `~~~`) conteniendo `- [x]`, `### [x]` o `Prueba Observada:` falsa.
  - Marcas no estándar (`1. [x] ...`, `[x] ...`) generando `UNPARSED_TASK_MARKER` con ruta, línea y ejemplo de corrección.
  - CLI `compass status` y `compass check` reflejando encabezados y fallando con código 1 ante `UNPARSED_TASK_MARKER`.
  - Dogfooding real sobre `/home/carlos/compass-harness`.
- **Templates & Updater (`tests/test_templates_and_skills.py`)**:
  - Verificar exactamente los 13 archivos del bundle y el contenido de `sdd-workflow`, `tdd` y `ui-design` (vocabulario de 5 vehículos, cobertura pendiente, alineación ODD, rúbrica actualizada, `COMPASS_ARTIFACTS_DIR`).
