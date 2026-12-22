# Ficha de Módulo: `ui-design-governance`

- **Ubicación**:
  - `src/compass_harness/core/inspector.py` (`detected_ui_signals`, `existing_design_files`)
  - `src/compass_harness/templates/compass_skills_assets.py` (`render_ui_design_skill`)
  - `src/compass_harness/templates/brain_assets.py` (UI / Frontend Gate en `AGENTS.md`)
  - `src/compass_harness/core/verifier.py` (`has_design_contract`, `DESIGN_MAX_LINES = 80`, `INCOMPLETE_DESIGN_CONTRACT`)
- **Spec asociada**: [`specs/06-ui-design-governance/spec.md`](../../../specs/06-ui-design-governance/spec.md)
- **Tests**: [`tests/test_ui_design_governance.py`](../../../tests/test_ui_design_governance.py)

---

## 1. Responsabilidad
Gobernar la creación y modificación de interfaces visuales (UI/Frontend) para evitar el *AI Slop* y la *Zombie UI* sin añadir peso de contexto a proyectos puramente backend:
1. Detectar señales de UI (`tailwind`, `shadcn-ui`, `nextjs`, `vite`, `.tsx`, etc.) y contratos previos (`DESIGN.md` / `docs/brain/design.md`) durante la inspección.
2. Instalar la 5.ª skill oficial (`.compass/skills/ui-design/SKILL.md`) con el protocolo de coherencia Brownfield, la entrevista de diseño desde cero para desarrolladores backend (apoyada en `https://ancient-prompt-design-flow.base44.app/` y 4 arquetipos con personalidad) y las 5 Leyes Duras Anti-Slop.
3. Activar de forma perezosa (*Just-In-Time UI Gate*) el contrato `docs/brain/design.md` solo cuando una tarea toque interfaz visual, y auditar su presupuesto (`<= 80` líneas) y completitud en `compass check` y `compass status`.

## 2. Dirección web bajo demanda

El router remite a la sección «Dirección web» de `ui-design` para crear o rediseñar webs, incluso con un contrato existente. En SDD y ODD, la especificación o el tracker comunica al constructor la intención, los recursos, la composición móvil y el recorrido verificable. Las preferencias estéticas del auditor son sugerencias. Un fallo observado se describe indicando vista, estado e impacto.

La comparación de dos portadas del mismo producto motivó esta revisión. La primera explicaba una secuencia mediante una ilustración. La segunda permitía recorrerla, usaba la identidad tipográfica para destacar el resultado y reorganizaba la interacción en móvil. La decisión reutilizable es encontrar qué parte de la propuesta puede experimentar el visitante. La estética pertenece a cada proyecto.

## 3. Casos para evaluar los próximos cambios

| Encargo | Qué observar en la primera propuesta |
| --- | --- |
| Programa de rutas en tren, sin referencias y con libertad creativa | El contenido real guía la composición. Se puede explorar una ruta y comprobar el destino de la acción principal. |
| Catálogo de cerámica con fotos propias y una referencia editorial | El agente extrae decisiones de escala y ritmo, mantiene la marca y comprueba el encuadre del objeto y la lectura de la ficha en móvil. |
| Nueva referencia tras la primera entrega | El agente identifica qué cambia en la composición, reevalúa la portada y comprueba que se conserva el recorrido principal. |
| Corregir el foco de un botón de una aplicación existente | Se prueba el foco y el recorrido afectado sin abrir otra entrevista ni rediseñar la página. |

Para comparar resultados, usa el mismo encargo y recursos con ambas versiones de la guía en sesiones limpias. Revisa las primeras entregas sin identificar la versión. Registra qué se entiende, qué se reconoce de la marca y si se completa el recorrido. Guarda los defectos reproducibles aparte de las preferencias. Las pruebas de plantillas y `compass check` verifican distribución y estructura. La calidad visual requiere observar el resultado.
