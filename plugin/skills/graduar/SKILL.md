---
name: graduar
description: Convierte en regla una corrección de la sesión actual, sin ticket, también en el perfil controles. Las líneas del incidente salen de git, del diff de la corrección. Solo lo invoca el usuario.
disable-model-invocation: true
---

# /odd-ws:graduar

Para que el agente no vuelva a cometer un error que le corregiste en esta sesión: la corrección se vuelve una fila de la matriz y su regla, sin abrir ni cerrar un ticket. Corre igual en el perfil `completo` y en `controles`, desde la raíz de la instancia. En los comandos, `<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts` y `<repo>` es la clave de un repo en `workspace.config.json`. En Windows con Codex o Pi, los comandos van con `python` en vez de `python3`. En Codex la skill es `$graduar`, y en Pi, `/skill:graduar`.

La fila, su regla, el sembrado, la calibración y el registro se arman como dice `references/matriz.md` de la skill `cerrar`: `${CLAUDE_PLUGIN_ROOT}/skills/cerrar/references/matriz.md` (desde la carpeta de este archivo, `../cerrar/references/matriz.md`). Léela antes del paso 3. Ahí, «la propuesta del paso 4» es el paso 3 de esta skill, y «el commit de cierre», su paso 5.

## Reglas duras

1. **Nada se escribe antes del sí** a la propuesta del paso 3.
2. **El incidente no lo escribes tú.** Su ubicación la da `reglas.py --incidente`, leída de git: no la armes a mano ni le cambies el rango. Es a la vez el sembrado de la regla y el `origen` de su fila.
3. **Los repos del equipo son de solo lectura:** ni `git add` ni `git commit` ahí. El único commit es el de la raíz de la instancia.
4. **Se gradúa solo a la matriz y a los destinos que ya existen**, los de `matriz.md`, salvo `guard`, cuyo `.claude/reglas/guards.json` nace con el primer guard. Con `"profile": "controles"` no hay revisores ni `criterios`, así que el destino nunca es `reviewer-PR` ni `criterios`; `guard` vale en los dos perfiles.

## 1. La corrección

Lee `workspace.config.json`: de ahí salen los repos y el perfil. Ubica la corrección en la sesión: en qué repo está y si ya está commiteada. El incidente es el lado viejo de su diff: lo que había antes de corregir. Si la sesión no te lo dice, pregúntale al usuario, de a una pregunta.

- **Sin commitear:** el diff es el de ese repo contra `HEAD`, y el incidente queda fijado a `HEAD`.
- **Commiteada:** el diff es el de su commit contra su padre, y el incidente queda fijado al padre.
- **En un worktree:** el script lee la carpeta del repo que dice la config, no sus worktrees. Una corrección sin commitear en un worktree no se ve ahí: tiene que estar commiteada (en un repo del equipo, el commit lo hace el usuario) para pasarla con `--commit`.

## 2. El incidente, de git

Solo lee:

```bash
python3 "<S>/reglas.py" --incidente <repo>
python3 "<S>/reglas.py" --incidente <repo> --commit <commit>
```

- **Sale con 0:** por cada bloque del diff, una línea con su ubicación, `<repo>:<ruta>@<hash>:<ini>-<fin>`, y debajo sus líneas viejas, numeradas, con `-` en las que la corrección quitó. Un bloque que solo agrega líneas trae igual su contexto. Un aviso «se omite un bloque» en stderr es un bloque que no se puede escribir como ubicación: muéstralo, y ese no puede ser el sembrado.
- **Sale con 1:** no hay líneas viejas que atar, y el mensaje dice por qué. También pasa si todo el diff es de una ruta con espacio o de un archivo que git trata como binario, como un SQL en UTF-16: la corrección existe, pero no da líneas reales que atar. Si dice que pases `--commit`, pide el commit y corre otra vez. Si no, sigue en «Sin incidente».
- **Sale con 2:** un error de uso o de entorno (un repo que la config no declara, un commit que no existe, git que no corre). Muestra el mensaje y detente.

Muestra la salida tal cual y pregúntale al usuario **cuál de los bloques tiene el error**, por su ubicación. Pueden ser varios, si es el mismo error repetido; los que son otros cambios no entran. Antes de seguir, confirma con él que esas líneas tienen el error: git muestra lo que había en el commit, y si el error del agente nunca llegó a uno (lo escribió y se corrigió antes de commitear), las líneas son anteriores y no lo tienen. En ese caso, sigue en «Sin incidente».

## 3. La propuesta y el sí

Muestra, **antes de escribir nada**:

1. **La fila de la matriz**, con todos sus campos, armada como dice `matriz.md`. Su `origen` es la ubicación elegida sin el `<repo>:` del principio (`<ruta>@<hash>:<ini>-<fin>`); con varios bloques, sus piezas separadas por `;`. Calcula su `id` como el script de `matriz.md`, sin escribir nada.
2. **La regla en su destino**, con su texto exacto, su ID, su severidad y sus números.
3. **La evidencia** en `.claude/reglas/evidencia.md`: cita el ID y la ubicación entera, con su repo, porque el `origen` no lo nombra.
4. **Si es un chequeo que tiene que bloquear,** su `sembrado` es el incidente: `{"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"}`, la misma ubicación que dio el script, o una lista con una por bloque. Así la calibración le pasa a la regla las líneas reales, y no un texto escrito para ella.
5. **El commit** (paso 5): los archivos y el mensaje.

**Si la corrección es de algo que no debía entrar a un repo de código**, por su nombre o por su contenido (un archivo de configuración con claves, un JSON de credenciales), propón el destino `guard`: su regla es una entrada de `.claude/reglas/guards.json`, armada como dice «Un guard de lo que entra a un repo» en `matriz.md`, y en vez del punto 4 di que el guard pregunta antes del `add` o el `commit` (en Codex, y en Pi sin pantalla, la pregunta sale como un bloqueo). Un patrón de comando no se gradúa como guard.

Después pide un sí explícito. Si el usuario corrige una línea, ajusta la propuesta y vuelve a mostrarla.

## 4. Con el sí

Escribe lo aprobado como dice `matriz.md`: la fila con su script, la regla en su destino, la evidencia, los dos chequeos de `matriz.py` con 0 fallas y, si es un chequeo que bloquea, su calibración. Muestra la línea de la regla que da la calibración: `puede bloquear`, o `solo avisa:` con el porqué. Si dice que no atrapa su sembrado, la regla no atrapa el incidente real: dilo, y corrige la regla con el sí del usuario o déjala anotada como pendiente.

Si dice `aciertos en bloqueo en el corpus` y son código viejo que no se toca, el legado se confirma como dice «Su legado» en `matriz.md`: muestra los grupos que vienen debajo de la línea, propón acotar la regla antes de aceptar uno con `conteo alto` y pregunta qué grupos se aceptan. Es un sí aparte, por grupo. Se confirma sobre el corpus commiteado: si el repo de la corrección es el del corpus y ella sigue sin commitear, `--legado` lo rechaza y nombra los archivos; en un repo del equipo el commit lo hace el usuario. Con él, corre con los ids de grupo que dio la calibración (varios, separados por coma; otra regla, con otro `--legado`):

```bash
python3 "<S>/reglas.py" --calibrar <capa> <carpeta> --guardar --legado <ID>=<grupo>
```

Muestra la línea nueva de la regla. Con todo su legado confirmado dice `puede bloquear lo nuevo (N aciertos en bloqueo confirmados en la línea base)`: lo confirmado no bloquea ni se informa, y uno más igual en el mismo archivo sí. Si dice `sin confirmar`, quedan aciertos que no se aceptaron y la regla sigue avisando: dilo.

## 5. El commit

En la raíz de la instancia, nunca en un repo del equipo:

1. Muestra el estado: `git -c status.relativePaths=false status --short`.
2. Las rutas, explícitas, nunca `-A`, solo de lo que esta skill tocó, ancladas con `:/`. Son la matriz, el destino, `evidencia.md` y, si calibraste, `.claude/registro/calibracion.json` y, si existen, `.claude/registro/linea-base.json` (calibrar la recalcula aunque no confirmes legado) y `.claude/registro/escapes.jsonl`.
3. Commitea sin volver a preguntar, salvo con `"ask_before_commit": true` en `workspace.config.json`, con el `git add` y el `git commit` en el mismo comando y con las mismas rutas. Nunca hagas push. Si el pre-commit de la instancia falla, muestra su salida y no lo saltees con `--no-verify`.

   **macOS, Linux, WSL o Git Bash:**

   ```bash
   git add -- ':/<ruta>' ':/<ruta>' … && git commit -m "chore(reglas): gradúa una corrección" -- ':/<ruta>' ':/<ruta>' …
   ```

   **Windows, en PowerShell**, que no acepta `&&`:

   ```powershell
   git add -- ':/<ruta>' ':/<ruta>' …; if ($LASTEXITCODE -eq 0) { git commit -m "chore(reglas): gradúa una corrección" -- ':/<ruta>' ':/<ruta>' … }
   ```

   - **Por ruta, en un solo comando.** `git commit -- <rutas>` lleva solo esas rutas: lo que otra sesión tenga stageado se queda en el índice y no entra con tu mensaje, así que no saques nada del índice.
   - **Si git no puede crear `index.lock`**, otra sesión está usando el índice, casi siempre con un commit, y su pre-commit corre las pruebas de las reglas, que pueden tardar: espera a que ese commit termine, que es cuando git borra el lock (no más de un par de minutos), y reintenta el mismo comando una vez. Si vuelve a fallar, muestra el error y detente, sin borrar el lock aunque git lo sugiera.
   - **«Nada para commitear» es un aviso** (`nothing to commit` o `no changes added to commit`): dilo en una línea, con lo que respondió git, y no digas que commiteaste.

## Sin incidente

Sin líneas reales que atar, esta skill no gradúa: no inventa un `origen` ni un sembrado. Dilo en una línea y deriva a `/odd-ws:cerrar`, donde la regla nace con el sembrado de texto de siempre:

- **Con un ticket activo** (`python3 "<S>/ticket.py" --activo`: el de esta sesión o, si no guardó uno, el de la marca de la instancia), propón anotar la corrección en sus «Candidatos a graduar», y con el sí se gradúa al cerrarlo con `/odd-ws:cerrar`.
- **Sin ticket, y siempre en `controles`,** con `/odd-ws:cerrar memorias`, si la corrección quedó en una memoria del proyecto.

Termina con la línea exacta que el usuario tiene que escribir: no la lanzas tú.

## Qué decir al final

Lo graduado (ID, destino y la ubicación del incidente), la línea de la calibración si hubo, los grupos que se aceptaron como legado, el hash del commit y lo pendiente; o, sin incidente, por qué y la línea que deriva a `cerrar`.
