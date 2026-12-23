# Hooks más rápidos (R57)

Objetivo: que odd-ws haga esperar menos, sin cambiar ninguna decisión. Rama `feat/r57-hooks-rapidos`, versión `0.54.0`.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10 (el mínimo).

## Specs

- **S1**: ninguna decisión, mensaje ni archivo que escribe un hook cambia. Lo único que cambia es cuánto tarda.
- **S2**: el lanzador `odd-python` arranca una sola shell por hook en Claude Code y no crea ningún proceso propio antes del de Python, si `python3` está en el PATH.
- **S3**: `revisar_turno` saca el commit de `HEAD` del `status` que ya corre, y no de otro `rev-parse`.
- **S4**: `verificar_capa`, después de editar, no le pregunta a git dos veces lo mismo. Hoy son 7 procesos en una edición de un archivo versionado; 4 o 5 deberían alcanzar.
- **S5**: ningún hook importa `dataclasses` ni `inspect`, ni `shutil` si no lo usa. `eventos` mantiene su contrato: inmutable, iguales por valor y tipo, `repr`, argumentos por nombre y por posición, y `replace`.
- **S6**: en Claude Code, el lanzador importa el módulo de cada hook y llama a su `main()`, en lugar de correr el archivo, así que usa su bytecode guardado. El módulo se comporta igual que como `__main__`: argumentos, código, bytes de la salida y del error, `sys.path`, el nombre que escriben `fallas` y `hooks-en-curso`, `guardar_bytecode`, un módulo que no se importa, `PYTHONSAFEPATH`, `-B` y una carpeta del plugin de solo lectura. Codex y Pi no cambian. (La S6 de antes, el `Read` que sale antes, se descartó: L7.)
- **S7**: una medición que se puede repetir, con el antes y el después de cada hook, en el Log.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1 a S7 | los hooks. Riesgo: ítem 2 (los guards y la revisión pasan por el código que cambia) | delegada | hecha | aff19e9 |
| T2 | todas | la versión `0.54.0`, el Auditor y la publicación | inline | hecha | a263e26 |

## Log

- **L1** (2026-12-22) El autor, de vacaciones: «mejora el proyecto hasta que se acabe los tokens tienes total libertad» (L1 de [menos-pendientes](menos-pendientes.md)).
- **L2** (2026-12-22) De dónde sale. El estudio I52 comparó una línea en el `CLAUDE.md` con una regla de odd-ws: evitaron lo mismo, y odd-ws tardó unos 7 s más por tarea corta. Cerca de 2,5 s son del modelo; el resto, espera de hooks. Es un costo medido y lo paga todo el mundo, así que va antes que cualquier otra cosa. El Auditor llegó a lo mismo.
- **L3** (2026-12-22) La medición de partida, en Windows 11, con Git Bash y Python 3.14, una instancia de `controles` con una regla y un repo de unos 20 archivos. Mediana de 8 corridas, en milisegundos:

  | Hook | Entero | De eso, lo que hace Python |
  |---|---|---|
  | Inicio de la sesión | 482 | 183 |
  | Inicio del turno | 628 | 339, con 2 git (143) |
  | Leer | 479 | 183 |
  | Antes de editar | 431 | 141 |
  | Después de editar | 960 | 663, con 7 git (463) |
  | Fin del turno | 643 | 336, con 2 git (153) |

  Una sesión corta corre unos 10 hooks: unos 6 s. Por piezas:
  - `bash -c exit` tarda 94; `sh` adentro, 33 más; `python -c pass`, 73. El lanzador completo con un script vacío tarda 253, así que unos 50 son del lanzador mismo: `cr=$(printf '\r')` crea un proceso en cada corrida y solo sirve en el último recurso.
  - De los imports, `dataclasses` con `inspect` cuesta unos 38, y `odd_ws.eventos`, 15 por armar sus clases. En `revisar_turno`, `shutil` cuesta 20.
  - Cada proceso de git, unos 65. Después de editar: `cat-file blob HEAD:<ruta>`, `blame`, `cat-file --batch`, `rev-parse --show-toplevel`, `ls-files --error-unmatch`, `cat-file -e HEAD:<ruta>` y `diff`.
- **L4** (2026-12-22) El coordinador pidió fijar con pruebas tres cosas del comando nuevo, porque ahora corre dentro de la shell que arrancó Claude Code, y volver a `sh` si alguna no se cumplía en alguna shell: que sin el lanzador, sin poder leerlo o sin Python el hook salga con un código que `onFailure` bloquea; una ruta del plugin con espacios, acentos y barras de Windows; y que nada de la shell de quien llama cambie lo que corre (`set -f`, `IFS`, `BASH_ENV`, un alias, una función con el mismo nombre). Las tres se cumplen en dash, bash, bash en modo POSIX y zsh en Ubuntu, y en Git Bash (bash, bash en modo POSIX y sh). Los códigos, antes y ahora:

  | Caso | dash | bash | zsh | Git Bash |
  |---|---|---|---|---|
  | Sin Python | 127 y 127 | 127 y 127 | 127 y 127 | 1 y 1, con el mismo mensaje |
  | Sin el lanzador, o ilegible | 2 y 2 | 2 y 1 | 2 y 127 | 127 y 1 |

  Ninguno es 0 (en Git Bash, el lanzador ilegible no se probó). El segundo caso lo escribe la shell y no odd-ws, así que cambia el número y el principio de su mensaje, no la ruta que nombra. Con la forma vieja, un alias o una función `sh` en el `BASH_ENV` dejaba al hook sin correr y con salida 0; con la nueva, no.
- **L5** (2026-12-22) Lo que se hizo:
  - **S2:** `odd-python` define la función `odd_python`, y `hooks.json` la carga con `.` y la llama. Se fue el proceso de `cr=$(printf '\r')`: el `\r` del `__target__` sale con el patrón `[[:cntrl:]]`. Llamado como un script, `odd-python` corre como antes, porque así lo llama una instancia con la copia de emergencia. `hooks-arranque` del doctor mide la misma línea.
  - **S3:** `_candidatos` recuerda el `HEAD` que dio cada `status`, y `_cabeza` lo usa, al empezar y al terminar el turno.
  - **S4:** un solo `git rev-parse` da la raíz y si el archivo está en `HEAD` y en el índice. De 7 procesos a 5 en un archivo versionado, y de 4 (o 5, si está en el índice) a 3 en uno nuevo.
  - **S5:** los eventos dejan de ser dataclasses. `shutil` se carga solo para borrar una carpeta con algo adentro, así que el inicio del turno no lo carga y el fin sí.
  - **S6:** `odd-python` corre `despachar.py <script>.py <argumentos>`, y `despachar.lanzar` importa ese módulo y llama a su `main()`: 8 líneas y ningún archivo nuevo. Antes, Python compilaba `verificar_capa.py` entero en cada hook suyo, unos 46 ms, porque nunca guarda el bytecode de lo que corre como `__main__`.
- **L6** (2026-12-23) La comparación de S1, entre una copia de `HEAD` y este árbol: mismo mundo, mismos eventos, y después de cada uno la salida, el error, el código y todo lo que cambió en la instancia, la casa y los repos, también el índice de git. En Windows, con la versión final, 1659 situaciones y ninguna distinta. En Ubuntu, 359 y ninguna distinta, pero con la S6 de antes: la final ahí solo la cubre el CI. Entran los tres hosts; 38 rutas (versionada, nueva, en el índice, con `add -N`, ignorada, renombrada, quitada del índice, con CRLF, con BOM, con espacios y acentos, en mayúsculas, por una carpeta y un archivo enlazados, en un worktree, en un submódulo, en una subcarpeta de su repo, sin commits, con `HEAD` suelto, con un rebase a medias, del taller y fuera de todo) y, en Ubuntu, otras 6 con saltos de línea, `:`, `\`, `..` o `^!` en el nombre; el turno con commits en el medio, con y sin ticket, en los dos perfiles; los tres valores de `porque_al_editar`; sin reglas, con los hooks apagados, con la configuración rota de cinco formas, por el registro y con entradas ilegibles. Con dos errores puestos a propósito en la versión final, la comparación los ve: 9 distintas de 33.
- **L7** (2026-12-23) Lo que se descartó. La S6 de antes, un `Read` que sale sin cargar lo que no necesita cuando la capa ya se tocó: ahorraba 38 ms (176 contra 214 de Python, mediana de 15), solo en esas lecturas, y pedía un módulo nuevo de 54 líneas. El coordinador prefirió el hallazgo de la misma medición, que es la S6 de ahora: ahorra casi lo mismo (L8) en todos los hooks de `verificar_capa`. Tampoco se borra a mano la carpeta de la foto al terminar el turno, para no cargar `shutil` (unos 15 ms): `rmtree` no sigue una junction y un borrado propio, sí. Y no se juntan los tres git de «El porqué antes de editar»: cada uno necesita la respuesta del anterior.
- **L8** (2026-12-23) La medición de S7, en milisegundos: mediana de 15 corridas por caso, y entre paréntesis el mínimo. En Windows 11, con Git Bash y Python 3.14, la misma instancia y el mismo repo de L3, y la máquina sin otra carga.

  | Hook | Antes (mínimo) | Ahora (mínimo) | De eso, Python: antes y ahora |
  |---|---|---|---|
  | Inicio de la sesión | 402 (366) | 269 (244) | 246 y 177 |
  | Inicio del turno | 544 (480) | 365 (336) | 389 y 268 |
  | Leer, primer toque | 400 (371) | 271 (234) | 239 y 181 |
  | Leer, ya tocada | 395 (356) | 269 (247) | 235 y 173 |
  | Antes de editar | 374 (330) | 272 (241) | 214 y 171 |
  | Después de editar | 827 (786) | 590 (541) | 675 y 491 |
  | Antes de Bash | 376 (358) | 278 (256) | 220 y 183 |
  | Fin del turno | 533 (504) | 373 (340) | 370 y 271 |

  - **Cómo se midió.** Dos copias del plugin, la de `0.53.0` y este árbol, cada una con la línea de su `hooks.json` por `bash -c`, intercaladas en la misma corrida y cambiando el orden en cada vuelta. Antes de cada corrida se restaura `.claude/estado` a como estaba en ese paso de la secuencia, así que las dos miden la misma situación; la medición de L3 no lo hacía, y mezclaba dos en el inicio y el fin del turno. La primera vuelta no cuenta: deja el bytecode guardado. La columna de Python corre lo mismo sin la shell.
  - **Una sesión corta de 10 hooks** (un inicio, un turno, tres lecturas, una edición con su antes y su después, dos comandos y el cierre) pasa de 4,6 s a 3,2 s: 1,4 s menos, un 30 %. Es la suma de las medianas, no una sesión medida. L3 decía unos 6 s; con sus números, esta misma mezcla da 5,4 s.
  - **De dónde sale**, restando unos casos de otros. La shell y el lanzador (S2), unos 60 ms en cada hook. Los eventos (S5), unos 40, que es lo que bajan los hooks del despachador. Los dos git menos después de editar (S4), unos 100. El `HEAD` del `status` (S3), unos 50 al empezar y al terminar el turno.
  - **La S6 sola**, el mismo árbol con y sin pasar por `despachar.py`, 25 corridas: 34 ms en el inicio de la sesión, 40 en una lectura y 36 después de editar, y unos 10 al empezar y al terminar el turno. En los hooks de `verificar_capa.py` pasa el límite de 30 ms que puso el coordinador, así que queda; en los de `revisar_turno.py` no llega, y dejarlos afuera pedía más código. En los del despachador no cambia nada.
- **L9** (2026-12-23) La auditoría de `aff19e9`, sin bloqueantes: 19 estados de git que el diferencial no nombra (un conflicto, un merge sin commit, sha256, un índice roto y otros), con 8 hooks en cada uno y los archivos que escriben, 0 diferencias; una sesión real, con el bloqueo de la regla, el del `push --force` y el del cierre; 24 hooks a la vez con el bytecode frío; y 25 `BASH_ENV` hostiles, donde ninguno deja pasar el push y tres que antes lo dejaban ahora lo frenan. Midió un 26 % menos, con la máquina cargada. Un límite que queda dicho: un `BASH_ENV` con `set -- a b` ahora frena todos los comandos, porque el lanzador ve esos argumentos. Falla cerrado y con su mensaje, y nadie lo vivió.
