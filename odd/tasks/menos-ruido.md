# Menos ruido (R61)

Objetivo: que lo que se ve de odd-ws diga solo lo que hace falta, en el repo y en la sesión. Rama `feat/v056`. Una versión, la `0.56.0`.
Pruebas con `tools/suites.py`, con Python 3.12 y 3.10.

## Specs

- **S1**: del issue #3 del autor: «Ordenar el roadmap público: dejar visibles pocas ideas claras y mover el resto a un archivo interno». Ninguna fila se pierde.
- **S2**: el `CLAUDE.md` y la regla no se contradicen en `graduar`: lo que se incumplió no «está bien ahí».
- **S3**: el README dice lo que se midió, sin redondear: una línea bastó en quince de las dieciséis convenciones.
- **S4**: lo que quedó del [primer día](../estudios/primer-dia.md): «`--medir` no muestra lo que se evitó» y «algo de ruido al cerrar el turno». La tercera, la lista de palabras, se cerró en la `0.55.0`.
- **S5**: del issue #2 del autor, «cuáles nunca se disparan». De las otras tres, los falsos positivos ya se ven en las disputas de `--medir`, y una regla vieja, en esta misma línea. Que dos reglas choquen no lo mira nada, y nadie lo ha vivido: queda afuera.
- **S6**: los dos defectos que encontraron las evaluaciones de L4: el doctor no escribe en otro repo, y ninguna skill manda a leer un archivo que el plugin instalado no trae.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1 | el roadmap con lo vivo y `odd/historial.md` con lo cerrado. Riesgo: ninguno | directa | hecha | `85f197a` |
| T2 | S2, S3 | los dos textos. Riesgo: ninguno | directa | hecha | `a4ca63a` |
| T3 | S4 | el cierre no repite lo que el agente ya le dijo al usuario, y `--medir` empieza con una frase que se entiende. Riesgo: ninguno | directa | hecha | `a4ca63a` |
| T4 | S5 | `--medir` dice qué reglas nunca saltaron y en cuántas ediciones. Riesgo: ninguno | directa | hecha | `a4ca63a` |
| T5 | S6 | los dos defectos. Riesgo: ninguno | directa | hecha | `a4ca63a` |

## Log

- **L1** (2026-12-23) El autor, de vacaciones: «Recuerda que te dejaré totalmente autonomía sin límites de tokens para automejorarlo en varios factores».
- **L2** (2026-12-23) T1: el roadmap pasa de 196 KB a 18 KB. De 241 ideas quedan 21, las que esperan algo o tienen un paso pendiente, y de 53 ítems de la cola, la R59 y esta. Un script movió las filas tal cual y comprobó que ninguna se perdió. Los estudios viejos citan líneas del roadmap de su commit, y esas citas no cambian.
- **L3** (2026-12-23) T3, qué sale hoy. En las sesiones grabadas de la `0.54.0` (`corrige-1-falso`), una regla se equivocó, el agente lo explicó y pidió el sí, y el cierre lo obligó a repetir todo el mensaje. Ahora no hace seguir si el agente ya vio ese bloqueo al editar y su mensaje final nombra la regla. Lo que se escribió por la shell sigue haciendo seguir. Y `--medir` contestaba «filas vivas=2» a la pregunta de si sirve.
- **L4** (2026-12-23) El autor: «También evalúa, ahora recuerda que tienes autonomía, como qué cosas podemos refactorizar o mejorar». Tres evaluaciones de solo lectura sobre `4c756c3`, con criterios distintos: lo que tardan los hooks, el código de producción, y las pruebas con `Doc/diseno.md`. No entran en esta versión: de ahí sale la próxima ronda.
- **L5** (2026-12-23) Lo que dieron las evaluaciones, con lo que comprobé yo.
  - **Dos defectos,** que entran acá (T5). Con `GIT_DIR` heredado, `doctor --arreglar` escribía `core.hooksPath` en el otro repo y decía OK. Ninguna prueba lo veía porque su contexto falso limpia el entorno. Y la skill `conocimiento` mandaba a leer `Doc/diseno.md`, que no viaja con el plugin.
  - **Código:** unas 650 líneas que se pueden quitar sin que se note: `MANIFIESTO` de los tres adaptadores, que solo leen las pruebas (146); `pi-plugin` sin simular a Pi (unas 355); un marco común para los CLI (unas 130); restos muertos (28). De los 14 `_git` repetidos, unificar ahorra 25 líneas: no vale la pena.
  - **Hooks:** unos 77 a 98 s en una sesión de 200 llamadas en Windows. Cerca de la mitad es arrancar Git Bash y Python. Lo que depende del código ahorra un 10 %. Llamar a Python sin shell ahorra unos 23 s, pero pierde la protección contra el alias de WindowsApps.
  - **Pruebas:** 26 de las 89 suites son el 91 % del tiempo del pre-commit. Las otras 63 corren en poco más de un minuto.
  - **`Doc/diseno.md`** está al día (sus 302 referencias a funciones existen). Su problema es el tamaño.
- **L6** (2026-12-23) T3 en una sesión real de Claude Code con Sonnet 5.5, sobre `a4ca63a`: se pidió la distancia a la tienda en kilómetros, y TS-01 («los montos se muestran con formatearMoneda») saltó por un `toFixed(1)` que no es dinero. El agente lo explicó una vez, pidió el sí y el turno cerró: un solo mensaje final. El registro tiene el bloqueo de la edición, y la foto del turno quedó borrada, así que el cierre corrió. Con la `0.54.0`, el mismo caso dio dos mensajes casi iguales. No lo probé en Codex ni en Pi, que también pasan el último mensaje.
- **L7** (2026-12-23) El autor: «Recuerda que te di total autonomía del proyecto todo con el fin se mejorar el proyecto cada decisión puedes utilizar un juez que revise todos los frentes y criterios y recomendaciones de decisión tomar». Un juez que no participó decidió dos cosas con los hechos y las opciones, sin mi preferencia.
  - **El lector único** sale en esta versión ([un-solo-lector](un-solo-lector.md), L10).
  - **El pre-commit** (R63): las 63 suites rápidas y la suite lenta de cada archivo tocado, por su nombre y sin grafo de imports. En 131 commits simulados baja de 14,5 minutos a una mediana de 2,8. A cambio, y en el mismo cambio, el pre-push a `main` o a una etiqueta exige una corrida completa en verde de ese árbol: hoy nada lo comprueba, y publicar con el CI verde es solo costumbre. Correr solo las rápidas soltaba demasiado: 88 de esos 131 commits tocan un módulo con suite lenta. Vuelve a como está si en un mes dos defectos reales llegan al CI y el pre-commit completo los habría frenado.
- **L8** (2026-12-23) El Auditor frenó `5c96857` por T3, y tenía razón: L3 no cumplía lo que decía. Mirar que el mensaje final nombre el ID no alcanza. Con dos errores de la misma regla, uno corregido y otro no, o con uno que mete la shell después, el turno cerraba y el usuario no se enteraba. Cinco formas, y la `0.55.0` frenaba las cinco.
  - **La salida, la más simple de las dos que propuso:** se quita la condición, y el mensaje del cierre pide no repetir la explicación. El hook siempre avisa. Depende de que el agente haga caso, así que va con una sesión real.
  - **`--medir`,** dos avisos suyos: «nunca saltaron» contaba ediciones de antes de que existiera la regla, y ahora cuenta desde su calibración. Y la frase del principio nombraba reglas que saltaron antes del periodo que dice.
- **L9** (2026-12-23) La sesión real de L8, dos veces, con Sonnet 5.5 en Claude Code y el pedido de L6. El cierre pidió otra vuelta en las dos. La segunda respuesta fue de dos o tres frases: la regla, el archivo, la línea y que espera la decisión. Antes repetía el mensaje entero. L6 queda superada: probaba la condición que se quitó.
