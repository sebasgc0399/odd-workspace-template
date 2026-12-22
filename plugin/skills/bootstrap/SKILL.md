---
name: bootstrap
description: Genera una instancia de la plantilla ODD, o completa la que ya existe sin pisar nada. Solo lo invoca el usuario.
disable-model-invocation: true
---

# /odd-ws:bootstrap

Arma una spec en JSON y se la pasa a un script determinista, `bootstrap.py`, que genera la instancia. El script **nunca pisa un archivo que ya existe**: lo deja como está y lo dice en su salida. En Windows con Codex o Pi, los comandos van con `python`, no `python3`. El detalle de cada paso está en `references/`, junto a este archivo: se lee cuando el paso lo pide, y ahí `<S>` es `${CLAUDE_PLUGIN_ROOT}/scripts`.

**Una sola parada.** Detecta todo lo que se puede detectar, arma la propuesta completa, corre el ensayo y muestra las dos cosas juntas, con **una sola pregunta**: si se aplica así o qué cambia. Pregunta aparte solo lo que no se puede inferir, como la ruta de un repo que no aparece por ningún lado, y si la instancia va en la raíz de un repo de código (paso 2).

**En español.** Todo lo que ve el usuario va en español, también la descripción de cada comando que corres, que el CLI muestra como título de la llamada (por ejemplo, «Ver archivos versionados y el manifiesto del repo»).

## 1. La raíz

- La raíz es la carpeta de la sesión, salvo que esa carpeta esté dentro de una instancia: entonces es la raíz de esa instancia (el script hace lo mismo cuando no recibe `--raiz`). No la preguntes aparte: va en la propuesta. La excepción es la raíz de un repo de código, que se pregunta siempre (paso 2).
- **Si la raíz ya tiene `workspace.config.json`, es completar una instancia:** antes de seguir, lee `references/completar.md`.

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
- **Sin `repos`** (no hay `.code-workspace`, o no lista repos), pregunta aparte qué repos de código trabaja y en qué ruta. Comprueba que cada ruta exista: si no, el script rechaza la spec.

Antes de armar la propuesta, lee `references/proponer.md`, con los demás campos: `repos`, `mismo_lenguaje`, `gentle_ai` y `avisos`.

Para entender el stack, mira solo los manifiestos de la raíz de cada repo (por ejemplo `package.json`, `Cargo.toml`, `pyproject.toml` o un `.csproj`), sin recorrer el repo entero.

## 3. La propuesta y el ensayo

**Una instancia nueva se propone con el perfil `controles`:** los guards, las reglas por capa y el doctor, con `"profile": "controles"` escrito en la spec. Da igual si hay gentle-ai. Propón `completo` solo si el usuario pide tickets, writers, revisores o recibos, también con otras palabras («que otro agente revise cada cambio»), o si rehace una instancia que ya los tiene; ahí, lee `references/decides.md` antes de la propuesta.

La respuesta va en este orden, para que en una terminal de unas 24 filas lo que el usuario decide quede a la vista junto a la pregunta, sin subir:

1. una línea de apertura fija y lo detectado, en una tabla fija, con la explicación de cada término;
2. el ensayo, agrupado, y después, con su título, las líneas que piden atención (ver «El ensayo»);
3. el bloque «Lo que decides», con el perfil (ver «Lo que decides»);
4. la única pregunta, justo debajo, y nada más después.

Lo detectado va en una tabla. Cada término que aparezca lleva su explicación en una línea. Antes de escribir la propuesta, lee `references/propuesta.md`: cada término y cómo se llenan la tabla y los grupos del ensayo.

La parte de arriba de la respuesta, hasta «Lo que decides», va siempre así, con los valores de tu propuesta en lugar de los `<…>` y sin frases propias antes, entre sus partes ni después. El bloque de fuera solo delimita el texto: en la respuesta va como texto normal, con sus negritas y su tabla, sin ese bloque; las líneas que piden atención sí van en su propio bloque de código `text`.

````text
Esto es lo que encontré y lo que voy a crear:

**Lo detectado**

| Qué | Propuesta | Qué significa |
|---|---|---|
| Proyecto | `<nombre>` | El nombre de la instancia (`proyecto.nombre`), tomado de su carpeta raíz. |
| Repo | `<repo>` → `<ruta>` | El nombre corto es la clave en `config.repos`; la ruta va a `local.repos.<repo>.path`. |
| Capa | `<capa>`: `<extensiones>` en `<repos>`, sin reglas todavía (serán `<PREFIJO>-01`, `<PREFIJO>-02`…) | Una por tecnología. Cuesta mantener su skill y su regla. |
| Extensiones sin capa | `<extensiones>` | Ninguna capa las cubre: ninguna regla de capa las chequea. <por qué> |
| Commits | sin `ask_before_commit` | El agente commitea sin pedirte el sí: el primer commit, el script; los siguientes, las skills. Con `true`, lo pide antes de cada uno. |

**El ensayo** (no escribió nada)

- **Capa `<capa>`:** su skill, su regla y la prueba de la regla.
- **Lo común:** la config, `.gitignore`, `.gitattributes`, el `CLAUDE.md`, la tabla de reglas (la matriz) y la evidencia de cada regla, el `settings.json` y el `pre-commit`.
- **Git:** `git init` si hace falta, `core.hooksPath` y el primer commit.

**Lo que pide atención**

```text
<las líneas que piden atención, tal cual y en su orden>
```
````

Con la propuesta, escribe la spec y corre el ensayo **en el mismo turno**, antes de preguntar nada.

### La spec

Escríbela con la herramienta Write, nunca con un heredoc ni con `echo` desde la terminal: ahí las barras invertidas de las rutas de Windows rompen el JSON (`Invalid \escape`) y el ensayo falla. Va en UTF-8 y **fuera de la instancia**, para que no termine en un commit: en el scratch de la sesión o en una carpeta bajo `%TEMP%\claude` (en macOS, `/tmp/claude-<uid>`; en Linux, `claude-<uid>` dentro del temp del sistema). No en la raíz del temp del sistema: ahí el guard de comandos no deja borrar con `rm -rf`, y la limpieza le queda al usuario. Antes de escribirla, lee su forma en `references/spec.md`.

### El ensayo

No escribe nada:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/bootstrap.py" --spec "<ruta de la spec>" --raiz "<raíz>" --ensayo --commitear
```

En la raíz de un repo de código, y solo si el usuario la eligió (paso 2), el ensayo y la aplicación llevan además `--confirmar-repo`.

Muéstralo **agrupado**, no línea por línea, con los grupos fijos de la parte de arriba, y aparte las líneas que piden atención: antes, lee `references/ensayo.md`.

### Lo que decides

Va al final de la respuesta, después del ensayo: un bloque corto con lo que el usuario decide. En `controles` es solo el perfil; en `completo` son tres filas, las de `references/decides.md`.

Muéstralo así. El bloque de código solo delimita el texto: en la respuesta va como texto normal, con sus negritas, sin el bloque de código.

```text
**Lo que decides**

- **Perfil:** `controles`: frena los comandos peligrosos, corre tus reglas y revisa la instalación. `completo` suma tickets, y agentes que escriben y revisan. Puedes pasar a `completo` después, pero no volver.

¿Lo aplico así, o quieres cambiar algo? Si dices que sí, también hago el primer commit.
```

Justo debajo del bloque va **la única pregunta**, y nada más después: el perfil no se pregunta con un menú aparte, porque el usuario cambia lo que quiera en su respuesta. Al completar una instancia (paso 1), su config ya lo fija: el bloque no va, y la pregunta sigue al ensayo.

Si el usuario corrige algo, ajusta la spec, vuelve a correr el ensayo y muestra solo lo que cambió. Si pide `completo`, lee `references/decides.md` y muestra también sus filas.

## 4. La aplicación

Con el sí, corre lo mismo sin `--ensayo` (con `--commitear`).

Si sale con 0, la respuesta empieza directamente con el título `**La aplicación**`, sin ninguna frase antes (ni «Listo», ni un resumen de lo que se hizo), y muestra la salida siempre igual, sin parafrasearla y sin agregar un resumen propio:

1. un bloque de código `text` con sus líneas tal cual y en su orden, menos las de cada archivo (`creado …` y `ya existía …`): quedan las de git (`git init`, `core.hooksPath`, `commit:` y `no entró al commit …`), las del registro (`registrado …`, `no se registró …` y `paso de …`), las que piden atención (como `falta en .gitignore: …`, `no se pudo borrar …` o `no se creó …`) y la última, `resumen:`;
2. debajo, un comentario de una línea solo para las que lo piden en `references/aplicacion.md`, en el orden del bloque. Las demás no se comentan.

Antes de mostrar la salida, también si sale con 2, lee `references/aplicacion.md`: cómo leer cada línea, cuáles se comentan y el paso de Claude Code, que va solo con un sí del usuario para cada repo.

## 5. El doctor

Corre el doctor:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/doctor.py"
```

Preséntalo bajo el título `**El doctor**`, solo con lo que pide atención: en un bloque de código `text`, las filas en FALTA y en AVISO, tal cual y cada una con sus líneas `arreglo:` y `cómo:`, y la línea de resumen, sin los encabezados de grupo ni las filas `OK` y `NO APLICA`, que en una instancia recién creada son casi todo el informe. Debajo, un comentario de una línea por cada una (qué rompe y qué hacer), como dice `/odd-ws:doctor` en «Cómo presentarlo». Si no hay ninguna, el bloque no va y queda solo la línea `Todo en orden: nada falta y no hay avisos.`, tal cual y como texto normal. No agregues un resumen propio.

Los arreglos se ofrecen de a uno, como dice el doctor, y se corren solo con un sí para ese ítem. El paso de Claude Code del paso 4, si salió, va antes que ellos. Si hay alguno que ofrecer, la respuesta termina con la pregunta del primero, y el cierre del paso 6 va cuando ya no quede ninguno por responder.

Si `capas-cobertura` sale en AVISO, lee `references/cobertura.md` antes de ofrecer nada para esa línea.

## 6. El siguiente paso

El cierre va al final de la respuesta, después del doctor, y es un texto fijo según el perfil: pégalo tal cual, sin cambiar ni agregar nada, salvo la viñeta de la siembra (abajo). Su bloque de código solo lo delimita: en la respuesta va como texto normal, con sus negritas, sin el bloque de código. Lo que depende de esta corrida va antes del texto fijo, en una línea aparte, y solo cuando ocurre: si la raíz es la carpeta aparte del paso 2 y no la de la sesión, la línea es «Abre `claude` en `<raíz>`: la instancia se trabaja desde ahí»; si corriste el paso de Claude Code en un repo, «En la sesión que tengas abierta en `<repo>`, corre `/reload-plugins`: solo tú puedes»; y si el usuario no quiso ese paso, «Desde `<repo>`, Claude Code no carga odd-ws hasta que instales el plugin ahí con `--scope local`».

### Con `controles`

No hay `/odd-ws:abrir` ni cierre de tickets: no los propongas. Mira engram con `references/engram.md`: si un repo ya tiene memorias de bugfix, su línea va antes del texto fijo. Y si `--proponer` dio `gentle_ai` en `true`, va también esta: «gentle-ai sigue siendo tu revisión: el doctor avisa si su RDD está apagado.»

```text
**Lo que sigue**

- **Tu primera regla.** Trabaja como siempre y, cuando le corrijas al agente algo que no quieres que repita, escribe `/odd-ws:graduar`: te muestra la regla y, con tu sí, la guarda.
- **La matriz empieza vacía, y es lo normal:** se llena con tus correcciones. Dos atajos: `/odd-ws:cerrar memorias` propone las reglas que ya están en las memorias del proyecto, y `/odd-ws:paquetes` trae las de otro repo git.
- **Si después quieres tickets, writers y revisores,** pasa al perfil `completo`: el `CLAUDE.md` de la instancia dice cómo.
```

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

## Reglas

- No edites a mano lo que generó el script ni un archivo que ya existía. Si algo no te convence, díselo al usuario.
- El primer commit lo hace el script con `--commitear`, no tú: no corras `git add` ni `git commit` por tu cuenta. Con `"ask_before_commit": true` en la config, el script no commitea y el commit es del usuario.
- `git init` y `core.hooksPath` los decide el script. No los corras por tu cuenta.
- El registro `~/.odd-ws/instancias.json` lo escribe el script, nunca tú a mano.
- `--confirmar-repo` va solo con el sí del usuario a usar la raíz de su repo de código como instancia (paso 2), nunca para que el script deje de salir con 2.
