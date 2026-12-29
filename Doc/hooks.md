# Hooks

Un hook es un chequeo de odd-ws que corre solo mientras el agente trabaja: antes de un comando, al editar un archivo y al terminar el turno. Casi siempre el agente resuelve sin ti lo que un hook le frena. Lo que haces tú en tu editor o en tu terminal no lo mira, salvo un archivo que cambie mientras el agente trabaja.

Tus reglas viven en la instancia, una carpeta aparte de tus repos, y se agrupan por capa: una tecnología de tu proyecto, como SQL. Los comandos van con la forma de Claude Code, como `/odd-ws:doctor`; en Codex es `$odd-ws:doctor` y en Pi, `/skill:doctor`.

## El agente me dice que algo lo frenó

El mensaje dice qué pasó, si algo se frenó y qué te toca a ti. Lo que sigue a «Agente:» es para él. Tu CLI puede poner algo antes.

**Si empieza con `odd-ws frenó el comando`,** el comando no corrió. No hay un permiso para una sola vez: si lo quieres, córrelo tú en tu terminal.

| Sigue con | Qué pasó | Qué haces |
|---|---|---|
| `y no se subió nada: un push forzado` | Quiso reescribir una rama remota. Tampoco pasa `--force-with-lease`. | Si hace falta, corre el comando que trae el mensaje: es la forma segura, con tu rama si el comando la nombra. |
| `y no se borró nada: git reset --hard`, `git clean -f` | Iba a borrar trabajo sin commitear. | Mira `git status` antes de correrlo tú. |
| `y no se borró nada:` y una carpeta | Iba a borrar una carpeta, y dice qué lo frenó: git no la ignora, no es de las que se regeneran, tiene un repo adentro o no se pudo saber. | Si sobra, bórrala tú en tu terminal: ahí nada te frena. El agente sí puede borrar lo que se regenera, como `node_modules`; si el mensaje lo pide, agrégalo al `.gitignore`. |
| `y no se escribió nada:` | Quiso escribir un archivo desde la terminal, y ahí tus reglas no corren. | Nada: el agente lo repite con su herramienta de edición. |

**Si empieza con `guard-comandos pregunta antes de correr el comando:`**, decides tú. Di que sí solo si es lo que pediste.

| Sigue con | Qué pasó | Qué haces |
|---|---|---|
| `git … en el repo «app», que el agente solo lee`, o lo mismo con `gh` | El comando no es una lectura, y ese repo está marcado de solo lectura. | [Los repos de solo lectura](#el-gh-de-la-sesión-principal-en-un-repo-de-solo-lectura). |
| `… con la configuración de la instancia rota` | Con la config rota, en la instancia pregunta por todo git que no sea de lectura. | Corre `/odd-ws:doctor`: ítem `config`. |
| `lo que entra al repo «app» trae lo que no debe salir de tu máquina` | Entra un archivo de secretos o una clave privada. | Di que no y déjalo fuera ([los secretos](#los-secretos-que-entran-a-un-repo-de-código)). |
| `lo que entra al repo «app» cae en tu guard AND-07` | Entra un archivo que tú pediste vigilar. | Decide con el texto que escribiste ([tus guards](#tus-guards-de-lo-que-entra-a-un-repo)). |
| `no se pudo revisar … por una clave privada pegada` | Entran más archivos de los que se leen a tiempo, o uno no se pudo leer. | Mira tú si hay una clave, o pide un `git add` con menos archivos. |
| `no se pudo ver qué entra al repo «app»` | Git no pudo leer ese repo, así que nada se revisó. | Corre ahí `git status` y `git diff --cached`: uno de los dos dice qué falla. |
| `tus guards de .claude/reglas/guards.json no se pueden leer` | El archivo está roto y nada se revisó contra él. | Corrige lo que dice el paréntesis. |
| `«app» tiene commits sin subir, hechos desde que odd-ws dejó de correr` | En esos commits hay una clave o un archivo de secretos, y este push puede publicarlo. | Di que no. Saca ese commit del historial antes de subir, o borra esa rama si ya no la usas ([al volver Python](#al-volver-python)). |
| `odd-ws estuvo un rato sin correr, y no se pudo buscar` | No se pudo leer lo que vas a subir, así que no se sabe si trae una clave. | Mira tú esos commits: `git log -p` desde la hora que dijo el aviso. |

En Codex, y en Pi sin pantalla, no se puede preguntar: llega como un bloqueo que termina en «pídele al usuario que lo corra él».

**Si empieza de otra forma:**

| Empieza con | Qué pasó | Qué haces |
|---|---|---|
| `odd-ws: estas son las reglas de «sql» del proyecto` | Es normal: antes de su primera edición en una capa, el agente recibe sus reglas. | Nada: el segundo intento pasa. |
| `odd-ws: esto pide el proyecto antes de escribir código` | Lo mismo, con [lo que se pide antes del código](#lo-que-se-pide-antes-del-código). | Nada, salvo que pida una decisión tuya. |
| `porqué antes de editar:` | La edición toca código que parece un error y es a propósito. | Confirma solo si cambiarlo es a propósito ([el porqué](#el-porqué-antes-de-editar)). |
| `odd-ws: 1 problema en src/ventas.sql` | Una regla tuya encontró algo en lo recién escrito. | Nada: lo corrige él. Si la regla se equivoca, pídele que [la corrija](capas-y-reglas.md#cambiar-o-retirar-una-regla) o que abra [una disputa](capas-y-reglas.md#las-disputas). |
| `odd-ws: 1 aviso en src/ventas.sql` | Una regla que no frena encontró algo; el cambio quedó. | Nada. Si dice «SQL-01 debería frenar y hoy solo avisa», corre `/odd-ws:doctor` y acepta que la pruebe ([cuándo bloquea una regla](capas-y-reglas.md#cuándo-bloquea-una-regla)). |
| `odd-ws: cambió el código de las reglas de «sql»` | El agente editó a mano el código de tus reglas, y las que nombra dejaron de frenar. | Cuando termine, corre `/odd-ws:doctor` y acepta que las pruebe otra vez. |
| `verificar-capa: no se pudo revisar` | Git tardó demasiado o no pudo mostrar la versión que guarda, o el chequeo falló, y esa edición quedó sin revisar. | Nada: se revisa otra vez al terminar el turno. Si nombra `git cat-file`, corre ese comando y te dice por qué; con Git LFS, casi siempre falta un `git lfs pull`. |
| `verificar-capa: hay reglas que no corrieron`, `verificar-capa: las reglas de la capa sql no corren` | El código de tus reglas falló: un error de sintaxis, las marcas de un merge o un paquete de Python que falta en esta máquina. El mensaje trae el error, y sale una vez por sesión. | Arréglalo en la instancia, en `.claude/reglas/verificar_<capa>.py`, o instala el paquete. Hasta entonces, esas reglas no revisan nada. |
| `odd-ws: el agente quiso cerrar el turno, pero en él cambió el código de unas reglas` | El agente tocó el código de tus reglas y lo dejó sin correr. | Nada: lo corrige él. Si el cambio es tuyo, te avisa. |
| `revisar-turno: hay cambios de este turno que quedaron sin revisar` | Cambiaron tantos archivos que no alcanzó el tiempo. Dice cuántos y nombra los primeros. | Mira tú los que faltaron. Si nombra una carpeta que no es código tuyo, como `node_modules`, agrégala al `.gitignore`. |
| `odd-ws: el agente quiso cerrar el turno con una regla sin cumplir` | Un archivo con reglas cambió en el turno y tiene un problema. | Nada: el agente lo corrige. Si el cambio es tuyo, te avisa y no lo toca. |
| `Este comando parece irreversible y odd-ws no pudo revisarlo` | Python no arranca o a odd-ws le falta una pieza: el mensaje dice cuál de las dos. | Apruébalo solo si tú lo pediste. Después, [Si Python no arranca](#si-python-no-arranca). |
| `odd-ws no te está protegiendo` | Python no arranca, o arranca y odd-ws no. Sale en cada mensaje tuyo hasta que lo arregles. | [Si Python no arranca](#si-python-no-arranca). |
| `odd-ws, que revisa lo que hace el agente, tuvo` | En Claude Code, uno de sus chequeos falló, y algo pudo quedar sin revisar. | Mira tú los últimos cambios, y después [Si un hook falla](#si-un-hook-falla). |
| `odd-ws estuvo sin correr desde` | Python no arrancaba, o a odd-ws le faltaba una pieza, y esto es lo que cambió mientras nada miraba. | Revisa esos commits y archivos ([al volver Python](#al-volver-python)). |
| `odd-ws frenó la herramienta: su chequeo … no pudo correr`, `odd-ws: el chequeo … no carga` | Sale en Codex, en Pi y en un writer: falta un archivo del plugin o está roto, y hasta arreglarlo frena todas las ediciones y los comandos. | [Actualiza o reinstala el plugin](actualizar.md). |
| `odd-python: no hay un python3`, `python3: not found` o `python3: command not found`, `no pudo correr (no hay un python`, `no se pudo lanzar python3` o, en Codex, `hook exited with code 1` o `127` | No hay un Python para los hooks de Codex o de Pi, o para un writer en Claude Code. Cambia según el sistema. | [Si Python no arranca](#si-python-no-arranca). |
| `Gentle AI safety policy` | Lo frenó gentle-shell, no odd-ws. Frena más: también `.env.example` y `git restore --staged .env`, y pregunta por cada `git push`. | Si lo quieres, córrelo tú. |
| `odd-ws: la configuración de … está rota`, `odd-ws: este repo es de la instancia …, pero su configuración está rota` | Ninguna regla corre hasta que la arregles. Los comandos sí se revisan. | El mensaje dice qué está mal, como una coma en `workspace.config.json` o la ruta de un repo en `workspace.local.json`. Corrige ese archivo y corre `/odd-ws:doctor`, que te dice en `config` si ya quedó. |
| `odd-ws: … trae reglas de odd-ws que esta máquina no ha aceptado` | Abriste una instancia que no creaste aquí, por ejemplo un clon. Sus reglas son código, y no corren. | Si confías en ella, corre `/odd-ws:doctor` y acéptala. Si es de un desconocido, no hagas nada. |
| `odd-ws: la lista de las instancias que aceptaste … está rota` | `~/.odd-ws/aceptadas.json` quedó mal escrito, y mientras tanto no corre ninguna regla. | Corrígelo. Si lo borras, se arma solo con todas las de `~/.odd-ws/instancias.json`: quita antes de ahí la que no sea tuya. |
| `odd-ws: … Ahí no corre ninguna regla; en los demás repos, sí` | Falta la carpeta de un repo de la instancia en esta máquina. El agente te lo cuenta una vez, y de nuevo si cambia el motivo o, más o menos, a la semana. | Si trabajas en ese repo, corre `/odd-ws:doctor`: ítem `config`. Si no, déjalo así. |
| En Codex y en Pi, `odd-ws: desde el último aviso hubo`; en los tres, `revisar-turno: este turno no tiene la foto de su inicio` | Un hook falló o se cortó, y algo quedó sin revisar. Si trae un «Por qué», había demasiados archivos sueltos, y nombra la carpeta. | Esa carpeta, si no es código tuyo, va al `.gitignore`. Lo demás, en [Si un hook falla](#si-un-hook-falla). |
| `odd-ws: el registro ~/.odd-ws/instancias.json` | La carpeta de tu instancia se movió o se borró, o no reconoce este repo. Nada se revisa, tampoco los comandos. | Si la moviste o la renombraste, [dile a odd-ws dónde quedó](mudanza.md#si-solo-moviste-la-carpeta). Si no, [Desde un repo de código](#desde-un-repo-de-código). |
| `pre-commit: no se encuentra el plugin odd-ws` | Sale al commitear en la instancia: falta anotar dónde está el plugin en esta máquina. | Corre `/odd-ws:doctor` ahí y acepta `plugin-root`. Si desinstalaste odd-ws, [suelta ese pre-commit](uso.md#desinstalar). |

En el perfil `completo` hay algunos más: [los mensajes de `completo`](#solo-en-el-perfil-completo).

## Cuándo corre cada uno

| Cuándo | Qué hace | Hook |
|---|---|---|
| Al abrir, retomar o compactar una sesión | Avisa si la config está rota o, en Codex y en Pi, si un hook falló, y le pide al agente que te lo diga al final de su respuesta. En `completo`, trae el ticket activo. | `verificar_capa` |
| Al leer por primera vez un archivo de una capa | Le da los no-negociables de esa capa (las reglas que se leen antes de escribir) y la lista de sus chequeos. | `verificar_capa` |
| Antes de editar | Si todavía no los tiene, frena una vez y se los da. Si la edición toca una desviación conocida, pregunta. | `verificar_capa` |
| Después de editar | Corre las reglas de la capa. | `verificar_capa` |
| Antes de un comando | Frena un push forzado, `git reset --hard`, `git clean -f`, un borrado recursivo y la escritura por la shell en una capa con reglas. Pregunta por lo que solo tú puedes autorizar. | `guard_comandos` |
| Al empezar y al terminar el turno | Compara los archivos de las capas y corre las reglas sobre lo que cambió, también por la shell, un script o git. | `revisar_turno` |

- **Las reglas de una capa salen una vez por sesión y por agente,** y otra vez tras `/compact` o `/clear`. Una capa sin reglas no frena.
- **Una regla tuya frena solo si está calibrada,** o sea, probada contra tu código. Si no, avisa y dice por qué.
- **En un archivo que git ignora, las reglas de la capa callan,** porque ese código no llega al repo. Vale por `.gitignore`, por `.git/info/exclude` o por tu configuración de git. Si git no contesta, la edición se frena como siempre.

## Qué frenan y qué no

Los hooks frenan los errores y los atajos del agente, no a un agente que los esquiva a propósito. Para eso está el sandbox del sistema.

**Frenan siempre,** también dentro de `bash -c '…'` o `powershell -Command "…"`:

- todo push forzado, `git reset --hard` y `git clean -f`;
- un borrado recursivo, salvo el de una carpeta que se regenera y que git ignora (`node_modules`, `dist`, `.venv`, `vendor`, `Pods`…), el de una ruta dentro de la carpeta temporal que nombra el mensaje, o el de una carpeta que creó `mktemp -d`;
- la escritura por la shell de un archivo de una capa con reglas.

**No frenan:**

- **Un `git push` normal, un commit o un merge,** salvo en un repo con `agent_readonly: true`. Un push pregunta también si odd-ws estuvo sin correr y en esos commits hay una clave ([al volver Python](#al-volver-python)).
- **Otras formas de perder trabajo:** `git checkout -- .`, `git restore .`, `git stash drop`, `git branch -D`, `git push --delete`, `find -delete` o un `rm` sin `-r`. Los de git preguntan en un repo con `agent_readonly`.
- **La escritura de un error.** Las reglas corren después de editar: el archivo ya cambió, y el bloqueo le pide al agente corregirlo.
- **Un script que el agente escribe y no corre en ese mismo comando,** aunque adentro lleve un push forzado, ni cuando lo corre después. Si lo escribe y lo corre en el mismo comando, sí se mira.
- **Un borrado en la nube:** `firebase firestore:delete`, `gcloud storage rm` o un despliegue corren sin que nadie pregunte.
- **Lo que hace un script por dentro.** `python limpiar.py` o `npx rimraf dist` borran sin que nadie pregunte. Lo que escriba en una capa lo revisa el fin del turno.
- **Lo que el agente escribe en una consola que ya tiene abierta,** como un `cmd` o un `python` interactivo en Codex: ese CLI no le avisa a ningún hook. Lo que escriba en una capa lo revisa el fin del turno.
- **Un comando escondido:** un alias que ya estaba en tu configuración de git, un comando en una variable que llega de afuera (de un `. env.sh`) o una palabra partida con un escape (`gi\t`).
- **Lo que se escribe por la terminal dentro de un submódulo.** Para git es una sola carpeta, así que el fin del turno no ve sus archivos. Con la herramienta de edición, sí se revisa.
- **Una sesión fuera de la instancia** y de [tus repos registrados](#desde-un-repo-de-código): ahí dejan pasar todo.

**Una pregunta sale también con `bypassPermissions` y en el modo `auto`.** Si nadie puede contestar, como en `claude -p`, la llamada se niega. Si otro contesta por ti (un host del SDK, un hook `PermissionRequest` o un mod), puede pasar sin que la veas.

Cada bloqueo y cada pregunta de `guard_comandos` queda en `.claude/medicion/bloqueos.jsonl`, sin el comando. Los resume [`reglas.py --medir`](capas-y-reglas.md#medir-si-funciona).

## El porqué antes de editar

Antes de que el agente cambie líneas de una desviación conocida, el hook pregunta. Una desviación es código que parece un error y es a propósito, anotado con `/odd-ws:cerrar` en `.claude/reglas/desviaciones.csv`.

Los valores de `porque_al_editar`, en `workspace.config.json`:

- `"indice"`, el valor por defecto: pregunta.
- `"apagado"`: no pregunta.

El valor `"todo"` se retiró en la `0.75.0` y corre como `"indice"`.

## Los secretos que entran a un repo de código

Antes de un `git add` o un `git commit` en uno de tus repos, el hook mira qué entraría y pregunta si algo no debe salir de tu máquina. Di que no, suma el archivo al `.gitignore` y, si ya estaba en el stage, sácalo con `git restore --staged <archivo>`.

- **Por su nombre:** `.env`, `.env.*`, `*.pem`, `*.key`, `id_rsa`, `id_ed25519` y `credentials*.json`. Los de ejemplo, como `.env.example`, pasan.
- **Por su contenido:** una clave privada pegada, también la de una cuenta de servicio de Google.

**No reconoce un token suelto ni una contraseña.** Tampoco ve lo que pasa de los primeros 5 MiB de un archivo sin stagear, un `git add` detrás de un alias o dentro de un script, una carpeta calculada (`cd $(…)`), ni un repo que no está en `workspace.config.json`. En un repo enorme, si `git status` no termina a tiempo, deja pasar y queda en `hooks-fallas`. En una instancia con su propio repo, frena su pre-commit.

## Tus guards de lo que entra a un repo

Si algo más no debe entrar a tus repos, vuélvelo un guard: cuéntale al agente qué se coló y corre `/odd-ws:graduar`. Queda en `.claude/reglas/guards.json`:

```json
{"version": 1, "guards": [
  {"id": "AND-07", "nombre": "(^|/)google-services\\.json$", "repos": ["app"],
   "mensaje": "el google-services.json del proyecto no entra al repo"}
]}
```

`nombre` es una expresión regular que se busca en la ruta; `contenido`, una que se busca en el texto. Va una de las dos, o ambas. Sin `repos`, vale en todos.

**Para que no toque un archivo,** como una migración o el lockfile, ningún hook lo frena antes de editarlo: eso lo hacen los permisos de tu CLI. Un guard pregunta antes de que el cambio entre al repo, y una regla que mire la ruta le pide deshacerlo después de la edición.

Un guard tuyo solo pregunta, y tiene los mismos límites que los secretos. Uno con `contenido` no mira `.claude/reglas/` de la instancia, porque ahí se anota el mismo error que busca.

## Si ya usas husky, lefthook o pre-commit

Te toca solo si la instancia está en la raíz de tu repo de código. En una carpeta aparte, tus hooks quedan como estaban.

El pre-commit de odd-ws frena un secreto, una prueba de tus reglas en rojo y una regla que se pierde. Git corre un solo pre-commit, y ya es el tuyo, así que llama al de odd-ws con esta línea:

```sh
if [ -d "${USERPROFILE:-$HOME}/.odd-ws" ]; then sh .githooks/pre-commit || exit 1; fi
```

En la máquina de un compañero sin odd-ws, o en el CI, no hace nada.

- **husky:** va tal cual en `.husky/pre-commit`.
- **lefthook,** en `lefthook.yml`:

  ```yaml
  pre-commit:
    commands:
      odd-ws:
        run: if [ -d "${USERPROFILE:-$HOME}/.odd-ws" ]; then sh .githooks/pre-commit || exit 1; fi
  ```

- **pre-commit,** en `.pre-commit-config.yaml`:

  ```yaml
  - repo: local
    hooks:
      - id: odd-ws
        name: odd-ws
        entry: sh -c 'if [ -d "${USERPROFILE:-$HOME}/.odd-ws" ]; then sh .githooks/pre-commit || exit 1; fi'
        language: system
        pass_filenames: false
        always_run: true
  ```

El doctor te dice en `instancia-hooks` si ya corre, y te da la línea exacta si tu `.githooks/pre-commit` es de otro.

**Si un formateador corre en el commit, déjale afuera `.claude/`:** con prettier, una línea `.claude/` en `.prettierignore`; con pre-commit, `exclude: ^\.claude/`. Si cambia el código de una regla, las de esa capa solo avisan hasta calibrarlas otra vez. `/odd-ws:graduar` te lo dice.

## El `gh` de la sesión principal en un repo de solo lectura

Un repo es de solo lectura para el agente si tiene `"agent_readonly": true` en `workspace.config.json`. Ahí el guard te pregunta antes de cualquier git o `gh` que no sea una lectura conocida.

- **Pasa en git:** las lecturas (`status`, `log`, `diff`, `show`, `blame`…), `fetch` y `worktree add`.
- **Pasa en `gh`:** `pr view`, `pr checks`, `pr list`, `pr diff`, `run view`, `run list` y `gh api` sin campos ni método.
- **Con `-R`, `--repo` o `GH_REPO`,** un `gh` que no es lectura pregunta en cualquier carpeta: no se puede saber si ese nombre de GitHub es uno de tus repos.
- **Si no puede leer el comando,** pregunta.

**No ve** un `gh` que nombra el repo en un argumento o en una URL fuera de esa carpeta (`gh repo edit o/r`), ni un alias. Un subagente tiene [su propia pregunta](#la-red-de-un-subagente), y solo en `completo`.

## Apagar un hook

Agrega su nombre a `disabled_hooks` en el `workspace.config.json` de la instancia. Vale enseguida, en los tres CLI, y se prende sacándolo de la lista.

```json
"disabled_hooks": ["revisar_turno"]
```

| Nombre | Qué pierdes |
|---|---|
| `guard_comandos` | Lo más caro: nada frena un push forzado ni un borrado, ni pregunta por los secretos. Apágalo solo si otra herramienta cumple ese papel, como el sandbox de tu CLI. |
| `verificar_capa` | Las reglas antes de la primera edición, las reglas al editar, la pregunta de las desviaciones conocidas y los avisos al abrir la sesión. Las reglas siguen corriendo al terminar el turno. |
| `revisar_turno` | La revisión de lo que no pasó por la herramienta de edición. |
| `writer_guard`, `writer_stop` | Los controles de los writers. En `controles` no hacen nada. |

Antes mira si alcanza con menos: si molesta una regla, [corrígela](capas-y-reglas.md#cambiar-o-retirar-una-regla) o abre [una disputa](capas-y-reglas.md#las-disputas); si molesta la pregunta de las desviaciones, pon `"porque_al_editar": "apagado"`. Para quitar todo: [Desinstalar](uso.md#desinstalar).

Un nombre mal escrito no apaga ninguno, y el doctor lo marca en `config`. Mientras haya uno apagado, te lo recuerda en `hooks-apagados`. Si es `guard_comandos`, el agente también te lo dice una vez al abrir una sesión: la config viene con el repo, y pudo apagarlo otro.

## Desde un repo de código

Los hooks también corren si abres la sesión en uno de tus repos: el agente recibe al abrirla una línea que empieza con «odd-ws: este repo es de la instancia». Si no llega, revisa dos cosas:

1. **El registro.** `~/.odd-ws/instancias.json` dice de qué instancia es cada repo. Lo escribe el bootstrap; si falta algo, el doctor te da el comando en `registro-repos`.
2. **El plugin en ese repo, solo en Claude Code.** Se instala ahí con `--scope local`, y en cada worktree donde abras una sesión: el comando está en [Reglas de la instalación](uso.md#reglas-de-la-instalación).

Si el aviso nombra el registro, lee lo que dice de la instancia. Si su config está rota, corre ahí `/odd-ws:doctor`: hasta que la arregles, en el repo no corre ninguna regla, y el guard de comandos pregunta antes de cada git que escriba. Si no reclama el repo, falta su ruta en el `workspace.local.json` de ella; y si el repo ya no es suyo, borra la entrada del registro.

## Si Python no arranca

**En Claude Code puedes seguir trabajando, pero odd-ws no revisa nada:** ni tus reglas ni los secretos. Te lo dice en cada mensaje. Solo mira los comandos que no tienen vuelta: si uno borra carpetas, hace `git reset --hard`, `git clean -f` o cualquier `git push`, te pregunta antes. En un modo donde Claude Code no pide permisos, ese comando no corre si nadie puede contestar.

Arréglalo tú, en tu terminal:

1. Instala Python 3.10 o más ([Requisitos](uso.md#requisitos-de-la-máquina)). Tiene que llamarse `python3`; en Windows, los hooks de Codex y de Pi buscan `python`.
2. En Windows, `python3` lo crean el Python install manager de python.org y la Microsoft Store, no el instalador clásico, winget ni choco. El alias que solo abre la Store no cuenta.
3. En macOS, el `python3` de las herramientas de Xcode suele ser 3.9 y no alcanza: instala otro.
4. Abre una sesión nueva y corre `/odd-ws:doctor`: el ítem `python` dice cuál encontró.

Si el aviso dice que Python sí corre, lo que falla es odd-ws: [actualízalo o reinstálalo](actualizar.md).

En Codex y en Pi es distinto:

| CLI | Qué dice, en Linux y macOS | La edición o el comando |
|---|---|---|
| Codex | `hook exited with code 127` | Pasa sin ningún chequeo |
| Pi | `no se pudo lanzar python3`, con `ENOENT` | Se frena |

Un [writer](#los-writers) no puede editar ni correr comandos mientras Python no arranque, en Pi y en Claude Code 2.1.295 o más.

### Al volver Python

Lo que pasó sin protección no se olvida:

- **En Claude Code, tu primer mensaje trae la lista:** los commits (hasta 20) y los archivos sin commitear de ese rato, y si alguno de esos commits lleva una clave o un archivo de secretos. Sale una vez.
- **Cada `git push` busca antes** claves y archivos de secretos en los commits hechos desde la primera vez que odd-ws no corrió y que ese remoto no tiene. Si están limpios, el push sale sin decirte nada. Si halla algo o no puede buscar, te pregunta; en Codex, lo bloquea. Ve también una clave que otro commit ya borró, porque sigue en el historial. Y mira todas tus ramas locales: si la clave está en una que ya no usas, bórrala y deja de preguntar.

Si la clave no se ha subido, sácala del historial. Si ya se subió, cámbiala.

**No ve** un token suelto ni una contraseña, como [al commitear](#los-secretos-que-entran-a-un-repo-de-código). Tampoco un push que corras en tu terminal, detrás de un alias o dentro de un script, `git subtree push` ni `gh pr create`. Ni una clave que viaje en un submódulo, en un stash o en un commit con fecha de antes de la caída. Si le cambias la dirección a un remoto, lo que ya se había subido al de antes no se vuelve a buscar. Y si el mismo comando cambia de rama y hace un `git push` a secas, mira el remoto de la rama en la que estabas.

Cada caída queda anotada en `~/.odd-ws/sin-python`: solo la hora y la carpeta de tu proyecto (en un worktree, también la de su repo). No se borra sola; si la borras, odd-ws deja de buscar en esos commits.

**En Codex, el doctor puede ver un Python que los hooks no ven.** Los hooks buscan `python3` con el PATH del programa que abrió Codex. El doctor lo busca desde la terminal del agente, que en macOS puede tener otro PATH. Si Codex muestra `exited with code 127` y el doctor dice que Python está bien, cierra Codex y ábrelo desde una terminal donde `python3` funcione.

## Si un hook falla

Un hook que arranca y falla por dentro deja pasar lo que le tocaba revisar. En Claude Code te lo dice al cerrar el turno o en tu siguiente mensaje; en Codex y en Pi, el agente te lo cuenta la próxima vez que esa sesión se abra, se retome o se compacte. El doctor lo muestra en `hooks-fallas`. Cuando esté resuelto, pídele al doctor `--arreglar hooks-fallas`, que vacía el registro.

- **No siempre deja pasar.** En un repo de solo lectura, el guard pregunta si el comando nombra git. Y si el chequeo de los comandos no carga, pasa lo mismo que [sin Python](#si-python-no-arranca): solo pregunta por lo que no tiene vuelta. En Codex, en Pi y para un writer, un chequeo que no carga bloquea la herramienta.
- **Un hook que tarda más de 30 s (60 al terminar el turno) lo corta el CLI,** y la falla queda como `Corte`. En Claude Code y en Pi, esa edición o ese comando queda bloqueado; en Codex pasa. Suele ser la máquina cargada: el doctor mide el arranque en `hooks-arranque`.

Las últimas 20 fallas están en `.claude/estado/fallas-de-hooks.jsonl`. **No deja rastro** un hook que el CLI corta mientras Python todavía arranca.

## Lo que cada CLI no permite

Las reglas son las mismas en los tres. Lo demás:

| Qué | Claude Code | Codex | Pi |
|---|---|---|---|
| Un hook que no arranca | Avisa, y pregunta por lo que no tiene vuelta; lo demás pasa | La edición y el comando pasan | La edición y el comando se frenan |
| Una pregunta | Te pregunta | Es un bloqueo: lo corres tú | Te pregunta y espera 60 s. Sin pantalla, es un bloqueo |
| Las reglas de una capa al leer un archivo | Llegan | Llegan al frenar la primera edición | Llegan |
| Los hooks en Windows sin Git Bash | No arrancan, y la edición y la shell quedan frenadas: instala Git for Windows | Corren | Corren |
| Tu confianza | No la pide | Cada hook la pide en `/hooks`; sin ella no corre | No la pide |
| Las memorias que lee `/odd-ws:cerrar memorias` | Las suyas y las de engram | Las de engram | Las de engram |
| La compuerta de cierre de un writer (`completo`) | Corre | Corre | Solo con gentle-shell |

## Solo en el perfil `completo`

Con [el perfil `controles`](uso.md#el-perfil-controles), el de una instancia nueva, no necesitas lo que sigue. Estos son sus mensajes:

| Dice | Qué pasó | Dónde seguir |
|---|---|---|
| `git commit en el repo`, `git commit con un recibo abierto` | Lo que entra al commit no es lo que se revisó, o no se pudo saber. | [El commit y el recibo](#el-commit-y-el-recibo) |
| `gh sale a la red y lo corre un subagente`, o `curl` | Un subagente va a usar tu sesión. | [La red de un subagente](#la-red-de-un-subagente) |
| `writer-guard bloqueó`, `writer-stop: todavía no puedes cerrar` | Un writer se salió de lo suyo o no terminó su cierre. | [Los writers](#los-writers) |

### Lo que se pide antes del código

Sirve para una regla que se cumple antes de la primera línea, como dejar una decisión anotada en el ticket. Escríbela en el bloque `<!-- antes-del-codigo -->` de `.claude/skills/criterios/SKILL.md`, una por línea. La primera edición de cada sesión y agente en uno de tus repos se frena y muestra el bloque, y `/odd-ws:abrir` anota esas reglas como pendientes en el ticket. El hook no comprueba que se cumplan: el reintento pasa igual.

### El commit y el recibo

`/odd-ws:revisar` deja un recibo atado al diff que revisó. Antes de un `git commit`, el guard pregunta si lo que entra no es eso:

- **`lo que entra al commit no es lo que se revisó`:** saca del stage lo que no se revisó. Si algo cambió después, corre otra ronda de `/odd-ws:revisar`.
- **`no se puede leer qué entra`:** pide el commit en una forma simple, con el `git add` en un comando aparte y sin `-p`, comodines ni `$(…)`.
- **`no se pudo comprobar dentro del plazo`:** repite el commit cuando la máquina esté menos cargada.

Si commiteas a mano lo revisado, pídele al agente que selle el recibo. Si no, el próximo commit que toque esos archivos vuelve a preguntar.

**No ve** un commit detrás de un alias de git o de `xargs`, ni el que hace un script. Un commit que no comparte archivos con el recibo pasa sin preguntar.

### La red de un subagente

El guard te pregunta antes de que un subagente que no es writer corra `gh`, `curl`, `wget`, `Invoke-WebRequest` o `Invoke-RestMethod`, porque usa tus credenciales y tu red. Los revisores de odd-ws no lo necesitan. Si dices que no, el subagente sigue sin eso y le cuenta al agente principal qué quería.

- **En segundo plano nadie puede contestar,** y el comando se niega. En Codex siempre se bloquea.
- **No ve** otros programas que salen a la red (`ssh`, `npm`, `pip`), ni un script o un `python -c` que la use por dentro.

### Los writers

Un writer es un subagente que solo escribe el código de una capa. Esto lo resuelven los agentes:

- **`writer-guard bloqueó el comando`:** quiso commitear, cambiar de rama o escribir por la shell. Lo hace el agente principal o tú.
- **`writer-guard bloqueó la edición`:** `writer-sin-capa` tocó un archivo de una capa, que le toca al writer de esa capa.
- **`writer-stop: todavía no puedes cerrar`:** una regla calibrada encontró algo, no alcanzó el tiempo para revisarlo todo o falta el bloque `## Resultado`. Frena una sola vez.

Un renombre lo hace el agente principal: el writer cierra con `estado: partial` y lo nombra. El trabajo con tickets y writers está en [tickets.md](tickets.md).

### Lo que quedó sin subir

Al abrir o retomar una sesión, el agente te cuenta qué tickets tienen cambios sin commitear o commits que no llegaron a `origin`. Lo mira sin `fetch`, así que puede estar atrasado. Si ya llegó por otro camino, o no va a subirse, `entregas.py --confirmar <ticket>` lo calla hasta que algo cambie.

El detalle de cada pieza está en `Doc/diseno.md`: [el guard de comandos, con todo lo que no ve](diseno.md#guard-de-comandos-guard_comandospy-l48-l49-l52-l53), [la revisión del fin del turno](diseno.md#revisión-del-fin-del-turno-revisar_turnopy-r1b), [el porqué](diseno.md#el-porqué-antes-de-editar-odd_wsporquepy-i90) y [la falla de un hook](diseno.md#la-falla-de-un-hook-odd_wsfallas-i2).
