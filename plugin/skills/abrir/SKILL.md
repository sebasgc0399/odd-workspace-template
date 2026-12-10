---
name: abrir
description: Abre un ticket nuevo de la instancia desde la plantilla, con su objetivo, sus criterios y su alcance. Solo lo invoca el usuario.
disable-model-invocation: true
---

# /odd-ws:abrir

Ritual de apertura de un ticket: que el trabajo arranque con el alcance entendido y no con el código. Corre desde la raíz de la instancia (o desde dentro de la carpeta de un ticket). En los comandos, `<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`, `<id>` es el id del pedido en el tracker, o el consecutivo de la instancia si no hay tracker, y `<ticket>` es la carpeta del ticket. En Windows con Codex, los comandos van con `python` en lugar de `python3`.

**Perfil `controles`.** Antes de nada, lee `workspace.config.json` en la raíz de la instancia: si dice `"profile": "controles"`, esta skill no aplica, porque esa instancia no tiene tickets: el método y la orquestación son los de la herramienta del usuario. Dilo en una línea y detente, sin escribir nada.

## Reglas duras

1. **Nada se escribe antes del sí.** La carpeta se crea con el sí del paso 2, y el contenido del ticket se escribe con el sí del paso 8. Mostrar primero, escribir después.
2. **Nada se asume.** Si algo del pedido no está claro, queda como pregunta en el ticket. En particular, todo «X o Y» del pedido es una pregunta por fijar con el líder antes de codear, no una elección tuya.
3. **Los repos del equipo no se tocan.** Esta skill no corre `git` sobre ellos: los comandos que pide (el worktree, un `fetch`) los corre el usuario. La única lectura es la de `ticket.py --cobertura` (paso 8), que lista lo versionado sin cambiar nada. Lo único que escribe es, en la instancia, la carpeta del ticket con su `.code-workspace` (paso 6), el `.code-workspace` de la raíz si le suma el worktree, lo que mueven `ticket.py --renombrar` y `--partir` si el alcance cambia, y el commit de eso (paso 8). La excepción es un repo con `"own": true` en `workspace.config.json`, que es del usuario: ahí la skill corre ella misma el `fetch`, crea el worktree y enlaza sus archivos locales (paso 6). Ni ahí commitea ni hace push.
4. **No hay contrato con el tracker.** Si esta sesión tiene una herramienta (MCP) del tracker del usuario, se usa para leer el pedido; si no, el usuario lo pega.
5. **Cuando el glob de un id encuentra más de una carpeta, muestras la lista y preguntas.** Nunca eliges una tú. Con ids que llevan guion, la carpeta de `AB-CD-x` también aparece en el glob del id `AB`.

## 1. El pedido

- Si la sesión tiene una herramienta del tracker del usuario, úsala para leer el work item (título, descripción, criterios, enlaces). Muestra lo que leíste.
- Si no la tiene, pídele al usuario que pegue el pedido y su id. No inventes ni completes datos que no vengan en él.
- **Si el usuario no usa un tracker**, no le pidas el id: propón el siguiente con `python3 "<S>/ticket.py" --siguiente`, que busca en `tickets/` (archivados incluidos) el número más alto del prefijo de `tickets.prefix` y sale con `siguiente: <id>`. Si sale con 1 porque la config no fija el prefijo, propón uno corto y pásaselo (`ticket.py --siguiente <prefijo>`); para no volver a preguntarlo, sugiere fijarlo en `workspace.config.json` como `"tickets": {"prefix": "<prefijo>"}`.
- Anota el enlace o la referencia del pedido: va al ticket como `Fuente:`.

## 2. El id, el slug y la carpeta

1. **Busca si el id ya tiene carpeta.** El glob es recursivo, porque un ticket archivado puede estar en una subcarpeta, y la herramienta Glob lista archivos, no carpetas: usa `tickets/**/<id>-*/CLAUDE.md`.
   - **Ninguna:** sigue.
   - **Una:** el ticket ya existe. Muestra la ruta y pregunta si quiere retomarlo; esta skill no vuelve a llenar un ticket que ya tiene contenido. Si lo retoma, márcalo como el ticket activo: `python3 "<S>/ticket.py" --activar <id>`. **Si su `Estado` es `nuevo`, es del backlog:** antes de leer ninguna de sus fuentes, muestra su Objetivo y su `Fuente:` y pregunta si siguen valiendo, como dice «Retomar un ticket del backlog» en `references/backlog-y-alcance.md`.
   - **Más de una:** lístalas todas y pregunta cuál es. No elijas.
2. **Propón el slug:** kebab-case, en minúsculas, derivado del título (por ejemplo, `lector-de-codigo`). Los ids válidos llevan letras, números, guion y guion bajo. Pregunta también si el ticket se trabaja ahora o va al **backlog**: uno de backlog lleva `--backlog` en el ensayo y en la corrida, y no queda como ticket activo; lee «Abrir un ticket para el backlog» en `references/backlog-y-alcance.md`.
3. **Ensayo:** no escribe nada. Muestra su salida tal cual.

   ```bash
   python3 "<S>/ticket.py" <id> <slug> --ensayo
   ```

   Lista lo que crearía (`crearía …`), el resumen (`ensayo: N se crearían, M ya existen, no se escribió nada`) y, al final, la línea `ticket: <ruta>`. Si dice `0 se crearían`, la carpeta ya está completa: pasa al caso «Una» de arriba. Si por stderr sale un aviso de que la plantilla no tiene `tickets/_plantilla/.claude/settings.json` (una instancia generada antes de que el ticket llevara su `settings.json`), una sesión abierta dentro del ticket no cargaría el plugin: completa la instancia con `/odd-ws:bootstrap` y vuelve a correr `ticket.py` (en el ensayo y, después, en la corrida real).
4. **Pide el sí** a la carpeta y su nombre. Con el sí, el mismo comando sin `--ensayo`:

   ```bash
   python3 "<S>/ticket.py" <id> <slug>
   ```

   Copia la plantilla entera sin pisar nada y termina con `ticket: <ruta>`: esa es la carpeta del ticket de ahora en adelante.
5. **Los códigos de salida:**
   - **0:** hecho.
   - **1:** el pedido no se puede cumplir, y el mensaje dice por qué. Un id con otra carpeta (nombra las que ya existen, archivadas incluidas): pregúntale al usuario si es el mismo ticket o si el id está mal. Un id o un slug inválido: corrígelo y vuelve a mostrar el ensayo. Una plantilla ausente (`falta tickets/_plantilla/CLAUDE.md`): la instancia está incompleta, manda al usuario a `/odd-ws:bootstrap`.
   - **2:** error de uso o de entorno. Sin instancia (`no hay workspace.config.json …`) o con la config rota: manda al usuario a `/odd-ws:doctor`, que dice qué falta. Con un uso mal formado, corrige el comando.

## 3. Llenar el ticket

Con la carpeta creada, lee `<ticket>/CLAUDE.md` y arma el borrador de estas secciones **sin escribirlo todavía** (se escribe en el paso 8):

- **Cabecera:** el título (`# <id> — <título corto>`), `Estado: en progreso` (en uno de backlog, `Estado: nuevo`) y `Conocimiento: pendiente`.
- **Objetivo:** una frase, qué resuelve y para quién, más la línea `Fuente: <enlace o referencia del pedido>`.
- **Criterios de aceptación:** una casilla `- [ ]` por criterio, con las palabras del pedido. Si el pedido no trae criterios, no los inventes: deja la pregunta. Un criterio que no sale tal cual del pedido es tuyo: márcalo `(derivado: <de dónde sale>)`, y va a «Lo que decidí yo» del paso 8.
- **Alcance y no-goals:** qué incluye y qué queda fuera. Un no-goal que se justifique con un conteo («N consumidores») lleva el comando y su salida, y eso lo corre el usuario si toca los repos del equipo.
- **Los «X o Y».** Recorre el pedido buscando alternativas («X **o** Y», «A / B», «según el caso»). Cada una va a una línea de Alcance:
  - `- **Por fijar con el líder (antes de codear):** <la alternativa tal cual viene en el pedido>`

  Muéstrale al usuario cuántas encontraste. Ninguna se resuelve por tu cuenta ni se cuenta como incluida o excluida hasta que el líder la fije.

## 4. Los docs de dominio, por el índice

No leas todos los docs. Mapéalos por el índice:

1. Lee la sección `knowledge` de `workspace.config.json`: `docs` es la carpeta de los docs de dominio y `index` es el índice (por defecto, el `CLAUDE.md` raíz).
2. Si no hay `knowledge.docs`, la instancia no declara docs de dominio: dilo y sigue.
3. Si lo hay, lista la carpeta con Glob (`<docs>/*.md`), lee el índice y elige por su descripción los docs que este ticket toca. Abre un doc solo si el índice no alcanza para decidir.
4. Muestra la lista: `<doc> — <por qué lo toca>`. Un doc que el índice no enlaza se avisa, pero no se descarta.

La lista va en «Contexto técnico» del ticket: `Docs de dominio: <doc> — <razón>, …`.

## 5. Candidatos de los tickets hermanos

Los candidatos a graduar de otros tickets pueden aplicar a este antes de que alguien los gradúe.

1. Busca la sección en todos los tickets. El glob es recursivo y la plantilla y el ticket nuevo no cuentan:

   `Grep`, patrón `^## Candidatos a graduar`, path `tickets`, glob `**/CLAUDE.md`, con `-A 12`.

2. Ignora el `_plantilla`, este ticket y la línea de ejemplo (`- <hallazgo general> → <doc destino o la raíz>`). Si la sección de un ticket sigue después de las 12 líneas, lee ese `CLAUDE.md`.
3. De los candidatos que quedan, elige los que tocan este ticket (el mismo tema, los mismos docs, la misma capa) y muéstralos con su ticket de origen.
4. Van a «Contexto técnico»: `Candidatos de tickets hermanos: <hallazgo> (<id del ticket>) — <por qué aplica>`. **No** van a la sección «Candidatos a graduar» de este ticket: siguen siendo del ticket que los anotó, y copiarlos aquí rompería la regla de que `graduado` exige esa sección vacía.

## 6. El worktree

Pregúntale al usuario si el trabajo va en un **worktree** o en el **árbol principal** de cada repo que toca. Los comandos sobre los repos del equipo los corre él, no esta skill. Dale el comando exacto:

- **Worktree** (el árbol principal queda como está):

  ```bash
  git -C <repo> worktree add --no-track <ruta del worktree> -b <rama> <base>
  ```

- **Árbol principal** (cambia la rama del árbol del usuario, por eso se confirma):

  ```bash
  git -C <repo> switch --no-track -c <rama> <base>
  ```

La ruta de `<repo>` sale de `workspace.local.json` (`repos.<repo>.path`). Propón la rama (por ejemplo, `feat/<id>-<slug>`), y pregunta por la `<base>`: la rama de integración del repo. Si el `origin` puede estar atrasado, propón el `git fetch` de ese repo, que corre el usuario porque habla con el remoto. Si la rama ya existe, el comando falla y no pisa nada: se elige otro nombre o se retoma esa rama.

**En un repo con `"own": true`**, si el usuario eligió un worktree, no le pases los comandos: corre tú `git -C <repo> fetch` y después el `worktree add`, y muestra lo que salió. Si eligió el árbol principal, pásale el `switch` como en cualquier repo, y que lo corra él: cambiar la rama de su árbol puede pisar trabajo sin commitear. Esta regla es de la skill: el guard de comandos solo protege los repos con `agent_readonly`, y un repo `own` no puede llevarlo. Si un comando falla, muestra el error y no lo reintentes con otra forma.

**Los archivos locales.** Si el repo declara `repos.<repo>.local_files` en `workspace.config.json` (los que git ignora y el repo necesita para correr, como un `.env`), propón enlazarlos al worktree: lee `references/archivos-locales.md`. Solo sus nombres, nunca su contenido, y nunca se commitean.

**La ventana del ticket.** Si el ticket lleva al menos un worktree, escribe `<ticket>/<id>.code-workspace` con la carpeta del ticket primero y después cada worktree, con su ruta de «Worktree y rama» escrita para que se resuelva desde la carpeta del ticket. VS Code resuelve una ruta relativa desde la carpeta del `.code-workspace`, no desde el repo ni desde la raíz, así que no la copies tal cual: escríbela absoluta y con `/` como separador (`D:/repos/app-T-1`, porque en JSON una `\` sin escapar rompe el archivo), o relativa, calculada desde la carpeta del ticket.

```json
{
  "folders": [
    { "path": "." },
    { "path": "<ruta del worktree>" }
  ]
}
```

Si ya existe (un ticket que se retoma), suma el worktree con Edit, sin tocar el resto. Abierto en VS Code, la carpeta del ticket es el directorio principal, con su `CLAUDE.md` y su `.claude/settings.json`, y los worktrees entran como directorios adicionales: una ventana por ticket. Sigue la regla del bootstrap, como el de la raíz: con rutas relativas en todas sus carpetas, entra al commit con el ticket; con alguna absoluta (una letra de unidad, `/`, `\` o `uri`), solo vale en esta máquina y queda sin trackear, así que el commit del paso 8.4 lo deja afuera.

**Si la raíz tiene un `.code-workspace`** (el usuario trabaja desde VS Code), suma el worktree como carpeta, después de la raíz, con Edit y sin tocar el resto, y avisa que VS Code lo toma al recargar la ventana. Así la sesión de la raíz puede editarlo sin pedir permiso. `/odd-ws:cerrar` lo saca al cerrar el ticket.

La respuesta va a «Contexto técnico», en `Worktree y rama:`: la ruta y la rama, o «árbol principal» y la rama, y la `<base>` entre backticks con su prefijo, `base: <base>` (por ejemplo, `base: origin/main`). `/odd-ws:cerrar` la lee con `quitado.py --ticket`, para no contar como del ticket los commits de su base. Con varios repos, una línea por repo, con la carpeta del repo o del worktree entre backticks y su base.

## 7. El Paso 0 de diseño

Recuérdalo y déjalo escrito en el ticket **antes de cualquier código**: para cada dato nuevo, el **hermano vigente** (qué existente ya resuelve algo igual) y su **consumidor** (quién lo lee en este flujo). Si todavía no se sabe, la línea queda como:

`Paso 0 de diseño: pendiente: hermano vigente y consumidor de cada dato nuevo, antes de escribir código.`

No lo llenes con suposiciones: se completa al explorar los repos y lo usa el revisor de diseño. Un ticket de mapa sigue `references/mapa.md`, y uno de siembra, `references/siembra.md`.

**Lo que los criterios piden antes del código.** Lee `.claude/skills/criterios/SKILL.md` en la raíz de la instancia: las reglas entre `<!-- antes-del-codigo -->` y `<!-- /antes-del-codigo -->` piden algo antes de editar, como una decisión anotada en el ticket o una zona del repo que se trata aparte. Escribe una línea pendiente en «Decisiones» por regla, `- pendiente — <la regla, con su ID si lo trae> — antes de escribir código`, sin resolverla tú: se decide con el usuario antes de tocar el código, y entonces la línea lleva la fecha y la decisión. Sin el archivo, sin el bloque o con el bloque vacío, no digas nada.

## 8. Mostrar, escribir y cerrar

1. **Muestra todo lo que se va a escribir**, junto, antes de tocar el archivo: la cabecera, el Objetivo, los criterios, el Alcance con sus preguntas por fijar, y el Contexto técnico con los repos y capas afectados (si el pedido los dice; si no, quedan como pregunta), los docs de dominio, los candidatos hermanos, el worktree, el Paso 0 y las líneas pendientes de «Decisiones». Marca lo que quedó pendiente. Aparte, bajo **«Lo que decidí yo»**, cada punto que no sale del pedido ni del usuario: los criterios derivados y lo que interpretaste tú del Alcance.
   - **La cobertura de capas.** Corre `python3 "<S>/ticket.py" --cobertura`, que hace la misma cuenta que el ítem `capas-cobertura` del doctor sobre toda la instancia, porque todavía no hay diff. Si sale `aviso capas-cobertura: …`, muéstralo tal cual, con su línea `cómo:`, junto a las capas afectadas: un cambio del ticket en esos archivos lleva `/odd-ws:revisar` a modo `completo`. Ese aviso sale entero una vez por sesión: si ya salió, la línea es `capas-cobertura: …; ya avisado en esta sesión; el cómo lo repite /odd-ws:doctor`, sin `cómo:`; no lo repitas, y dilo en una línea solo si el ticket va a tocar esos archivos. Si sale `capas-cobertura: todo lo versionado …`, no hace falta decir nada. Si sale `capas-cobertura: sin capa y esperados: …` (datos y configuración, como `.json`, `.yml` o los archivos sin extensión, y las extensiones que la config reconoce en `sin_capa`), no es un aviso: dilo en una línea solo si el ticket va a tocar esos archivos, porque un cambio en ellos lleva `/odd-ws:revisar` a modo `completo`.
   - **Los hooks de los repos.** Si la misma salida trae `aviso hooks-de-repos: …`, muéstralo tal cual, con su línea `cómo:`, junto a los repos afectados: esos hooks (un guard, un formateador) corren solo si la sesión arranca en el repo, así que desde la raíz de la instancia no van a correr. Si no sale, no hace falta decir nada.
   - **Si el ticket es grande** (no cabe en una sesión, espera algo externo o trae entregas separadas), suma sus `## Specs`, con cada S# citando el pedido tal cual, y sus `## Tareas`. Con gentle-ai, ese ticket es el documento de ODD: no se crea `odd/tasks/`, y el espejo en engram va en `odd/<id>/tasks`, que se actualiza al cerrar cada tarea, no en cada edición.
   - **Si es chico**, di que vas a quitar esas dos secciones.
2. **Pide el sí.** Sin sí, no se escribe nada. Cada punto de «Lo que decidí yo» pide su propio sí: un «sí» suelto al borrador no los aprueba, y el que no lo tiene sale del ticket o queda como pregunta. Si el usuario corrige algo, ajusta y vuelve a mostrar.
3. **Con el sí**, edita `<ticket>/CLAUDE.md` con Edit, sección por sección, sin tocar las demás (Seguimientos, Gotchas, Candidatos a graduar y Cierre quedan como los trae la plantilla). Escribe exactamente lo que mostraste: un criterio que cambió o apareció después del sí vuelve a mostrarse y pide su sí antes del commit. «Decisiones» lleva las líneas pendientes del paso 7 y cada punto aprobado de «Lo que decidí yo», con las palabras del usuario: `- <fecha> — <el punto> — «<lo que dijo el usuario>»`; sin ninguna, queda como la trae la plantilla. En un ticket chico, quita `## Specs` y `## Tareas`; `## Seguimientos` queda, porque ahí van los hallazgos que una revisión derivó y los pendientes, también en un ticket chico. La primera entrada de la bitácora lleva el pedido tal cual, porque la bitácora hace de Log: `<fecha> — el pedido, tal cual: «<…>»; abierto desde <fuente>; preguntas por fijar: <n>`.
4. **Commitea el ticket en la raíz de la instancia**, sin volver a preguntar: el sí del paso 2 ya lo cubre, y en la instancia el agente commitea sin pedir aprobación. Solo si `workspace.config.json` dice `"ask_before_commit": true`, pide el sí antes. Así el ticket tiene historia desde el primer día, y el commit de `cerrar` no se lleva todo de una vez: en un ticket real, el cierre barrió 151 archivos. `git add` explícito, nunca `-A`, y en el mismo comando `git commit` con las mismas rutas: la carpeta del ticket, sin su `.code-workspace` si quedó sin trackear (paso 6), y el `.code-workspace` de la raíz si este `abrir` le sumó el worktree y git ya lo sigue (`git ls-files -- ':/<archivo>.code-workspace'` lo imprime); si no lo sigue, queda así, como lo dejó el bootstrap. Nunca hagas push.

   **macOS, Linux, WSL o Git Bash:**

   ```bash
   git add -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] [':/<archivo>.code-workspace'] && git commit -m "chore(<id>): abre el ticket" -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] [':/<archivo>.code-workspace']
   ```

   **Windows, en PowerShell**, que no acepta `&&`:

   ```powershell
   git add -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] [':/<archivo>.code-workspace']; if ($LASTEXITCODE -eq 0) { git commit -m "chore(<id>): abre el ticket" -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] [':/<archivo>.code-workspace'] }
   ```

   - **Por ruta, en un solo comando.** `git commit -- <rutas>` lleva solo esas rutas: lo que otra sesión tenga stageado se queda en el índice y no entra con tu mensaje, así que no saques nada del índice.
   - **Si git no puede crear `index.lock`**, otra sesión está usando el índice, casi siempre con un commit, y su pre-commit corre las pruebas de las reglas, que pueden tardar: espera a que ese commit termine, que es cuando git borra el lock (no más de un par de minutos), y reintenta el mismo comando una vez. Si vuelve a fallar, muestra el error y detente, sin borrar el lock aunque git lo sugiera.
   - **«Nada para commitear» es un aviso** (`nothing to commit` o `no changes added to commit`): dilo en una línea, con lo que respondió git, y no digas que commiteaste.
   - Si el pre-commit de la instancia falla, muestra su salida: no lo saltees con `--no-verify`.
5. **Di qué quedó escrito** y qué sigue:
   - las dos formas de trabajar el ticket, con las rutas reales:
     - **desde su carpeta**, con `claude --add-dir <ruta>` por cada repo o worktree de «Worktree y rama», o en VS Code abriendo `<ticket>/<id>.code-workspace` (paso 6), que ya suma sus worktrees. Sin eso, Claude Code pide permiso para leer o editar fuera de la carpeta del ticket;
     - **desde la raíz**, que es lo cómodo en VS Code: `ticket.py` ya lo dejó como ticket activo (uno de backlog no: se marca al retomarlo), así que un resumen de su `CLAUDE.md` (objetivo, specs, tareas, seguimientos y la bitácora reciente) llega al arrancar y después de cada `/compact`;
   - las preguntas por fijar con el líder, que van primero;
   - el Paso 0, antes de cualquier código;
   - `/odd-ws:revisar` antes de cada commit, y antes de mostrarle el cambio a un líder. Si `--cobertura` avisó extensiones sin capa, repite el aviso: un cambio en esos archivos sube la revisión a `completo` hasta que su capa se declare;
   - `/odd-ws:cerrar` al terminar, para graduar lo aprendido.

## Cuando el alcance cambia

Si mientras abres el ticket, o después, el usuario lo renombra (otro slug) o parte una porción en un ticket aparte, no muevas carpetas ni escribas enlaces a mano: lee «Renombrar un ticket» o «Partir un ticket» en `references/backlog-y-alcance.md`. Los dos van con ensayo y con el sí, y la rama la renombra el usuario.

## Los enlaces del ticket

Si el usuario quiere revisar, abrir, copiar o depurar los enlaces del ticket, o los de cualquier `.md`, sigue `/odd-ws:enlaces`: el procedimiento vive ahí, y esa skill la puedes usar tú también, fuera de este ritual.

## Scripts

| Script | Para qué | Salidas |
|---|---|---|
| `ticket.py` | crea `tickets/<id>-<slug>/` desde la plantilla sin pisar nada; `--ensayo` solo muestra | 0 ok · 1 pedido rechazado (conflicto, id o slug inválido, plantilla ausente) · 2 error de uso o de entorno |
| `ticket.py <id> <slug> --backlog` | crea el ticket como la fila de arriba, sin marcarlo como activo, para el backlog; va también con `--ensayo` | 0 lo mismo que arriba y `backlog: no queda como ticket activo` · 1 y 2 como arriba |
| `ticket.py --renombrar <id> <slug>` | mueve la carpeta del ticket a `<id>-<slug>` sin correr git: corrige la marca de ticket activo, las entregas y los enlaces relativos de los otros tickets, e imprime el `git branch -m` de la rama para el usuario; `--ensayo` solo muestra | 0 `movido …`, sus pasos y las líneas `rama:` · 1 sin carpeta o con varias, id o slug inválido, el mismo nombre, un destino que existe u otro renombre a medias · 2 error de uso o de entorno, una carpeta que no se pudo mover o un renombre a medias, que la misma corrida retoma |
| `ticket.py --partir <id> <id-nuevo> <slug>` | crea el ticket nuevo como de backlog e imprime los enlaces recíprocos sin escribirlos; `--ensayo` solo muestra | 0 dos líneas `enlace para <ticket>/CLAUDE.md: …` · 1 sin carpeta o con varias, id o slug inválido, el mismo id, un id nuevo con carpeta o plantilla ausente · 2 error de uso o de entorno |
| `ticket.py --activar <id>` | marca como activo el ticket de ese id, en la instancia y, en Claude Code, en esta sesión, que lo recibe al arrancar y tras cada `/compact`; crear un ticket ya lo marca | 0 `ticket activo: <carpeta>` · 1 sin carpeta, con varias o id inválido · 2 error de uso o de entorno |
| `ticket.py --desactivar <id>` | quita la marca de esta sesión y la de la instancia, cada una solo si es de ese ticket | 0 sin sesión: `sin ticket activo` o `ticket activo: <carpeta> (no es el <id>)`; en Claude Code, dos líneas: `marca de la instancia: …` y `ticket de esta sesión: …` · 2 error de uso o de entorno |
| `ticket.py --activo` | dice el ticket activo de esta sesión, o la marca de la instancia si no guardó uno; no escribe nada | 0 `ticket activo: <carpeta>` o `sin ticket activo` · 2 error de uso o de entorno |
| `ticket.py --siguiente [<prefijo>]` | propone el siguiente id consecutivo, con el prefijo de `tickets.prefix` o el que se le pasa; no escribe nada | 0 `siguiente: <id>` · 1 sin prefijo o prefijo inválido · 2 error de uso, sin instancia o config rota |
| `ticket.py --cobertura` | repite los avisos `capas-cobertura` y `hooks-de-repos` del doctor: cuenta por extensión lo versionado en los repos que ninguna capa clasifica, sin los docs; los datos y la configuración (`.json`, `.jsonc`, `.yml`, `.yaml`, `.toml`, `.lock`, `.ini` y los archivos sin extensión) y las extensiones de `sin_capa` son esperados y no avisan; después, los repos con hooks propios en su `.claude/settings.json` o `.claude/settings.local.json`; solo lee, salvo la marca de la sesión en `.claude/estado/` | 0 `aviso capas-cobertura: …` y su `cómo:` (solo las extensiones no esperadas, y la línea `"sin_capa": [...]` para reconocer las que van sin capa a propósito), una vez por sesión, y después `capas-cobertura: …; ya avisado en esta sesión; el cómo lo repite /odd-ws:doctor`, sin el `cómo:`; `capas-cobertura: sin capa y esperados: …` si solo quedan esperados, o `capas-cobertura: todo lo versionado en los repos tiene capa o es doc`; y, si algún repo trae hooks, `aviso hooks-de-repos: …` y su `cómo:` · 2 error de uso, sin instancia o config rota |
