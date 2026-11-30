# Graduar a un repo propio (I38)

Estudio del 2026-11-29, para la R28. La idea, del roadmap: «`cerrar` también gradúa a un repo marcado como propio (`own`), atado a la entrega y al chequeo de conocimiento.» Su origen: «`cerrar` solo gradúa a la instancia, y un writer recibió la premisa contraria; la tarea quedó bloqueada. Al cerrar, el agente igual graduó a un doc del repo en una rama sin mergear, y el ticket quedó `graduado` sin que nada lo verificara.» Lo nuevo de G8, en L44 de `odd/tasks/experiencia-de-uso.md`, es esa segunda mitad.

La `0.26.0` trae el parche (S4 de `odd/tasks/cerrar-y-medir.md`): «Un doc de un repo no es un destino», en `cerrar/references/entrega.md`, que la fila «Conocimiento de dominio» del paso 2 del núcleo nombra. Este estudio mira qué haría falta para que un doc de un repo propio sí fuera un destino.

## La pregunta

¿Puede `cerrar` graduar a un doc de un repo propio sin perder lo que hoy hace creíble al `graduado`: un destino que ya existe en la instancia, un solo commit en la raíz de la instancia y `conocimiento.py` revisando lo que se escribió?

## Lo que hay hoy

- **La config.** `knowledge.docs`, `knowledge.index` y `knowledge.claims` pasan por `config_loader._ruta_de_conocimiento`, que rechaza una ruta absoluta, con `\`, con `:` o con un `..`: solo cabe una ruta relativa a la raíz de la instancia. `knowledge.scan` también se resuelve desde esa raíz (`conocimiento.archivos_de_escaneo`). Una clave desconocida dentro de `knowledge` es una config rota («no es una clave conocida»), y una dentro de `repos.<repo>` se ignora sin aviso. El bootstrap no propone `knowledge.docs` por la misma razón (L17 de `odd/tasks/experiencia-de-uso.md`, y «`knowledge.docs` no se propone» en `Doc/diseno.md`).
- **`own` (I10)** solo deja que el agente corra el `fetch` y arme el worktree del ticket (`abrir`), y que lo desarme en el paso 7 de `cerrar`. Sus commits y sus push siguen siendo puntuales («Autoridad de commit» de la plantilla `CLAUDE.md`). No puede ir con `agent_readonly`.
- **Las reglas duras de `cerrar`.** La 2 gradúa solo a lo que ya existe: los docs de `knowledge.docs`, el `CLAUDE.md` raíz y los archivos de `.claude/reglas/`. La 3 dice que los repos del equipo son de solo lectura y que «el único commit es el de la raíz de la instancia (paso 9)».
- **`graduado` es un recibo que mira el agente**: «Candidatos a graduar» tiene que quedar vacía, y ningún script lo chequea (paso 6).
- **`conocimiento.py`** (paso 8) revisa los docs de la instancia: los indexados, sus enlaces, sus cifras y el tope del índice. No lee ningún repo.
- **El guard de los commits** pregunta antes de un `git commit` en un repo con `agent_readonly: true`, o cuando lo que entra no es lo que revisó `/odd-ws:revisar` con un recibo abierto (`Doc/hooks.md`). En un repo propio, un commit fuera de una revisión pasa sin pregunta.

## Lo que cambiaría

Seis piezas, cada una con su costo:

1. **El formato de la config.** Para nombrar un doc de un repo hace falta una forma nueva, y es un contrato que otros consumen (ítem 3 de riesgo alto): la validan `config_loader.conocimiento` y el bootstrap antes de escribir, la usa `conocimiento.py`, y la leen `abrir` en su paso 4 y `cerrar` en su paso 2, para elegir el doc.
   - `knowledge.docs` con prefijo de repo (`<repo>:<ruta>`) afloja `_ruta_de_conocimiento`, que hoy es una guarda, y un plugin viejo la rechaza como config rota.
   - Una clave nueva dentro de `knowledge` también la rechaza un plugin viejo.
   - Una clave por repo (`repos.<repo>.knowledge`) no rompe a un plugin viejo, pero la ignora en silencio: en la máquina de un compañero sin actualizar, el doc del repo queda sin chequeo y nadie lo ve.
2. **Un segundo commit, en la rama del repo propio.** El doc cambia en el repo, así que su commit va en la rama del ticket de ese repo, o en su worktree, aparte del commit de cierre. Hoy `own` no autoriza commits del agente: habría que decidir si el sí de la propuesta del paso 4 lo cubre, como cubre el de la instancia. Además ese commit cambia lo que `revisar` aprobó: con el recibo de la rama todavía abierto, el guard pregunta (en Codex y en Pi sin pantalla, bloquea), y con el recibo sellado el doc entra sin revisión.
3. **`graduado` atado al merge.** Un doc en una rama sin mergear no lo lee nadie desde la rama principal, que es justo el caso de I38. Para que el recibo diga la verdad, o `graduado` espera a que la rama llegue a `origin/HEAD`, lo que ya mira `auditar_ramas.py`, o aparece un valor intermedio, como `graduado (pendiente de merge)`, que «La entrega después del cierre» pasa a `graduado`. Es un valor nuevo del reloj de `Conocimiento`, que hoy es `pendiente`, `graduado` o `descartado` en la plantilla del ticket (`plantillas/ticket.md`), así que también cambia una plantilla que cada instancia ya copió. Ningún script lee ese reloj: lo sigue mirando el agente.
4. **`conocimiento.py` escaneando docs de repos.** Para que el doc del repo tenga el mismo chequeo que uno de la instancia, `conocimiento.py` tendría que leer la carpeta del repo, que sale de `workspace.local.json`, y elegir qué árbol mira: el del usuario, el worktree del ticket o `origin/HEAD`. Cada uno da otro resultado, y en una máquina sin el repo clonado el chequeo no puede correr.
5. **La regla dura 3.** Un repo propio no es del equipo, pero la regla también dice que el único commit es el de la instancia: habría que reescribirla, y con ella «Autoridad de commit» de la plantilla, que dice que en un repo propio los commits siguen siendo puntuales.
6. **El commit único del paso 9.** Es uno solo para que los docs no queden rezagados del ticket que los cambió. Con dos commits en dos repos el cierre deja de ser atómico: uno puede entrar y el otro no, y el paso 9 tendría que decir qué hacer si falla el segundo, después de que el primero ya quedó.

## Las opciones

| Opción | Qué es | A favor | En contra |
|---|---|---|---|
| A. El parche solo (la `0.26.0`) | Un doc de un repo no es destino; lo de dominio va a `knowledge.docs`, y el cambio del repo queda como pendiente de la entrega en la bitácora | Sin formato nuevo ni reglas reescritas; el `graduado` sigue siendo de la instancia | El conocimiento que el equipo lee en el repo se escribe aparte, en la entrega |
| B. El doc del repo en la entrega | `cerrar` propone el texto del doc del repo como pendiente, y «La entrega después del cierre» lo commitea en la rama del ticket, antes de su última ronda de `revisar` | El commit del repo tiene un solo dueño, la entrega, y pasa por `revisar` | Necesita la forma nueva de la config para saber qué doc es; el `graduado` sigue sin mirar el merge |
| C. La graduación completa | Las seis piezas: la forma nueva, el segundo commit, `graduado` atado al merge, `conocimiento.py` sobre los repos, la regla dura 3 y el paso 9 reescritos | Es el pedido original de I38, entero | Toca un contrato (ítem 3), suma un valor al reloj de `Conocimiento` y un chequeo que depende de la máquina |
| D. Un espejo | El doc vive en `knowledge.docs`, y un paso de la entrega lo copia al repo | Sin cambio de config | Dos copias que se separan; el paso 5 ya pide buscar las copias de un dato justamente por eso |

## La recomendación

A en la `0.26.0`, y no abrir C todavía:

- el caso de I38, un writer con la premisa contraria y un `graduado` sin nada que lo verifique, lo cierra el parche: el destino no existe, y el pendiente queda en la bitácora a la vista;
- B es el paso siguiente si un ticket real vuelve a pedir conocimiento escrito en un repo propio: reusa la entrega, que ya comprueba la rama y commitea en la instancia, y no reescribe la regla dura 3;
- C pide decidir antes el formato de la config, que es un contrato: se estudia con ese caso real delante, no en abstracto.

## Lo que decide el autor

1. ¿Alcanza el parche, o hay un caso real que pida B ya?
2. Si va B, ¿el sí de la propuesta del paso 4 cubre el commit en el repo propio, o se pide aparte en la entrega?
3. ¿`graduado` espera al merge, o basta con que la entrega esté hecha?
4. ¿La forma de la config es una clave por repo (`repos.<repo>.knowledge`), que un plugin viejo ignora, o `knowledge.docs` con prefijo de repo, que un plugin viejo rechaza?
