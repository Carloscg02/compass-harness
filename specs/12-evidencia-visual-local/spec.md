# 12 · Evidencia visual local y actualización segura de plantillas

Como responsable de un proyecto quiero ver el estado de interfaz que cambió y saber si mi arnés incorpora las instrucciones vigentes antes de actualizarlo sin perder ajustes locales.

## Criterios de aceptación

- CA-1 · new-seam-test · El paquete renderizado exige en AGENTS.md, sdd-workflow y ui-design un `visual-check` con captura real para todo cambio de UI visible, incluidos arreglos FTD, SDD y ODD en portátil, VPS con T3 + Harness y Factory. Las comprobaciones de tokens, `ariaSnapshot` o equivalente, `scrollWidth <= clientWidth` y cero errores de consola se registran aparte y por sí solas nunca acreditan el resultado visual.
- CA-2 · new-seam-test · Las instrucciones exigen capturar selectivamente 1–2 imágenes de la vista y estado afectados, inspeccionarlas y mostrarlas al usuario en la entrega. La Prueba Observada identifica vista, viewport, acción y resultado, separando DOM de observaciones en píxeles. Sin acceso visual se declara la revisión pendiente y no se da el criterio por cumplido. El consejo de ahorrar contexto limita volcados masivos y capturas gigantes sin desaconsejar las selectivas.
- CA-3 · new-seam-test · §5.3 de ui-design exige una única carpeta temporal ignorada por Git en el proyecto (p. ej. `test-results/visual/`), limpia antes de escribir en cada ejecución, sin historial ni carpetas por tarea. Sin `COMPASS_ARTIFACTS_DIR` se mantiene la captura local y solo se omite la copia al staging de Factory. Con la variable se entregan allí las capturas sin datos privados ni credenciales. Antes/después solo se ofrece bajo demanda para refactors que lo justifiquen por UX, con la misma escena y viewport y destinos temporales separados.
- CA-4 · new-seam-test · El contrato recomienda en `objetivo` de `visual-check` la forma `capture:<slug>` o `capture:<slug-a>,capture:<slug-b>`, con cada slug ajustado a `[a-z0-9][a-z0-9-]{0,63}`. Se admiten objetivos históricos sin inferir identificadores de rutas `.spec.ts` ni añadir validaciones bloqueantes.
- CA-5 · new-seam-test · Una instalación limpia guarda en `.compass/config.json` el mapa `managed_file_hashes` con el SHA-256 de AGENTS.md y de cada `.compass/skills/*/SKILL.md` del paquete renderizado para el proyecto. Quedan fuera memoria viva, guías, specs, enlaces, CLAUDE.md y auxiliares de TDD. Un conflicto omitido distinto de la plantilla no se registra como instalado.
- CA-6 · new-seam-test · Para cada archivo gestionado presente, `verify_harness` aplica en orden la tabla siguiente. Emite como máximo un aviso de deriva por ruta, en orden estable, sin escribir ni ejecutar comandos.

| Condición, primera coincidencia | Resultado en HarnessReport.warnings |
| --- | --- |
| Disco igual al render actual, incluso sin huella o con huella antigua | Sin aviso |
| Disco igual a la última huella instalada y distinto del render actual | TEMPLATE_OUTDATED con recomendación de compass update |
| Huella previa válida y disco distinto de ambas referencias | TEMPLATE_CUSTOMIZED con indicación de conservación |
| Disco distinto del render sin huella válida para esa ruta | TEMPLATE_TRACKING_MISSING con recomendación de compass update --preview |

- CA-7 · new-seam-test · `compass check` y `compass status` muestran código, ruta relativa y orientación por aviso sin exponer contenido ni valores de configuración. Solo avisos mantienen `passed` y salida 0. Un fallo previo conserva salida 1 en check y los avisos siguen visibles. Status conserva su carácter informativo.
- CA-8 · new-seam-test · `compass update --preview` anticipa las escrituras y omisiones sin mutar el proyecto. `--apply` actualiza los obsoletos, registra los instalados y adopta los idénticos. Conserva los personalizados y los divergentes sin huella, incluida su referencia anterior o su ausencia. Solo `--apply --force` autoriza reemplazarlos y registrar el nuevo render.
- CA-9 · new-seam-test · Una segunda aplicación normal con la misma configuración y plantillas no escribe archivos ni configuración, no recrea enlaces correctos ni informa reparaciones ficticias. La memoria viva permanece idéntica en ambas pasadas, también al forzar una actualización.
- CA-10 · existing-test · Siguen funcionando las comprobaciones de presupuesto (AGENTS.md ≤ 99 líneas, design.md ≤ 80 y handoff.md ≤ 30), la detección de tareas sin Prueba Observada y la comprobación de enlaces rotos.

## Límites

El cambio visual afecta a instrucciones distribuidas. Harness permanece agnóstico al stack. Nada de ejecutar navegadores desde check, depender de Playwright, comparar píxeles, mantener snapshots dorados ni puntuar estética mediante IA. No se modifica design.md, no se reescriben specs históricas ni se imponen reglas retroactivas. La Parte A de Factory corresponde a su Spec 93.

## Registro de Cobertura Pendiente

Todos los CA tienen vehículo automatizado previsto. CA-1 a CA-4 verifican las instrucciones que recibe el agente. Que el agente de un proyecto consumidor capture, inspeccione y muestre efectivamente la imagen se observa en cada entrega de UI y queda fuera de las garantías del CLI offline. Esta spec no cambia una vista de producto.
