---
name: bootstrap
description: Genera una instancia de la plantilla ODD, o completa la que ya existe sin pisar nada. Solo lo invoca el usuario.
disable-model-invocation: true
---

# /odd-ws:bootstrap

Arma una spec en JSON y se la pasa a un script determinista, `bootstrap.py`, que genera la instancia. El script **nunca pisa un archivo que ya existe**: lo deja como está y lo dice en su salida. En Windows con Codex o Pi, los comandos van con `python`, no `python3`.

**Una sola parada.** Detecta todo lo que se puede detectar, arma la propuesta completa, corre el ensayo y muestra las dos cosas juntas, con **una sola pregunta**: si se aplica así o qué cambia. Pregunta aparte solo lo que no se puede inferir, como la ruta de un repo que no aparece por ningún lado, y si la instancia va en la raíz de un repo de código (paso 2).

**En español.** Todo lo que ve el usuario va en español, también la descripción de cada comando que corres, que el CLI muestra como título de la llamada (por ejemplo, «Ver archivos versionados y el manifiesto del repo»).

## 1. La raíz

- La raíz es la carpeta de la sesión, salvo que esa carpeta esté dentro de una instancia: entonces es la raíz de esa instancia (el script hace lo mismo cuando no recibe `--raiz`). No la preguntes aparte: va en la propuesta. La excepción es la raíz de un repo de código, que se pregunta siempre (paso 2).
- **Si la raíz ya tiene `workspace.config.json`, es completar una instancia.**
  - Lee `workspace.config.json` y `workspace.local.json`.
  - La spec lleva esa config **tal cual**, y como `local` lo que diga `workspace.local.json`, sin `plugin_root`.
  - Propón solo lo que no está en la config: el nombre del proyecto.
  - No la cambies para que la spec pase. La config es del usuario y el script no la reescribe.
- **Pasar de `controles` a completo.** Si la config ya no tiene `profile` y el `CLAUDE.md` raíz es el reducido (tiene la línea `<!-- odd-ws:perfil controles -->`), el usuario está pasando a completo. Antes del ensayo, dile que lo borre si no lo editó: el script no lo reemplaza, y sin borrarlo la instancia queda con el reducido y el doctor lo avisa. Si lo editó, que lo borre igual y pase sus cambios al completo después. El resto (writers, revisores, criterios y la plantilla del ticket) lo completa el script sin pisar nada.
- **Bajar de completo a `controles` no se soporta** en esta versión: si la config de una instancia completa pasa a `"profile": "controles"`, el script no borra nada, y los writers, los revisores, los tickets y el `CLAUDE.md` completo quedan.

## 2. Detectar (instancia nueva)

Corre la detección, que no escribe nada y sale en JSON:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/bootstrap.py" --proponer --raiz "<raíz>"
```

- **`repo_de_codigo`:** `true` si la raíz es la raíz de un repo git con archivos versionados y sin `workspace.config.json`. Ahí la instancia quedaría en el git de ese repo: el primer commit iría a su rama y el hook a su config. **Pregunta siempre, aparte y antes de la propuesta**, con la pregunta de abajo, que recomienda una carpeta aparte, al lado del repo, con el repo como repo de la instancia.

  Hazla con la herramienta de preguntas del CLI si la tiene (en Claude Code, `AskUserQuestion`); si no, escríbela como texto normal. Va tal cual y en español: el encabezado (la primera línea), la pregunta y las dos opciones en ese orden, cada una con su descripción debajo. No le agregues «(Recommended)» ni nada en inglés, aunque la guía de la herramienta lo sugiera: la opción recomendada ya lo dice, «(recomendado)». `<raíz>` y `<repo>` salen de `--proponer` (`raiz` y `proyecto`); `<lenguaje>`, de los manifiestos de la raíz (ver abajo) o, si no tiene, de las extensiones de sus archivos versionados; y `<carpeta aparte>` es `<raíz>-ws`, al lado del repo.

  ```text
  Ubicación

  La carpeta de la sesión (<raíz>) es la raíz de un repo de código (<lenguaje>, con commits). Si creo la instancia ahí, queda en el git de ese repo: el primer commit iría a su rama actual y el hook pre-commit, a su config de git. ¿Dónde la creo?

  1. Carpeta aparte (recomendado)
     Crear la instancia en <carpeta aparte>, con <repo> como repo de la instancia. El repo no se toca.
  2. Dentro del repo
     Crear la instancia en la raíz de <repo>: sus archivos, su primer commit y el hook quedan en el git de ese repo.
  ```

  - Si elige la carpeta aparte, esa es la raíz: vuelve a correr la detección con `--raiz` en esa carpeta, y al terminar dile que abra `claude` ahí.
  - Solo si te dice que la quiere en el repo, pasa `--confirmar-repo` al ensayo y a la aplicación. Sin la bandera, el script sale con 2 sin escribir nada: nunca la pases sin ese sí.
- **`proyecto`:** el nombre de la carpeta raíz, que es tu propuesta para `proyecto.nombre`.
- **`repos`:** los repos git que lista algún `.code-workspace` de la raíz, con un nombre corto, su ruta y las extensiones de sus archivos versionados, de la más usada a la menos. Cada uno trae además:
  - `dueno_del_remoto`, `own` y `own_por`: el dueño que dice la URL de su remoto (`origin`, o el único que tenga) y si el repo es tuyo. `own` es `true` si el dueño es tu usuario de `gh` (`own_por`: `gh`) o, sin `gh`, si todos los commits recientes del repo son de ese dueño (`own_por`: `commits`); `false` si `gh` dice otro usuario y los commits no son de ese dueño; `null` si no se pudo saber (sin remoto, sin `gh` y con commits de otros, o `gh` dice otro usuario y los commits son del dueño). Se usan en «Lo que decides» (paso 3).
  - `reglas_escritas`: los archivos de reglas que el repo ya tiene versionados (su `CLAUDE.md` o `AGENTS.md`, un `CONTRIBUTING`, los agentes, skills o comandos de su `.claude/` y una carpeta de gotchas). Se usan en «Lo que sigue» (paso 6).
- **`mismo_lenguaje`:** los grupos de extensiones de esos repos que son de un mismo lenguaje, como `[".ts", ".mjs"]` o `[".kt", ".kts"]`. Son lo único que se ofrece sumar a una capa (paso 3).
- **`gentle_ai`:** `true` si esta máquina tiene gentle-ai, con la misma detección que el ítem `gentle-ai` del doctor. Decide el perfil que propones (paso 3).
- **`avisos`:** una carpeta del workspace que no es repo, un workspace que no se pudo leer. Pásaselos al usuario: van en «Lo que pide atención» (paso 3).
- **Sin `repos`** (no hay `.code-workspace`, o no lista repos), pregunta aparte qué repos de código trabaja y en qué ruta. Comprueba que cada ruta exista: si no, el script rechaza la spec.

Para entender el stack, mira solo los manifiestos de la raíz de cada repo (por ejemplo `package.json`, `Cargo.toml`, `pyproject.toml` o un `.csproj`), sin recorrer el repo entero.

## 3. La propuesta y el ensayo

La respuesta va en este orden, para que en una terminal de unas 24 filas lo que el usuario decide quede a la vista junto a la pregunta, sin subir:

1. una línea de apertura fija y lo detectado, en una tabla fija, con la explicación de cada término;
2. el ensayo, agrupado, y después, con su título, las líneas que piden atención (ver «El ensayo»);
3. el bloque «Lo que decides», con el perfil, los tickets y `own` (ver «Lo que decides»);
4. la única pregunta, justo debajo, y nada más después.

Lo detectado va en una tabla. Cada término que aparezca lleva su explicación en una línea:

- **El nombre del proyecto** (`proyecto.nombre`).
- **Los repos:** su nombre corto, que es la clave en `config.repos`, y su ruta, que va a `local.repos.<repo>.path`.
- **Las capas.** El criterio es **una capa por tecnología**, es decir, por un juego de extensiones con convenciones propias: la config separa capas por extensión, no por carpeta ni por plataforma. Lo que genera una herramienta (por ejemplo, el proyecto nativo que arma un framework móvil) no lleva capa. **Los scripts del mismo lenguaje van en la misma capa:** en un proyecto TypeScript, `.js`, `.mjs` y `.cjs` van en la capa `ts`, y en uno Kotlin, `.kts` va en la capa `kt`. Todo archivo que no sea doc (`.md`, `.txt` o `.rst`) y que ninguna capa cubra lleva el triaje de `/odd-ws:revisar` a modo `completo`, así que en la propuesta nombra las extensiones de `--proponer` que quedan sin capa y por qué. **A una capa solo se le ofrece sumar extensiones de su mismo lenguaje:** las del grupo de `mismo_lenguaje` que comparte alguna de sus extensiones. Ninguna otra se ofrece para esa capa: un `.json` o un `.yml` en un repo TypeScript queda sin capa, y es esperado. Lo que cuesta una capa, dicho tal cual: mantener su writer, su revisor, su skill y su regla, y una corrida de revisor más **solo cuando un cambio toca esa capa** (`/odd-ws:revisar` corre el revisor de cada capa tocada). Por cada capa:
  - el nombre, en minúsculas y con guiones. `diseno` está reservado para el revisor de diseño;
  - las extensiones, como `.sql`, y los repos que la usan;
  - el `rule_prefix`: el prefijo de los ids de las reglas de esa capa en la matriz. La capa arranca sin reglas: las que entren a la matriz se van a llamar `<PREFIJO>-01`, `<PREFIJO>-02`… (en una capa `ts`, `TS-01`). Sale del nombre, en mayúsculas y dígitos, empezando por letra: `sql` da `SQL`, `capa-web` da `CW`. Tiene que ser único entre las capas.
- **El molde** (`defaults.mold_source`): `repo` quiere decir que los revisores comparan cada cambio contra el código que ya está en el repo. `propio` solo anota la intención de que la instancia tenga sus propios moldes: todavía no cambia ninguna revisión, así que hoy se revisa igual con los dos valores. Propón `repo`, también en un repo casi vacío, y no ofrezcas `propio` en la propuesta: solo va si el usuario lo pide.
- **Los commits.** En la instancia, el agente commitea sin pedir aprobación: el primer commit lo hace este script, y los siguientes, las skills. Con `"ask_before_commit": true`, pide el sí antes de cada uno. Propón dejarlo sin la clave.

`knowledge` y `hosts` son opcionales: súmalas solo si el usuario las menciona. `hosts` dice en qué CLI se trabaja la instancia (sin ella, solo Claude Code); el plugin conoce `claude-code`, `codex` y `pi`, y va dentro de `config`, como `"hosts": ["claude-code", "codex"]`.

La parte de arriba de la respuesta, hasta «Lo que decides», va siempre así, con los valores de tu propuesta en lugar de los `<…>` y sin frases propias antes, entre sus partes ni después. El bloque de fuera solo delimita el texto: en la respuesta va como texto normal, con sus negritas y su tabla, sin ese bloque; las líneas que piden atención sí van en su propio bloque de código `text`.

````text
Esto es lo que encontré y lo que voy a crear:

**Lo detectado**

| Qué | Propuesta | Qué significa |
|---|---|---|
| Proyecto | `<nombre>` | El nombre de la instancia (`proyecto.nombre`), tomado de su carpeta raíz. |
| Repo | `<repo>` → `<ruta>` | El nombre corto es la clave en `config.repos`; la ruta va a `local.repos.<repo>.path`. |
| Capa | `<capa>`: `<extensiones>` en `<repos>`, sin reglas todavía (serán `<PREFIJO>-01`, `<PREFIJO>-02`…) | Una por tecnología. Cuesta mantener su writer, su revisor, su skill y su regla, y una corrida de revisor más solo si un cambio la toca. |
| Extensiones sin capa | `<extensiones>` | Ninguna capa las cubre: un cambio en ellas pasa por la revisión más completa de `/odd-ws:revisar`, con más revisores. <por qué> |
| Molde | `repo` | Los revisores comparan cada cambio con el código que ya está en el repo. |
| Commits | sin `ask_before_commit` | El agente commitea sin pedirte el sí: el primer commit, el script; los siguientes, las skills. Con `true`, lo pide antes de cada uno. |

**El ensayo** (no escribió nada)

- **Capa `<capa>`:** su writer, su revisor, su skill, su regla y la prueba de la regla.
- **Lo común:** la config, `.gitignore`, `.gitattributes`, el `CLAUDE.md`, la plantilla del ticket, el revisor de diseño, los criterios, la tabla de reglas (la matriz) y la evidencia de cada regla, los `settings.json` y el `pre-commit`.
- **Git:** `git init` si hace falta, `core.hooksPath` y el primer commit.

**Lo que pide atención**

```text
<las líneas que piden atención, tal cual y en su orden>
```
````

- **La tabla** lleva esos encabezados y esas filas, en ese orden: una fila «Repo» por repo y una «Capa» por capa. La columna «Qué significa» va tal cual, salvo el `<repo>` de la fila «Repo», que lleva el nombre corto de ese repo, como en «Propuesta» (`local.repos.mi-proyecto.path`), y el `<por qué>` de la fila «Extensiones sin capa» (abajo). No sumes filas (la raíz, el stack) ni cambies las etiquetas o los encabezados.
- **Extensiones sin capa:** las de `--proponer` que ninguna capa cubre, sin las de docs (`.md`, `.txt` y `.rst`), escritas como las da `--proponer`, separadas por coma: los archivos sin extensión van como `(sin extensión)`, con los paréntesis. `<por qué>` es «Son datos o configuración: es lo esperado.», tal cual, si todas son de las esperadas: `.json`, `.jsonc`, `.yml`, `.yaml`, `.toml`, `.lock`, `.ini` y los archivos sin extensión. Si alguna no lo es, es una frase corta con el motivo de cada una de esas (por ejemplo, que la genera una herramienta). Sin ninguna, la propuesta dice «ninguna» y `<por qué>` no va.
- **El ensayo:** un grupo «Capa» por capa, y los grupos van tal cual aunque algo ya exista o no haga falta: eso lo dicen las líneas que piden atención. Con Codex o Pi en `hosts`, el grupo de cada capa y «Lo común» suman al final, en pocas palabras, lo que el ensayo crea para ese CLI.
- **En `controles`,** la fila «Molde» no va, porque sin revisores nadie lo usa, y cambian cuatro textos: el «Qué significa» de cada capa es «Una por tecnología. Cuesta mantener su skill y su regla.»; el de «Extensiones sin capa», «Ninguna capa las cubre: ninguna regla de capa las chequea.», con su `<por qué>`; su grupo del ensayo, «su skill, su regla y la prueba de la regla.»; y «Lo común», «la config, `.gitignore`, `.gitattributes`, el `CLAUDE.md` reducido, la tabla de reglas (la matriz) y la evidencia de cada regla, el `settings.json` y el `pre-commit`.»
- **Lo que pide atención** va justo antes de «Lo que decides», con los `avisos` de `--proponer` y después las líneas del ensayo que lo piden (ver «El ensayo»), tal cual y sin comentarios: el paso 4 comenta las que lo necesitan después de aplicar. Si no hay ninguna, el título y su bloque no van, y «Lo que decides» sigue al ensayo.

Con la propuesta, escribe la spec y corre el ensayo **en el mismo turno**, antes de preguntar nada.

### La spec

Escríbela con la herramienta Write, nunca con un heredoc ni con `echo` desde la terminal: ahí las barras invertidas de las rutas de Windows rompen el JSON (`Invalid \escape`) y el ensayo falla. Va en UTF-8 y **fuera de la instancia**, para que no termine en un commit: en el scratch de la sesión o en una carpeta bajo `%TEMP%\claude` (en macOS, `/tmp/claude-<uid>`; en Linux, `claude-<uid>` dentro del temp del sistema). No en la raíz del temp del sistema: ahí el guard de comandos no deja borrar con `rm -rf`, y la limpieza le queda al usuario.

```json
{
  "spec_version": 1,
  "proyecto": {"nombre": "<nombre>"},
  "config": {
    "schema_version": 1,
    "defaults": {"mold_source": "repo"},
    "repos": {"<repo>": {}},
    "layers": {"<capa>": {"extensions": [".<ext>"], "repos": ["<repo>"], "rule_prefix": "<PREFIJO>"}}
  },
  "local": {"repos": {"<repo>": {"path": "<ruta absoluta>"}}}
}
```

Nunca pongas `plugin_root` en `local`: lo anota el script cuando crea `workspace.local.json`.

### El ensayo

No escribe nada:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/bootstrap.py" --spec "<ruta de la spec>" --raiz "<raíz>" --ensayo --commitear
```

En la raíz de un repo de código, y solo si el usuario la eligió (paso 2), el ensayo y la aplicación llevan además `--confirmar-repo`.

Muéstralo **agrupado**, no línea por línea, con los grupos fijos de la parte de arriba:

- por capa: su writer, su revisor, su skill, su regla y la prueba de la regla;
- lo común: la config, `.gitignore`, `.gitattributes`, el `CLAUDE.md`, la plantilla del ticket, el revisor de diseño, los criterios, la tabla de reglas (la matriz) y la evidencia de cada regla, los `settings.json` y el `pre-commit`. En `controles` no salen los writers, los revisores, el revisor de diseño, los criterios ni la plantilla del ticket, ni sus derivados de Codex y Pi, y el `CLAUDE.md` es el reducido;
- git: `git init` si hace falta, `core.hooksPath` y el primer commit;
- **aparte y tal cual**, bajo «Lo que pide atención», las líneas que piden atención: `ya existe …`, `falta en .gitignore: …`, `no se tocó …`, `git init: no se hizo; …`, `commit: no se hizo; …`, la de `commit:` que suma lo que ya existía (`…; entrarían también los que ya existían: …`), `no entraría al commit …`, `no se crearía …`, `registraría …` y `no se registraría …`. Las dos del registro piden atención porque la aplicación escribe fuera de la instancia, en `~/.odd-ws/instancias.json`: es lo que deja a los hooks encontrar la instancia desde un repo de git que no está dentro de ella. No piden atención, y no van, `ya existe .claude/settings.json, igual al que escribe el bootstrap` (lo deja la instalación del plugin) ni la de `commit:` cuando lo que suma es solo ese `.claude/settings.json`, el `.code-workspace` de la raíz o los dos: entran al commit como parte de la instancia.

### Lo que decides

Va al final de la respuesta, después del ensayo: un bloque corto con lo que el usuario decide, una fila por decisión, en este orden, cada una con tu propuesta y una explicación corta.

- **El perfil** (`profile`): `completo` es la plantilla entera, con tickets, writers, revisores y recibos; `controles` trae solo los guards, las reglas por capa y el doctor, para quien ya tiene su propia orquestación o revisión (por ejemplo, gentle-ai con su RDD). Propón `controles` si `--proponer` da `gentle_ai` en `true`, y `completo` si no; pasa a `controles` también si el usuario dice que ya tiene su propia orquestación o revisión. En `completo` la spec no lleva la clave; en `controles` va dentro de `config` como `"profile": "controles"`, una capa cuesta solo su skill y su regla, y las filas de los tickets y de los repos tuyos no van, ni sus claves en la spec, porque sin tickets ni worktrees esas claves no cambian nada. Con gentle-ai, la fila del perfil es «- **Perfil:** `controles`: gentle-ai ya orquesta y revisa, y odd-ws suma guards, reglas y doctor. Para los tickets y revisores de odd-ws, `completo`.» Si el usuario cambia de perfil, el ensayo nuevo trae o saca esas filas.
- **Los tickets.** Si el usuario no usa un tracker (Jira, Azure Boards, GitHub Issues, Linear…), propón un prefijo corto (por ejemplo, las iniciales del proyecto) en `"tickets": {"prefix": "T"}`: empieza por letra y sigue con letras, números o guion bajo, hasta 32. Con él, `/odd-ws:abrir` propone el siguiente id (`T-1`, `T-2`…) solo. Si usa un tracker, la spec no lleva `tickets`: el id de cada ticket es el de su tracker.
- **Los repos propios** (`own`): propón `"own": true` en los repos que `--proponer` da con `own` en `true`, y del equipo los demás: la spec no lleva `own` salvo en esos y en los que el usuario diga que son suyos. No lo infieras de otra cosa: ni de que el repo sea local, no tenga remoto o lo haya creado él, ni de su nombre. Un repo con `"own": true` es del usuario: con él, `/odd-ws:abrir` corre el `fetch` y crea el worktree del ticket sin pasarle los comandos, y un cambio chico que no es de ningún ticket se commitea en la rama donde está el repo, mostrando el diff y con el sí del usuario, nunca con push. No va junto con `agent_readonly`. En la fila, `<tuyos>` son los repos tuyos, con su nombre corto y separados por coma, o «ninguno». `<duda>` va solo si algún repo tiene `own` en `null`, o si `--proponer` no leyó los repos porque los dio el usuario: «No sé si `<repo>` es tuyo: si lo es, dímelo; con un sí a secas, queda del equipo. », en plural si son varios. Si el usuario pregunta por qué un repo es suyo, `own_por` lo dice: su usuario de `gh` o sus commits.

Muéstralo así, con los valores de tu propuesta en lugar de los `<…>`. El bloque de código solo delimita el texto: en la respuesta va como texto normal, con sus negritas, sin el bloque de código.

```text
**Lo que decides**

- **Perfil:** `<perfil>`. Si ya usas tu propia orquestación o revisión (por ejemplo, gentle-ai), `controles`; si no, `completo`.
- **Tickets:** prefijo `<P>` (`<P>-1`, `<P>-2`…), o el id de tu tracker si usas uno (Jira, Azure Boards, GitHub Issues, Linear).
- **Repos tuyos** (`own`): <tuyos>. <duda>En un repo tuyo, `/odd-ws:abrir` hace el `fetch` y crea el worktree por ti.

¿Lo aplico así, o quieres cambiar algo? Si dices que sí, también hago el primer commit.
```

Justo debajo del bloque va **la única pregunta**, y nada más después: las filas no se preguntan una por una ni con un menú aparte, porque el usuario cambia lo que quiera en su respuesta. Al completar una instancia (paso 1), su config ya fija estas tres cosas: el bloque no va, y la pregunta sigue al ensayo.

Si el usuario corrige algo, ajusta la spec, vuelve a correr el ensayo y muestra solo lo que cambió.

## 4. La aplicación

Con el sí, corre lo mismo sin `--ensayo` (con `--commitear`).

Si sale con 0, la respuesta empieza directamente con el título `**La aplicación**`, sin ninguna frase antes (ni «Listo», ni un resumen de lo que se hizo), y muestra la salida siempre igual, sin parafrasearla y sin agregar un resumen propio:

1. un bloque de código `text` con sus líneas tal cual y en su orden, menos las de cada archivo (`creado …` y `ya existía …`): quedan las de git (`git init`, `core.hooksPath`, `commit:` y `no entró al commit …`), las del registro (`registrado …`, `no se registró …` y `paso de …`), las que piden atención (como `falta en .gitignore: …`, `no se pudo borrar …` o `no se creó …`) y la última, `resumen:`;
2. debajo, un comentario de una línea solo para las que lo piden abajo, en el orden del bloque. Las demás no se comentan.

Cómo leer la salida:

- **Sale con 2:** muestra el error tal cual.
  - Si el error es de la spec, corrige la spec y vuelve al ensayo.
  - Si es de una config que ya existía, el arreglo es del usuario: dile qué falta.
  - Si dice que la raíz es la raíz de un repo de código, haz la pregunta del paso 2 antes de seguir.
- **`no se tocó` en una línea de git** (hooks propios, un worktree enlazado, un `core.hooksPath` con otro valor): explica en una línea qué significa. No lo cambies por tu cuenta.
- **La línea `commit:`** no se comenta. `commit: <hash> con N archivos (el pre-commit, marcado como ejecutable)` es el primer commit hecho: los archivos que el script creó, sin lo ignorado, nunca `workspace.local.json` (tiene las rutas de la máquina) y nunca un push. Si termina en `; entraron también los que ya existían: …`, sumó lo que ya estaba sin trackear y es de la instancia: el `.claude/settings.json` igual al que escribe el script (el que deja `claude plugin install --scope project`) y el `.code-workspace` de la raíz con rutas relativas. Si dice `commit: no se hizo; …` (la config pide aprobar cada commit, hay cambios stageados ajenos, la raíz está dentro de otro repo) o `commit: falló (…)`, trae lo que tiene que hacer el usuario, con el `chmod` del hook.
- **`no entró al commit …`:** un `.claude/settings.json` con otro contenido, o un `.code-workspace` con alguna ruta absoluta o que no se pudo leer. Quedan sin trackear y la línea trae el motivo: no la comentes ni los commitees tú.
- **`falta en .gitignore: …`** y **`no se pudo borrar …`:** comenta cada una en su línea: qué falta ignorar, o que esa copia se borra a mano antes de commitear.
- **`no se creó … ya existía, así que lo deriva de ahí el doctor`**: el agente de otro CLI que ya tenía su `.md`. No es un error: lo genera el doctor del paso 5, desde ese `.md`, con su arreglo. Dilo así en su línea.
- **`registrado …`** no se comenta: desde ese repo, los hooks ya encuentran la instancia. Si termina con `antes apuntaba a <otra>`, díselo al usuario: desde ese repo, los hooks ya no encuentran esa otra instancia. La clave del registro es la raíz principal del repo, nunca un worktree enlazado.
- **`no se registró …`:** trae el motivo. Comenta en su línea que, desde ese repo, los hooks dejan pasar todo, y qué hacer: con el registro ilegible, que el usuario lo corrija o lo borre a mano y después corra `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/bootstrap.py" --registrar --raiz "<raíz>"`; con otra instancia arriba del repo, nada, porque ese repo ya es de esa.
- **`paso de claude-code: …`:** es el único paso para que Claude Code cargue odd-ws en una sesión abierta en ese repo. Ofrécelo antes que los arreglos del paso 5, de a un repo y con la misma regla: solo con un sí del usuario para ese repo. Con el sí, corre `claude plugin install odd-ws@odd-workspace-template --scope local` con la carpeta de trabajo en ese repo: escribe su `.claude/settings.local.json`, que git no versiona, así que no planta nada en el repo. Vale para esa carpeta: en un worktree enlazado del repo, Claude Code no carga odd-ws hasta que lo instales también ahí. Después, `/reload-plugins` lo corre el usuario en la sesión que ya tenga abierta ahí, porque tú no puedes. Sin el sí, no lo corras.
- **`paso de codex: ninguno; …`** y **`paso de pi: ninguno; …`** no se comentan: el plugin de Codex y el paquete de Pi son del usuario, y sus hooks ya encuentran la instancia por el registro.

## 5. El doctor

Corre el doctor:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py"
```

Preséntalo bajo el título `**El doctor**`, solo con lo que pide atención: en un bloque de código `text`, las filas en FALTA y en AVISO, tal cual y cada una con sus líneas `arreglo:` y `cómo:`, y la línea de resumen, sin los encabezados de grupo ni las filas `OK` y `NO APLICA`, que en una instancia recién creada son casi todo el informe. Debajo, un comentario de una línea por cada una (qué rompe y qué hacer), como dice `/odd-ws:doctor` en «Cómo presentarlo». Si no hay ninguna, el bloque no va y queda solo la línea `Todo en orden: nada falta y no hay avisos.`, tal cual y como texto normal. No agregues un resumen propio.

Los arreglos se ofrecen de a uno, como dice el doctor, y se corren solo con un sí para ese ítem. El paso de Claude Code del paso 4, si salió, va antes que ellos. Si hay alguno que ofrecer, la respuesta termina con la pregunta del primero, y el cierre del paso 6 va cuando ya no quede ninguno por responder.

En la línea de `capas-cobertura`, si sale en AVISO, vale la regla del paso 3: solo ofrece sumar a una capa las extensiones de su grupo de `mismo_lenguaje`; las demás quedan con el aviso, salvo las que van sin capa a propósito (imágenes, recursos, archivos de build), que el usuario reconoce en la clave `sin_capa`, como dice el `cómo:` del aviso. Las reglas de seguridad (como `.rules`) nunca van a `sin_capa`: el `cómo:` lo dice y, en `controles`, propone darles una capa propia.

## 6. El siguiente paso

El cierre va al final de la respuesta, después del doctor, y es un texto fijo según el perfil: pégalo tal cual, sin cambiar ni agregar nada, salvo la viñeta de la siembra (abajo). Su bloque de código solo lo delimita: en la respuesta va como texto normal, con sus negritas, sin el bloque de código. Lo que depende de esta corrida va antes del texto fijo, en una línea aparte, y solo cuando ocurre: si la raíz es la carpeta aparte del paso 2 y no la de la sesión, la línea es «Abre `claude` en `<raíz>`: la instancia se trabaja desde ahí»; si corriste el paso de Claude Code en un repo, «En la sesión que tengas abierta en `<repo>`, corre `/reload-plugins`: solo tú puedes»; y si el usuario no quiso ese paso, «Desde `<repo>`, Claude Code no carga odd-ws hasta que instales el plugin ahí con `--scope local`».

### Con `completo`

```text
**Lo que sigue**

- **Abre el primer ticket** con `/odd-ws:abrir`, con un cambio real y chico.
- **La matriz empieza vacía, y es lo normal.** Las reglas nacen al cerrar tickets: `/odd-ws:cerrar` gradúa lo aprendido. No hace falta cargarlas a mano.
- **Dos atajos:** `/odd-ws:cerrar memorias` pasa a la matriz las reglas que ya están en las memorias del proyecto (las de la instancia y las de cada repo), y `/odd-ws:paquetes` trae las reglas de una capa desde otro repo git.
- **Si alguno de los repos ya tiene reglas escritas** (su `CLAUDE.md`, una carpeta de gotchas, sus docs o sus propios agentes), que el primer ticket sea sembrarlas con la receta de `/odd-ws:abrir`: un explorador propone cada regla con su archivo y el commit del repo, tú dices cuáles siguen vigentes y cuáles vienen de una forma de trabajar vieja, y las vigentes se gradúan al cerrarlo con `/odd-ws:cerrar`, que también propone cómo dejar el `CLAUDE.md` del repo.
- **Si alguno de los repos ya tiene código,** que un ticket de mapa vaya antes del primer cambio real, después de la siembra si la hay: un explorador propone el molde vigente de cada tipo de pieza de la capa, tú lo confirmas fila por fila y queda en la tabla `## Moldes` de su skill. `/odd-ws:abrir` trae la receta.
```

La viñeta de la siembra usa lo que leyó `--proponer`: si algún repo trae `reglas_escritas`, su comienzo, hasta la coma, pasa a ser «**Como `<repo>` ya tiene reglas escritas** (`<archivo>`, `<archivo>`)», con los archivos de `reglas_escritas`, y en plural, con cada archivo detrás de su repo (`<repo>/<archivo>`), si son varios repos. Sin `reglas_escritas` en ningún repo, o al completar una instancia, va tal cual.

La siembra pasa por un ticket porque la matriz cita la bitácora del ticket: de un repo de código, el único origen directo es el incidente de una corrección, el que da `/odd-ws:graduar`.

### Con `controles`

No hay `/odd-ws:abrir` ni cierre de tickets: no los propongas. Antes, mira engram con `references/engram.md`: si un repo ya tiene memorias de bugfix, su línea va antes del texto fijo.

```text
**Lo que sigue**

- **En `controles` no hay tickets.** La revisión sigue siendo la de tu herramienta: el doctor avisa si su RDD está apagado.
- **La matriz empieza vacía, y es lo normal.** Las reglas nacen con tres atajos: `/odd-ws:graduar` convierte en regla una corrección de la sesión, `/odd-ws:cerrar memorias` pasa a la matriz las reglas que ya están en las memorias del proyecto (las de la instancia y las de cada repo), y `/odd-ws:paquetes` trae las reglas de una capa desde otro repo git.
```

## Reglas

- No edites a mano lo que generó el script ni un archivo que ya existía. Si algo no te convence, díselo al usuario.
- El primer commit lo hace el script con `--commitear`, no tú: no corras `git add` ni `git commit` por tu cuenta. Con `"ask_before_commit": true` en la config, el script no commitea y el commit es del usuario.
- `git init` y `core.hooksPath` los decide el script. No los corras por tu cuenta.
- El registro `~/.odd-ws/instancias.json` lo escribe el script, nunca tú a mano.
- `--confirmar-repo` va solo con el sí del usuario a usar la raíz de su repo de código como instancia (paso 2), nunca para que el script deje de salir con 2.
