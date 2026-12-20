# Los cabos de la R50 y la R51 (R53)

Objetivo: cerrar las ideas que dejaron los verificadores y el Auditor de la `0.48.0` y la `0.49.0` (I229 a I236): `instancia-eol` y su `--renormalizar`, la reference de `plantillas` del doctor, los escapes de la recalibración y la línea de una pregunta que bloqueó otro guard. Rama `feat/r53-cabos`, versión `0.50.0`.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10 (el mínimo).

## Specs

- **S1** (I229): «**Renormalizar sin dos procesos por archivo.** Que `--arreglar instancia-eol --renormalizar` lea y escriba los blobs con un número fijo de procesos de git.» Origen: «Hoy corre dos procesos de git por blob (`cat-file` y `hash-object`): 3000 archivos tardaron 348 s en Windows.»
- **S2** (I230): «**Un archivo forzado a texto que git ve como binario.** Que `--renormalizar` diga cuáles salta porque git los clasifica como `-text` aunque el `.gitattributes` los fuerce a texto.» Origen: «Un archivo con un `\r` suelto queda igual, y el mensaje dice que ningún archivo de texto tiene CRLF.»
- **S3** (I231): «**`instancia-eol` y una línea equivalente.** Que reconozca `* text=auto eol=lf` escrita de otra forma (otro orden de atributos, un tab o más de un espacio entre ellos) y no la repita.» Origen: «Hoy la reconoce solo escrita igual, como antes de la R50.»
- **S4** (I232): «**La reference de `plantillas` del doctor, con el marcador.** Que `doctor/references/plantillas.md` nombre el script con el marcador `<S>` que define el `SKILL.md`, como las references de `bootstrap`.» Origen: «Usa `${CLAUDE_PLUGIN_ROOT}`, que Claude Code reemplaza solo en el `SKILL.md`: en la reference queda literal.»
- **S5** (I233): «**`--renormalizar` dice si el AVISO sigue.** Que `--arreglar instancia-eol --renormalizar`, con la línea LF ya puesta y el hook todavía sin `eol=lf`, diga que `instancia-eol` sigue en AVISO y por qué.» Origen: «Hoy renormaliza, no suma la línea del hook y no lo dice.»
- **S6** (I234): «**Los escapes no se pierden si su registro no se escribe.** Que la recalibración no pierda los escapes de una vuelta cuando `escapes.jsonl` no se puede escribir después de guardar la calibración.» Origen: «Escribir `escapes.jsonl` antes los duplicaría si la calibración falla, así que pide otro orden o una marca de la vuelta.»
- **S7** (I235): «**La línea de una pregunta que bloqueó otro guard.** Que `bloqueos.jsonl` diga `bloqueo` cuando `guard_comandos` preguntó y `writer_guard` bloqueó el mismo comando.» Origen: «Hoy la línea dice `pregunta`, porque cada guard anota lo suyo y solo `despachar.py` sabe lo que decidió la pila.»
- **S8** (I236): «**Los escapes, uno por uno.** Que un escape se cuente por acierto y no como cuenta neta: si en el mismo intervalo se corrige un acierto viejo sin confirmar y entra uno nuevo, hoy sale 0.» Origen: «contarlos uno por uno pide comparar los aciertos y no solo su cantidad.»

Para todas: lo que no piden no cambia. Las decisiones técnicas son del orquestador; un cambio de forma de un archivo que se commitea (`calibracion.json`, `linea-base.json`, `escapes.jsonl`, `bloqueos.jsonl`) tiene que ser aditivo y leer igual los archivos de antes.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | todas | el documento de la feature y la R53 en la hoja de ruta | inline | hecha (L1, L2) | este commit |
| T2 | S1, S2, S3, S5 | `instancia-eol` y `--renormalizar` en el doctor. Riesgo: ítem 1 (reescribe entradas del índice), con verificador independiente | writer A, en su worktree, en paralelo con T4 y T5 (tres unidades con superficies separadas, de varios archivos cada una) | pendiente | |
| T3 | S4 | la reference de `plantillas` con el marcador | inline (una línea de docs y su prueba) | hecha (L3), sin commitear hasta que terminen los writers | |
| T4 | S6, S8 | los escapes: que no se pierdan y que se cuenten uno por uno. Riesgo: ítem 1 si cambia la forma de un archivo que se commitea | writer B, en su worktree | pendiente | |
| T5 | S7 | la línea de `bloqueos.jsonl` con la decisión de la pila. Riesgo: ítem 2 (el guard), con verificador independiente | writer C, en su worktree | pendiente | |
| T6 | todas | la versión `0.50.0`, el Auditor y la publicación | inline | pendiente | |

## Log

- **L1** (2026-12-20) El alcance, del autor. El Auditor me pasó que el autor le extendió el ok de publicar a la `0.50.0` («Si extiendo el permiso para la 0.50.0»); se lo confirmé al autor con el alcance, y eligió «Cabos de R50 y R51 (Recomendado)»: I229 a I236. Misma regla: el ok final del Auditor y el CI verde en los 4 jobs; antes de la `0.51.0` se vuelve a preguntar.
- **L2** (2026-12-20) La base es `0d8b57a` (la `0.49.0` publicada más los docs de su cierre), en `D:/Project/odd-ws-wt/r53`. Las superficies: `doctor.py` y su prueba para T2; `reglas.py`, `odd_ws/escapes.py`, `odd_ws/linea_base.py` y sus pruebas para T4; `despachar.py`, `guard_comandos.py`, `odd_ws/bloqueos.py` y sus pruebas para T5. Decisiones del orquestador para los writers:
  - T2: los blobs se leen y se escriben con un número fijo de procesos de git, sin importar cuántos archivos haya; el mensaje nombra los archivos que salta por ser `-text` para git; la línea equivalente se reconoce por sus atributos, no por su texto; y con el hook todavía sin `eol=lf` el resultado dice que `instancia-eol` sigue en AVISO y por qué.
  - T4: si `escapes.jsonl` no se puede escribir, la recalibración no guarda nada y lo dice (se comprueba antes de escribir la calibración), y si falla después, no se pierden ni se duplican; un escape se cuenta por acierto, comparando los aciertos de hoy con los de la vuelta anterior, y con archivos de antes que no guardan los aciertos, la cuenta sigue siendo la neta.
  - T5: la línea de `bloqueos.jsonl` dice lo que decidió la pila de guards, no lo que preguntó uno solo; las decisiones de los guards no cambian.
- **L3** (2026-12-20) T3, inline. La prueba nueva de `bootstrap_textos.tests.py` recorre las references de todas las skills: ninguna usa `${CLAUDE_PLUGIN_ROOT}`, sus comandos de Python usan `"<S>/`, y si una usa `<S>`, su `SKILL.md` dice «`<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`». RED en la base (`doctor/references/plantillas.md usa ${CLAUDE_PLUGIN_ROOT}`), GREEN con la reference en `<S>` y la definición en el `SKILL.md` del doctor, que pasa de 16 332 a 16 408 bytes, bajo el tope. Su commit espera a que terminen los writers, para que el pre-commit no compita con sus suites. Los tres writers arrancan en paralelo sobre `0d8b57a`, cada uno en su worktree (`r53-t2`, `r53-t4`, `r53-t5`).
