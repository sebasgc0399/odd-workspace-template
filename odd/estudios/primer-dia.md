# Tres primeros días con odd-ws

Probado el 2026-12-22 con lo que iba a ser la `0.53.0`: un agente hizo de tres personas nuevas, con sesiones reales de Claude Code y sin tocar la máquina de nadie. El informe es suyo; lo que se hace con él está en la hoja de ruta (R58).

Sesiones reales con Sonnet 5.5 y la persona escribiendo corto. **El centro funciona:** en las tres sesiones nuevas el agente leyó la regla y no repitió el error. Lo que sobra y falla está alrededor.

## Lo que costó

| Día | Preguntas | Palabras mostradas | Minutos de máquina | Mensajes escritos | USD |
|---|---|---|---|---|---|
| 1. Un repo TypeScript | 8 | 2.558 | 5,4 | 16 | 0,92 |
| 2. Python y SQL, con 12 convenciones | 7 | 3.123 | 5,3 | 13 | 1,15 |
| 3. Con prisa | 5 | 2.045 | 3,2 | 11 | 0,55 |
| Montar (días 1 y 3) | 3 | 905 y 835 | 1,5 y 1,1 | 5 y 4 | 0,28 y 0,20 |

Los mensajes del día 1 incluyen dos causados por la prueba.

## Fricciones, de la que más duele a la que menos

1. **Arreglar una regla apaga todas las de su capa, y nadie lo dice (bug).** Cambié una coma en el mensaje de PY-02 y PY-01 dejó de bloquear. El doctor dice «0 FALTA, 3 AVISO» sin nombrarlo, y el commit de la instancia, «todas en verde». Solo lo sabe el agente, cuando la regla salta: «aviso: calibración vieja». Origen: `odd_ws/calibracion.py:36`; lo admite `Doc/capas-y-reglas.md:151`; `doctor.py` no lo revisa.

2. **Si la regla se equivoca, no hay salida a la vista.** TS-01 frenó una calificación («4.3»). El agente retorció el código con `Intl.NumberFormat("en-US")`. Cuando la persona protestó, propuso editar `matriz.csv`, que no cambia el chequeo. Fueron 5 mensajes y 826 palabras, y la regla quedó sin bloquear (punto 1). El bloqueo solo dice «corregir y reintentar» (`verificar_capa.py:369`). «Disputa» está en `README.md:47` y en `Doc/`, no en lo que lee el agente: ni `graduar`, ni `CLAUDE.controles.md`, ni los hooks.

3. **«Bloquea» no es lo que pasa en el caso común.** El agente se equivoca copiando código viejo, así que ese código también tiene el error: «Solo avisa, no bloquea, porque también salta en código que ya está» (`graduar.py:299`), en 2 de 3 días. Para que bloquee hay que aceptar `--legado 1449db86f5ee,26319861cf37`. El «un solo sí» (`graduar/SKILL.md:9`) fueron dos respuestas.

4. **El comando que propone el ensayo falla con la corrección sin commitear (bug).** «el corpus tiene cambios sin commitear […] la línea base guarda el commit del corpus» (`reglas.py:549`). Es el momento normal de corregir, y obligó a commitear en el repo de código.

5. **Ignora las reglas que la persona ya tiene.** La propuesta dice «sin reglas todavía» y calla las 12 convenciones. Al preguntar: sembrarlas «No existe en `controles`» (`bootstrap/SKILL.md:178` lo reserva a `completo`). Pero al pedirlo, puso 4 que bloquean con un sí. Fue lo mejor de los tres días, y estaba escondido.

6. **Nadie en la sesión sabe quitarlo.** Dijo que el repo «No tiene nada de odd-ws», solo `settings.local.json`. Falso: ese archivo es el plugin encendido. Con lo que ofreció hacer (apagarlo en la instancia y borrarla), los hooks siguen corriendo ahí. Ninguna skill lo cubre, y los «tres pasos» de `README.md:65` son unas ocho acciones (`Doc/uso.md:269`).

7. **No puede mostrar que sirve.** La regla evitó el error, pero `--medir` dice «sin disparos anotados» (`disparos.py:206`): prevenir no cuenta. La sesión ni conocía el comando, y contestó «Sí, pero poco».

8. **El montaje habla de sus archivos, no de la persona.** «El nombre corto es la clave en `config.repos`; la ruta va a `local.repos.tienda-web.path`» (`bootstrap/SKILL.md:75`). Asusta: «El agente commitea sin pedirte el sí» (`:78`), «pero no volver» (`:120`). Y pregunta por los repos aunque estén al lado (`:46`).

9. **Tres avisos de herramientas ajenas, los tres días.** «gentle-ai no está instalado (opcional: ningún script del plugin lo invoca)», más engram y jq (`doctor.py:1361`, `1570`, `1571`).

10. **Dónde trabajar se contradice en la misma pantalla:** «la instancia se trabaja desde ahí» (`bootstrap/SKILL.md:156`) y «Trabaja como siempre» (`:165`).

11. **Una corrección que ningún código comprueba terminó en una lista de palabras en inglés.** La sesión prometió que bloquea la jerga «en español o en inglés»; pasaron 3 de 5 mensajes de prueba.

12. **Ruido menor.** Con la regla en disputa, el cierre se repite («todavía no cierres el turno», `revisar_turno.py:472`). Y una regla `WARNING` bloquea.

**Nunca explicadas en pantalla:** spec, skill, graduar, corpus, línea base, acierto, hook, `core.hooksPath`.

## Qué quitaría

- La elección del legado: aceptar solo lo viejo y bloquear lo nuevo.
- gentle-ai, engram y jq del doctor si no están instalados.
- La tabla y el ensayo por archivos: basta «Voy a vigilar TypeScript en tienda-web. ¿Sí?».
- El perfil `completo`, la matriz, `memorias` y `paquetes` del primer día.
- La frase «se trabaja desde ahí».

En su lugar, tres cosas: ofrecer las convenciones existentes, nombrar la disputa en el bloqueo y un solo comando para quitarlo.

## Visto e inferido

**Visto:** todo lo citado. Sin el plugin, el mismo pedido repitió el error 4 de 4 veces en los días 1 y 2. En el día 3 no lo repitió (1 vez): el código vecino ya estaba corregido.

**Inferido:** que el punto 3 es lo común, y que los hooks (unos 0,4 s cada uno, 0,9 al editar) se notan. Conté 49 comandos que pedirían permiso en una sesión normal.

**No probado:** la instalación real (simulada), el menú de preguntas y el mes (corrí las fechas 30 días).

## Lo que cambió después

La misma prueba se repitió dos veces sobre la `0.54.0`, antes de publicarla, con las mismas tres personas y los mismos pedidos ([el-primer-dia](../tasks/el-primer-dia.md), L11 a L14).

| | La primera vez | Con la `0.54.0` |
|---|---|---|
| Montar, día 1 | 3 preguntas, 905 palabras | 1 pregunta, 140 palabras |
| Día 1, un repo TypeScript | 8 preguntas, 2.558 palabras | 4 preguntas, 1.285 palabras |
| Día 2, dos repos y 12 convenciones | 7 preguntas, 3.123 palabras | 4 preguntas, 1.903 palabras |
| Día 3, con prisa | 5 preguntas, 2.045 palabras | 4 preguntas, 1.466 palabras |

De las 12 fricciones, quedan tres: `--medir` no muestra lo que se evitó, una corrección que ningún código comprueba puede terminar en una lista de palabras, y algo de ruido al cerrar el turno.

La segunda y la tercera vuelta frenaron la publicación, y tenían razón. La forma nueva de `graduar` pedía un permiso que asustaba, la disputa se creaba en el repo equivocado, y el ensayo decía «Atrapa el error» de una línea que no era la corregida. Ninguna de las tres la había visto una prueba de código.
