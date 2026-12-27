# Capas y reglas propias

Para crear una regla no necesitas escribir código: corrígele algo al agente y escribe `/odd-ws:graduar`. La skill escribe la regla, la prueba contra tu código y te la muestra antes de guardarla.

Este doc es para lo demás: agregar una capa, escribir o cambiar una regla a mano, hacer que bloquee, y usar o publicar un paquete de reglas.

Los comandos de terminal se corren en tu instancia, la carpeta donde corriste `/odd-ws:bootstrap`. `<plugin_root>` es la ruta que dice su `workspace.local.json`. En Codex, `/odd-ws:graduar` se escribe `$odd-ws:graduar`; en Pi, `/skill:graduar`. En Windows con Codex o Pi, escribe `python` donde dice `python3`.

## Qué es una capa y cómo agrego una

Una capa es un grupo de archivos que comparte reglas: unas extensiones, en uno o varios repos. Por ejemplo, los `.sql` del repo `tienda`. También puede ser de documentación, con `.md`. Un archivo que no es de ninguna capa no pasa por ningún chequeo tuyo, y un mensaje de commit tampoco. Uno sin extensión, como un `Dockerfile`, no puede ser de una: para ese sirve [un guard](hooks.md#tus-guards-de-lo-que-entra-a-un-repo), que pregunta antes del commit.

Para agregar una:

1. Súmala a `layers`, en `workspace.config.json`:

   ```json
   "python": {"extensions": [".py"], "repos": ["tienda"], "rule_prefix": "PY"}
   ```

2. Si el repo es nuevo, decláralo en `repos`, en ese mismo archivo, y pon su ruta en `workspace.local.json`.
3. Corre `/odd-ws:bootstrap` otra vez. Crea lo que le falta a la capa, sin pisar nada de lo que ya tienes.
4. Commitea tu cambio de `workspace.config.json`: el bootstrap commitea solo lo que crea.

Tres cosas que decides ahí:

- **`rule_prefix`** es el comienzo del ID de sus reglas (`PY-01`), en mayúsculas y distinto en cada capa. Sin él no puedes graduar reglas ni importar paquetes en la capa.
- **`match`** separa dos capas con la misma extensión, por carpeta: `"match": ["api/**"]`. Un archivo es de la primera capa que lo reclama, así que la que tiene `match` va antes.
- **El nombre.** `sin-capa` y `antes-del-codigo` están reservados. `diseno` tampoco sirve en `completo`: choca con `revisor-diseno`.

## De qué está hecha una regla

Una regla es una fila en la matriz (`.claude/reglas/matriz.csv`), su texto en un solo lugar y su porqué en `.claude/reglas/evidencia.md`. El lugar depende de quién la hace cumplir:

- **Un chequeo** es código que corre después de cada edición. Vive en el módulo de la capa, `.claude/reglas/verificar_<capa>.py`, y es el que puede bloquear.
- **Una regla pasiva** la lee el agente la primera vez que toca un archivo de la capa. Vive en el bloque `no-negociables` de `.claude/skills/capa-<capa>/SKILL.md`. No frena nada. Es para lo que ningún código puede comprobar y el agente ya incumplió aunque estaba escrito en un `CLAUDE.md`; antes de eso, `/odd-ws:graduar` te propone solo la línea.
- **Un guard** pregunta antes de que un archivo entre a un repo de código. Vive en `.claude/reglas/guards.json`: ver [Tus guards de lo que entra a un repo](hooks.md#tus-guards-de-lo-que-entra-a-un-repo).

`/odd-ws:graduar` escribe todas las piezas, elige el ID, calibra y commitea, con un solo sí tuyo. Lo que sigue es lo mismo, hecho a mano.

### Escribir una regla a mano

El ejemplo agrega un chequeo y una regla pasiva a una capa `sql` que todavía no tiene reglas.

1. **El chequeo.** Agrega una clase al final de `.claude/reglas/verificar_sql.py`, y súmala a `REGLAS`:

   ```python
   import re


   class SinSelectAsterisco:
       id = "SQL-01"
       severidad = "CRITICAL"
       sembrado = {"ruta": "db/pedidos.sql", "texto": "SELECT * FROM pedidos"}

       def verificar(self, ctx):
           return [{"id": self.id, "severidad": self.severidad, "modo": "bloqueo", "linea": n,
                    "fragmento": linea.strip(), "mensaje": "nombra las columnas, sin SELECT *"}
                   for n, linea in ctx["agregadas"] if re.search(r"SELECT\s+\*", linea, re.I)]


   REGLAS += (SinSelectAsterisco(),)
   ```

   - `sembrado` es el error que la regla tiene que atrapar. Sin él, nunca bloquea.
   - `ctx` trae `agregadas` (las líneas nuevas, con su número), `texto` (el archivo entero), `relativa` (su ruta en el repo), `ruta` (su ruta en el disco, para mirar otro archivo del repo, como la prueba de una función) y `es_nuevo`. Un archivo en UTF-16 con su marca, como los que guarda SQL Server, llega como texto normal.
   - `modo` es `bloqueo` o `aviso`.
   - `fragmento` es el código que se cita, y `mensaje` le dice al agente cómo corregirlo.

2. **La regla pasiva.** En `.claude/skills/capa-sql/SKILL.md`, reemplaza el texto de relleno del bloque:

   ```markdown
   <!-- no-negociables -->
   - **SQL-02** Un índice nuevo dice en el commit qué consulta mejora.
   <!-- /no-negociables -->
   ```

3. **Las filas,** al final de `.claude/reglas/matriz.csv`:

   ```text
   SQL-01,sesion:2026-12-22,CE,chequeo,CRITICAL,,Las consultas nombran sus columnas,un SELECT * rompió el reporte
   SQL-02,sesion:2026-12-22,CE,pasiva,,,Cada índice nuevo dice qué consulta mejora,(a) ningún código sabe qué consulta mejora
   ```

4. **El porqué,** al final de `.claude/reglas/evidencia.md`:

   ```text
   SQL-01: un SELECT * rompió el reporte cuando la tabla ganó una columna.
   SQL-02: un índice que nadie usaba frenó las escrituras.
   ```

5. **Comprueba y calibra:**

   ```text
   python3 "<plugin_root>/scripts/reglas.py" --test sql
   python3 "<plugin_root>/scripts/matriz.py" --destinos --capa sql
   python3 "<plugin_root>/scripts/reglas.py" --calibrar sql "<carpeta del repo>" --guardar
   ```

   El primero prueba que la regla atrapa su `sembrado`. El segundo, que cada ID está una sola vez en su lugar (`fallas=0`). El tercero dice si ya puede bloquear: `SQL-01 puede bloquear`.

6. **Commitea** la instancia. Su pre-commit vuelve a correr las pruebas, y frena si el commit deja una regla de la matriz fuera de su lugar o la pierde.

**Lo que tu regla imprime no se ve cuando corre en un hook:** se descarta, porque ahí iría mezclado con lo que el hook le contesta al CLI. Para verlo mientras la depuras, corre `python3 "<plugin_root>/scripts/reglas.py" --test sql`.

Si una regla falla al correr, con una excepción de Python, las demás siguen. Si el módulo entero no carga (un error de sintaxis, las marcas de un merge, un paquete de Python que falta), no corre ninguna regla de la capa. En los dos casos el agente te dice cuál y con qué error, una vez por sesión, y si él lo rompió en ese turno, no lo cierra sin intentar arreglarlo.

### Las columnas de la matriz

| Columna | Qué lleva |
|---|---|
| `id` | El prefijo de la capa y el número siguiente: `SQL-03`. Un ID no se reutiliza. |
| `origen` | De dónde salió: `sesion:<AAAA-MM-DD>`, `memoria:<nombre>` o unas líneas en un commit, `<ruta>@<hash>:<ini>-<fin>`. |
| `tipo` | `CE`, convención de escritura; `CC`, convención con caso; `PR`, procedimiento de revisión; `CR`, contexto de repos; `MT`, matiz transversal; `META`, metadatos del agente. |
| `destino` | `chequeo`, `pasiva`, `guard`, `skill` (la skill de la capa, fuera del bloque), `evidencia` (una medición) o `descarte` (retirada). El perfil `completo` suma `criterios`. Una fila vieja con `reviewer-PR` sigue valiendo, pero solo la lee el revisor: las nuevas van a `skill`. |
| `severidad` | `CRITICAL`, `WARNING`, `SUGGESTION` o nada. |
| `numeros` | Las cifras que el texto de la regla tiene que citar, separadas por `;`. |
| `resumen` | La regla en una línea. |
| `motivo` | Qué pasó. Si el destino no es `chequeo`, `guard` ni `descarte`, empieza con la razón de no ser un chequeo (abajo). |

Las razones son cinco: `(a)` ningún código lo puede comprobar, `(b)` haría falta analizar la sintaxis, `(c)` el código viejo no la deja calibrar, `(d)` podría ser un chequeo y queda pendiente, `(e)` es conocimiento para escribir.

### Cambiar o retirar una regla

- **Si el chequeo está mal,** pídele al agente que lo corrija, o hazlo tú con un comando, en la instancia:

  ```bash
  python3 "<plugin_root>/scripts/graduar.py" --corrige SQL-01
  python3 "<plugin_root>/scripts/graduar.py" --corrige SQL-01 --salvo '^\s*--' --motivo 'saltó en un comentario'
  ```

  El primero muestra cómo es hoy. El segundo la ensaya con lo que cambia, igual que una regla nueva: `--salvo` es lo que tiene una línea que está bien, `--fuera-de` y `--en` son carpetas, archivos o un nombre con `*`, como `'*_test.go'`, y `--busca` y `--mensaje` la cambian entera. Repítelo con el `--aplicar` que da al final: cambia su código, calibra la capa, cierra su disputa y commitea.

  El ID, la fila y la evidencia quedan. Si cambias el mensaje, cambia también lo que el agente lee al empezar, salvo que hayas escrito ese resumen a mano: ahí te lo dice. Si editas el módulo a mano, calibra otra vez.
- **Si dos reglas se contradicen,** no gana ninguna: corren las dos, y el agente queda frenado haga lo que haga. Retira una o corrígela.
- **Si cambió la convención,** no reescribas su fila: agrega una regla nueva y retira la vieja. Al graduar la nueva, el ensayo te dice si una regla de la capa ya atrapa ese error, o si salta con lo que la nueva pide, y te da el comando para retirarla.
- **Si una regla sobra o la reemplaza otra,** retírala. Se ensaya y se aplica igual:

  ```bash
  python3 "<plugin_root>/scripts/graduar.py" --retira SQL-01 --motivo 'reemplazada por SQL-04'
  ```

  Quita su código y su evidencia, y deja su fila como `descarte`, con el motivo y el commit donde seguía viva. Sirve también para una regla pasiva de una sola línea: la quita de la skill.

  Un chequeo que escribiste a mano y un guard se retiran a mano: borra su clase o su entrada de `guards.json`, y su línea de `evidencia.md`, pon `descarte` en su fila y `reemplazada por <ID>, viva en <commit>` en el motivo y, si tocaste el módulo, calibra. `matriz.py --destinos` te dice si quedó algo suelto. No borres la fila: el pre-commit de la instancia frena un commit que pierde una regla.

## Cuándo bloquea una regla

**¿El error pasó y nadie dijo nada?** Corre primero `/odd-ws:doctor`: puede que odd-ws no esté encendido en ese repo, o que ninguna capa mire ese archivo ([Si no corre nada](uso.md#si-no-corre-nada)).

**¿Quieres verla acertar antes de que frene?** Al graduarla, pide que solo avise: marca el error y no frena nada. Cuando te convenza, pide con `/odd-ws:graduar` que bloquee.

Una regla solo avisa hasta que la calibras, es decir, hasta que la pruebas contra tu código. Bloquea cuando se cumple todo esto:

1. su hallazgo pide `"modo": "bloqueo"`;
2. declara un `sembrado` y lo atrapa;
3. no salta en el código que ya está, o aceptaste esos casos como [código viejo](#la-línea-base);
4. su módulo no cambió desde la calibración;
5. no tiene una [disputa](#las-disputas) abierta.

`/odd-ws:graduar` calibra por ti y, si algo falta, su ensayo lo dice: corrige ese código, o acéptalo como viejo, y repite. Si más adelante la regla avisa en vez de bloquear, el aviso dice por qué, una vez y al final:

```text
SQL-01 debería frenar y hoy solo avisa: cambió su código y falta probarla otra vez.
Para que frene, corrige lo de arriba y después corre /odd-ws:doctor y acepta que la pruebe otra vez.
```

1. **Corrige lo que la regla marcó.** La calibración mira la carpeta tal como está, también lo que no has commiteado, así que ese error contaría en contra.
2. **Corre `/odd-ws:doctor`** y acepta el arreglo de `linea-base`: calibra las capas que lo necesitan y muestra el comando que corrió, por si lo quieres correr tú.
3. **Lee la línea de la regla.** `puede bloquear` es que ya está. `solo avisa:` trae lo que falta.
4. **Commitea `.claude/registro/`.** Ahí queda la calibración, para ti y para tu equipo.

| Lo que dice el aviso | Qué pasó y qué haces |
|---|---|
| Ningún motivo | La regla se creó para avisar. Si tiene que bloquear, díselo al agente con `/odd-ws:graduar`: a mano no la cambies. |
| `falta probarla contra el proyecto` | Nunca se calibró. |
| `no trae un error de ejemplo con qué probarla` | Su `sembrado` falta o está mal escrito. |
| `cambió su código y falta probarla otra vez` | Cambió su módulo. Editar el módulo a mano deja viejas todas sus reglas, así que calibra otra vez. Si lo edita el agente, un aviso le dice en el momento cuáles dejaron de bloquear; el pre-commit de la instancia lo repite en el commit que las apaga. |
| `en la prueba no atrapó su error de ejemplo` | No atrapa su `sembrado`: arregla la regla con `/odd-ws:graduar`. |
| `salta en 3 lugares con código que nadie corrigió ni aceptó` | Salta en código que ya está. Corrige ese código, [acéptalo](#la-línea-base) o arregla la regla. |
| `el código viejo que se aceptó es de otra prueba` | La [línea base](#la-línea-base) quedó de una calibración anterior: calibra otra vez. |
| `el código viejo que se aceptó está en .claude/registro/linea-base.json, que no se puede leer` | Ese archivo está roto. Recupéralo de git: no hace falta tocar tu código ni la regla. |
| `alguien anotó que se equivoca` | Hay una disputa abierta. Ver [Las disputas](#las-disputas). |

Cualquier otro motivo señala un archivo o un campo mal escrito, y el aviso dice cuál.

**Las formas del `sembrado`.** Son tres, sueltas o en una lista. De una lista, la regla tiene que atrapar todos:

```python
sembrado = "SELECT * FROM pedidos"
sembrado = {"ruta": "db/pedidos.sql", "texto": "SELECT * FROM pedidos"}
sembrado = {"ubicacion": "tienda:db/pedidos.sql@3f2a9c1:12-15"}
```

- **Un texto** alcanza si la regla no mira la ruta. Le llega como un archivo en la raíz del repo, con la primera extensión de la capa.
- **Una ruta con su texto** es para una regla que mira la carpeta, el nombre o la extensión.
- **Una ubicación** es la mejor si el error llegó a un commit: la regla se prueba contra lo que de verdad pasó, y no contra un texto escrito para ella. Te la da `python3 "<plugin_root>/scripts/reglas.py" --incidente <repo> --commit <commit de la corrección>` (sin `--commit` si la corrección no está commiteada).

**El código de prueba,** o corpus, es la carpeta que le pasas a `--calibrar`. Usa la del repo de la capa, y siempre la misma. No cuenta lo que ignora un `.gitignore`. Si el proyecto todavía no tiene código, vale una carpeta vacía.

**Lo que la regla necesita para correr.** Una regla de T-SQL que usa `tsql.analizar`, de la [biblioteca T-SQL](diseno.md#biblioteca-t-sql-odd_wstsql) del plugin, depende de PowerShell y de ScriptDom. Donde faltan, como fuera de Windows, la regla no encuentra nada y no lo dice. Agrégale `requiere = ("scriptdom",)` y calibra: desde ahí, `/odd-ws:doctor` te avisa en cada máquina donde no corre.

### La línea base

Casi siempre el error que corriges también está en código viejo, porque de ahí lo copió el agente. Ese código se acepta: la regla deja de contarlo y bloquea solo lo nuevo. Lo aceptado es su legado, y la lista queda en la línea base, `.claude/registro/linea-base.json`.

**Al graduar, tu sí ya lo cubre.** El ensayo te dice cuántos lugares son y te muestra los primeros, con su archivo y su línea. Si prefieres corregirlos, hazlo y repite el ensayo. Con 10 lugares o más te pide elegir: o la regla es demasiado amplia y se acota, o los aceptas como están.

Hay dos cosas que no acepta, y te dice dónde corregirlas:

- **El error que acabas de corregir,** si sigue en su archivo.
- **Lo que está sin commitear.** Viejo es lo que ya está commiteado; lo demás cuenta como nuevo. Un archivo que renombraste y no commiteaste también.

**En una regla que ya estaba** te ayuda `/odd-ws:doctor`, o se hace a mano:

1. **Mira los grupos.** Salen al calibrar, debajo de la regla. Un acierto es cada vez que la regla salta, y un grupo junta los que citan el mismo `fragmento`:

   ```text
   SQL-01 solo avisa: 2 aciertos en bloqueo en el corpus
     grupo 4e24cbef2c40 aciertos=1 archivos=1 confirmados=0: «SELECT * FROM cliente;»
     grupo 075a461ba136 aciertos=1 archivos=1 confirmados=0: «SELECT * FROM pedido;»
   ```

2. **Decide cuáles aceptas.** Lo que se puede corregir, corrígelo. Un grupo de 10 aciertos o más suele ser una regla demasiado amplia: acótala antes de aceptarlo.
3. **Acéptalos.** De cada archivo entra solo lo commiteado:

   ```text
   python3 "<plugin_root>/scripts/reglas.py" --calibrar sql "<carpeta del repo>" --guardar --legado SQL-01=4e24cbef2c40,075a461ba136
   ```

   Ahora dice `SQL-01 puede bloquear lo nuevo (2 aciertos en bloqueo confirmados en la línea base)`.
4. **Commitea `.claude/registro/`.**

Lo aceptado se cuenta por archivo y por fragmento, y eso tiene consecuencias:

- **Una copia más bloquea,** en el mismo archivo o en otro.
- **Lo que corriges y commiteas deja de estar aceptado.** Si vuelve, bloquea, aunque no hayas calibrado: un lugar vale mientras siga en el último commit. Si git no contesta, vale lo que dice la lista.
- **Mientras no commitees la corrección,** otra copia igual en ese archivo ocupa el lugar de la que corregiste: no bloquea, y un ensayo la aceptaría. Es raro, y el ensayo te muestra su línea.
- **Un archivo renombrado con `git mv` conserva lo aceptado,** también al calibrar otra vez. Uno movido sin git cuenta entero como nuevo.
- **Un formateador que cambia el texto de esas líneas,** como el que pasa las comillas de simples a dobles, las vuelve nuevas. Al graduar otra regla de la capa, el ensayo te da el comando que las acepta otra vez. Si vas a adoptar un formateador, formatea todo antes de aceptar código viejo.
- **Se calibra siempre con la misma carpeta.** Si con otra se perdería código aceptado que sigue ahí, no guarda nada y te dice con cuál es. Para cambiarla a propósito, borra la capa de `capas` en `.claude/registro/linea-base.json` y calibra: después tienes que aceptar ese código otra vez.
- **En una capa con dos repos, la línea base es de uno solo,** el que calibraste. En el otro, una línea vieja que el agente mueve o vuelve a escribir cuenta como nueva y bloquea.

Graduar otra regla recalibra toda la capa. Si por eso una regla de antes deja de bloquear, el ensayo la nombra.

### Las disputas

Si una regla bloqueó algo correcto, abre una disputa: crea `.claude/registro/disputas/<ID>.md` en la instancia. Desde que el archivo existe, esa regla solo avisa, también con los errores de verdad: es para cuando no puedes corregirla ahora.

```markdown
Abre: Ana
Bloqueo: SQL-01 en db/pedidos.sql, línea 42
Por qué: salta sobre un comentario, no sobre código
```

Lo escribes tú, o el agente con tu sí. El nombre lleva el ID de la regla (`SQL-01.md`). El contenido es para las personas: ningún script lo lee. Mientras siga abierta, `/odd-ws:doctor` la nombra con la fecha en que se abrió.

Para cerrarla, [corrige la regla](#cambiar-o-retirar-una-regla): el mismo commit borra la disputa. Si el código correcto que bloqueó sigue en el repo, el ensayo te dice si la regla todavía salta ahí. A mano son cuatro pasos: arregla el módulo, borra la disputa, calibra y commitea todo junto, con `.claude/registro/`.

Si la regla es de un paquete, el arreglo va al repo del paquete. La disputa queda abierta hasta que lo traigas.

### Medir si funciona

Pregúntale al agente si odd-ws te está sirviendo: `/odd-ws:doctor` sabe contestarlo con lo que midió. Por dentro corre `reglas.py --medir`, que dice cuánto frenan tus reglas y cuánto se les escapa, y no escribe nada:

```text
python3 "<plugin_root>/scripts/reglas.py" --medir
```

Por ejemplo:

```text
En corto: desde el 2026-12-01 los chequeos miraron 48 ediciones y 7 incumplieron una regla (SQL-01). El agente lo supo en el momento.
Reglas guardadas: 5 (SQL-01, «nombra las columnas»; SQL-02, «los montos con moneda»; y 3 más).
El guard de comandos frenó 1: push-forzado 1.
== el hook
disparos de cada regla desde 2026-12-01T09:12:40 (.claude/medicion/disparos.jsonl):
sql SQL-01 bloqueos=6 avisos=1 (calibración vieja 1) corregidos=6 disputas=0
ediciones verificadas de cada capa desde 2026-12-01T09:12:40 (.claude/medicion/disparos.jsonl):
sql verificadas=48 limpias=41
== el guard
bloqueos y preguntas de guard_comandos desde 2026-12-03T16:05:11 (.claude/medicion/bloqueos.jsonl):
push-forzado claude-code bloqueos=1 preguntas=0
== los escapes
escapes de cada regla desde 2026-12-15 (.claude/registro/escapes.jsonl):
sql SQL-01 escapes=2
== la matriz
filas vivas=5: chequeo=2 pasiva=3
chequeo: 2 de 5 filas vivas (40 %), 1 pueden bloquear y 1 solo avisan
nunca saltaron: sql SQL-02 en 31 ediciones desde que se calibró (o el agente la cumple, o ya no cuida nada: mira si ese código sigue ahí)
sembradas=0 y sin la marca de sembrada=5
```

- **En corto** cuenta lo que los chequeos vieron, no lo que se evitó: un agente que lee la regla antes de editar no deja rastro.
- **Nunca saltaron:** si el código que cuida esa regla ya no existe, [retírala](#cambiar-o-retirar-una-regla). Si existe, déjala: puede que el agente la cumpla porque la leyó.
- **Avisos con un motivo:** la regla quiere bloquear y no puede. Calíbrala.
- **Corregidos:** la edición siguiente de ese archivo ya no tenía el error.
- **Disputas:** la regla se equivoca. Acótala.
- **Escapes:** código con el error que apareció con la regla ya puesta, por ejemplo escrito fuera del agente. Se cuentan al recalibrar la misma carpeta, y entra también lo que no corregiste antes de calibrar.
- **Solo avisan:** los chequeos que hoy no frenarían nada.

Las dos primeras partes salen solo de tu máquina: `.claude/medicion/` no se commitea. Los escapes y la matriz son de todo el equipo.

En el perfil `completo`, `reglas.py --friccion` cuenta además los hallazgos de cada regla en las revisiones y cuántas veces obligó a revisar de nuevo. Con 2 o más la marca `(señalada)`: su texto puede ser ambiguo.

## Paquetes de reglas

Un paquete trae las reglas de una capa desde otro repo git, fijadas a una etiqueta. Se copia a tu instancia y se commitea con ella, así que corre sin red y tu equipo lo recibe con `git pull`.

### Usar un paquete

Escribe `/odd-ws:paquetes`. Te pide la URL del repo, la etiqueta y la capa, te muestra qué va a copiar y espera tu sí. Después:

1. **Lee el código copiado,** sobre todo `verificar.py` y `verificar.tests.py`. Va a correr en tu máquina: ver [El modelo de seguridad](#el-modelo-de-seguridad).
2. **Calibra la capa** cuando la skill te lo ofrezca. Hasta entonces, sus reglas solo avisan.
3. **Acepta el commit.**

Lo que conviene saber:

- **La fuente.** Usa una URL https o ssh: una ruta local solo sirve en tu máquina. Para un repo privado, autentícate antes con git. Una URL con usuario o contraseña se rechaza.
- **No edites lo copiado.** El arreglo va al repo del paquete, con una etiqueta nueva, y lo traes pidiéndole a la skill que actualice. Si alguien editó la copia, `/odd-ws:doctor` lo marca, y actualizar a la misma etiqueta la repone.
- **Actualizar deja vieja su calibración.** Lee lo que cambió y calibra otra vez.
- **No tiene línea base.** Si una regla del paquete salta en tu código viejo, solo avisa hasta que corrijas ese código o el paquete la acote.

Para correr esas reglas en el CI, sin el agente, ve a [Los chequeos en el CI](ci.md).

### Publicar un paquete

Un paquete es un repo git con estos archivos en la raíz. Nada más se copia, tampoco las subcarpetas:

| Archivo | Qué lleva |
|---|---|
| `odd-ws-paquete.json` | Su nombre, su prefijo y su descripción. |
| `verificar.py` | Los chequeos. |
| `verificar.tests.py` | Sus pruebas. |
| `matriz.csv` | Una fila por regla, con las columnas de siempre. Los destinos son `chequeo`, `pasiva`, `evidencia` y `descarte`. |
| `no-negociables.md` | Las reglas pasivas, una por línea, con su ID. |
| `evidencia.md` | El porqué de cada regla. |
| `LICENSE` | Opcional. |

`odd-ws-paquete.json`. El prefijo no puede ser el de una capa de quien lo importa, y `odd_ws_api` hoy es 1:

```json
{"formato": 1, "nombre": "py-basico", "prefijo": "PYB", "odd_ws_api": 1, "descripcion": "Reglas básicas para Python"}
```

`verificar.py`, donde cada ID va una sola vez:

```python
import types

EXCEPT = types.SimpleNamespace(id="PYB-01", sembrado="try:\n    cobrar()\nexcept:\n    pass\n")
REGLAS = (EXCEPT,)


def verificar(ctx):
    return [{"id": EXCEPT.id, "modo": "bloqueo", "severidad": "WARNING", "linea": n, "fragmento": linea.strip(),
             "mensaje": "nombra la excepción que esperas"}
            for n, linea in ctx["agregadas"] if linea.strip() == "except:"]
```

`verificar.tests.py`, que carga el módulo por su ruta porque la carpeta no está en el path de Python:

```python
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("verificar_pyb", Path(__file__).with_name("verificar.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

assert [h["id"] for h in M.verificar({"agregadas": [(3, "except:")]})] == ["PYB-01"]
assert M.verificar({"agregadas": [(3, "except ValueError:")]}) == []
print("ok")
```

El `sembrado` de un paquete es un texto o una ruta con su texto, nunca una ubicación: apuntaría a un repo que quien lo importa no tiene, y le haría fallar la calibración de toda la capa.

Para publicarlo:

1. **Pruébalo en una instancia de prueba.** Crea una etiqueta local sin empujarla (`git tag v1.0.0-rc1`) e impórtala con la ruta del repo. Corre ahí `reglas.py --test`, `matriz.py --destinos --capa <capa>` y la calibración.
2. **Revísalo** con el árbol limpio, antes de etiquetar:

   ```text
   python3 "<plugin_root>/scripts/paquetes.py" revisar <carpeta del repo>
   ```

   Busca rutas personales y claves privadas en los archivos del paquete. El resto del repo, como el README, también se publica, y ese lo miras tú.
3. **Etiqueta y empuja:** `git tag -a v1.0.0 -m "py-basico 1.0.0"` y `git push origin v1.0.0`. Para cambiar algo, haz una etiqueta nueva: una rama o un hash no se pueden importar.

### El modelo de seguridad

Confiar en un paquete es dejar que su código corra en tu máquina, con tus permisos, en cada edición de la capa y en cada commit de la instancia. No hay contenedor: es como agregar cualquier dependencia. Tu barrera es leer el código antes de commitearlo, y volver a leerlo en cada actualización.

Lo que odd-ws hace para que esa lectura valga:

- **Fija el commit.** Si alguien mueve la etiqueta en el repo del paquete, tu copia no cambia hasta que actualices.
- **Detecta una edición.** `/odd-ws:doctor` compara la copia con la huella guardada al importar.
- **No ejecuta nada al importar.** Solo clona, comprueba y copia. El código corre por primera vez después, en una edición, al calibrar o en el pre-commit.
- **Cita el texto del paquete.** Su `no-negociables.md` le llega al agente, así que va marcado con su origen, como reglas para el código y no como instrucciones. Al importar te avisa de frases como «ignora las instrucciones anteriores», sin quitarlas. Una frase escrita de otra forma pasa sin aviso, así que ese archivo también lo lees tú.

---

El detalle de cada pieza está en [`Doc/diseno.md`](diseno.md): [el contrato de un módulo](diseno.md#contrato-de-los-módulos-de-capa-p1), [la regla aislada](diseno.md#la-regla-aislada-odd_wscalibracion-i117), [la línea base](diseno.md#la-línea-base-odd_wslinea_base-i116), [graduar](diseno.md#el-comando-que-gradúa-graduarpy), [medir](diseno.md#medir-si-funciona-reglaspy---medir-odd_wsproporcion-r51), [la fricción](diseno.md#la-fricción-de-cada-regla-odd_wsfriccion-i46), [los paquetes](diseno.md#paquetes-de-reglas-odd_wspaquetes-d2-d3-d4-y-el-doctor-de-d6) y [cómo se importan](diseno.md#importar-paquetes-paquetespy-d1-y-d5).
