# El perfil `completo`

La plantilla entera: lo de `controles` más tickets, writers, revisores y recibos. Se propone solo si el usuario lo pide o si rehace una instancia que ya los tiene. Aquí sí ve las piezas, porque decide sobre ellas. `<S>`, `<raíz>` y `<spec>` son los del `SKILL.md`.

Es una sola parada: arma la propuesta, corre el ensayo en el mismo turno y muestra las dos cosas juntas, con **una sola pregunta**.

## 1. La spec

1. Corre el comando del paso 1 del `SKILL.md`. Si pregunta dónde va la carpeta, en qué repos o qué extensiones, haz esa pregunta y repítelo, como dice ahí. Cuando dé la propuesta, no la muestres, porque es la de `controles`: lo que sirve es `<spec>`, con los repos y las capas.
2. Corre `python3 "<S>/bootstrap.py" --proponer --raiz "<raíz>"`, que no escribe nada y da en JSON de quién es cada repo y qué reglas tiene escritas. Sus campos están en `references/proponer.md`.
3. En `<spec>`, dentro de `config`, quita `"profile": "controles"` y agrega `"defaults": {"mold_source": "repo"}`; los tickets y `own`, como dice `references/decides.md`. Nunca pongas `plugin_root` en `local`: lo anota el script. Edítala con la herramienta de archivos, no con un heredoc ni con `echo`: ahí las barras invertidas de las rutas de Windows rompen el JSON (`Invalid \escape`).

## 2. La propuesta y el ensayo

El ensayo no escribe nada:

```bash
python3 "<S>/bootstrap.py" --spec "<spec>" --raiz "<raíz>" --ensayo --commitear
```

En la raíz de un repo de código, y solo si el usuario la eligió, el ensayo y la aplicación llevan además `--confirmar-repo`.

La respuesta va en este orden, para que en una terminal de unas 24 filas lo que el usuario decide quede a la vista junto a la pregunta, sin subir:

1. una línea de apertura fija y lo detectado, en una tabla fija, con la explicación de cada término;
2. el ensayo, agrupado, y después, con su título, las líneas que piden atención;
3. el bloque «Lo que decides», con sus tres filas, como dice `references/decides.md`;
4. la única pregunta, justo debajo, y nada más después.

La parte de arriba va siempre así, con los valores de tu propuesta en lugar de los `<…>` y sin frases propias antes, entre sus partes ni después. Cómo se llena cada parte está en `references/propuesta.md`: léelo antes. El bloque de fuera solo delimita el texto: en la respuesta va como texto normal, con sus negritas y su tabla, sin ese bloque; las líneas que piden atención sí van en su propio bloque de código `text`.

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

Si el usuario corrige algo, ajusta la spec, vuelve a correr el ensayo y muestra solo lo que cambió.

## 3. La aplicación

Con el sí, corre lo mismo sin `--ensayo` (con `--commitear`).

Si sale con 0, la respuesta empieza directamente con el título `**La aplicación**`, sin ninguna frase antes (ni «Listo», ni un resumen de lo que se hizo), y muestra la salida siempre igual, sin parafrasearla y sin agregar un resumen propio:

1. un bloque de código `text` con sus líneas tal cual y en su orden, menos las de cada archivo (`creado …` y `ya existía …`): quedan las de git (`git init`, `core.hooksPath`, `commit:` y `no entró al commit …`), las del registro (`registrado …`, `no se registró …` y `paso de …`), las que piden atención (como `falta en .gitignore: …`, `no se pudo borrar …` o `no se creó …`) y la última, `resumen:`;
2. debajo, un comentario de una línea solo para las que lo piden en `references/aplicacion.md`, en el orden del bloque. Las demás no se comentan.

Antes de mostrar la salida, también si sale con 2, lee `references/aplicacion.md`: cómo leer cada línea, cuáles se comentan y el paso de Claude Code, que va solo con un sí del usuario para cada repo.

## 4. El doctor

Corre el doctor, `python3 "<S>/doctor.py"`, y preséntalo bajo el título `**El doctor**`, solo con lo que pide atención: en un bloque de código `text`, las filas en FALTA y en AVISO, tal cual y cada una con sus líneas `arreglo:` y `cómo:`, y la línea de resumen, sin los encabezados de grupo ni las filas `OK` y `NO APLICA`, que en una instancia recién creada son casi todo el informe. Debajo, un comentario de una línea por cada una (qué rompe y qué hacer), como dice `/odd-ws:doctor` en «Cómo presentarlo». Si no hay ninguna, el bloque no va y queda solo la línea `Todo en orden: nada falta y no hay avisos.`, tal cual y como texto normal. No agregues un resumen propio.

Los arreglos se ofrecen de a uno, como dice el doctor, y se corren solo con un sí para ese ítem. El paso de Claude Code, si salió, va antes que ellos. Si hay alguno que ofrecer, la respuesta termina con la pregunta del primero, y el cierre va cuando ya no quede ninguno por responder.

Si `capas-cobertura` sale en AVISO, solo ofrece sumar a una capa las extensiones de su grupo de `mismo_lenguaje`; las demás quedan con el aviso, salvo las que van sin capa a propósito (imágenes, recursos, archivos de build), que el usuario reconoce en la clave `sin_capa`, como dice el `cómo:` del aviso. Las reglas de seguridad (como `.rules`) nunca van a `sin_capa`.

## 5. El siguiente paso

El cierre va al final de la respuesta, después del doctor, y es un texto fijo: pégalo tal cual, sin cambiar ni agregar nada, salvo la viñeta de la siembra (abajo). Su bloque de código solo lo delimita: en la respuesta va como texto normal, con sus negritas, sin el bloque de código. Lo que depende de esta corrida va antes del texto fijo, en una línea aparte, y solo cuando ocurre: si la raíz no es la carpeta de la sesión, la línea es «Abre `claude` en `<raíz>`: los tickets se abren desde ahí»; si corriste el paso de Claude Code en un repo, «En la sesión que tengas abierta en `<repo>`, corre `/reload-plugins`: solo tú puedes»; y si el usuario no quiso ese paso, «Desde `<repo>`, Claude Code no carga odd-ws hasta que instales el plugin ahí con `--scope local`».

```text
**Lo que sigue**

- **Abre el primer ticket** con `/odd-ws:abrir`, con un cambio real y chico.
- **La matriz empieza vacía, y es lo normal.** Las reglas nacen al cerrar tickets: `/odd-ws:cerrar` gradúa lo aprendido. No hace falta cargarlas a mano.
- **Dos atajos:** `/odd-ws:cerrar memorias` pasa a la matriz las reglas que ya están en las memorias del proyecto (las de la instancia y las de cada repo), y `/odd-ws:paquetes` trae las reglas de una capa desde otro repo git.
- **Si alguno de los repos ya tiene reglas escritas** (su `CLAUDE.md`, una carpeta de gotchas, sus docs o sus propios agentes), que el primer ticket sea sembrarlas con la receta de `/odd-ws:abrir`: un explorador propone cada regla con su archivo y el commit del repo, tú dices cuáles siguen vigentes y cuáles vienen de una forma de trabajar vieja, y las vigentes se gradúan al cerrarlo con `/odd-ws:cerrar`, que también propone cómo dejar el `CLAUDE.md` del repo.
- **Si alguno de los repos ya tiene código,** que un ticket de mapa vaya antes del primer cambio real, después de la siembra si la hay: un explorador propone el molde vigente de cada tipo de pieza de la capa, tú lo confirmas fila por fila y queda en la tabla `## Moldes` de su skill. `/odd-ws:abrir` trae la receta.
```

La viñeta de la siembra usa lo que leyó `--proponer`: si algún repo trae `reglas_escritas`, su comienzo, hasta la coma, pasa a ser «**Como `<repo>` ya tiene reglas escritas** (`<archivo>`, `<archivo>`)», con los archivos de `reglas_escritas`, y en plural, con cada archivo detrás de su repo (`<repo>/<archivo>`), si son varios repos. Sin `reglas_escritas` en ningún repo, o al completar una instancia, va tal cual.
