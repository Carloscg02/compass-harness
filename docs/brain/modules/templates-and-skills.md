# Ficha de Módulo: `templates-and-skills`

- **Ubicación**:
  - `src/compass_harness/core/renderer.py`
  - `src/compass_harness/templates/tdd_skill_assets.py`
  - `src/compass_harness/templates/brain_assets.py`
  - `src/compass_harness/templates/compass_skills_assets.py`
- **Specs asociadas**:
  - [`specs/03-templates-and-skills/spec.md`](../../../specs/03-templates-and-skills/spec.md)
  - [`specs/09-task-verification-and-criteria/spec.md`](../../../specs/09-task-verification-and-criteria/spec.md)
- **Tests**: [`tests/test_templates_and_skills.py`](../../../tests/test_templates_and_skills.py) (`12 passed`)

---

## 1. Responsabilidad
Generar en memoria de forma pura y determinista (`dict[str, str]`, sin tocar el sistema de archivos) el paquete completo de documentos (13 archivos base) que `compass init --apply` y `compass update --apply` instalan o sincronizan:
1. El Router de arranque (`AGENTS.md`, garantizando `< 100` líneas).
2. El Cerebro de 3 niveles (`docs/brain/index.md`, `architecture.md`, `handoff.md`, `decisions/index.md`, `decisions/0001-initial-architecture.md`).
3. Las 5 Skills instaladas en `.compass/skills/`:
   - `tdd` (la skill oficial íntegra de Matt Pocock: `SKILL.md`, `tests.md`, `mocking.md`, más el mapeo breve `Compass Verification Vehicle Mapping` para `existing-test` y `new-seam-test`).
   - `project-architect` (negociación arquitectónica y diagnóstico Greenfield vs Brownfield).
   - `sdd-workflow` (flujo `spec -> plan -> tasks`, contrato mínimo de criterios binarios observables con vocabulario cerrado de vehículos `existing-test`, `new-seam-test`, `invariant:<id>`, `visual-check`, `manual-only`, Registro de Cobertura Pendiente, alineación ODD, *Seams*, *ADR Gate*, formato de `tasks.md` / `UNPARSED_TASK_MARKER`, *Observed Proof* y Rúbrica de Auditoría de 4 puntos).
   - `mentor-guide` (generador bajo demanda de `guides/<slug>-GUIDE.md` con doble lente).
   - `ui-design` (gobernanza UI/Frontend, *Agent Eyes* y convención opcional de capturas selectivas para `visual-check` vía `COMPASS_ARTIFACTS_DIR`).

---

## 2. API Pública (Seam)
- `ProjectConfig` (`@dataclass(frozen=True)`):
  - Parámetros: `project_name`, `project_goal`, `tech_stack`, `domain`, `architecture_style`, `model_strategy`, `target_assistants`, `test_command`, `lint_command`, `e2e_command`.
- `render_project_bundle(config: ProjectConfig) -> dict[str, str]`:
  - Devuelve el diccionario con las 13 rutas relativas listas para previsualizar (`--preview`), instalar (`--apply`) o actualizar (`compass update`).
