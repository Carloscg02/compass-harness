# Relevo de compass-harness

- **Spec 11 integrada** · a031a41 en main y en la VPS de kband el 31 de diciembre de 2026. 109 pruebas locales. [Preparación offline](modules/verification-check.md#preparación-antes-de-delegar) comprobada con compass check en host, runner y verify. No se migraron repositorios de producto.
- **Piloto B, 1 de enero de 2027.** El constructor de Factory ejecutó Ruff durante la edición de `task-45169902be` y Verify lo ejecutó aparte. Faltaba la regla hexagonal. En un ensayo local separado, OpenCode 1.19.6 devolvió TID251 al modelo simulado y el aviso desapareció tras la corrección programada.
- **Siguiente decisión** · Validar primero la regla en Factory. Después, probar la misma idea en otro proyecto compatible antes de ofrecerla desde Harness. [Alcance, prueba y límites](modules/verification-check.md#análisis-estático-reutilizable). No se han activado reglas ni modificado plantillas.
- **Decisión** — Cada proyecto conserva sus herramientas. Compartir una protección solo tras validarla en otro proyecto compatible con un defecto real y un ejemplo correcto. Sin incorporar motores de reglas ni agentes adicionales.
- **Entrega anterior** — [Dirección web](modules/ui-design-governance.md) en las plantillas de `ui-design`, `AGENTS.md` y `sdd-workflow`. Se aplica al crear o rediseñar webs. Mantiene el paquete de 13 archivos y la carga bajo demanda.
- **Verificación anterior de UI** — 88 pruebas de pytest. En proyectos temporales se probó el alta y la actualización desde `3abfaa8` dos veces. Se conservaron los seis documentos de memoria, incluido el diseño, y se verificaron los enlaces de asistentes.
- **Adopción** — Los proyectos existentes necesitan `compass update --preview` y `compass update --apply` con el CLI actualizado. No se han migrado repositorios consumidores.
- **Siguiente evaluación** — Comparar primeras propuestas con los encargos de la ficha de UI. El resultado depende del agente, los recursos y el acceso al navegador.
- **Continuidad** — Bloque 2 integrado. [Verificación de criterios](verification-gaps.md) y [contexto operativo](modules/operational-context.md) siguen disponibles para las líneas de trabajo de ODD y RDD.
