# La fila de la matriz: el comando que la agrega, sus columnas, la evidencia, la regla sembrada, los dos chequeos, el retiro, el chequeo que bloquea, los guards y las disputas

Detalle del paso 5 del `SKILL.md` de `/odd-ws:cerrar`, que también usa M4 del modo memorias. `<S>` es la carpeta `scripts` del plugin, como en el `SKILL.md`, y los pasos que se citan son los del `SKILL.md`.

## El comando que la agrega

```bash
python3 "<S>/graduar.py" --capa <capa> --destino <destino> --origen <origen> --resumen '<la regla>' --motivo '<por qué>' --evidencia '<su fuente>'
```

Pone el id siguiente de la capa, agrega la fila, la regla en su destino y su evidencia, comprueba la matriz y, con un `chequeo`, lo prueba contra su error y calibra la capa. Las demás opciones están en `--help`.

- **En la propuesta del paso 4,** sin `--aplicar`: no escribe nada y dice el id, la regla, su porqué y lo que da. Muéstralo, y de cada `chequeo` di si bloquea o solo avisa. Lo que recomiendas va ya ensayado: una versión que no ensayaste no se aplica con ese sí. Varias filas de una misma capa salen todas con el mismo id, porque ninguna está escrita: al aplicarlas se numeran en orden, así que dilo.
- **Con el sí,** lo mismo con el `--aplicar` de la última línea de su ensayo y `--sin-commit`, una fila por vez. La clave no depende del id: las de la propuesta sirven todas, sin repetir el ensayo. Si cambió la regla o el código viejo que se acepta, no escribe: repítelo y muéstralo. El commit es el de cierre (paso 9), con los archivos que nombra cada corrida: los de `.claude/registro/` también.
- **La regla de un `chequeo`** sale de `--busca '<regex>' --mensaje '<cómo se corrige>' --ruta <archivo> --error '<la línea que estaba mal>'`, o de `--incidente <ubicación>` en vez del error, sin escribir código, como en `/odd-ws:graduar`. Esa línea es la que se corrigió, o un ejemplo con su forma, nunca una que siga en el código: con esa, la regla solo avisa. Si hay que mirar varias líneas u otro archivo, `--regla -` y un heredoc, o `--regla <archivo>`: una clase con `id = ID`, su `sembrado` y `verificar(self, ctx)`, como la de `quitado.md`. Entra al final del módulo, y lo que ya estaba no cambia. Una `pasiva` es su `--resumen`. Un `guard`, `--nombre`, `--busca` o los dos, con su `--mensaje`, o un objeto JSON (abajo).
- **Con `skill` o `criterios`** no hay `--regla`: después de aplicar, la escribes tú en el archivo que nombra el comando, con ese id una sola vez, en una línea o un párrafo que además lleve la severidad y los números de la fila, y corres los dos chequeos.
- **Si sale con 1,** dice qué corregir en la fila, la regla o la evidencia, y no escribió nada.

## Las columnas

Son `id, origen, tipo, destino, severidad, numeros, resumen, motivo`:

- `origen` (`--origen`): fijado a un commit que ya existe, `<ruta>@<hash>:<ini>-<fin>` (el rango es de líneas, base 1), normalmente la decisión del ticket o su bitácora (la de una tarea cerrada está en `bitacora/<ID>.md`, y esa es la `<ruta>`). **Si la fuente todavía no está commiteada, hay que commitearla antes** (con el sí del usuario): compruébalo con `git status --short -- <ruta>`, que tiene que salir vacío, y saca el hash con `git log -1 --format=%h -- <ruta>`. Una memoria va como `memoria:<slug>`, sin hash. Sin `--origen`, es el incidente del sembrado o, si el error nunca llegó a un commit, `sesion:<AAAA-MM-DD>`: son los que usa `/odd-ws:graduar`.
- `tipo` (`--tipo`): qué clase de conocimiento es la regla, uno de `CE` (convención de escritura), `CC` (convención con caso), `PR` (procedimiento de revisión), `CR` (contexto de repos), `MT` (matiz transversal) o `META` (los metadatos del agente, como su frontmatter). Propón el que corresponda y confírmalo con el usuario; si dudas, mira el de una fila vecina con el mismo destino.
- `destino` (`--destino`): **uno solo**. `chequeo` es `.claude/reglas/verificar_<capa>.py`; `pasiva` es el bloque `no-negociables` de `.claude/skills/capa-<capa>/SKILL.md`; `skill` es ese mismo archivo, fuera del bloque; `criterios` es `.claude/skills/criterios/SKILL.md` (o su `references/`); `evidencia` es `.claude/reglas/evidencia.md`; `guard` es `.claude/reglas/guards.json`; `descarte` no está en ninguno. Una fila vieja puede decir `reviewer-PR`, que es `.claude/agents/revisor-<capa>.md`: sigue valiendo, pero las nuevas van a `skill`, porque a ese archivo solo lo lee el revisor y quien escribe incumple la regla sin saberlo.
- `severidad`: `CRITICAL`, `WARNING`, `SUGGESTION` o vacía. En un `chequeo`, `WARNING` también bloquea: solo avisa `SUGGESTION`. En una `pasiva` va vacía, o su texto tiene que llevar esa palabra. `numeros`: cifras que la regla tiene que citar, separadas por `;`, o vacío. `resumen` y `motivo`: texto, no pueden quedar vacíos. El `motivo` de una regla retirada empieza con `reemplazada por <ID>` (abajo, «Retirar una regla»).
- **Por qué no es chequeo.** Una fila nueva con un destino que no es `chequeo`, `guard` ni `descarte` empieza su `motivo` con la razón, una de cinco: `(a)` no es determinista; `(b)` lo sería, pero sin un AST es caro; `(c)` lo sería, pero el legado no la deja calibrar, porque tiene casos que no cumplen (dilo con el número, por ejemplo «19 archivos no cumplen»); `(d)` podría ser chequeo y queda pendiente; `(e)` es conocimiento para escribir, como un molde o un catálogo. Por ejemplo, `(e) molde del caso de uso`. Las filas `(d)` son los candidatos a chequeo. Las filas viejas sin la marca no se tocan.
- **Antes de `(a)`, una señal que la haga medible.** Antes de dejar una regla en `(a)`, busca en el repo algo que diga dónde vale: una carpeta (`vistas/`), un prefijo del nombre (`v_`) o un patrón del contenido (`^CREATE\s+VIEW`). Traduce su premisa al patrón que la regla comprobaría y cuenta cada señal candidata con `python3 "<S>/senales.py" <capa> <corpus> --carpeta <ruta> --exige "<patrón>"`, nunca a ojo: `<corpus>` es la carpeta que se calibra (la del repo de la capa), y el script ve el mismo corpus que la calibración. En lugar de `--carpeta` van `--prefijo <prefijo>` o `--patron "<patrón>"`, y si la regla prohíbe algo, `--prohibe "<patrón>"` en lugar de `--exige`. Te da cuántos archivos de la capa caen en el alcance de la señal, cuántos cumplen la premisa y cuántos no (con uno de ejemplo), y un caso positivo: un archivo donde el patrón aparece, que prueba que el conteo sabe decir que sí. Prefiere la señal más estrecha, una carpeta antes que todo el repo. Por ejemplo, para «las vistas de reporte nunca muestran inactivos», `--carpeta vistas --exige "activo\s*=\s*1"`.
  - **La pregunta.** Las candidatas de todas las filas del cierre van en la propuesta del paso 4 en **una sola lista numerada**, cada una con su conteo y su caso positivo, y se pregunta una sola vez, como con lo quitado: «números, o "ninguno"». Un `chequeo` que ya atrapa su error no la lleva: su sí es el de la propuesta. Pregunta por la convención hacia adelante, no por el estado de hoy: «SQL-01: ¿toda vista nueva de `vistas/` es de reporte? Hoy cumplen 2 de 2 (caso positivo: `vistas/v_ventas.sql`)». Con pocos archivos, dilo: 2 archivos no prueban una convención, la confirma el usuario.
  - **Con el sí,** la fila va a `chequeo`, sin marca de `(a)` a `(e)`: su `resumen` dice el alcance («Toda vista nueva de `vistas/`…»), la regla mira la ruta con `(^|/)vistas/`, su mensaje nombra la convención que asume («SQL-01 asume que toda vista de `vistas/` es de reporte») y su `sembrado` lleva una ruta dentro del alcance.
  - **Una señal que es solo un indicio** mide el archivo y no lo que dice la regla, como «el archivo abre una transacción» por «la escritura va dentro de la transacción». Su `sembrado` es una lista con un segundo caso, el que la evade; si el comando dice que no lo atrapa, la regla no se gradúa por esa señal y queda `pasiva`.
  - **Con 0 archivos en su alcance** (el script sale con 1 y lo dice), el corpus no prueba nada: dilo en la propuesta y no la propongas como chequeo por ese conteo. Sin caso positivo, también sale con 1: el patrón de la premisa no aparece en ningún archivo, así que corrígelo y vuelve a contar.
  - **Sin señal, o con «ninguno»,** la fila queda en `(a)` y su `motivo` dice lo que se buscó, para no volver a preguntarlo en el cierre siguiente: «(a) un archivo no dice si una vista es de reporte; señal buscada: `vistas/`, 2 de 2, no aceptada».
- Una regla transversal lleva una fila por cada capa a la que aplica, y se deja escrito por qué no a las otras.

## La evidencia

Una regla sin evidencia no entra a la matriz: `--evidencia` es su fuente, y el comando la anota en `.claude/reglas/evidencia.md` como `<ID>: <evidencia>`. Una medición es una fila con `destino` `evidencia`, y su texto es ese, con las cifras de `--numeros`. Un `descarte` no lleva: su ID no aparece en ningún destino.

## Una regla sembrada

La que viene de un ticket de siembra, con la receta de `/odd-ws:abrir` (desde la carpeta de este archivo, `../../abrir/references/siembra.md`). No es el `sembrado` de un chequeo, más abajo.

- **Su `origen`** es la línea de la bitácora del ticket que la anotó, `tickets/<id>-<slug>/CLAUDE.md@<hash>:<n>-<n>`, y no el archivo del repo: la ruta no admite `<repo>:`, y sin el repo se lee como un archivo de la instancia.
- **Su evidencia** es la línea donde estaba escrita, con la ubicación que trae la bitácora: pasa `--evidencia` con «sembrada de `<repo>:<ruta>@<hash>:<ini>-<fin>`», y queda `<ID>: sembrada de …`, la marca que cuenta `reglas.py --medir`.
- **La propuesta del paso 4** suma, por cada repo sembrado, cómo dejar su `CLAUDE.md`, como dice «Al cerrar» de esa receta: va a la bitácora como un pendiente de la entrega, nada se escribe en el repo sin el sí, y en uno sin `"own": true` lo aplica el usuario.

## Los dos chequeos

El comando los corre solo. Córrelos tú después de escribir la regla de una `skill` o un `criterios`, y después de editar una fila a mano, por ejemplo para retirarla:

```bash
python3 "<S>/matriz.py" --destinos --capa <capa>
python3 "<S>/matriz.py" --severidad --capa <capa>
```

Salen con 0 si todo cuadra, con 1 si hay `FALLA` o `ESQUEMA` (muestra el mensaje y corrige la fila o la regla) y con 2 por un error de entorno (por ejemplo, una capa sin `rule_prefix`). `--destinos` busca un `chequeo` en las `REGLAS` que carga su módulo, no en su texto. Si falta el archivo de un `chequeo`, una `pasiva` o un `guard`, es una `FALLA`, porque esa regla no corre; el de otro destino queda `PENDIENTE`: no es una falla, pero tampoco una regla escrita. El pre-commit de la instancia comprueba lo mismo y frena si el commit trae una fila sin su regla, deja sin correr una que corría o pierde una sin retirarla: el commit va después de escribirla.

## Retirar una regla

Una regla vieja no se borra ni se reescribe: se retira, y solo con el sí del usuario. Un script puede señalarla, pero nunca la retira.

- **Si lo que está mal es el código,** no la retires: `--corrige <ID>` cambia el código y deja la fila (abajo, «Un bloqueo que estuvo mal»).
- **Una fila se edita en su lugar solo por una errata o para retirarla.** El sentido de `resumen` nunca cambia en su lugar, salvo el que `--corrige` pone al día con el mensaje del chequeo: si la convención cambia, la nueva entra como otra fila, con el comando de arriba, y la vieja se retira.
- **Un chequeo que puso `graduar.py` y una pasiva de una línea** se retiran con `python3 "<S>/graduar.py" --retira <ID> --motivo 'reemplazada por <ID>'`: hace lo de abajo, se ensaya y se aplica como cualquier fila. Lo demás, a mano.
- **Retirar es editar solo esa línea:** `destino` pasa a `descarte` y `motivo` empieza con `reemplazada por <ID>`, el ID de la fila que la reemplaza, de la misma matriz y la misma capa. Después del ID va el commit de la instancia donde la regla todavía está viva (`git log -1 --format=%h`, antes de retirarla): su evidencia sale de `evidencia.md`, y el porqué se recupera de ese commit con git. Por ejemplo, `reemplazada por EJ-09, viva en 3f2a1bc`; si el `motivo` lleva comas, va entre comillas dobles.
- **Su ID sale de todos los destinos**, como el de cualquier `descarte`, también del texto de la regla que la reemplaza: si la regla nueva dice «reemplaza a EJ-03», `--destinos` da `FALLA EJ-03: descarte aparece en …`. El enlace vive solo en la matriz.
- **Una regla transversal** tiene una fila por capa: se retiran todas, cada una con el reemplazo de su capa.
- **Si el equipo vuelve a una forma retirada,** el ID viejo no se reactiva: nace otra fila, que puede citar a la vieja en su `motivo`, y la intermedia se retira con `reemplazada por <el ID nuevo>`.

`matriz.py --destinos` valida el enlace: el ID existe en la matriz y es de la misma capa, y si es otro `descarte`, tiene a su vez su `reemplazada por`, sin que la cadena vuelva sobre sí misma. Cada problema es una `FALLA`, como un descarte que aparece en un destino, y también lo es un `motivo` que empieza con `reemplazada por` en una fila que no es `descarte`: es un retiro a medias. La marca cuenta solo al comienzo del `motivo`; en otro lugar es texto libre. Lo mismo vale para el porqué de lo que no es chequeo: un `motivo` que empieza con `(a)` a `(e)` en una fila `chequeo` es una `FALLA`.

## Un chequeo que tiene que bloquear

- **Su `sembrado`** es el defecto que la regla tiene que atrapar, y sin él no entra: `{"ruta": "<ruta relativa, con />", "texto": "<el defecto>"}`, un texto solo si la regla no mira la ruta ni la extensión, o una lista, y tiene que atraparlos todos. Si el defecto está en un commit, es mejor la ubicación de esas líneas, `{"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"}`, que da `python3 "<S>/reglas.py" --incidente <repo>` desde el diff de la corrección (con `--commit <commit>` si ya está commiteada): la regla tiene que atrapar el incidente real y no un texto escrito para ella.
- **Si solo avisa,** el comando dice por qué y qué corregir; dilo tú también y, si queda así, anótalo como pendiente.
- **Su legado** es el código que ya está commiteado y tiene el mismo error. El ensayo lo lista con su archivo y su línea, y el sí a la fila lo cubre: desde ahí no bloquea ni se informa, y uno más igual en el mismo archivo, o el mismo fragmento en otro, bloquea. Lo que está sin commitear, y el error que se acaba de corregir, no se aceptan: corrígelos. Con 10 lugares o más, el ensayo pide elegir entre acotar la regla y aceptarlos: elige el usuario.
- **Las otras reglas de la capa** se recalibran con cada chequeo nuevo, sobre el repo y la carpeta de la última calibración. Si una deja de bloquear, también una de un paquete, el comando la nombra: muéstralo, sin cambiar nada por tu cuenta. Una regla que repite un nombre del módulo no entra, porque cambiaría a las otras.
- **Para aceptar legado de una regla que ya estaba,** o recalibrar sin graduar nada: `python3 "<S>/reglas.py" --calibrar <capa> <carpeta> --guardar --legado <ID>=<grupo>`. Sin `--legado`, da los grupos debajo de cada regla. Las reglas de un paquete no tienen legado.

## Un guard de lo que entra a un repo

Para una corrección sobre lo que no debe entrar a un repo de código, por su nombre o por su contenido: el `google-services.json` del proyecto, un JSON con la cuenta de Firebase Admin. No es una regla de capa, porque no mira cómo está escrito un archivo sino si entra, y no sirve para un patrón de comando.

- **Qué hace.** Antes de un `git add`, un `git stage` o un `git commit` en un repo de `workspace.config.json`, `guard_comandos` mira lo que entraría y, si algo cae en un guard, **pregunta**, con su ID y su `mensaje`. Nunca bloquea ni relaja un guard del plugin. En Codex, y en Pi sin pantalla, la pregunta sale como un bloqueo.
- **Su capa** es la del archivo del incidente o, si no es de ninguna (un `.json`, por ejemplo), una del mismo repo.
- **Su `--regla`** es un objeto JSON sin `id`, que el comando agrega al final de `.claude/reglas/guards.json` (lo crea con el primero):

```json
{"repos": ["app"], "nombre": "\\.json$", "contenido": "firebase-adminsdk", "mensaje": "la cuenta de Firebase Admin no entra al repo", "sembrado": {"ruta": "app/cuenta.json", "texto": "firebase-adminsdk-x1"}}
```

- `nombre`: una expresión regular de Python que se busca en la ruta del archivo, relativa al repo y con `/`. Distingue mayúsculas; para no distinguirlas, empieza con `(?i)`.
- `contenido`: una expresión regular que se busca en el texto del archivo, en sus primeros 5 MiB: el del índice si ya está stageado, y si no, el del disco.
- Lleva `nombre`, `contenido` o los dos. Con los dos, tienen que coincidir ambos.
- `repos`: opcional, las claves de `workspace.config.json` donde vale. Sin él, vale en todos los repos de código.
- `mensaje`: una frase corta, sin punto final, que dice qué no entra. Si la fila lleva severidad o números, van aquí: es el segmento que mira `matriz.py --severidad`.
- `sembrado`: el archivo que no debía entrar, con su `texto` si el guard mira el contenido. El comando prueba el guard con él y no lo guarda; nunca pongas ahí un secreto de verdad.

Un `guards.json` roto es una `FALLA` de los dos chequeos y no apaga nada en el hook: los chequeos del plugin siguen, y cada `add` o `commit` que mete algo en un repo de código pregunta con el motivo, porque no se revisó contra tus guards; la falla la muestra el doctor.

## Un bloqueo que estuvo mal: la disputa

Si el ticket anota que una regla bloqueó algo correcto, propón en el paso 4 su corrección: el ensayo de `python3 "<S>/graduar.py" --corrige <ID>` con lo que cambia, que al aplicarlo también borra su disputa. `--corrige <ID>` solo muestra cómo es hoy. Si no se corrige en este cierre, propón su disputa: el archivo `.claude/registro/disputas/<ID>.md` de la instancia, con quién la abre, qué bloqueo (archivo y línea) y por qué. Mientras exista, la regla solo avisa. Se escribe con el sí, como todo: ningún script abre una disputa solo. Una regla de un paquete se arregla en el repo del paquete, no aquí: su disputa queda abierta hasta que `actualizar` traiga el arreglo. El formato está en «Las disputas» de `Doc/capas-y-reglas.md`, en el repo del plugin.
