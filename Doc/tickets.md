# Tickets

Esta guía es para el perfil `completo`: una carpeta por tarea, agentes que escriben los cambios grandes y agentes que los revisan. Si tu instancia es `controles`, pasa antes a [`completo`](uso.md#pasar-a-completo). Lo que vale para los dos perfiles está en [Usar odd-ws](uso.md).

Los comandos van como en Claude Code. En Codex, `/odd-ws:abrir` se escribe `$odd-ws:abrir`; en gentle-shell, `/skill:abrir`. En Windows, si usas solo Codex o Pi, escribe `python` donde dice `python3`. Los comandos de `python3` se corren desde la raíz de la instancia, y `<plugin>` es el `plugin_root` de `workspace.local.json`.

| Palabra | Qué es |
|---|---|
| Ticket | La carpeta de una tarea, `tickets/<id>-<slug>/`. Su `CLAUDE.md` guarda el objetivo, los criterios, las decisiones y la bitácora. |
| Writer | Un agente que escribe los cambios grandes de una capa, `writer-<capa>`. |
| Revisor | Un agente que solo lee el cambio antes del commit: uno por capa, `revisor-<capa>`, y `revisor-diseno`, que mira entre capas. |
| Recibo | `recibo.json`: qué se revisó, exactamente. Si el código cambia después, deja de valer. |

## El ciclo de un ticket

1. **Abre** con `/odd-ws:abrir`. Fija el objetivo y el alcance antes del código.
2. **Escribe el Paso 0 en el ticket.** Por cada pieza nueva, qué código parecido ya existe y quién va a usar cada dato.
3. **Escribe el cambio.** Lo chico, en la sesión. Lo grande, con un [writer](#cambios-grandes-los-writers).
4. **Revisa** con `/odd-ws:revisar` y commitea.
5. **Cierra** con `/odd-ws:cerrar`. Lo aprendido sube a reglas y docs.

Repite los pasos 3 y 4 por cada parte del ticket.

## Abrir un ticket

Escribe `/odd-ws:abrir` y pega el pedido, o su enlace si el agente tiene una herramienta para leer tu tracker. Te propone la carpeta y el contenido, y no escribe nada sin tu sí. Con el ticket escrito, lo commitea en la instancia, sin push.

Mira tres cosas antes de decir que sí:

- **Los «X o Y» del pedido.** Quedan como preguntas para quien lo pidió. El agente no elige por él.
- **«Lo que decidí yo».** Es lo que el agente agregó y no estaba en el pedido. Cada punto necesita su propio sí.
- **El worktree o la rama.** En un repo del equipo, te da el comando y lo corres tú. En un repo tuyo, crea el worktree él.

Tres claves de `workspace.config.json` te ahorran pasos:

| Clave | Para qué |
|---|---|
| `"tickets": {"prefix": "T"}` | Sin tracker, propone el siguiente id: `T-1`, `T-2`… |
| `repos.<repo>.own: true` | El repo es tuyo: el agente hace el `fetch` y crea el worktree del ticket. No empuja sin que se lo pidas. |
| `repos.<repo>.local_files: [".env"]` | Te propone enlazar al worktree los archivos que git ignora y el repo necesita para correr. |

**Si es para después,** pide que vaya al backlog. Para retomarlo, cambiarle el nombre o partirlo en dos, vuelve a `/odd-ws:abrir`.

**Si el repo ya tiene historia,** empieza por uno de estos dos tickets, que no cambian código:

- **Siembra,** si ya tiene reglas escritas (un `CLAUDE.md`, una guía de estilo). El agente las lista, tú dices cuáles siguen vigentes y se gradúan al cerrar.
- **Mapa,** si mezcla patrones viejos y nuevos. El agente propone qué ejemplo copiar para cada tipo de pieza, y tú lo confirmas.

### Abrir la sesión de un ticket

Tienes dos formas:

- **Desde la carpeta del ticket,** agregando cada repo o worktree. Es la que conviene con varios tickets a la vez.

  ```text
  cd tickets/T-123-mi-cambio
  claude --add-dir D:/code/mi-repo
  ```

  En VS Code, abre `<ticket>/<id>.code-workspace`, que `/odd-ws:abrir` escribe si hay worktree. Acepta confiar en él: en modo restringido, Claude Code no carga.
- **Desde la raíz de la instancia.** El ticket activo es el último que abriste, y te llega un resumen al arrancar y después de cada `/compact`. Para cambiarlo, dile al agente cuál retomas.

## Cambios grandes: los writers

Un cambio que pasa de un ajuste mínimo va al agente `writer-<capa>`, y los archivos sin capa, a `writer-sin-capa`. Lo lanza el agente principal, después de que apruebas el diseño.

De ti necesita los comandos que prueban el cambio, como las pruebas o el build. Van en `## Verificación` del ticket; si faltan, te los pide una vez.

Un hook le frena al writer los commits y las escrituras directas por la terminal, pero no lo que haga un script, un formateador o un alias de git. Que toque solo los archivos autorizados es parte de su encargo, pero ningún hook lo comprueba. Al terminar corren los chequeos de la capa, y cierra con un bloque `## Resultado`. Lee dos campos:

- **`estado`:** `ok`, `partial` (algo quedó sin hacer o sin verificar) o `blocked` (lo frenó una regla o le faltó algo).
- **`limites`:** lo que sus pruebas no demuestran.

Ese control al terminar lo frena una sola vez. Si vuelve a cerrar mal, pasa: por eso el cambio se revisa después.

### Writers en Codex

Necesitan Codex 0.167 o más. En Windows, además, permiso para escribir en tus repos, en `~/.codex/config.toml` y con rutas absolutas:

```toml
sandbox_mode = "workspace-write"

[windows]
sandbox = "unelevated"

[sandbox_workspace_write]
writable_roots = ["D:/code/mi-repo"]
```

Con `unelevated`, el conteo de líneas del writer sale en 0. Los bloqueos funcionan igual.

### Writers en gentle-shell

Necesitan gentle-shell: Pi solo no tiene subagentes. Un writer arranca si se cumple todo esto:

- **Abriste gentle-shell en la raíz de la instancia,** y esa carpeta es la raíz de su repo git o no está en ninguno.
- **El writer corre ahí.** Se lanza sin `repository_root` ni `workspace_root`, y edita tus repos por su ruta absoluta.
- **Su tarea no empieza con `/`,** porque Pi la tomaría como un comando.

Si odd-ws le bloquea todas las herramientas, falta su archivo en `.pi/agents`: corre el doctor, acepta el arreglo `pi-agentes` y relánzalo. A un revisor, una configuración de gentle-shell (un overlay) puede sumarle herramientas, y el doctor no lo ve.

## Revisar antes del commit

Escribe `/odd-ws:revisar`. Mira el diff, te propone un modo con su costo y espera tu sí:

| Modo | Cuándo sale | Corridas de agentes |
|---|---|---|
| `0` | Solo cambiaron docs o notas | Ninguna, y no pide tu sí |
| `rapido` | Ninguna señal de riesgo | 1 de diseño, más 1 por capa tocada |
| `completo` | Hay una señal de riesgo, un archivo sin capa, o el cambio va a un líder | 3 de diseño, más 1 por capa tocada |

Junto al modo te cita cuánto tardó y costó la última revisión medida. Tú decides:

- **Si el cambio va a un líder.** Si va, el modo es `completo`.
- **Si bajas de `completo` a `rapido`.** Te lo ofrece solo cuando no vio un riesgo real. Anota tu motivo.
- **Si corriges antes de lanzar.** Primero corren tus chequeos, que no cuestan. Si dice «corregir antes de lanzar», arregla eso antes de gastar en agentes.

Al terminar, lee `consolidado.md`, en `tickets/<id>-<slug>/revision/<fecha>-<modo>/`. Eliges qué se corrige, todo en un lote, y un solo sí cubre la corrección y un rechequeo. Si el rechequeo encuentra algo más, solo lo `CRITICAL` se corrige ahí. El resto se anota en `## Seguimientos` del ticket, para que revisar no se vuelva un bucle.

**Commitea y avísale al agente,** antes de cualquier otro commit. El commit del código es tuyo; el agente anota en el recibo cuál fue (lo sella), para que la próxima revisión parta de ahí. Si lo que entra al commit no es lo que se revisó, `guard-comandos` pregunta (en Codex, bloquea). También pasa cuando el recibo anterior quedó sin sellar: corre otra ronda de `/odd-ws:revisar` sobre lo que cambió.

**Un límite:** los secretos que aparezcan en la revisión se tapan antes de guardarla, pero solo los de formato conocido, como los de AWS o GitHub, y las claves privadas. Una contraseña suelta queda a la vista, y los reportes se commitean en la instancia.

## Cerrar un ticket

Escribe `/odd-ws:cerrar`. Te muestra una propuesta con todo lo que va a escribir, y tu sí cubre también el commit de cierre en la instancia, sin push. Mira qué pasa con cada cosa:

- **Lo que vale para todo el proyecto** sube a una regla, a tus docs o al `CLAUDE.md` de la raíz.
- **Lo que es solo de este ticket** se queda en su carpeta.
- **Lo que el ticket quitó,** como un archivo o una dependencia. Te pregunta si puede volver; si no, queda un chequeo que lo frena.
- **El código que parece un error y es a propósito.** Queda anotado: los revisores no lo vuelven a marcar, y el agente pregunta antes de tocarlo.
- **El material de la revisión** (los diffs y los registros de cada agente) se borra, y no queda en el historial de git. Los reportes, el consolidado y el recibo se quedan.

Cerrar no es entregar. Si el código sale después, dile al agente cuando quede entregado: anota la entrega sin repetir el cierre. El worktree lo desarma él solo en un repo tuyo, si está limpio y su rama ya está en `origin`.

**Lo que quedó sin subir** te lo recuerda cada sesión al arrancar, una línea por ticket. Si ya llegó por otro camino, cállalo con `python3 "<plugin>/scripts/entregas.py" --confirmar <id>`.

**Antes de publicar una versión,** corre `python3 "<plugin>/scripts/auditar_ramas.py"`. Hace un `fetch` de cada repo y dice qué rama no llegó a la principal, también la que recibió un commit después de mergeado su PR. Para saber cómo va un PR de GitHub, pregúntale al agente: lo lee una vez con `gh` y no escribe en él.

### Graduar las memorias del proyecto

`/odd-ws:cerrar memorias` vuelve reglas lo que tu agente ya recuerda del proyecto, y sirve en los dos perfiles. No cierra ningún ticket. Lee la memoria de Claude Code, la de la instancia y la de cada repo, y engram si lo usas. En Codex y en Pi, solo engram.

Por cada candidata ves la regla exacta antes de decir que sí. Mira que no quede el nombre de una persona ni nada privado: la regla viaja en el repo de tu instancia, y nadie más lo revisa. El nombre del archivo de la memoria también queda escrito: si no debe salir de tu máquina, renómbralo antes.

Mira las correcciones (`feedback`) y, si se lo pides, las del proyecto (`project`). Las que son sobre ti y las de referencia nunca entran. Lo que no apruebas no vuelve a salir mientras la memoria no cambie; lo de engram sí puede volver. Para que una vuelva, borra su entrada en `~/.odd-ws/memorias/<proyecto>.json`.

## Varios tickets a la vez

Abre una sesión por ticket, desde su carpeta y con su propio worktree. Cada sesión recuerda el suyo, y la revisión del fin del turno mira solo sus carpetas.

- **Usa la raíz para orquestar:** ver cómo va cada uno, abrir y cerrar.
- **Dos o tres a la vez, como mucho.** Con más, las pruebas y los revisores compiten por la máquina, los hooks se pasan de tiempo y llegas antes al límite de uso.
- **Que no toquen los mismos archivos.** Si dos tickets cambian el mismo, van uno después del otro. Lo compartido, como el CHANGELOG, tiene un solo dueño.
- **Contesta por tandas:** todas las preguntas de un ticket juntas, en vez de saltar de ventana con cada mensaje.
- **Nunca corras `claude --worktree` en la raíz.** Crea un worktree de la instancia, no del repo de tu ticket.

Los commits de la instancia llevan solo sus archivos, así que lo que otra sesión tenga stageado no entra en el tuyo.

## Varios writers en paralelo

Al terminar el lote, y antes del commit, busca los archivos que tocó más de uno. Corre esto con la fecha y la hora local en que los lanzaste:

```text
python3 "<plugin>/scripts/writer_stop.py" --solapes --desde 2026-11-28T14:30
```

Sale con 0 si no hay nada que mirar y con 1 si hay algo tuyo por revisar:

- **Un archivo con varios writers.** Ábrelo y comprueba que los dos cambios están.
- **«Sin datos».** Ese writer se cortó o sigue trabajando. Revisa a mano lo que tocó.
- **«Sin comparar».** Un comando escribió con una ruta relativa y no se sabe en qué carpeta. No cambia el código de salida, así que léelo tú.

Lo de otras sesiones sale marcado y no cambia el resultado. Después de `/clear` tu sesión es otra: para ver los writers de antes como tuyos, agrega `--sesion <id de antes>`.

## Medir a los revisores

`/odd-ws:eval-reviewers` compara lo que dice un revisor con la revisión real de un líder, sin que el revisor la vea. Úsala para decidir si un cambio en sus instrucciones lo mejoró.

Te dice cuántas corridas cuesta y espera tu sí. Preparar el caso es trabajo a mano: hay que sacar la revisión del líder del alcance de los agentes y copiar los repos en el commit de antes.

Lo mejor es guardar el caso antes de mostrarle el código al líder: es el modo sombra, que congela las corridas en `revision/<fecha>-sombra/`. Después puntúas. Mientras un ticket tenga un caso sin puntuar, `/odd-ws:cerrar` se detiene.

---

El detalle de cada pieza está en [`Doc/diseno.md`](diseno.md): [abrir](diseno.md#abrir-skillsabrir-t9), [los writers](diseno.md#writers-la-compuerta-de-cierre-writer_stoppy-l25l28-l35), [revisar](diseno.md#revisar-skillsrevisar-t9), [el commit y el recibo](diseno.md#el-commit-y-el-recibo-guard_comandospy-y-recibopy-i1), [cerrar](diseno.md#cerrar-skillscerrar-t9), [las memorias](diseno.md#memorias-memoriaspy-y-cerrar-memorias) y [medir revisores](diseno.md#medir-revisores-rescatarpy-auditar_lecturaspy-puntuarpy-l87).
