# La misma ruta con otro nombre (R83)

**Objetivo:** que una ruta larga de Windows no pase sin chequeo, y cerrar lo que las pruebas de la `0.74.0` dejaron sin cubrir. **Rama:** `feat/v075`, sobre la `0.74.0`. **Pruebas:** `python tools/suites.py <suite>`, todas al final, y el CI de Linux y macOS.

## Specs

- **S1. En Windows, `\\?\C:\equipo\web\a.cs` es `C:\equipo\web\a.cs`,** igual que `//?/C:/…`, `\\.\C:\…` y `\??\C:\…`. En la `0.74.0` no lo es, y nada avisa:
  - **un secreto entra sin la pregunta:** con `git -C '\\?\C:\repo' add clave.txt`, y lo mismo con `cd`, con `R='…'; cd "$R"`, con `--git-dir` y con `Set-Location`;
  - `>`, `rm`, `Set-Content` y `Remove-Item` escriben en un archivo de la capa sin que el guard los frene, con las tres primeras formas;
  - una edición por esa ruta no se chequea en el momento. La revisión del final del turno sí la ve.

  También frena de más: borrar así un `node_modules` ignorado se bloquea, porque el `?` se lee como comodín. Y borrar carpetas muy hondas es para lo que más se usa el prefijo.

  El prefijo se quita al leer el evento (con su carpeta de trabajo), al leer una ruta de un comando, al leer el transcript del writer y en la carpeta donde se abrió la sesión. Delante de un servidor (`\\?\UNC\…`) no se toca.
- **S2. Cuatro pruebas que faltaban,** sin cambio de código:
  - un submódulo en otro commit con `diff.ignoreSubmodules = all`, en el triaje con su carpeta presente y en `recibo.py --check` cuando la base se movió;
  - `echo R=/tmp` no cambia lo que vale `R` para el guard;
  - una variable que llena un `for` o un `read` deja de valer lo que valía antes.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1 | en línea | hecha: rojo antes, verde después |
| T2 | S2 | en línea | hecha: verdes de entrada; el rojo lo da el mutante |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo».
- **L2, de dónde sale** (2026-12-27): S1 apareció al revisar las rutas de red de la `0.74.0`. Lo de los secretos y lo del `node_modules` lo encontró el Auditor, al comparar 43 comandos y ediciones con cada forma. S2 son mutantes que el Auditor dejó vivos en esa versión. No sabemos de nadie a quien le haya pasado S1, así que esta versión espera a la próxima falla real, con tope el 2027-01-03.
- **L3, lo que se quitó:** contar `.env` como archivo en `sed -i .env -e …`. El Auditor comparó 14 formas con cuatro agentes en la `0.73.0`, la `0.74.0` y esta rama, y a nadie le cambiaba el resultado.
- **L4, lo que no entra** (medido en Windows 11, 2026-12-27): un `path` de la config escrito a mano con el prefijo sigue sin coincidir con nada; el bootstrap no lo escribe así. Y si la carpeta del archivo pasa de 260 caracteres, el chequeo al editar no corre, con prefijo o sin él: git no puede entrar ahí. Con `core.longpaths` prendido, el final del turno sí lo ve; sin él, git tampoco puede commitearlo. Un writer parado en el workspace que escribe desde `python -c` con `\\.\C:\…` también pasa, como en la `0.74.0`.
- **L5, la carpeta de la sesión** (2026-12-28, el Auditor sobre `9ea892a`): con `CLAUDE_PROJECT_DIR` en la forma larga no aparecía la instancia: desde un repo del registro no corría ninguna regla, sin aviso. Eran 52 de 216 comparaciones distintas a la ruta normal, y con el prefijo quitado en `inicio_de_sesion` quedan en 0. Se midió poniendo la variable a mano; qué valor pone Claude Code cuando la sesión se abre así, no se midió. Queda para la `0.76.0` que `odd_ws.fallas` anote una falla de Codex o Pi en una sesión así.
