# Pendiente de verificación del cierre de tareas

Estado tras las specs 09 y 11. Consultar [compass check](modules/verification-check.md) para interpretar errores y avisos.

## Incidente resuelto de las tareas omitidas

En las specs 18–20 de Factory se reconocían 63 de 72 tareas. Nueve estaban escritas como encabezados. Desde la spec 09 se admiten listas y encabezados Markdown y se separa la evidencia de cada tarea. Los formatos sospechosos generan UNPARSED_TASK_MARKER. Véanse las [regresiones](../../tests/test_verification_check.py).

## Alcance del cierre local y del despliegue

En el mismo incidente, la interfaz compilada y el Python activos estaban actualizados, pero el checkout del VPS, el índice y el relevo del directorio de ejecución seguían en la spec 17. El comando actual verifica invariantes locales. Su resultado no acredita publicación, despliegue ni vigencia semántica de la memoria.

- [ ] Definir qué evidencia de consolidación puede comprobarse localmente. Cubrir una spec terminada sin referencia en el índice y un relevo antiguo. Admitir referencias a fichas bajo demanda para mantener breve el relevo.
- [ ] Para proyectos con despliegue, evaluar un control opcional que compare revisión local, origen, checkout de destino, archivos activos y huella de los artefactos publicados. Separar coincidencia, divergencia y estado sin verificar. Una respuesta HTTP 200 por sí sola no prueba la versión.
- [ ] Mantener `compass check` utilizable sin red ni Git. Delegar las consultas externas en el proyecto o su CI mediante evidencia explícita. Evitar credenciales en el cerebro y cambios automáticos del servidor durante una comprobación.
