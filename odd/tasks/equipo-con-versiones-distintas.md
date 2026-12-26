# Un equipo donde no todos tienen la misma versión (R72)

**Objetivo:** que nadie pierda una regla, ni deshaga el trabajo de otro, porque en el equipo hay versiones distintas de odd-ws o dos personas calibran a la vez. **Rama:** `feat/v064`, sobre la `0.63.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

La vara: una versión vieja ya publicada no se puede corregir. Lo que llega de ella lo tiene que decir la nueva, a quien lo recibe. Y se prefiere quitar a agregar.

## Specs

- **S1. El pre-commit de la instancia dice lo que el commit apaga o pierde, por cualquier camino.** Hoy solo mira si cambió el módulo: de seis formas de apagar una regla, avisa una.
  - **Avisa, sin frenar,** cada regla que bloqueaba en `HEAD` y ya no bloquea en el commit: por recalibrar con otro repo, por un error que entró al repo, por una disputa o por un cambio del módulo. Reemplaza al aviso de hoy, no se suma. Calla si la regla se retiró a propósito, y en un commit que no toca reglas ni registro.
  - **Frena** si el commit pierde una regla: de una fila que estaba en `HEAD` (o en `MERGE_HEAD`) no quedan, en ninguna fila, ni su resumen, ni su motivo, ni su línea de `evidencia.md` (sin su fila, la línea sola no cuenta). Se comparan los valores leídos, no el texto del CSV. Una regla se retira con `descarte`, no se borra: una que desaparece es casi siempre un choque mal resuelto. Dice cuál se perdió y cómo recuperarla.
  - **No frena:** pasar una regla a otro id al resolver un choque, cambiar el `rule_prefix` de la capa, `--corrige`, `--retira` ni mejorar la redacción de una fila. En un merge, tampoco si estaba en el ancestro común y uno de los dos lados ya la había quitado. Si la matriz entera ya no está en el commit, no opina. Deshacer la propia graduación con `--amend` no se distingue, así que el mensaje da la salida: `git reset --soft HEAD~1`, o ponerla en `descarte`.
- **S2. El primer toque no afirma que corre una regla que no corre.** Si la matriz de esa capa no cuadra, lo dice en una línea, con las reglas que son. Es lo único que alcanza al daño que llega de un compañero con una versión vieja.
- **S3. El doctor no va hacia atrás.** Si un writer o lo anotado en `plantillas` es de una versión más nueva que la del plugin, no ofrece arreglo y dice «actualiza tu odd-ws». Si todas las copias son idénticas a las de esta versión, no hay nada que anotar; con una editada, sigue pidiendo anotarla, porque lo anotado es la base de la próxima fusión.
- **S4. Recalibrar no borra código viejo aceptado de archivos que siguen existiendo.** Pasa con otro repo de la misma capa, y también con una carpeta más angosta del mismo repo. En esos casos no guarda nada, dice qué se perdería y con qué se calibra, y cómo cambiar a propósito: el archivo y el nombre exacto de la capa. Si el repo de lo aceptado ya no está declarado en la config, por ejemplo porque se renombró su clave, hace lo de hoy.
- **S5. Un clon atrasado no borra la calibración buena de una regla.** Si el error de la regla es un incidente de git que ese clon no tiene y el módulo no cambió, la regla conserva su calibración, y se dice.
- **S6. Una clave que no se conoce en `calibracion.json` o `linea-base.json` puede ser de un odd-ws más nuevo:** el mensaje lo dice, y pide actualizar antes de tocar el archivo. `CONTRIBUTING.md` lleva la regla: no se suman claves a esos dos archivos, porque apagan los bloqueos de quien no actualizó.
- **S7. `Doc/equipo.md`:** si dos personas gradúan a la vez en capas distintas, se dejan las dos filas (hoy manda a rehacer la graduación sin necesidad). Actualicen todos el mismo día, y por qué. En `capas-y-reglas.md`, una frase sobre una capa con dos repos: la línea base es de uno solo.
- **S8. Cuatro pruebas de `triaje.py` que faltaban** (los mutantes del Auditor sobre la `0.63.0`): borrar un archivo de prueba vacío, una base que no se puede leer, una prueba que se nombra a sí misma y una que nombra solo un archivo del segundo repo.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1 a S8 | delegada a un escritor: los arreglos ya están ensayados, y el contexto de la sesión principal va lleno | hecha: S4 a S6 en `5519fbe`, S3 y S8 en `d38da46`, S1 y S2 en `282e54f` |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer pruebas, o simulaciones con proyectos, y podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo».
- **L2** (2026-12-25): la simulación puso a dos personas sobre la misma instancia, una con la `0.63.0` y otra con la `0.36.0`, la `0.58.0` o la `0.61.0`. **Los formatos aguantan:** lo que una gradúa, corrige o retira, la otra lo aplica igual. Falla la protección que la versión nueva sumó solo de su lado.
- **L3, lo que no tiene arreglo aquí.** Con menos de la `0.47.0` los guards del equipo no corren; con menos de la `0.52.0` no se puede graduar sobre filas nuevas; y con la `0.61.0` o menos, la primera recalibración después de renombrar una carpeta borra lo aceptado. Los tres se arreglan solo si esa persona actualiza.
- **L4, lo que no se toca.** Una línea base por repo resolvería las capas con dos repos, pero cambia el formato, y eso apaga los bloqueos de quien no actualizó (S6).
- **L5** (el Auditor, al leer la spec): buscar una fila perdida por su id frenaba cinco casos legítimos, entre ellos resolver bien un choque. Se busca por su contenido. S4 mira si se pierde algo de archivos que existen, y no solo si cambió el repo. En S3, una copia editada sigue pidiendo anotar: con una base vieja, la próxima fusión choca en una línea que nadie editó.
- **L6** (al revisar lo del escritor): su versión daba por viva a una regla si quedaba su línea en `evidencia.md`, aunque su fila ya no estuviera. Es justo lo que deja quien resuelve el choque con un lado en `matriz.csv` y los dos en `evidencia.md`. La evidencia cuenta ahora solo con su fila, y si un ID tiene varias líneas, cuentan juntas.
- **L7** (de una auditoría de la publicación, el mismo día): Codex, sin `--ref`, actualiza `odd-ws` solo al abrirse, y sus hooks dejan de correr hasta que se aprueban otra vez. Se suma a esta versión porque es la próxima que les va a llegar así. En la misma auditoría: `paquetes.py actualizar` no avisaba de una inyección de prompt, y `git push` sin `--atomic` podía dejar publicada la etiqueta de algo que no entró a `main`.
- **L8** (el Auditor, sobre una copia de una instancia real con 31 reglas): S1 frenaba una fila mejor redactada, porque solo leía la evidencia escrita como `ID:`; callaba la pérdida de 9 de las 31, porque comparten el motivo con otra; y quitar una capa entera dejaba en círculo entre dos mensajes. Ahora es de un ID la línea que empieza por él, escrita como sea; un valor repetido en la matriz solo cuenta en su mismo ID; y el mensaje dice cómo quitar una capa. También un `print` suelto en el módulo de una capa ensuciaba la salida del primer toque.
- **Sin cubrir:** fuera de un merge, una regla con el mismo ID y el mismo motivo pasa por la que reemplazó. Un rebase que resuelve todo el choque con el otro lado deja un commit vacío, y git no corre ningún hook. El primer toque no nombra un ID repetido. Con una clave nueva en `linea-base.json`, el aviso de cada edición dice «no pasó la calibración», y el porqué lo da el doctor.
