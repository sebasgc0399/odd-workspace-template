# Una corrección se vuelve regla con un solo sí (R55)

Objetivo: que lo que promete el titular sea lo más fácil de hacer. Rama `feat/r55-un-solo-si`, versión `0.52.0`.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10 (el mínimo).

## Specs

Las citas de S1 a S5 son del alcance que propuso el Auditor y aprobó el autor (L1).

- **S1**: «`graduar` se explica sola, con un ejemplo de regla y sin lo que no usa.»
- **S2**: «Un comando que ensaya la regla, la escribe y commitea. `cerrar` lo usa en lugar del script copiado.»
- **S3**: «Vale el error corregido antes del commit.» Hoy, «en un archivo nuevo sale con 1 y sugiere `--commit`, que no aplica. En uno que ya existía sale con 0 y ofrece una línea vecina que no tiene el error».
- **S4**: «`controles` por defecto y `completo` a pedido; el inicio rápido termina en la primera regla.» Vale para instancias nuevas: una que ya existe no cambia de perfil.
- **S5**: «Los mensajes de H1 y H5.» H1 es el de S3. H5: «`TS-01 archivos=0 aciertos=0` se lee como un corpus vacío, y quiere decir que no hubo aciertos en 3 archivos».

### El diseño de S1 a S3 (del orquestador)

- **El comando** es `plugin/scripts/graduar.py`. Sin `--aplicar` ensaya y no escribe nada en la instancia; con `--aplicar` escribe y commitea; con `--aplicar --sin-commit` escribe y deja el commit a quien lo llama (`cerrar`, que junta varias filas en su commit de cierre).

  ```text
  graduar.py --capa <capa> --regla <archivo> --resumen <texto> --motivo <texto>
             [--destino chequeo|pasiva|guard|skill|reviewer-PR|criterios|evidencia|descarte]   (chequeo por defecto)
             [--severidad CRITICAL|WARNING|SUGGESTION] [--tipo CE] [--numeros "a;b"]
             [--incidente <repo>:<ruta>@<hash>:<ini>-<fin> | --origen <origen>] [--evidencia <texto>]
             [--repo <repo>] [--legado <grupo>[,<grupo>]] [--aplicar [--sin-commit]]
  ```
- **`--regla`** es un archivo con la palabra `ID` donde va el id, que pone el comando. Para `chequeo`, una clase con `id = ID`, que se agrega al final de `verificar_<capa>.py` con su `REGLAS += (…,)`; nada de lo que ya está en el módulo cambia. Para `pasiva`, el texto, que entra al final del bloque `no-negociables` de la skill de la capa. Para `guard`, un objeto JSON sin `id`, que entra al final de `guards.json`. Para los demás destinos el comando agrega la fila y la evidencia y dice el id: el texto lo ubica el agente.
- **El ensayo** arma en una carpeta temporal los archivos como van a quedar, corre los dos chequeos de `matriz.py` y la calibración, y dice en pocas líneas: el id, **el error tal cual** (el texto del sembrado), si la regla lo atrapa, si salta en el código que ya está y en cuántos archivos miró, qué archivos cambia y el commit. Eso es lo que ve la persona antes de su único sí.
- **Con `--aplicar`** repite el ensayo desde el estado de ese momento y copia el resultado. Si algo falla, el commit incluido, deja los archivos y el índice como estaban. No arranca si uno de esos archivos tiene cambios sin commitear que no son suyos.
- **El corpus** es el de la última calibración de la capa, si hay una, para no cambiarle la medición a las otras reglas; si no, el repo de `--repo`, o el único de la capa.
- **El incidente.** Si el error llegó a un commit, su ubicación de git sigue siendo la preferida (`--incidente`): es el sembrado y el origen. Si no llegó, el sembrado es el texto de la sesión y el origen es `sesion:<AAAA-MM-DD>`, una forma nueva de la columna `origen`. Lo que se cede: hoy git garantiza que el error no se inventó a la medida de la regla; con el texto de la sesión, lo garantiza la persona, que ve la línea exacta en el sí.

Para todas: lo que no piden no cambia. El motor (calibración, línea base, disputas, hooks) no cambia. Un archivo que se commitea cambia solo de forma aditiva y los de antes se leen igual.

Lo que el Auditor avisó que va a mirar: repetir sus dos pruebas con un agente nuevo, y que las instancias que ya existen no cambien de perfil.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | todas | el documento y la R55 en la hoja de ruta | inline | en curso | |
| T2 | S1, S2, S3, S5 | `graduar.py`, la skill, `matriz.md` y `cerrar`, los dos mensajes. Riesgo: ítem 3 (una forma nueva de `origen`, un mensaje que cambia) e ítem 1 (escribe y commitea en la instancia), con verificador independiente | writer A, en su worktree, en paralelo con T3 (dos unidades con superficies separadas, de varios archivos cada una) | hecha (L5 a L7) | c0add52 |
| T3 | S4 | `controles` por defecto, su plantilla y el inicio rápido. Riesgo: ítem 3 (lo que propone el bootstrap), con el mismo verificador | writer B, en su worktree | hecha (L4) | a601c72 |
| T4 | todas | la prueba con agentes nuevos: una corrección antes del commit y una después | orquestador | hecha (L6, L7) | |
| T5 | todas | la versión `0.52.0`, el Auditor y la publicación | inline | hecha (L8, L9) | b12bd49, 10d773d |

## Log

- **L1** (2026-12-22) El alcance, del autor. Al Auditor: «Sigue con la auditoria para mejorarlo con el objetivo de simplificación y mejora de experiencia de usuario» y «Sí, pásale la propuesta a Roadmap para la 0.52.0». A mí, con el alcance a la vista: «Hazla y publícala (Recomendado)». Misma regla: el ok final del Auditor y el CI verde en los 4 jobs; antes de la `0.53.0` se vuelve a preguntar.
- **L2** (2026-12-22) La base es `5db11a1` (la `0.51.0` publicada más los docs de su cierre). El Auditor recorrió la `0.51.0` como una persona nueva y armó un prototipo: 5.020 palabras de instrucciones contra 414, 16 pasos contra 5 y 5 síes contra 1, con una corrida de cada uno. Se usa como idea y no como código: no cubre guards, reglas que no son chequeo, legado, otros CLI ni dos sesiones a la vez, y no deshace lo escrito si algo falla. Decisiones del orquestador:
  - **`REGLAS += (…,)` al final del módulo,** y no editar la tupla del principio: no hay que entender el módulo, sirve con una tupla o una lista, y el diff solo agrega.
  - **`sesion:<fecha>` como origen.** `memoria:<slug>` pasa la validación pero no dice la verdad. Un plugin anterior marca esa fila como mal formada en `matriz.py` y no la nombra al cargar la capa; el chequeo corre igual, porque lo lee del módulo.
  - **`mold_source`, la plantilla `capa.md` y la reescritura de los docs quedan fuera:** `capa.md` les pediría a todos fusionar una plantilla, y los docs son la idea 7 de [complejidad](../estudios/complejidad.md).
- **L3** (2026-12-22) El Auditor probó el diseño contra el motor de la `0.51.0` y encontró dos huecos, que entran a T2 antes de que esté escrito. En un módulo donde una regla no trae su `verificar`, `REGLAS += (…,)` no alcanza, porque el motor corre el `verificar(ctx)` del módulo y ese no llama a la nueva. Y una regla nueva que define un nombre que ya estaba (`PATRON`) apaga a la vieja sin que se note: el ensayo compara el veredicto de las demás reglas antes y después. Además, el ensayo dice qué repo y qué carpeta miró. El chequeo de cambios ajenos corre solo cuando el comando va a commitear: con `--sin-commit` el árbol es de `cerrar`.
- **L4** (2026-12-22) T3, del writer B. El perfil por defecto vive solo en la skill `bootstrap` y su `spec.md`: no cambió ningún script. Una persona con un repo contesta 3 preguntas, nacen 12 archivos y el doctor da 0 FALTA. Con una spec de la `0.51.0` sin `profile`, los hooks, `ticket.py`, el doctor y el bootstrap dan lo mismo antes y después. `CLAUDE.controles.md` baja de 597 a 395 palabras y ya no supone gentle-ai. El orquestador ajustó `Doc/porque.md`, `Doc/diseno.md` y un mensaje de `revisar_turno.py` que mandaba a una sección que ya no existe.
- **L5** (2026-12-22) T2, del writer A. La skill baja de 1.753 a 597 palabras y ya no manda a leer las 3.267 de `matriz.md`, que baja a 2.805. `graduar.py` quedó en 614 líneas, contra las 109 del prototipo: suma pasivas, guards, los demás destinos de `cerrar`, el legado, deshacer todo y no apagar reglas viejas. En un módulo con la forma vieja agrega un `verificar` de 9 líneas que corre el de antes con las reglas de antes. Una regla que solo avisa se puede aplicar, y el ensayo dice por qué solo avisa.
- **L6** (2026-12-22) La verificación.
  - **Tres agentes nuevos** (Sonnet), cada uno con lo que queda instalado y un caso distinto: un error corregido antes del commit, uno ya commiteado y graduado desde el repo de código, y una regla que ningún código comprueba. Los tres a la primera, con un sí, un archivo leído (la skill) y entre 36 y 48 s. Dudaron en cómo escribir una regla de varias líneas y en qué quiere decir `(a)`.
  - **El verificador independiente:** el todo o nada aguantó disco lleno en cada escritura, archivos de solo lectura y abiertos, hooks en rojo, `index.lock`, Ctrl+C y corridas a la vez. Un bloqueante: una regla de un paquete podía dejar de bloquear sin que se dijera. Además dio una lista de unas 50 líneas que cubren casos que nadie vive. Van todas en una tanda de corrección: el proyecto tiene que achicarse.
- **L7** (2026-12-22) La tanda de corrección y su rechequeo. `graduar.py` baja de 614 a 536 líneas. El bloqueante, cerrado: una regla de un paquete que deja de bloquear sale nombrada en el ensayo y al aplicar. El verificador repitió sus pruebas de todo o nada, de las reglas viejas y de dos corridas a la vez sobre la versión recortada, sin bloqueantes.
  - Los recortes dejaban un caso real: en una instancia de antes de la `0.32.0` con la capa vacía, el módulo devolvía `[]` sin mirar `REGLAS`, y la primera regla fallaba en el commit. Si el módulo es exactamente ese, se cambia por el vacío de hoy.
  - Dos agentes nuevos más: el error de varias líneas otra vez, ahora con una regla mejor, y uno con código viejo que tiene el mismo error y el usuario pidió no tocar, que terminó bloqueando solo lo nuevo. Son cinco de cinco, con un sí.
- **L8** (2026-12-22) El Auditor encontró un bloqueante y un aviso sobre `c0add52`, corregidos con su prueba. En Codex, con `.git` de solo lectura por el sandbox, el comando decía que otra sesión estaba usando git y se perdía el «Permission denied»: ahora culpa a otra sesión solo si el lock existe, y si no, muestra lo que dijo git. Y después de una corrida cortada entre escribir y commitear, el mismo comando pedía cambiarle el nombre a la clase: ahora mira primero lo que está sin commitear y nombra los archivos.
- **L9** (2026-12-22) Publicada. main `fc88ab1..10d773d`, etiqueta anotada `odd-ws--v0.52.0`, release en verde, gh-pages `3ee3b03`. El CI de la rama (51213945217), verde en los 4 jobs.
  - El Auditor dio su ok final sobre `10d773d`, sin bloqueantes: 88 de 88 en 3.12 y 3.10, un diferencial de 21 comandos y hooks en los dos perfiles, 29 de 30 mutantes muertos, y sus dos pruebas con agentes nuevos, a la primera y con un sí.
  - Sus tres avisos quedan aquí, sin idea nueva: repetir solo el ensayo después de una corrida cortada todavía pide cambiar el nombre de la clase; en `controles`, `--destino criterios` o `reviewer-PR` dice que el archivo lo genera el bootstrap, y ahí no lo genera; y con Ctrl+C al aplicar, el mensaje sale sin motivo, aunque deshace todo.
