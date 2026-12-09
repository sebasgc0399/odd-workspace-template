# La siembra con receta (R41)

Objetivo: que sembrar las reglas que un repo ya tiene escritas sea una receta de `/odd-ws:abrir`, como la del mapa, y no un párrafo que cada uno improvisa. Rama `feat/r41-siembra`, encadenada después de R40 (arrancó en `b45e8e3` y se pone al día con fast-forwards). Entrega: la `0.40.0`, publicada con el ok del Auditor y el CI en verde. Pruebas: las suites `*.tests.py` de `plugin/scripts`.

## Specs

- **S1** (I136, prioridad alta): **Arranque, la siembra con receta.** Reabre la I16: una receta de siembra en `/odd-ws:abrir`, como la del mapa, que lee el `CLAUDE.md` y los docs de cada repo y propone regla por regla con el origen `archivo@commit`. Separa las reglas vigentes de las que vienen de una forma de trabajar vieja, dice qué evidencia lleva una regla sembrada y, al cerrar, propone cómo dejar el `CLAUDE.md` del repo. Hoy la siembra es un párrafo de «Lo que sigue» (`bootstrap/SKILL.md:226`), y `cerrar memorias` lee las memorias pero no el `CLAUDE.md` (`cerrar/references/memorias.md:7,43`). En la prueba el usuario preguntó «¿eso no lo debería hacer odd-ws?». El criterio «cada regla del `CLAUDE.md` a la matriz» metió reglas de una metodología que ya no usa, que se descartaron después. `evidencia.md` pide evidencia y una regla copiada solo tiene la línea donde estaba escrita. Al cerrar, el `CLAUDE.md` del repo seguía diciendo lo viejo. Se recicla la receta del mapa (`abrir/references/mapa.md`) como molde y el sí regla por regla.

Decisiones del orquestador:
- La receta vive en una referencia nueva, `abrir/references/siembra.md`, con la forma de `abrir/references/mapa.md`. `abrir/SKILL.md` solo la apunta: no tiene tope de bytes, pero lo que pasa de ~5000 tokens no vuelve después de compactar.
- Cada regla candidata sale con su origen `archivo@commit:líneas` y una pregunta numerada para todas a la vez: cuáles siguen vigentes y cuáles son de una forma de trabajar vieja (las viejas se descartan con su porqué).
- La evidencia de una regla sembrada es la línea donde estaba escrita, citada en `evidencia.md` como «sembrada de `<archivo>@<commit>`».
- Al cerrar, `cerrar` propone cómo dejar el `CLAUDE.md` del repo (por ejemplo, un puntero a la instancia), sin escribir en el repo sin el sí del usuario.

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| T1 | S1 | delegada (writer): la receta y sus pruebas de texto; los cambios en `abrir/SKILL.md`, `bootstrap/SKILL.md` y `cerrar` se proponen, porque otras versiones los tocan antes | hecha (L3) | `8d965cf` |
| T2 | todas | inline: la versión | hecha (L4) | |
| T3 | todas | la auditoría | pendiente | |

## Log

- **L1** (2026-12-08) El autor, sobre el plan de versiones: «Vale, me parece bien, quiero que trabajes toda la noche en loop y trabaja con el auditor»; después, «Publica cada una» (con el ok del Auditor y el CI en verde) y «sigue trabajando en paralelo».
- **L2** (2026-12-08) T1 escribió `abrir/references/siembra.md` y nada lo apunta todavía.
  - Corrección al supuesto del brief: el `origen` de una regla sembrada no puede ser el archivo del repo, porque `matriz.py` rechaza `<repo>:` y sin el repo la ruta se lee como un archivo de la instancia. Por eso el `origen` cita la línea de la bitácora del ticket, y la ubicación `<repo>:<ruta>@<hash>:<ini>-<fin>` va en la bitácora y en `evidencia.md` («sembrada de …»).
  - Las reglas viejas quedan en la bitácora con su porqué y no entran a la matriz, porque un `descarte` retira una regla que estuvo viva.
  - Las ediciones propuestas tienen el texto exacto en el scratch del orquestador (`aplicar_propuestas.py`): el puntero en `abrir/SKILL.md:120`, el párrafo del bootstrap (`:226`), una sección «Una regla sembrada» en `cerrar/references/matriz.md` (no en `cerrar/SKILL.md`, que no tiene lugar), `Doc/uso.md` y `Doc/diseno.md:1162`, y dos pruebas en `bootstrap.tests.py` y un caso en `matriz.tests.py:221`.
  - Probadas en una copia: `bootstrap` 221/221, `matriz` 74/74, `memorias` 46/46.
- **L3** (2026-12-09) Con la R40 commiteada (`3128e52`), la rama se puso al día con un fast-forward y se aplicaron las ediciones propuestas: todos los anclajes coincidieron. Suman el puntero de `abrir/SKILL.md`, el párrafo del bootstrap, la sección «Una regla sembrada» de `cerrar/references/matriz.md`, `Doc/uso.md`, `Doc/diseno.md` y las pruebas de `bootstrap.tests.py` y `matriz.tests.py`. La sección `0.40.0` del CHANGELOG va con el commit de versión, después de la etiqueta de la `0.39.0`.
- **L4** (2026-12-09) La `0.39.0` se publicó (`3128e52`, etiqueta `odd-ws--v0.39.0`). El Auditor dejó cuatro huecos de prueba en el código de la R40, que funciona bien: la nota de renombre vieja (T2 y T3), el `IGNORECASE` de `_rama_nueva` (T16), el antes-del-código que deja pasar si no puede escribir su marca (V7) y un enlace con ruta de la máquina al reescribir (E2). Van como un commit de solo pruebas en esta rama (`0cc9a86`, 79 de 79 en el pre-commit), antes del de versión, y el Auditor revisa ese diff sin repetir la auditoría de la `0.39.0`. Sus avisos sobre `--renombrar` quedan como I192 en la hoja de ruta, y los atajos de los guards que ya estaban en la base, como I191.
  - La versión: `0.40.0` en `package.json`, los dos `plugin.json`, el `README`, `Doc/uso.md` y `Doc/actualizar.md`; `tools/huellas.py` suma la `0.40.0` con las mismas huellas que la `0.39.0`, porque la R41 no cambia ninguna plantilla. La hoja de ruta marca hechas las ideas de R38 a R41 que seguían como nuevas o en la cola.
