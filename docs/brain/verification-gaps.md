# Pendiente de verificación del cierre de tareas

Propuesta para v1.3+. Consultar al trabajar en [compass check](modules/verification-check.md) y en el cierre de una sesión. El alcance sigue abierto.

## Tareas completadas que pasan inadvertidas

El 12 de diciembre de 2026, al consolidar [compass-factory](https://github.com/Carloscg02/compass-factory/commit/1b54bee4f3f65fce8c27cbc1d4afa77361b618ef), las specs 18–20 sumaban nueve tareas escritas como encabezados. El verificador aprobaba 63 tareas. Al convertir esos encabezados a listas pasó a auditar 72. El cambio corrigió los documentos del proyecto consumidor. El parser del Harness todavía omite esos encabezados.

En [verifier.py](../../src/compass_harness/core/verifier.py), `TASK_HEADER_PATTERN` y `_parse_tasks_file` delimitan las tareas por listas con guion. La prueba observada solo se exige a las tareas reconocidas. Un encabezado omitido también puede dejar su evidencia dentro del cuerpo de la tarea anterior.

### Reproducción observada

En una copia temporal con cerebro válido, una sola spec y un único `specs/demo/tasks.md`, ejecutar `compass check --path <directorio>` tras sustituir todo el archivo por cada caso.

| Contenido | Salida observada | Tareas válidas |
| --- | --- | --- |
| `### [x] Demo` sin prueba | 0, PASS | 0 |
| `- [x] Demo` sin prueba | 1, MISSING_OBSERVED_PROOF | 0 |
| `- [x] Demo` con `  - **Prueba Observada**: pytest 1 passed` en la línea siguiente | 0, PASS | 1 |

### Criterios propuestos

- [ ] Reconocer listas y encabezados Markdown de tarea en `status` y `check`. Si se decide restringir el formato, fallar con archivo, línea y ejemplo de corrección ante una tarea omitida. Evitar un PASS con cero tareas cuando existen marcas de cierre.
- [ ] Probar tareas abiertas y cerradas, formatos mezclados, evidencia vacía, evidencia de la tarea siguiente y ejemplos dentro de bloques de código. Mantener el comportamiento de documentos válidos existentes.
- [ ] Alinear las plantillas y la guía de SDD con el formato aceptado. Añadir regresiones de CLI y de `verify_harness` en [tests/test_verification_check.py](../../tests/test_verification_check.py).

## Alcance del cierre local y del despliegue

En el mismo incidente, la interfaz compilada y el Python activos estaban actualizados, pero el checkout del VPS, el índice y el relevo del directorio de ejecución seguían en la spec 17. El comando actual verifica invariantes locales. Su resultado no acredita publicación, despliegue ni vigencia semántica de la memoria.

- [ ] Definir qué evidencia de consolidación puede comprobarse localmente. Cubrir una spec terminada sin referencia en el índice y un relevo antiguo. Admitir referencias a fichas bajo demanda para mantener breve el relevo.
- [ ] Para proyectos con despliegue, evaluar un control opcional que compare revisión local, origen, checkout de destino, archivos activos y huella de los artefactos publicados. Separar coincidencia, divergencia y estado sin verificar. Una respuesta HTTP 200 por sí sola no prueba la versión.
- [ ] Mantener `compass check` utilizable sin red ni Git. Delegar las consultas externas en el proyecto o su CI mediante evidencia explícita. Evitar credenciales en el cerebro y cambios automáticos del servidor durante una comprobación.
