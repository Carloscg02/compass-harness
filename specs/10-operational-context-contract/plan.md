# Plan Técnico: 10-operational-context-contract

## 1. Alineación con la Arquitectura
El diseño mantiene la arquitectura de 3 capas de `compass-harness` ([`docs/brain/architecture.md`](../../docs/brain/architecture.md)):
- **Capa Templates (`src/compass_harness/templates/brain_assets.py`, `compass_skills_assets.py`)**: Generación pura y determinista de las plantillas opcionales (`render_operations_index_md`, `render_operation_sheet_md`) e instrucciones de consulta selectiva en `sdd-workflow` y `project-architect`.
- **Capa Core (`renderer.py`, `updater.py`, `verifier.py`, `__init__.py`)**: Reexportación de funciones puras sin alterar las 13 rutas por defecto de `render_project_bundle`, protección de `docs/brain/operations` en `plan_update` y validación determinista 100 % offline en `verify_harness`.
- **Capa CLI (`src/compass_harness/cli.py`)**: Visualización del estado `Contexto operativo (operations/)` en `compass status`; `compass check` reporta automáticamente cualquier `CheckIssue` generado por `verify_harness`.

---

## 2. Consulta de ADRs (ADR Gate)
- Consultado [`docs/brain/decisions/index.md`](../../docs/brain/decisions/index.md).
- Alinea directamente con **ADR-0005 (`0005-brain-hierarchy-and-decisions.md`)**: extiende el patrón de sub-índice $O(1)$ (`decisions/index.md`) al contexto operativo bajo demanda (`operations/index.md`), evitando inflar `docs/brain/index.md` y `docs/brain/handoff.md`. No requiere un ADR contradictorio ni cambios en decisiones previas.

---

## 3. Diseño Detallado de Componentes

### 3.1. Plantillas Puras en `src/compass_harness/templates/brain_assets.py` y `renderer.py`
1. `render_operations_index_md(config: ProjectConfig) -> str`:
   - Documento compacto (`< 40` líneas, muy por debajo del tope `80`) para `{config.project_name}`.
   - Define tabla de catálogo (`Tema | Tareas aplicables | Entorno | Ficha`) y reglas:
     - Consultar únicamente las fichas pertinentes antes de fijar requisitos de entorno.
     - Distinguir **Ejemplo** (no vinculante), **Valor declarado** y **Hecho observado** (con fecha, vigencia y método).
     - Si un dato falta, está vencido o es contradictorio, registrar incertidumbre y pedir comprobación autorizada.
     - Prohibido guardar secretos, tokens o rutas privadas locales en Git; usar nombres lógicos (`env:...`, `secret:...`). Un documento del repo no concede acceso a máquinas ni autoriza comandos.
2. `render_operation_sheet_md(topic: str, environment: str, authorized_source: str) -> str`:
   - Plantilla estructurada con secciones claras y palabras clave verificables:
     - Encabezado `# Ficha Operativa: {topic}`
     - Metadatos: `- **Tema**: {topic}`, `- **Tareas aplicables**: ...`, `- **Entorno**: {environment}`, `- **Fuente autorizada**: {authorized_source}`
     - Sección `## 1. Referencias Logicas (Sin Secretos ni Rutas Privadas)` (explica placeholders `<env:...>` / `secret:...` y ausencia de permisos implícitos)
     - Sección `## 2. Afirmaciones por Nivel de Evidencia`:
       - `### Ejemplo` (ilustrativo, nunca requisito)
       - `### Valor declarado` (esperado en entorno, sin observación reciente)
       - `### Hecho observado` con campos `- **Fecha**:`, `- **Vigencia**:`, `- **Verificacion**:`
     - Sección `## 3. Manejo de Datos Ausentes, Vencidos o Contradictorios`
3. En `src/compass_harness/core/renderer.py` y `src/compass_harness/core/__init__.py`:
   - Reexportar `render_operations_index_md` y `render_operation_sheet_md`.
   - Mantener `render_project_bundle(config)` exactamente en sus 13 claves actuales.

### 3.2. Skills (`src/compass_harness/templates/compass_skills_assets.py`)
1. `render_sdd_workflow_skill`:
   - En la Fase 2 (`Plan Tecnico`) y la nota de alineación ODD, añadir **Contexto Operativo Bajo Demanda (`docs/brain/operations/index.md`)**:
     - Consultar únicamente las fichas pertinentes a la tarea y entorno antes de fijar requisitos dependientes del entorno (tanto en SDD como en exploración ODD).
     - Nunca promover un `ejemplo` frente a un `hecho observado` vigente del mismo entorno.
     - Ante datos ausentes, vencidos o contradictorios, registrar la incertidumbre y pedir verificación autorizada o aclaración al usuario.
     - Mantener credenciales fuera de Git (nombres lógicos) y no volcar datos operativos en `docs/brain/handoff.md` (solo estado y enlace cuando corresponda).
2. `render_project_architect_skill`:
   - Añadir nota sobre la convención opcional `docs/brain/operations/index.md` enlazada en $O(1)$ desde `docs/brain/index.md` (solo cuando el proyecto tenga requisitos de despliegue, servicios o topología por entorno).

### 3.3. Preservación en `src/compass_harness/core/updater.py`
- En `plan_update`: añadir `"docs/brain/operations"` a la tupla de directorios de memoria viva preservados:
  `for folder in ("docs/brain/modules", "docs/brain/decisions", "docs/brain/operations", "specs", "guides"):`
- Esto garantiza que tanto `plan_update` como `apply_update` (incluso con `force=True` o ejecuciones repetidas) registran como protegidos e intocables todos los archivos bajo `docs/brain/operations/**`.

### 3.4. Validación Local Offline en `src/compass_harness/core/verifier.py` y `cli.py`
1. Constante `OPERATIONS_INDEX_MAX_LINES = 80` y atributo `has_operations_context: bool = False` en `HarnessReport`.
2. Helper privado limpio `_verify_operations_context(root_path: Path, index_content: Optional[str]) -> tuple[bool, list[CheckIssue]]`:
   - Detecta `ops_dir = root_path / "docs" / "brain" / "operations"`.
   - Busca `ops_index = ops_dir / "index.md"` y `ops_sheets = sorted(p for p in ops_dir.rglob("*.md") if p != ops_index)` si `ops_dir.is_dir()`.
   - Si no existe `ops_index` ni `ops_sheets`: retorna `(False, [])`. (Incluso si solo existe el directorio vacío sin archivos, `has_operations_context=False` y 0 errores).
   - Si hay `index.md` o fichas: `has_operations_context = True`.
   - **Aislamiento $O(1)$ en `docs/brain/index.md`** (cuando `index_content is not None`):
     - `ops_lines = [line for line in index_content.splitlines() if "operations/" in line]`
     - Si `len(ops_lines) > 1`: emitir `OPS_INDEX_BLOAT`.
     - Else if `"operations/index.md" not in index_content`: emitir `OPS_INDEX_UNLINKED` (indicando que `docs/brain/index.md` debe enlazar a `operations/index.md`).
   - **Validación de `docs/brain/operations/index.md`**:
     - Si `not ops_index.is_file()` (existen fichas sueltas sin índice): emitir `OPS_INDEX_UNLINKED` en `docs/brain/operations/index.md`.
     - Si existe `ops_index`:
       - Leer líneas; si `len(lines) > OPERATIONS_INDEX_MAX_LINES`: emitir `BUDGET_EXCEEDED` en `docs/brain/operations/index.md`.
       - Extraer enlaces Markdown `[texto](destino)` fuera de cercas de código (reutilizando `_open_fence_marker` / `_is_fence_close`): ignorar `http://`, `https://`, `mailto:`, `#...`; quitar fragmento `#...` y parámetros `?`; si el destino termina en `.md` (o no tiene extensión de URL externa) y `(ops_index.parent / clean_target).resolve()` no existe como fichero -> emitir `BROKEN_OPS_LINK` en `docs/brain/operations/index.md`.
   - **Validación de formato de fichas (`ops_sheets`)**:
     - Comprobar case-insensitive (ignorando cercas o en el cuerpo de la ficha):
       - Entorno: `entorno` o `environment`
       - Fuente autorizada: `fuente autorizada` o `authorized source`
       - Clasificación de datos: al menos una de `ejemplo`/`example`, `declarado`/`declared`, `observado`/`observed`
       - Si aparece sección/etiqueta de observación (`hecho observado` / `observado:` / `observed:` / `**observado**` / `**observed**`) exigir `fecha`/`date` y `vigencia`/`ttl`/`validity`.
       - Si falta cualquiera -> emitir `INVALID_OPS_SHEET` con detalle concreto de los campos faltantes.
   - **Escaneo offline de secretos y rutas privadas (`[ops_index] + ops_sheets` existentes)**:
     - Compilar patrones conservadores:
       - Claves privadas: `r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"`
       - Tokens conocidos: `r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b"`
       - Credenciales literales no placeholder: `r"(?im)\b(?:password|passwd|secret|api_key|apikey|token|bearer)\b\s*[:=]\s*[\"']?(?!<|\$\{|\$\(|env:|secret:|vault:|placeholder|example|ejemplo|none|n/a|pendiente|\*)([^\s\"'`]{6,})"`
       - Rutas privadas de home de usuario: `r"(?:/home/[A-Za-z0-9._-]+/|/Users/[A-Za-z0-9._-]+/|C:\\Users\\[A-Za-z0-9._-]+\\)"`
     - Emitir `OPS_SECRET_OR_PRIVATE_PATH` indicando el archivo afectado y motivo, sin exponer el valor literal del secreto completo en el mensaje.
3. En `cli.py::status`:
   - Mostrar `Contexto operativo (operations/): Activo` o `No configurado / Opcional` según `report.has_operations_context`.

---

## 4. Plan de Pruebas (`tests/test_operational_context.py`)
- **Plantillas y Skills**:
  - `render_operations_index_md` (`<= 80` líneas) y `render_operation_sheet_md` (entorno, fuente autorizada, ejemplo/declarado/observado, fecha, vigencia, verificación, nombres lógicos, sin secretos).
  - `render_project_bundle` mantiene exactamente 13 archivos.
  - `sdd-workflow` y `project-architect` contienen las reglas de consulta selectiva bajo demanda, ODD, precedencia de observaciones vigentes sobre ejemplos, incertidumbre ante datos vencidos/ausentes y prohibición de volcar secretos/detalles en `handoff.md`.
- **Preservación en `init` y `update`**:
  - `compass update --apply` ejecutado dos veces consecutivas (y con `--force`) preserva íntegras las fichas en `docs/brain/operations/`.
  - `compass init --apply` (sin `--force`) sobre un proyecto Brownfield con `docs/brain/operations/` preserva las fichas existentes.
- **Aislamiento de dos entornos + worktree limpio**:
  - Proyecto con fichas separadas (`staging.md`, `production.md`) + `handoff.md` breve: verificar que las fichas están aisladas por entorno, que `handoff.md` no recibe secretos ni datos privados de entorno, y que un worktree simulado sin ficheros privados locales pasa `compass check`.
- **Validación offline (`verify_harness`, `compass status`, `compass check`)**:
  - Sin `docs/brain/operations/`: `passed is True`, `has_operations_context is False`.
  - Con `docs/brain/operations/` válido: `passed is True`, `has_operations_context is True`, `compass status` muestra `Activo`.
  - Casos de fallo explícitos: `OPS_INDEX_BLOAT`, `OPS_INDEX_UNLINKED`, `BUDGET_EXCEEDED` (`> 80` líneas en `operations/index.md`), `BROKEN_OPS_LINK`, `INVALID_OPS_SHEET` (sin entorno/fuente/observado sin fecha/vigencia), `OPS_SECRET_OR_PRIVATE_PATH` (token/credencial literal y ruta `/home/user/` o `/Users/user/`).
