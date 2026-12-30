# Contribuir a la plantilla

Esta guía es para quien modifica la plantilla misma. Si quieres usar el plugin en tu proyecto, empieza por el [README](README.md).

## Puesta en marcha del clon

Necesitas Python 3.10 o más, el mínimo del plugin, que también corre las suites, y Node 22.18 o más (el CI usa 24) para las suites del shim de Pi, que el pre-commit también corre.

1. Clona el repo (si no eres colaborador, trabaja en un fork y propón el cambio con un pull request) y, desde el clon, corre `python3 plugin/scripts/doctor.py`. Muestra qué falta, con el arreglo de cada ítem.
2. `python3 plugin/scripts/doctor.py --arreglar repo-hooks` (o `git config core.hooksPath .githooks`). **Obligatorio:** git no instala hooks solo, y un clon sin este paso no corre ningún barrido.
3. Crea la lista negra en `~/.odd-ws/denylist.txt` (o apunta `ODD_WS_DENYLIST` a otra ruta). Va **fuera** del repo y no viaja con él. Sin ella, el barrido bloquea todos los commits: falla cerrado.
4. Vuelve a correr el doctor hasta que no quede ninguna FALTA.

## Los hooks del repo

| Hook | Qué corre |
|---|---|
| `.githooks/pre-commit` | La autoprueba del barrido, el barrido de lo stageado, el chequeo de marcadores de conflicto, el filtro de ideas del roadmap (abajo) y, después, las suites rápidas y la de cada archivo que tocas, en paralelo con `tools/suites.py` (abajo, «El gate de las suites»). En un commit en el que todo lo stageado está bajo `odd/`, las suites no corren; el barrido, los marcadores y el filtro, sí |
| `.githooks/commit-msg` | El barrido del mensaje del commit |
| `.githooks/pre-push` | El barrido de todo lo que se empuja (contenido, rutas y mensajes) y después el chequeo de la entrega (`tools/entrega.py`): la etiqueta de la versión, sus notas en `CHANGELOG.md`, que el README y la página digan esa versión y los mismos requisitos, que la tabla de huellas de las plantillas esté al día y que ese árbol tenga una corrida completa en verde |

Los tres corren Python con el primero que arranca de `python3`, `python` y `py` (`.githooks/python.sh`); si no arranca ninguno, frenan con el motivo.

El chequeo de marcadores (`plugin/scripts/odd_ws/marcadores.py`) frena el commit si un mismo archivo agrega una línea de apertura (`<<<<<<<`) y una de cierre (`>>>>>>>`) de un conflicto, y nombra cada archivo y línea. Un `=======` suelto pasa, porque es un subrayado de Markdown, y los errores de espacios nunca frenan. Si un archivo trae esas líneas a propósito, sácalo del chequeo en `.gitattributes` con un tamaño de marcador que no use (`<ruta> conflict-marker-size=32`). Si git falla, avisa y deja pasar el commit. `git rebase --continue` no corre el pre-commit, así que al resolver un conflicto en un rebase, corre `git commit` antes de seguir: así el chequeo pasa por lo que resolviste. El detalle, con el caso del merge, está en `Doc/diseno.md` (§8).

**Una idea entra solo si alguien la necesita.** El filtro de ideas (`tools/filtro_de_ideas.py`) frena el commit si una fila abierta de «Ideas» del `odd/roadmap.md` stageado (su Estado empieza con `nueva`, `en la cola` o `estudiando`) no dice en ese Estado que es `pedida` (por quién), `vivida` (dónde) o `irreversible` (qué se pierde en el uso normal), y nombra esas filas. Un borde que encontró un verificador y que nadie vivió queda en el Log de su tarea, no en la hoja de ruta: 40 de 49 ideas de diciembre de 2026 habían salido de ese ciclo ([complejidad](odd/estudios/complejidad.md)). El filtro también frena si no puede leer el roadmap o si una fila no tiene sus 6 columnas (un `|` sin escapar la parte).

### El gate de las suites

**Un commit corre lo rápido y lo suyo; `main` pide todo.** 26 de las 89 suites gastan el 91 % del tiempo, y correrlas todas en cada commit costaba 15 minutos.

- **En el commit:** las suites que la última vez tardaron 30 s o menos, las que esta máquina todavía no midió, y la de cada archivo que tocas (`x.py` corre `x.tests.py`). Si tocas un `.py` o un `.ts` sin suite propia, corren todas, porque sus pruebas viven en otra. El resto queda para el CI, que corre todas en cada push de cualquier rama.
- **Para empujar a `main` o una etiqueta:** el pre-push pide una corrida completa en verde de ese mismo árbol. Se hace con `python tools/suites.py`, sin cambios sin commitear, y queda anotada en `.git/odd-ws/verde.json`. Empuja desde el worktree de ese commit: el hook que corre es el de la carpeta donde estás, y el de un worktree viejo no lo pide.
- **Un rojo del CI se arregla antes del siguiente commit** en esa rama.
- **Se vuelve a correr todo en cada commit** si en un mes dos defectos reales llegan al CI y el commit completo los habría frenado.

`tools/suites.py` corre las suites que lista `git ls-files`, o las que le pases, cada una en su proceso: las `*.tests.py` con el mismo Python que eligió el hook y las `*.test.ts` con `node --test`. Cada una recibe una carpeta de usuario vacía, y sale en rojo si deja ahí algo de un CLI o de odd-ws. Si hay suites `.test.ts` y `node` no corre TypeScript sin flags, frena antes de correr ninguna, con el mismo mensaje de antes; el hook de antes corría primero las de Python y frenaba después.

- **Corre todas aunque alguna falle.** Cada suite en rojo deja su línea `suite en rojo: <ruta>`, lo que escribió en stderr y las líneas de su salida que no son una prueba en verde. Si hubo alguna en rojo, sale con 1. Al final imprime un resumen en el orden de `git ls-files`, con lo que tardó cada una.
- **6 a la vez.** En Windows, así tardó 11 min 59 s en una corrida suelta y 10 min 22 s en un commit real, contra casi una hora de a una. `ODD_WS_HILOS` cambia cuántas corren juntas, y `ODD_WS_HILOS=1` las corre de a una, como el gate de antes: es la salida si sospechas que una falla viene del reloj y no del código.
- **8 en toda la máquina, y uno es del commit.** Todos los corredores de la máquina comparten un cupo de 8 suites a la vez, con candados de archivo en la carpeta temporal (`odd-ws-cupo-de-suites`). Así, dos pre-commits en dos worktrees y las corridas sueltas de los agentes se reparten esos 8 lugares en vez de sumarse. Una corrida sin `--pre-commit` usa 7 y deja el último para el pre-commit, así la compuerta de un commit no espera detrás de las suites de los agentes (con `--cupo 1` no deja nada). Si están todos ocupados, lo avisa y espera. Una suite que lanza el corredor por dentro, como las pruebas del propio corredor, no pide otro lugar: ya tiene el suyo.
- **Lo que la reserva no cubre.** Es un solo lugar: con los agentes ocupando los otros 7, el commit corre sus suites de a una y puede avisar que espera, porque sus otros hilos esperan ese lugar. Vale cuando el `tools/suites.py` de todos los clones y worktrees de la máquina es de la 0.44.0 o posterior: el de una versión anterior recorre los 8 lugares y toma el último si los demás están ocupados, y lo mismo hace una corrida con un `--cupo` mayor que 8. Y una corrida suelta con `ODD_WS_HILOS` igual o mayor que el cupo llena los lugares que no son del pre-commit y avisa que espera aunque no corra nada más: espera a sus propias suites, no a otra corrida. Con los valores por defecto (6 a la vez y 8 lugares) no pasa.
- **Sin el repo del hook.** git les pasa a sus hooks `GIT_DIR`, `GIT_INDEX_FILE` y otras. El corredor se las quita a las suites, para que una prueba que corre `git init` no toque el repo real.
- **Un plazo por suite.** Cada suite tiene 1800 s (`--plazo`). Si se pasa, el corredor la corta junto con todo lo que lanzó y la cuenta como roja.
- **Si lo cortas.** Con Ctrl+C, o en Linux y macOS con un SIGTERM o un SIGHUP, para las suites que corrían, junto con todo lo que lanzaron, lo dice y sale con error.
- **Las más largas primero.** Empieza por las que más tardaron la vez anterior. Esas duraciones quedan en `.git/odd-ws/suites.json`, nunca en el árbol.

Un commit que solo toca `odd/` no corre ninguna. Es seguro porque ninguna suite lee el `odd/` del repo; `tools/suites.tests.py` falla si alguna empieza a leerlo. El hook solo ve lo stageado, así que un `git commit --amend` que stagea solo cosas de `odd/` también las salta, aunque el commit que corrige traiga código que entró sin pasar por el hook (con un cherry-pick o un rebase). Para ese caso, el control es el CI, que sigue corriendo todas las suites de a una. También lo es para el reloj: una suite que falla solo en el paralelo local y pasa en el CI apunta al reloj, no a un defecto.

## Los registros que comparte un equipo

**No se suman claves a `calibracion.json` ni a `linea-base.json`.** Los dos viajan en la instancia, y en un equipo no todos actualizan el mismo día. Un plugin que encuentra ahí una clave que no conoce rechaza el archivo entero: con `calibracion.json`, deja de bloquear todas las reglas; con `linea-base.json`, las que tienen código viejo aceptado. Un dato nuevo va en un archivo aparte, que el plugin anterior no lee, como se hizo con `escapes.jsonl`.

## Dependencias

odd-ws corre con la biblioteca estándar de Python, los módulos `node:` de Node y `git`. No se agrega ningún paquete de PyPI ni de npm: el `package.json` de la raíz no declara dependencias y no hay `requirements.txt`. Un programa externo entra solo como ayudante opcional, como ScriptDom para T-SQL, y si falta, la regla que lo necesita lo dice en vez de pasar callada (ver «Lo que la regla necesita para correr» en [Doc/capas-y-reglas.md](Doc/capas-y-reglas.md)).

## Las pruebas

No hay pytest: cada `*.tests.py` es un script que se corre solo. Las suites del shim de Pi son `*.test.ts` y corren con `node --test`, sin flags. `.github/workflows/pruebas.yml` corre todas en Ubuntu, Windows y macOS con Python 3.12 y Node 24, y otra vez en Ubuntu con Python 3.10. Una suite no puede pedir lo que 3.10 no trae: lo de 3.11 o 3.12 se elige por versión, como el borrado con `shutil.rmtree(onexc=)` desde 3.12 y con `onerror` antes, y una prueba que necesita `tomllib` se omite con 3.10 y lo imprime.

```text
python3 plugin/scripts/<script>.tests.py
python3 tools/suites.py plugin/scripts/<script>.tests.py
python3 tools/suites.py
node --test plugin/shim/*.test.ts
```

La primera línea muestra el detalle de cada prueba, y corre con tu carpeta de usuario de verdad: una prueba mal aislada puede escribir en tu `~/.odd-ws`. La segunda corre la misma suite por el corredor, con una carpeta de usuario vacía y un lugar del cupo de la máquina, y dice qué falló: es la forma normal de correrla. La tercera corre todas, como el CI, y es la que hace falta antes de empujar a `main`.

Una prueba que no mide un plazo le pasa al hook uno holgado (`PLAZO_HOLGADO`), y una que sí lo mide escala su margen con una medición de referencia tomada en el momento (`tope_con_carga`): así aguanta el paralelo y una máquina cargada sin dejar de fallar si el plazo no se respeta.

Una suite borra sus carpetas temporales con `rmtree(..., onexc=)` (con `onerror` antes de la 3.12), que quita el solo lectura que git deja en Windows, y anota lo que no pudo borrar, como `_borrar` de `writer_guard.tests.py`: si algo sobra, la suite sale en rojo con `TEMPORALES SIN BORRAR`. Un `rmtree(..., ignore_errors=True)` en una suite hace fallar `tools/temporales_de_las_pruebas.tests.py`, porque en Windows ese borrado falla callado. También falla con lo que la prueba no puede leer: `*args` o `**kwargs` que pueden traer esa opción, o más argumentos de los que acepta la firma (`onexc` va siempre por nombre), y ve un `rmtree` o un `TemporaryDirectory` importados con otro nombre. Marca además un `onexc` u `onerror` que no hace nada: una `lambda` sin llamadas o un `def` que solo tiene `pass`. Un `rmtree` pasado por referencia lo lee en un nombre que lo guarda (`borrar = shutil.rmtree`) y en `addCleanup`, `callback` o `register`, con los argumentos que les siguen; en cualquier otra parte, como un `functools.partial`, un atributo o `Thread(target=...)`, lo marca porque no puede saber con qué lo llaman.

## Una entrega

1. Sube `version` en `plugin/.claude-plugin/plugin.json`, en `plugin/.codex-plugin/plugin.json` y en el `package.json` de la raíz (las tres tienen que coincidir: lo exige un test), escribe sus notas en una sección `## <versión>` de `CHANGELOG.md` y commitea las dos cosas juntas.
   - En el mismo commit, después de subir la versión, corre `python3 tools/huellas.py`: reescribe `plugin/plantillas/huellas.json` con la huella de cada plantilla que el bootstrap copia a la instancia, en cada etiqueta publicada y en la versión nueva. El doctor de una instancia la usa para saber qué copias quedaron viejas.
2. En el mismo commit, sube la «Versión actual» de `README.md`, la «Current version» de `README.en.md` y la versión de los comandos de instalación: cada `odd-ws--v` de los dos README, de `Doc/uso.md`, `Doc/uso.en.md`, `Doc/actualizar.md` y `Doc/ci.md` lleva el número de la versión nueva.
   - Si cambiaste el README, la guía de uso o la página, cambia lo mismo en su versión en inglés. Ningún chequeo compara los dos textos: solo mira la versión.
3. Commitea la página de la versión en la rama `gh-pages` **antes de empujar `main`**, en español (`index.html`) y en inglés (`en/index.html`): su «Versión actual» o «Current version», el pie, los comandos de instalación y la tabla de requisitos, que en español tiene que ser igual a la de «Instalación» en el README.
4. Etiqueta con `claude plugin tag ./plugin --dry-run` y después sin `--dry-run`. Crea `odd-ws--v<versión>` y exige el árbol limpio.
5. Empuja `main` y la etiqueta juntas:

   ```text
   git push --atomic origin <sha>:refs/heads/main refs/tags/odd-ws--v<versión>
   ```

   Con `--atomic` suben las dos o ninguna. Sin él, si `main` se rechaza, la etiqueta sube igual, publica su versión y ya no se puede borrar.

   El pre-push frena un push a `main` que cambie `plugin/` si el commit no lleva la etiqueta de la versión de su `plugin.json`. También frena cualquier etiqueta `odd-ws--v*` empujada cuyo commit no tenga sus notas en `CHANGELOG.md`, cualquier push a `main` o a una etiqueta cuyo README o página no cumplan los pasos 2 y 3 con la versión de su `plugin.json`, y uno cuya tabla de huellas no sea la que sale de `tools/huellas.py` (el paso 1). Los archivos en inglés se revisan solo si están: si falta `README.en.md`, `Doc/uso.en.md` o `en/index.html`, pasa sin avisar. La página la lee de tu rama local `gh-pages` o, si no la tienes, de `origin/gh-pages`; sin ninguna de las dos, avisa y deja pasar.
6. Empuja la página después:

   ```text
   git push origin gh-pages
   ```

   El chequeo de la entrega no revisa el push de `gh-pages`: por eso la página se revisa en el push de `main`, antes de que salga.
7. **El release se publica solo.** Al llegar la etiqueta, `.github/workflows/release.yml` comprueba que coincida con `plugin.json` y publica el release en GitHub con la sección del CHANGELOG como cuerpo. Si el release ya existe, no lo toca.

### Cómo se escriben las notas

La sección `## <versión>` es lo que lee la comunidad en el release, así que va en dos partes:

- **Arriba, `### Lo que cambia para ti`:** qué nota distinto quien usa el plugin, en qué CLI o sistema, y si tiene que hacer algo en su instancia. Se escribe para alguien que usa odd-ws y no conoce sus tripas: cada punto dice qué ve o qué hace esa persona (un comando, un aviso, un bloqueo, un paso al actualizar), con las palabras que ve en su pantalla. Sin nombres de scripts internos, funciones, archivos del plugin ni detalles de implementación; si un punto solo se entiende sabiendo cómo está hecho, va abajo. El auditor de la versión lo revisa con esa vara antes de publicar.
- **Abajo, `### Detalle técnico`:** los scripts, las causas y los casos borde, para quien mantiene el plugin.
- **Dentro de la sección, solo encabezados `###`.** `tools/notas.py` toma todo lo que hay hasta el siguiente `## `, así que un `##` la cortaría. Pruébalo antes de etiquetar: `python3 tools/notas.py <versión>` imprime el cuerpo que va a publicar el release.

## Dónde está el porqué

| Doc | Qué tiene |
|---|---|
| [`Doc/diseno.md`](Doc/diseno.md) | Todas las decisiones de diseño y la especificación de cada script |
| `odd/tasks/<feature>.md` | La bitácora de cada feature: los requisitos, las tareas con su commit y el log de decisiones |
| `odd/roadmap.md` | Lo que viene: la cola, lo que espera y las ideas abiertas. Lo cerrado, con su porqué, está en `odd/historial.md` |

## Estructura del repo

| Ruta | Qué es |
|---|---|
| `.claude-plugin/marketplace.json` | El catálogo: un solo plugin, `odd-ws` |
| `plugin/.claude-plugin/plugin.json` | El nombre y la versión del plugin. `plugin/.codex-plugin/plugin.json` es el de Codex, con la misma versión |
| `package.json` | El paquete de Pi, que gentle-shell instala desde git: apunta al shim y a las skills, y lleva la misma versión |
| `plugin/skills/` | Las 9 skills |
| `plugin/hooks/` | Los hooks del plugin en cada CLI: `hooks.json` (Claude Code), `hooks.codex.json` y `hooks.pi.json` |
| `plugin/shim/` | El shim de Pi en TypeScript (`pi.ts` y `nucleo.ts`), que lleva los eventos de Pi a los hooks de Python, con sus `*.test.ts` |
| `plugin/scripts/` | Los scripts de las skills y los hooks, cada uno con su `*.tests.py`. `odd_ws/` es la biblioteca que importan los hooks y las reglas de la instancia |
| `plugin/plantillas/` | Lo que el bootstrap copia a la instancia: `CLAUDE.md` (o `CLAUDE.controles.md` con el perfil `controles`), `ticket.md`, `capa.md`, `criterios.md`, `revisor.md`, `revisor-diseno.md`, `writer.md`, `reglas/`, `pre-commit` y `bootstrap.ejemplo.json`, más `huellas.json`, la tabla de huellas que genera `tools/huellas.py` |
| `tools/` | `barrido.py` (el barrido de confidencialidad), `entrega.py` (el chequeo de la entrega), `notas.py` (saca del CHANGELOG las notas de una versión), `huellas.py` (escribe `plugin/plantillas/huellas.json`, la huella de cada plantilla copiada en cada versión), `filtro_de_ideas.py` (frena una idea abierta del roadmap que no dice por qué entra), `suites.py` (corre las suites del pre-commit en paralelo, con el cupo de la máquina) y `cli_de_verdad/` (instala odd-ws en un CLI real, con un modelo falso y sin credenciales, y mira qué frena y qué dice). Son del repo, no viajan con el plugin |
| `.githooks/` | Los hooks de git del repo |
| `.github/workflows/release.yml` | Publica el release de cada etiqueta `odd-ws--v*` |
| `.github/workflows/cli-de-verdad.yml` | Corre `tools/cli_de_verdad/` en Ubuntu y macOS con Claude Code, Codex, gentle-shell y Pi: cada lunes con su última versión, y a mano con la fijada. No corre en cada push, así que si cambias un hook o el texto que ve la persona, lánzalo a mano |
| `CHANGELOG.md` | Las notas de cada versión, una sección `## <versión>` por entrega |
| `README.md` y `Doc/` | La portada y las guías de uso. El README y `uso.md` también están en inglés, en `README.en.md` y `Doc/uso.en.md`. Las guías: `uso.md` (el perfil `controles`), `tickets.md` (el `completo`), `hooks.md`, `capas-y-reglas.md`, `equipo.md`, `mudanza.md`, `ci.md` y `actualizar.md`. Cada sección responde una pregunta del lector, y el detalle va a `diseno.md`. `porque.md` cuenta el porqué en corto y `diseno.md` es la especificación de cada pieza |
| `Doc/img/` | El banner, la tarjeta para redes, que también es la imagen social del repo, y las tres ilustraciones, cada una en español y en inglés (`.en.png`). Salen de `Doc/img/fuente/`, un `.html` con sus textos en `.es.js` y `.en.js`: `CHROME=<chrome-headless-shell> node render.mjs <archivo.html> <idioma> <salida.png>` y después `python3 optimizar.py <salida.png>`, que usa Pillow. La tarjeta sale de `banner.html` con un `600` al final del primer comando. `odd-ws-portada.gif` es de la portada anterior |
| `odd/` | La bitácora del proyecto: `roadmap.md`, `historial.md`, `tasks/` (una por feature) y `estudios/` |
| La rama `gh-pages` | La página del proyecto: un `index.html` estático y su versión en inglés, `en/index.html`, con sus fuentes en `assets/` y `favicon.svg` en la raíz. Se commitea antes de empujar `main` (ver «Una entrega») |

**No crees otro repo llamado `odd-workspace-template` en esta cuenta.** Es el nombre viejo de este. GitHub lleva de ahí a `odd-ws`, y los avisos de las versiones ya instaladas dan esa dirección: otro repo con ese nombre los dejaría apuntando mal.
