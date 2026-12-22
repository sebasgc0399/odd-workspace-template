# El heredoc que lee un shell y los cabos de la `0.50.0` (R54)

Objetivo: que un comando irreversible no pase escondido en el cuerpo de un heredoc que lee un shell (I203, I210), que ninguna prueba lance un `git` con el entorno heredado (I224) y cerrar los cabos de la `0.50.0` (I237 a I239). Rama `feat/r54-heredoc-a-un-shell`, versión `0.51.0`.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10 (el mínimo).

## Specs

- **S1** (I203): «**Los guards, un heredoc que alimenta a un shell y no es el primero.** Que `guard_comandos` lea el cuerpo de un heredoc que recibe `bash` (u otro shell o intérprete) aunque no sea la primera apertura del comando: un `git push -f` en el cuerpo de `… ; bash <<'B'` pasa.» Origen: «`ALIMENTA_SHELL` mira solo la primera apertura de heredoc del comando: pasa en la base de la T3 y después de su corrección. Se recicla el recorrido de `OPERADOR_DE_HEREDOC` de la R47, que ya encuentra cada apertura de la línea.»
- **S2** (I210): «**Los guards, los programas que leen la entrada como shell.** Que `guard_comandos` lea como comando el cuerpo de un heredoc que va a `sudo -s`, `su`, `ssh <host>`, `dash` o `source /dev/stdin` (`sudo -s <<'EOF' > log.txt⏎git push --force⏎EOF`).» Origen: «`ALIMENTA_SHELL` y `RELEE_EL_MENSAJE`, que también usa la lectura del mensaje de commit. Sumar `sudo` alcanza a `sudo tee <<'EOF'`, una forma común de escribir un archivo: hace falta mirar la opción (`-s`, `-i`) o el programa que sigue. Sin redirección después del delimitador ya pasaba en la `0.43.0`.»
- **S3** (I224): «**Las pruebas, sin un git con el entorno heredado.** Una prueba de las suites que marque cada `git` lanzado desde una prueba con un entorno que no quita las `GIT_*` heredadas.» Origen: «git exporta `GIT_DIR` y `GIT_INDEX_FILE` a sus hooks. Dentro del pre-commit, una prueba nueva hizo `git init` con `os.environ` sin limpiar, reinicializó el repo real y le dejó `core.bare = true`. Lo atrapó el rojo del pre-commit, no una regla.»
- **S4** (I237): «**Las entradas forzadas a texto fuera de las dos listas.** Que `--renormalizar` nombre también la entrada forzada a texto que git ve `-text` cuando está en `skip-worktree`, `assume-unchanged` o en conflicto.» Origen: «Hoy no sale ni en la lista de lo que salta ni en la de lo que renormaliza: la de S2 cubre solo las entradas limpias.»
- **S5** (I238): «**El archivo que nombra una falla de todo el lote.** Que, si el `cat-file --batch` de `--renormalizar` vence su plazo o no se puede crear la carpeta temporal, el mensaje diga eso y no nombre el primer archivo.» Origen: «Hoy dice `no se pudo renormalizar <primer archivo>` aunque ese archivo no fue el que falló; el índice queda igual.»
- **S6** (I239): «**La vuelta que no cambia.** Que `escapes.jsonl` no cambie en un commit de calibración cuando los aciertos de cada regla son los mismos.» Origen: «La vuelta guarda la huella de su entrada de `calibracion.json`, que cambia con la fecha, así que cada recalibración la reescribe aunque nada haya cambiado.»

Para todas: lo que no piden no cambia. Las decisiones técnicas son del orquestador; un cambio de forma de un archivo que se commitea tiene que ser aditivo y leer igual los archivos de antes.

Lo que el Auditor avisó que va a mirar:

- S1 y S2: el diferencial de los guards contra `ef94d32` en los 4 hosts. Fuera de los casos de I203 e I210, ninguna decisión cambia. Lo delicado es lo legítimo que hoy pasa: `sudo tee <<'EOF'`, `cat <<'EOF' > nota.md` y un mensaje de commit que menciona `git push --force`.
- S6: `escapes.jsonl` sigue contando igual que en la `0.50.0` cuando los aciertos sí cambian.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | todas | el documento de la feature y la R54 en la hoja de ruta | inline | en curso | |
| T2 | S1, S2 | el cuerpo de un heredoc que lee un shell, en `guard_comandos`. Riesgo: ítem 2 (el guard), con verificador independiente | writer A, en su worktree, en paralelo con T3 (dos unidades con superficies separadas, de varios minutos cada una) | pendiente | |
| T3 | S3 | la prueba que marca un `git` con el entorno heredado, y los lugares que encuentre | writer B, en su worktree | pendiente | |
| T4 | S4, S5 | lo que nombra `--renormalizar`. Riesgo: ninguno previsto (solo mensajes) | inline, mientras corren los writers | pendiente | |
| T5 | S6 | la vuelta de `escapes.jsonl` que no cambia. Riesgo: ítem 1 (la forma de un archivo que se commitea), con verificador independiente | inline | pendiente | |
| T6 | todas | la versión `0.51.0`, el Auditor y la publicación | inline | pendiente | |

## Log

- **L1** (2026-12-22) El alcance, del autor. El Auditor me pasó que el autor le extendió el ok de publicar a la `0.51.0` («Te extiendo el permiso para la 0.51.0») y que aceptó el alcance que le propuso, I203, I210, I224 e I237 a I239 («Sí, estaría bien. Empecemos con eso para la versión 0.51. 0.»). En esta sesión el autor había elegido antes solo I237 a I239 («Cabos de la R53 (Recomendado)»); al preguntarle con cuál seguir, eligió «El del Auditor (Recomendado)». I222 e I223 (el modo `ci` y la GitHub Action) quedan para una versión propia. Misma regla: el ok final del Auditor y el CI verde en los 4 jobs; antes de la `0.52.0` se vuelve a preguntar.
- **L2** (2026-12-22) La base es `1740ec0` (la `0.50.0` publicada más los docs de su cierre), en `D:/Project/odd-ws-wt/r54`. Una sonda sobre la base, con un `git push -f` en el cuerpo:
  - S1: pasa cuando otro heredoc se cerró antes en el comando y la línea del shell no trae nada después del delimitador (`cat > a.md <<'A'⏎x⏎A⏎bash <<'B'⏎…⏎B`, también con `bash -s`, con `echo y; bash` o después de un `git commit -F - <<'A'`). `echo hola; bash <<'B'` ya bloquea: ahí el de `bash` es la primera apertura.
  - S2: pasan `sudo -s`, `sudo -i`, `sudo su`, `su`, `ssh <host>`, `dash`, `ksh`, `fish`, `source /dev/stdin` y `. /dev/stdin`. Con el heredoc por un tubo (`cat <<'EOF' | sudo -s`) ya bloquean todos.
  - Lo legítimo que hoy pasa y tiene que seguir pasando: `sudo tee <<'EOF'` (con `-u`, con `> /dev/null`), `sudo cat <<'EOF' > f`, `cat <<'EOF' > nota.md`, un archivo llamado `dash.md`, `su.md` o `ssh.md`, `ssh h 'cat > f' <<'EOF'`, `ssh h tee f <<'EOF'`, `gh pr create --body-file - <<'EOF'` y un mensaje de commit que menciona el push, `ssh` o `su`.
- **L3** (2026-12-22) Superficies: `guard_comandos.py` y su prueba para T2; `tools/` y las suites para T3, menos `guard_comandos.tests.py`, `doctor.tests.py`, `reglas.tests.py`, `odd_ws/escapes.tests.py` y `odd_ws/linea_base.tests.py`, que el writer B solo reporta; `doctor.py`, `reglas.py`, `odd_ws/escapes.py` y sus pruebas para T4 y T5. Los docs los escribe el orquestador, desde lo que devuelva cada writer.
