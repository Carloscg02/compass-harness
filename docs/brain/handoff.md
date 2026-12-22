# Relevo de compass-harness

- **Último cambio** — [Dirección web](modules/ui-design-governance.md) en las plantillas de `ui-design`, `AGENTS.md` y `sdd-workflow`. Se aplica al crear o rediseñar webs. Mantiene el paquete de 13 archivos y la carga bajo demanda.
- **Verificación** — 88 pruebas de pytest. En proyectos temporales se probó el alta y la actualización desde `3abfaa8` dos veces. Se conservaron los seis documentos de memoria, incluido el diseño, y se verificaron los enlaces de asistentes.
- **Adopción** — Los proyectos existentes necesitan `compass update --preview` y `compass update --apply` con el CLI actualizado. No se han migrado repositorios consumidores.
- **Siguiente evaluación** — Comparar primeras propuestas con los encargos de la ficha de UI. El resultado depende del agente, los recursos y el acceso al navegador.
- **Continuidad** — Bloque 2 integrado. [Verificación de criterios](verification-gaps.md) y [contexto operativo](modules/operational-context.md) siguen disponibles para las líneas de trabajo de ODD y RDD.
