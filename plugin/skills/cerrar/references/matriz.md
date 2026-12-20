# La fila de la matriz: sus columnas, el script, la evidencia, la regla sembrada, los dos chequeos, el retiro, el sembrado, los guards y las disputas

Detalle del paso 5 del `SKILL.md` de `/odd-ws:cerrar`, que también usan M4 del modo memorias y `/odd-ws:graduar`. `<S>` es la carpeta `scripts` del plugin, como en el `SKILL.md`, y los pasos que se citan son los del `SKILL.md`.

## Las columnas

Las columnas, en este orden, son `id, origen, tipo, destino, severidad, numeros, resumen, motivo`:

- `id`: el siguiente libre de la capa, `<rule_prefix>-NN` (por ejemplo `EJ-01`, `EJ-02`). El script de abajo lo calcula con la matriz y con los ids que ya usa `.claude/reglas/verificar_<capa>.py`, porque una instancia puede traer reglas propias sin fila en la matriz.
- `origen`: fijado a un commit que ya existe, `<ruta>@<hash>:<ini>-<fin>` (el rango es de líneas, base 1), normalmente la decisión del ticket o su bitácora (la de una tarea cerrada está en `bitacora/<ID>.md`, y esa es la `<ruta>`). **Si la fuente todavía no está commiteada, hay que commitearla antes** (con el sí del usuario): compruébalo con `git status --short -- <ruta>`, que tiene que salir vacío, y saca el hash con `git log -1 --format=%h -- <ruta>`. Una memoria va como `memoria:<slug>` y no lleva hash. Con `/odd-ws:graduar`, el `origen` es el incidente: la ubicación que da `reglas.py --incidente`, sin el `<repo>:` del principio.
- `tipo`: qué clase de conocimiento es la regla, uno de `CE` (convención de escritura), `CC` (convención con caso), `PR` (procedimiento de revisión), `CR` (contexto de repos), `MT` (matiz transversal) o `META` (los metadatos del agente, como su frontmatter). Propón el que corresponda y confírmalo con el usuario; si dudas, mira el de una fila vecina de la matriz con el mismo destino.
- `destino`: **uno solo**: `chequeo`, `pasiva`, `skill`, `reviewer-PR`, `criterios`, `evidencia`, `guard` o `descarte`. Son archivos de la instancia: `chequeo` es `.claude/reglas/verificar_<capa>.py`; `pasiva` es el bloque `no-negociables` de `.claude/skills/capa-<capa>/SKILL.md`; `skill` es ese mismo archivo, fuera del bloque; `reviewer-PR` es `.claude/agents/revisor-<capa>.md`; `criterios` es `.claude/skills/criterios/SKILL.md` (o su `references/`); `evidencia` es `.claude/reglas/evidencia.md`; `guard` es `.claude/reglas/guards.json` (abajo, «Un guard de lo que entra a un repo»).
- `severidad`: `CRITICAL`, `WARNING`, `SUGGESTION` o vacía. `numeros`: cifras que la regla tiene que citar, separadas por `;`, o vacío. `resumen` y `motivo`: texto, no pueden quedar vacíos. El `motivo` de una regla retirada empieza con `reemplazada por <ID>` (abajo, «Retirar una regla»).
- **Por qué no es chequeo.** Una fila nueva con un destino que no es `chequeo`, `guard` ni `descarte` empieza su `motivo` con la razón, una de cinco: `(a)` no es determinista; `(b)` lo sería, pero sin un AST es caro; `(c)` lo sería, pero el legado no la deja calibrar, porque tiene casos que no cumplen (dilo con el número, por ejemplo «19 archivos no cumplen»); `(d)` podría ser chequeo y queda pendiente; `(e)` es conocimiento para escribir, como un molde o un catálogo. Por ejemplo, `(e) molde del caso de uso`. Las filas `(d)` son los candidatos a chequeo. Las filas viejas sin la marca no se tocan.
- **Antes de `(a)`, una señal que la haga medible.** Antes de dejar una regla en `(a)`, busca en el repo algo que diga dónde vale: una carpeta (`vistas/`), un prefijo del nombre (`v_`) o un patrón del contenido (`^CREATE\s+VIEW`). Traduce su premisa al patrón que la regla comprobaría y cuenta cada señal candidata con `python3 "<S>/senales.py" <capa> <corpus> --carpeta <ruta> --exige "<patrón>"`, nunca a ojo: `<corpus>` es la carpeta que calibrarías con `reglas.py --calibrar`, y el script ve el mismo corpus que la calibración. En lugar de `--carpeta` van `--prefijo <prefijo>` o `--patron "<patrón>"`, y si la regla prohíbe algo, `--prohibe "<patrón>"` en lugar de `--exige`. Te da cuántos archivos de la capa caen en el alcance de la señal, cuántos cumplen la premisa y cuántos no (con uno de ejemplo), y un caso positivo: un archivo donde el patrón aparece, que prueba que el conteo sabe decir que sí. Prefiere la señal más estrecha, una carpeta antes que todo el repo. Por ejemplo, para «las vistas de reporte nunca muestran inactivos», `--carpeta vistas --exige "activo\s*=\s*1"`.
  - **La pregunta.** Las candidatas de todas las filas del cierre van en la propuesta del paso 4 en **una sola lista numerada**, cada una con su conteo y su caso positivo, y se pregunta una sola vez, como con lo quitado: «números, o "ninguno"». Pregunta por la convención hacia adelante, no por el estado de hoy: «SQL-01: ¿toda vista nueva de `vistas/` es de reporte? Hoy cumplen 2 de 2 (caso positivo: `vistas/v_ventas.sql`)». Con pocos archivos, dilo: 2 archivos no prueban una convención, la confirma el usuario.
  - **Con el sí,** la fila va a `chequeo`, sin marca de `(a)` a `(e)`: su `resumen` dice el alcance («Toda vista nueva de `vistas/`…»), la regla mira la ruta con `(^|/)vistas/` y su mensaje nombra la convención que asume («SQL-01 asume que toda vista de `vistas/` es de reporte»). Lleva su `sembrado` con una ruta dentro del alcance y se calibra como cualquier chequeo (abajo, «Un chequeo que tiene que bloquear»).
  - **Una señal que es solo un indicio** mide el archivo y no lo que dice la regla, como «el archivo abre una transacción» por «la escritura va dentro de la transacción». Su `sembrado` es una lista con un segundo caso, el que la evade; si la calibración dice que no lo atrapa, la regla no se gradúa por esa señal y queda `pasiva`.
  - **Con 0 archivos en su alcance** (el script sale con 1 y lo dice), el corpus no prueba nada: dilo en la propuesta y no la propongas como chequeo por ese conteo. Sin caso positivo, también sale con 1: el patrón de la premisa no aparece en ningún archivo, así que corrígelo y vuelve a contar.
  - **Sin señal, o con «ninguno»,** la fila queda en `(a)` y su `motivo` dice lo que se buscó, para no volver a preguntarlo en el cierre siguiente: «(a) un archivo no dice si una vista es de reporte; señal buscada: `vistas/`, 2 de 2, no aceptada».
- Una regla transversal lleva una fila por cada capa a la que aplica, y se deja escrito por qué no a las otras.

## El script que la agrega

Se agrega **al final**, con el módulo `csv` de Python (para que el resto del archivo quede byte a byte), con LF y sin BOM. Guarda este script con la herramienta Write en un archivo fuera de la instancia, completa los campos y córrelo desde la raíz de la instancia:

```python
import csv, re

RUTA = ".claude/reglas/matriz.csv"
REGLAS = ".claude/reglas/verificar_<capa>.py"
PREFIJO = "<rule_prefix>"
FILA = ["", "<ruta>@<hash>:<ini>-<fin>", "<tipo>", "<destino>", "<severidad>", "<numeros>", "<resumen>", "<motivo>"]

ID = re.escape(PREFIJO) + r"-([0-9]{2,})"
ultimo = 0
with open(RUTA, encoding="utf-8", newline="") as f:
    for reg in csv.reader(f):
        m = re.fullmatch(ID, reg[0]) if reg else None
        if m:
            ultimo = max(ultimo, int(m.group(1)))
try:
    with open(REGLAS, encoding="utf-8", errors="replace") as f:
        for m in re.finditer(r"\b" + ID + r"\b", f.read()):
            ultimo = max(ultimo, int(m.group(1)))
except FileNotFoundError:
    pass
FILA[0] = "%s-%02d" % (PREFIJO, ultimo + 1)
with open(RUTA, "a", encoding="utf-8", newline="") as f:
    csv.writer(f, lineterminator="\n").writerow(FILA)
print(FILA[0])
```

Imprime el ID asignado. Después escribe la regla **en su destino, con ese ID**, en una línea o párrafo que además contenga la severidad y los números de la fila (el chequeo busca el ID y su segmento, hasta la línea en blanco siguiente).

## La evidencia

Una medición es una fila con `destino` `evidencia`: su ID tiene que aparecer **una sola vez** en `.claude/reglas/evidencia.md`, con su fuente (por ejemplo, bajo un encabezado con el ID). La evidencia de una regla que va a otro destino también se anota ahí citando su ID, salvo que la fila sea `descarte`: el chequeo exige que un descarte no aparezca en ningún destino. Una regla sin evidencia no entra a la matriz.

## Una regla sembrada

La que viene de un ticket de siembra, con la receta de `/odd-ws:abrir` (desde la carpeta de este archivo, `../../abrir/references/siembra.md`). No es el `sembrado` de un chequeo que bloquea, más abajo.

- **Su `origen`** es la línea de la bitácora del ticket que la anotó, `tickets/<id>-<slug>/CLAUDE.md@<hash>:<n>-<n>`, y no el archivo del repo: la ruta no admite `<repo>:`, y sin el repo se lee como un archivo de la instancia.
- **Su evidencia** es la línea donde estaba escrita, con la ubicación que trae la bitácora: «<ID>: sembrada de `<repo>:<ruta>@<hash>:<ini>-<fin>`».
- **La propuesta del paso 4** suma, por cada repo sembrado, cómo dejar su `CLAUDE.md`, como dice «Al cerrar» de esa receta: va a la bitácora como un pendiente de la entrega, nada se escribe en el repo sin el sí, y en uno sin `"own": true` lo aplica el usuario.

## Los dos chequeos

Después de cada fila nueva, con su regla en el destino y su evidencia, la matriz tiene que dar 0 fallas para su capa:

```bash
python3 "<S>/matriz.py" --destinos --capa <capa>
python3 "<S>/matriz.py" --severidad --capa <capa>
```

Salen con 0 si todo cuadra, con 1 si hay `FALLA` o `ESQUEMA` (muestra el mensaje y corrige la fila o la regla) y con 2 por un error de entorno (por ejemplo, una capa sin `rule_prefix`). Un `PENDIENTE` significa que el destino todavía no existe: no es una falla, pero tampoco una regla escrita.

## Retirar una regla

Una regla vieja no se borra ni se reescribe: se retira, y solo con el sí del usuario. Un script puede señalarla, pero nunca la retira.

- **Una fila se edita en su lugar solo por una errata o para retirarla.** El sentido de `resumen` nunca cambia en su lugar: si la convención cambia, la nueva entra como otra fila, con el script de arriba, y la vieja se retira.
- **Retirar es editar solo esa línea:** `destino` pasa a `descarte` y `motivo` empieza con `reemplazada por <ID>`, el ID de la fila que la reemplaza, de la misma matriz y la misma capa. Después del ID va el commit de la instancia donde la regla todavía está viva (`git log -1 --format=%h`, antes de retirarla): su evidencia sale de `evidencia.md`, y el porqué se recupera de ese commit con git. Por ejemplo, `reemplazada por EJ-09, viva en 3f2a1bc`; si el `motivo` lleva comas, va entre comillas dobles.
- **Su ID sale de todos los destinos**, como el de cualquier `descarte`, también del texto de la regla que la reemplaza: si la regla nueva dice «reemplaza a EJ-03», `--destinos` da `FALLA EJ-03: descarte aparece en …`. El enlace vive solo en la matriz.
- **Una regla transversal** tiene una fila por capa: se retiran todas, cada una con el reemplazo de su capa.
- **Si el equipo vuelve a una forma retirada,** el ID viejo no se reactiva: nace otra fila, que puede citar a la vieja en su `motivo`, y la intermedia se retira con `reemplazada por <el ID nuevo>`.

`matriz.py --destinos` valida el enlace: el ID existe en la matriz y es de la misma capa, y si es otro `descarte`, tiene a su vez su `reemplazada por`, sin que la cadena vuelva sobre sí misma. Cada problema es una `FALLA`, como un descarte que aparece en un destino, y también lo es un `motivo` que empieza con `reemplazada por` en una fila que no es `descarte`: es un retiro a medias. La marca cuenta solo al comienzo del `motivo`; en otro lugar es texto libre. Lo mismo vale para el porqué de lo que no es chequeo: un `motivo` que empieza con `(a)` a `(e)` en una fila `chequeo` es una `FALLA`.

## Un chequeo que tiene que bloquear

Una regla que va a `chequeo` con `modo` `bloqueo` empieza avisando: bloquea solo después de calibrarse.

- **Su sembrado.** En su objeto de `REGLAS` lleva `sembrado`: un texto con el defecto que la regla tiene que atrapar. Si la regla mira la ruta del archivo o una extensión que no es la primera de la capa, el `sembrado` es `{"ruta": "<ruta relativa, con />", "texto": "<el defecto>"}`, porque un texto solo le llega como `sembrado<primera extensión>`. Si el defecto está en un commit, el `sembrado` es mejor la ubicación de esas líneas, `{"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"}` (la forma de `desviaciones.csv`), que da `python3 "<S>/reglas.py" --incidente <repo>` desde el diff de la corrección (con `--commit <commit>` si ya está commiteada): la calibración las lee de git, así que la regla tiene que atrapar el incidente real y no un texto escrito para ella. Puede ser también una lista de sembrados, y la regla tiene que atraparlos todos. Va en la propuesta del paso 4, junto a la fila. Una regla de estilo que solo avisa no lo necesita.
- **Su calibración.** Después de escribirla, corre `python3 "<S>/reglas.py" --calibrar <capa> <carpeta> --guardar`, con código real de la capa (o una carpeta vacía en un proyecto sin código todavía), y muestra la línea de la regla: `puede bloquear`, o `solo avisa:` con el porqué. Si solo avisa, dilo y anótalo como pendiente; no lo escondas.
- **Su legado.** Si la línea dice `solo avisa: N aciertos en bloqueo en el corpus` y esos aciertos son código viejo que no se toca, debajo vienen sus grupos, uno por fragmento distinto: `grupo <id> aciertos=N archivos=N confirmados=N: «<fragmento>»`. Muéstralos y pregunta cuáles se aceptan como legado, por grupo y nunca acierto por acierto: es un sí aparte. Un grupo con `conteo alto` dice que la regla es demasiado amplia: antes de aceptarlo, propón acotarla y vuelve a calibrar. Un acierto que se puede corregir no es legado: se corrige. Los de `sin fragmento` o `sin guardar` no entran en la línea base y siguen contando como nuevos. El legado se confirma sobre el corpus commiteado: si `--legado` dice que hay cambios sin commitear, muéstralos y pide que se commiteen (en un repo del equipo lo hace el usuario) o se descarten antes de volver a correrlo. Con el sí, corre `python3 "<S>/reglas.py" --calibrar <capa> <carpeta> --guardar --legado <ID>=<grupo>[,<grupo>…]`, con los ids que dio la calibración (uno por regla, repetido para otra), y muestra los grupos con su `confirmados`. Guarda cada grupo en `.claude/registro/linea-base.json`, que sigue al corpus de la última calibración: si una calibración dice `N entradas salen porque el corpus cambió`, dilo. Con todos sus aciertos en bloqueo confirmados, la línea de la regla dice `puede bloquear lo nuevo (N aciertos en bloqueo confirmados en la línea base)`: lo confirmado no bloquea ni se informa en el hook ni al terminar el turno (tampoco en un archivo renombrado con `git mv`), y uno más igual en el mismo archivo, o el mismo fragmento en otro, bloquea. Si queda alguno sin confirmar, dice `solo avisa: N aciertos en bloqueo sin confirmar en el corpus (M confirmados en la línea base)` y la regla sigue avisando. Las reglas de un paquete no tienen línea base.
- **El registro** `.claude/registro/calibracion.json` entra en el commit de cierre (paso 9), y también `.claude/registro/linea-base.json` si existe, porque calibrar la recalcula aunque no se confirme legado, y `.claude/registro/escapes.jsonl` si existe (también guarda los aciertos de cada regla que tiene alguno sin confirmar, así que puede existir aunque no haya escapes). Al recalibrar una capa ya calibrada, la calibración dice `escapes de <ID>: N aciertos en bloqueo nuevos desde la calibración del <fecha>, fuera de su línea base` por cada regla con código que entró al repo con la regla ya puesta, y lo suma a `escapes.jsonl`: muéstralo tal cual, sin cambiar nada por tu cuenta. Calibrar reescribe la entrada de todas las reglas de la capa y de sus paquetes, porque cambiar el módulo, aunque sea en una sola regla, deja vieja la calibración de toda la capa. Si cada regla del módulo trae su función en `verificar` (la forma por regla) y una falla al calibrar, se guardan las otras y su línea dice `solo avisa: falló al calibrar y no se guardó`: dilo y anótalo como pendiente.

## Un guard de lo que entra a un repo

Para una corrección sobre lo que no debe entrar a un repo de código, por su nombre o por su contenido: el `google-services.json` del proyecto, un JSON con la cuenta de Firebase Admin. No es una regla de capa, porque no mira cómo está escrito un archivo sino si entra, y no sirve para un patrón de comando.

- **Qué hace.** Antes de un `git add`, un `git stage` o un `git commit` en un repo de `workspace.config.json`, `guard_comandos` mira lo que entraría, con los mismos lectores que el chequeo de secretos, y si algo cae en un guard **pregunta**, con su ID y su `mensaje`. Nunca bloquea ni relaja un guard del plugin: el archivo no tiene una clave para eso, y una clave que no conoce lo deja roto. En Codex, y en Pi sin pantalla, la pregunta sale como un bloqueo, como cualquier pregunta del guard.
- **Su `id`** lleva el `rule_prefix` de la capa del archivo del incidente o, si ese archivo no es de ninguna capa (un `.json`, por ejemplo), el de una capa del mismo repo. Se calcula con el script de arriba, como cualquier fila.
- **Su entrada** va en `.claude/reglas/guards.json`, en UTF-8 sin BOM, que se crea con el primer guard. La agregas tú, al final de la lista, sin tocar las demás.

```json
{
  "version": 1,
  "guards": [
    {"id": "AND-07", "nombre": "(^|/)google-services\\.json$", "mensaje": "el google-services.json del proyecto no entra al repo"},
    {"id": "AND-08", "repos": ["app"], "contenido": "firebase-adminsdk", "mensaje": "la cuenta de Firebase Admin no entra al repo"}
  ]
}
```

- `id`: el de la fila, una sola vez en el archivo.
- `nombre`: una expresión regular de Python que se busca en la ruta del archivo, relativa al repo y con `/`. Distingue mayúsculas; para no distinguirlas, empieza con `(?i)`.
- `contenido`: una expresión regular que se busca en el texto del archivo, en sus primeros 5 MiB: el del índice si ya está stageado, y si no, el del disco.
- Lleva `nombre`, `contenido` o los dos. Con los dos, tienen que coincidir ambos.
- `repos`: opcional, las claves de `workspace.config.json` donde vale. Sin él, vale en todos los repos de código.
- `mensaje`: una frase corta, sin punto final, que dice qué no entra. Si la fila lleva severidad o números, van aquí: es el segmento que mira `matriz.py --severidad`.

Los dos chequeos lo validan como a cualquier destino: el ID aparece una vez en `guards.json`, y un archivo que no se puede leer es una `FALLA` con el motivo (`FALLA <ID>: .claude/reglas/guards.json esta roto: …`). Un archivo roto tampoco apaga nada en el hook: los chequeos del plugin siguen, y cada `add` o `commit` que mete algo en un repo de código pregunta con el motivo, porque no se revisó contra tus guards; la falla queda anotada y la muestra el doctor. La evidencia cita el ID en `evidencia.md`, como la de cualquier regla, y el commit lleva `guards.json` como el destino.

## Un bloqueo que estuvo mal: la disputa

Si el ticket anota que una regla bloqueó algo correcto, propón en el paso 4 su disputa: el archivo `.claude/registro/disputas/<ID>.md`, con quién la abre, qué bloqueo (archivo y línea) y por qué. Mientras exista, la regla solo avisa. Se escribe con el sí, como todo: ningún script abre una disputa solo. Si este cierre arregla el chequeo de una regla disputada, el mismo commit borra su archivo y lleva la recalibración. Una regla de un paquete se arregla en el repo del paquete, no aquí: su disputa queda abierta hasta que `actualizar` traiga el arreglo. El formato está en «Las disputas» de `Doc/capas-y-reglas.md`, en el repo del plugin.
