# Contexto operativo bajo demanda · propuesta v1.3+

Pendiente de especificación. El objetivo es que un agente pueda encontrar información operativa relevante sin cargarla en cada conversación. Debe funcionar al abrir el proyecto en Antigravity o Codex y al planificar tareas desde [Compass Factory](https://github.com/Carloscg02/compass-factory/blob/master/docs/brain/modules/operational-context.md).

## Motivación

En diciembre de 2026 la spec de CI/CD de Factory convirtió la URL de salud de una guía genérica en un requisito de producción. La dirección del ejemplo rechazaba conexiones y la dirección real de la instalación devolvía HTTP 200. La información local no viajaba con el worktree de Git. La ejecución se detuvo por dictámenes de auditoría antes de desplegar. La discrepancia se descubrió en el diagnóstico posterior.

## Alcance del Harness

1. Diseñar una convención opcional de fichas operativas y referencias desde el índice. Ejemplo de ubicación a consensuar, `docs/brain/operations/index.md`. El relevo solo debería incluir el estado y un enlace cuando corresponda.
2. Describir por ficha el tema, tareas a las que aplica, entorno y fuente autorizada. Distinguir ejemplo, valor declarado y hecho observado. Asociar a cada observación fecha, vigencia y forma de comprobarla. Distinguir datos ausentes, obsoletos y contradictorios.
3. En las instrucciones de planificación, consultar únicamente las fichas pertinentes antes de fijar requisitos dependientes del entorno. Si falta un dato decisivo, pedir una comprobación autorizada o una aclaración. Aplicar el mismo criterio a la exploración ODD cuando esté disponible.
4. Mantener fuera de Git las credenciales y los valores privados de cada instalación. Referenciar necesidades por nombre lógico. Un documento del repositorio no concede acceso a una máquina ni autoriza ejecutar comandos.
5. Definir plantillas, documentación y compatibilidad de `compass init`, `update` y `check`. Conservar la memoria ya escrita. Admitir repositorios sin fichas y comprobar localmente el formato y los enlaces declarados sin requerir red.

## Criterios para la futura spec

- Una tarea de despliegue encuentra las referencias a topología, servicios y salud. Una tarea de tipografía no carga esos datos.
- Un ejemplo que contradice una observación vigente del mismo entorno no se convierte en requisito. Si solo existe un dato vencido, el agente deja constancia de la incertidumbre.
- Probar dos entornos y un worktree sin archivos privados. Verificar que la información de uno no aparece en el otro ni se vuelca en el relevo.
- Actualizar dos veces un proyecto que ya tenga fichas conserva las ediciones del usuario. Mantener los presupuestos actuales de contexto.
- Acordar un ejemplo mínimo compartido con Factory antes de fijar el formato. Factory es responsable de resolver las fuentes permitidas, limitar el contexto e inyectarlo en cada etapa. Seguimiento en la clave `contexto-operativo-bajo-demanda` de su backlog.

Separar esta propuesta de la [verificación del cierre](verification-gaps.md). Aquí se busca disponer de hechos fiables al formular la tarea.
