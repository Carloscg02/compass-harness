# Comprobación local

- [x] CA-1 y CA-3 · Discrepancias sin exponer comandos, archivos inválidos, coincidencias y CLI.
  - **Prueba Observada**: tests/test_preparation.py cubre salida 0 con avisos y salida 1 si fallan invariantes anteriores. 11 pruebas iniciales correctas.
- [x] CA-2 · Manifiestos, scripts y proyectos mixtos.
  - **Prueba Observada**: tres pruebas fallaron antes de implementar los avisos. Después pasaron las 102 pruebas de Harness. En seis copias de configuración se detectó una discrepancia real de navegador sin escribir en los originales.
- [x] Auditoría independiente y regresiones.
  - **Prueba Observada**: Claude detectó dos fallos mayores. Cuatro casos reprodujeron la pérdida de anotaciones y los avisos npm tras cambios de directorio. Otros tres reprodujeron comandos vacíos. Tras la corrección pasaron 109 pruebas, compass check y la revisión incremental APPROVED. Las cadenas de shell se dejan de analizar en el primer segmento no reconocido.
