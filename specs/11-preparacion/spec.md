# 11 · Preparación del proyecto antes de delegar (A)
Como operador quiero descubrir incoherencias locales en las instrucciones de comprobación sin ejecutar el proyecto.
- CA-1 · new-seam-test · verify_harness y compass check avisan de discrepancias explícitas entre .compass/config.json y docs/brain/architecture.md para tests, lint y navegador. N/A declarado en ambos es válido. No imprimir valores ni secretos.
- CA-2 · new-seam-test · Avisar si falta el manifiesto o script de un npm test o npm run simple declarado en arquitectura, incluido npm --prefix relativo. Advertir de los valores Python por defecto en proyecto solo Node sin indicios de Python. No imponer stack a proyectos mixtos.
- CA-3 · new-seam-test · Avisos sin impacto en passed o códigos de salida. No interpretar shell ni ejecutar comandos ni seguir rutas de manifiesto fuera de la raíz. Archivos inválidos generan aviso acotado.
## Registro de Cobertura Pendiente
La disponibilidad en el entorno de ejecución se comprueba por separado. Sin criterios manuales.
