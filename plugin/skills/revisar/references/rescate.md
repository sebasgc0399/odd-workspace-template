# El rescate: qué escribe y qué se mide

Detalle de la tabla de corridas de la sección 4 y de la sección 6 del `SKILL.md` de `/odd-ws:revisar`. `<S>` es la carpeta `scripts` del plugin, como en el `SKILL.md`.

## La tabla de corridas

La tabla va en `corridas/tabla.json` de la ronda y no solo en la conversación, porque una compactación se la lleva: en un ticket grande, el agente la guardó en la memoria «por si se compacta» y después parseó su propio transcript para recuperar lo que necesitaba. La escribes tú al lanzar las corridas, antes de esperarlas, con todas las del costo anunciado:

```json
{"corridas": [
 {"nombre": "revisor-diseno-r1", "agentId": "<agentId>"},
 {"nombre": "revisor-capa-a-r1", "agentId": "<agentId>"}
]}
```

- `nombre` es el de la corrida, `<revisor>-r<i>`: el de `--corrida` y el de los archivos que deja el rescate.
- La clave del id es la del host: `agentId` en Claude Code, `task_id` en Pi y, en Codex, `task_name`, el que le diste a `spawn_agent`, más `thread_id` (`references/hosts.md`): `{"nombre": "revisor-diseno-r1", "task_name": "t1_a_revisor_diseno_r1_ronda1", "thread_id": null}`. Un id que todavía no tienes va en `null`: el de un lanzamiento que el host rechazó por su límite de concurrencia, hasta que lo relanzas, y en Codex el `thread_id`, hasta que lo encuentras.
- Reescríbela cuando cambie un id: al relanzar una corrida, rechazada o cortada, con el mismo nombre, y al encontrar un `thread_id`. No lleva nada más: ni la carpeta de la sesión, que se encuentra con el id, ni el prompt.
- La lee cada paso que necesita las corridas: la espera (cuáles faltan), el rescate y su costo (cada `--corrida <nombre>=<id>`) y la consolidación (qué corridas son de diseño y sobre cuántas va la frecuencia). Después de una compactación, las corridas salen de este archivo, nunca de la memoria ni del transcript.
- No es material de medición: la poda de `/odd-ws:cerrar` la deja y `podar_revision.py --quedan` la lista, así que entra al commit del sello.

## Lo que escribe

- `--sesion` es la carpeta `subagents` de esta sesión, bajo `~/.claude/projects/<proyecto>/<sesión>/`. También acepta la carpeta de la sesión que la contiene. Si no la encuentras, búscala con Glob: `~/.claude/projects/*/*/subagents/agent-<agentId>.jsonl`.
- Por cada corrida escribe `<nombre>.md` (el reporte), `.prompt.txt`, `.lecturas.json`, con el costo de la corrida en `costo`, y, si hubo comandos, `.comandos.json` (en Codex, los que el rescate no sabe interpretar). Si la devolución es una línea `VEREDICTO:` (I35), el reporte es el texto que el revisor escribió justo antes de devolverla, y en Pi, el texto del hilo después de su última herramienta. Si no, el reporte sale del `SubagentHandback` o, si no hubo, del último texto. En Codex no escribe `.prompt.txt` y el reporte es el mensaje final sin la línea del veredicto (`references/hosts.md`).
- Cuenta como veredicto una devolución de una sola línea que empieza con `VEREDICTO:`, `Veredicto final:` o `Verdict:`, aunque traiga un emoji o una marca delante, o que trae las cuentas `<n> critical, <n> warning, <n> suggestion` en cualquier lugar, sin importar las mayúsculas. Una devolución de varias líneas sigue siendo el reporte, salvo una: el encabezado del veredicto solo en una línea y las cuentas solas en la siguiente (`VEREDICTO:` y debajo `0 critical, 1 warning, 0 suggestion`), que también cuenta como veredicto.
- Antes de escribirlos, tapa los secretos de esos cuatro archivos (I86): cada token o clave con un formato concreto queda como un marcador con su tipo, como `<GITHUB_TOKEN>`, y los JSON siguen siendo válidos. Si tapó alguno, la línea `ok` lo dice. Los diffs de `entrada/` y `consolidado.md` se tapan después, en el paso 8.
- Con `--costo` escribe también `corridas/costo.json`: el modo, los motivos de `entrada/triaje.json`, cada corrida con su costo (también la cortada, que se pagó igual), las líneas de los diffs de `entrada/` (los `entrada/*.diff`, sin el diff de la unidad que un rechequeo deja en `entrada/unidad/`), el costo de esta sesión desde el último `triaje.py` antes de lanzar las corridas (`orquestador`, leído de `<sesión>.jsonl`, junto a la carpeta de la sesión, en Claude Code; del rollout de `CODEX_THREAD_ID` en Codex y del JSONL de `PI_SESSION_FILE` en Pi) y si las corridas corrieron en serie (`en_serie`). Es lo que lee `--ultimo-costo` en el anuncio (paso 2). Un rescate posterior en la misma carpeta, por ejemplo el de una corrida relanzada, suma sus corridas sin pisar las anteriores. Si falta `triaje.json` o los diffs, lo avisa y deja ese campo en `null`; si no encuentra el tramo de esta sesión, deja `orquestador` en `null`, también con aviso, y no es una falla del rescate. Si `costo.json` ya tenía un `orquestador` medido, por ejemplo cuando relanzas una corrida desde otra sesión, se queda con ese y el aviso lo dice; una medición nueva lo reemplaza. `--costo` va solo con el `--destino` de una revisión (`<ticket>/revision/<fecha>-<modo>[-<n>]/corridas`); con otro sale con 2 sin escribir nada.
- `triaje.json` es el triaje del paso 2 con `--json`, con los mismos argumentos. De ahí saca el rescate los motivos del modo para el costo de la revisión.
- Sale con 0 si todas están bien, con 1 si alguna corrida no dejó reporte (`FAIL … sin SubagentHandback`, `FAIL … devolvio solo el veredicto` o `no existe agent-…`) y con 2 por error de uso.
- Un lanzamiento que el host rechazó por su límite de concurrencia no es una corrida cortada: se relanzó por tandas (paso 4) y se rescata con las demás.

## Lo que se mide

- **El último costo medido** se anuncia, salvo en modo `0`, porque las corridas no dicen cuánto cuesta cada una. `python3 "<S>/rescatar.py" --ultimo-costo "<ticket>"` imprime una línea que se cita tal cual: es el `costo.json` más nuevo del ticket o, si el ticket no tiene, el de la instancia (las carpetas `-sombra`, de una versión anterior a la 0.75.0, no cuentan). Empieza por los minutos que tardaron los revisores: las corridas en serie se suman, las que corrieron a la vez cuentan una sola vez, y una espera de 10 minutos o más dentro de una corrida, como la de un límite de uso, no cuenta y la línea la nombra. El orquestador no entra, porque su tramo puede incluir esperas al usuario, como la respuesta a si se relanza una corrida cortada. Los tokens por corrida quedan detrás, como detalle. Si alguna corrida no guardó su inicio y su fin, dice `minutos sin medir` en vez de inventarlos. Es una referencia, no una estimación: no la multipliques ni la ajustes a este diff. Si sale con 1, no hay ningún costo medido: anuncia solo las corridas. Cada corrida cuesta lo que una corrida de revisor sobre este diff.
- **El rendimiento** de la primera línea de `consolidado.md` es lo que mide qué rinde cada corrida: con esos datos se decide si un `completo` puede bajar a 2 corridas de diseño. En `completo`, la segunda línea desglosa su destino por acuerdo y severidad, y es la alarma de esa decisión (`references/recibo.md`).
