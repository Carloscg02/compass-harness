# Relevo de compass-harness

- **Spec 12 implementada y auditada (`feat/12-evidencia-visual-local`, base `b637c54`)** · `VERDICT: APPROVED` por Gemini Neon High en Ronda 2 (tras cerrar symlink escape `[CRITICAL]`, no-UTF-8 `[MAJOR]` y 3 `[MINOR]`/`[NIT]`). `150 passed in 1.19s`, `compass check` exit `0` (`TEMPLATE_TRACKING_MISSING` no bloqueante sobre `AGENTS.md` propio del repo).
  - Plantillas `AGENTS.md`, `sdd-workflow` y `ui-design`: `visual-check` con captura real obligatorio para cambios de UI visible, separación DOM vs. píxeles, carpeta temporal única gitignoreada limpia por ejecución y `capture:<slug>` recomendado.
  - `managed_file_hashes` en `.compass/config.json`, detección determinista de deriva en 4 estados (`TEMPLATE_OUTDATED`, `TEMPLATE_CUSTOMIZED`, `TEMPLATE_TRACKING_MISSING`, al día), guardas `O_NOFOLLOW`/symlink en `config_state.py`, `--force` explícito e idempotencia en segunda pasada.
  - Pendiente: abrir PR / fusionar en `main` y ejecutar `compass update` en proyectos consumidores (p. ej. Spec 93 Parte A en `compass-factory`).
- **Spec 11 integrada** · `a031a41` en `main` y en la VPS de kband el 31 de diciembre de 2026 (`109` pruebas). [Preparación offline](modules/verification-check.md#preparación-antes-de-delegar).
- **Piloto B, 1 de enero de 2027.** Ruff temprano validado en `task-45169902be` y `TID251` probado con OpenCode simulado. [Alcance y límites](modules/verification-check.md#análisis-estático-reutilizable).
- **Decisión** — Cada proyecto conserva sus herramientas. Compartir una protección solo tras validarla en otro proyecto compatible con un defecto real y un ejemplo correcto.
- **Adopción** — Los proyectos existentes necesitan `compass update --preview` y `compass update --apply` con el CLI actualizado.
- **Continuidad** — Bloque 2 integrado. [Verificación de criterios](verification-gaps.md) y [contexto operativo](modules/operational-context.md) siguen vigentes.
