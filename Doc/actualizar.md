# Actualizar el plugin

La versión está fijada en `plugin.json` y la actualización automática viene apagada, así que se actualiza a mano, entre tickets. Qué trae cada versión está en el [CHANGELOG](../CHANGELOG.md).

## En Claude Code

```text
claude plugin marketplace update odd-workspace-template
claude plugin update odd-ws@odd-workspace-template
```

**Corre el segundo comando en la instancia y también en cada repo y worktree donde esté odd-ws:** actualiza solo la carpeta en la que estás. `claude plugin list --json` dice en cuáles está y con qué versión.

Después, `/plugin` dentro de una sesión debe mostrar la versión nueva, con la pestaña de errores vacía. Los dos comandos van juntos: sin el primero, el clon local del marketplace no ve la versión nueva, y la instancia sigue en la anterior sin avisar. En una instancia real pasó eso: corrió la `0.7.0` con la `0.8.0` ya publicada.

## En Codex

```text
codex plugin marketplace upgrade odd-workspace-template
codex plugin add odd-ws@odd-workspace-template
```

Después, abre `codex` y vuelve a confiar los hooks en `/hooks`. `/odd-ws:doctor` (en Codex, `$doctor`) avisa si a alguno le falta la confianza.

## En gentle-shell (Pi)

Instalado por git, Pi fija la etiqueta de la versión, y `pi update` no la mueve. Para pasar a la versión actual, vuelve a instalar con su etiqueta:

```text
gentle-shell install git:github.com/sebasgc0399/odd-workspace-template@odd-ws--v0.57.0
```

Usa `gentle-shell --link install …` si trabajas con el home de `~/.pi/agent`. Reinstalar reemplaza la entrada y pone el clon en la etiqueta nueva. Si lo instalaste desde un clon tuyo, actualiza el clon y corre `/reload` en gentle-shell.

## Después de actualizar: el doctor

Corre `/odd-ws:doctor` (en Codex, `$doctor`; en Pi, `/skill:doctor`). La ruta del plugin lleva la versión, y la primera sesión que abres en la instancia la pone al día sola: si `plugin_root` en `workspace.local.json` apunta a otra versión del mismo plugin (una carpeta con nombre de versión junto a la de esa sesión, como las del caché, que guarda una carpeta por versión), el hook de inicio de sesión anota la de esa sesión y se lo dice al agente en el contexto de la sesión. Así el pre-commit de la instancia corre las reglas de la versión vigente, y `plugin-root` sale OK. Si sale en FALTA igual (por ejemplo, con el hook `verificar_capa` apagado en `disabled_hooks`, o con una ruta anotada a mano fuera del caché), aplica su arreglo, `--arreglar plugin-root`, que anota la nueva.

En la `0.41.0`:

- **`instancia-eol` sale en AVISO en una instancia de antes,** porque su `.gitattributes` dejaba en LF solo el hook. `--arreglar instancia-eol` suma `* text=auto eol=lf` al principio y, si tienes gentle-ai, `.atl/` al `.gitignore`. Si después `git status` muestra como modificados archivos que no tocaste, corre `--arreglar instancia-eol --renormalizar` (desde la `0.48.0`; `git add --renormalize .` stagea también lo que editaste), y commitea eso con `.gitattributes` y `.gitignore`.
- **`instancia-remoto` es un ítem nuevo:** si la instancia tiene tickets y ningún remoto, sale en AVISO, sin arreglo. Súbela a un remoto privado o guarda un `git bundle`, como dice [Mudar la instancia](mudanza.md).
- **Si antes sumaste `.rules` o `.rego` a `sin_capa`,** sácalas de ahí y dales una capa propia. Son reglas de seguridad: el `cómo:` de `capas-cobertura` ya no te las propone para esa lista, pero tampoco avisa de las que ya están.

En la `0.43.0`:

- **Tres ítems nuevos, que solo leen:** `hooks-usuario` (los hooks de tu `settings.json` de usuario que comparten evento con odd-ws), `hooks-arranque` (cuánto tarda en arrancar un proceso nuevo de un hook) y `plugin-prueba` (solo si corres el doctor desde una copia de prueba con la instalada habilitada). Un AVISO de `hooks-arranque` con la máquina cargada puede ser pasajero: mira qué la carga (compilaciones, el antivirus) y vuelve a correr el doctor.

## Después de actualizar: las plantillas de la instancia

El bootstrap no pisa el `CLAUDE.md` de la raíz, la plantilla de los tickets (`tickets/_plantilla/CLAUDE.md`), el `.githooks/pre-commit` ni la prueba de las reglas de cada capa si ya existen, porque son tuyos o ya están commiteados en la instancia. Los tickets que ya existen no hace falta tocarlos.

El ítem `plantillas` de `/odd-ws:doctor` te dice cuáles cambiaron desde la versión con que quedaron tus copias, anotada en `"plantillas"` de `workspace.config.json`:

- **Sin tocar: se reemplaza.** La copia es igual a la plantilla de alguna versión publicada, así que no tiene nada tuyo. `--arreglar plantillas` la reemplaza por la de esta versión, con el nombre de tu proyecto en el `CLAUDE.md`.
- **Editada: fusiónala con `fusionar_plantillas.py --fusionar --escribir` (o a mano); después, `--arreglar plantillas`.** La copia tiene cambios tuyos, y el doctor no la toca. `/odd-ws:doctor` te ofrece fusionarla con `plugin/scripts/fusionar_plantillas.py`: te muestra qué cambió la plantilla desde la versión de tu copia, con el nombre de tu proyecto (`--diff <copia>`), te propone la fusión de 3 vías (`--fusionar <copia>`) y la escribe solo con tu sí (`--escribir`). Si tu cambio y el de la plantilla chocan, te muestra solo los bloques en conflicto y no escribe nada: llévalos a mano, con la lista de abajo. Cuando la copia ya tiene los cambios de la plantilla (una fusión de 3 vías no le cambiaría nada), deja de salir como pendiente: si no queda otra, el doctor dice «falta anotar la versión» y `--arreglar plantillas` la anota.
- **Primero las editadas, después el arreglo.** `--arreglar plantillas` reemplaza las sin tocar y anota la versión nueva en `"plantillas"`; desde ahí el ítem sale OK. Después, commitea las copias.
- **Con la config rota,** con el ítem `config` en FALTA, `plantillas` sale NO APLICA y `--arreglar plantillas` no escribe nada. Arregla primero la config.
- **Sin la clave** (una instancia creada antes de la 0.14.0), el doctor dice «sin versión anotada» y deduce la versión de las copias sin tocar. Si coinciden con más de una versión, porque la plantilla no cambió entre ellas, dice «de la X a la Y» y te manda a leer desde la más vieja.
- **La primera sesión después de actualizar** ya te nombra las copias que cambiaron y te manda al doctor, si el plugin vive en una carpeta con su versión, como el caché de Claude Code o de Codex. Si la ruta no cambia con la versión, como en Pi instalado por git, ese aviso no sale: el doctor te avisa igual.

Abajo está cada cambio, por versión, para fusionar las editadas: el doctor te dice desde qué versión leer. Copia lo de esa versión y lo de las que siguen.

En la `0.2.2`:

- **El `CLAUDE.md` de la raíz**, desde `plugin/plantillas/CLAUDE.md`: la sección «Si también usas gentle-ai», entera.

En la `0.3.1`:

- **El `.githooks/pre-commit`**: cópialo encima desde `plugin/plantillas/pre-commit`. El nuevo prueba `python3`, `python` y `py`, así que también corre en macOS, Ubuntu y Debian, que no traen `python`.

En la `0.7.0`:

- **El `CLAUDE.md` de la raíz**: en «Skills del plugin», la línea de `/odd-ws:paquetes`.

En la `0.9.0`:

- **El `CLAUDE.md` de la raíz**, desde `plugin/plantillas/CLAUDE.md`:
  - en «Cómo se carga el contexto», los párrafos sobre trabajar desde la raíz (el ticket activo llega como resumen) y sobre el idioma de la conversación;
  - en «Ciclo de un ticket», el paso 3: con gentle-ai, el documento de ODD es el `CLAUDE.md` del ticket;
  - en «Repos del equipo», la autoridad de commit en la instancia y los repos con `"own": true`;
  - en «Si también usas gentle-ai», el primer ajuste: el trabajo de un ticket se anota en su carpeta;
  - en «Skills del plugin», el párrafo de los rituales.
- **La plantilla de los tickets**, desde `plugin/plantillas/ticket.md`: las secciones `## Specs`, `## Tareas` y `## Seguimientos`, y la nota de la Bitácora.

En la `0.10.0`:

- **El `CLAUDE.md` de la raíz**: en «Skills del plugin», la línea de `/odd-ws:enlaces`.

En la `0.12.0`:

- **La prueba de las reglas de cada capa**, `.claude/reglas/verificar_<capa>.tests.py`: cópiala encima desde `plugin/plantillas/reglas/verificar.tests.py`. Comprueba los `sembrado` de las reglas que bloquean (ver [calibrar las reglas que bloquean](#después-de-actualizar-calibrar-las-reglas-que-bloquean)).
- **`CLAUDE.controles.md`** es nueva, y la usa solo una instancia creada con el perfil `controles`: en una instancia que ya existe no hay nada que copiar.

En la `0.14.0`:

- **El `CLAUDE.md` de la raíz**: en «Cómo se carga el contexto», la frase sobre abrir la raíz. Ahora dice que tras `/compact` el `CLAUDE.md` de un ticket no vuelve entero, y que del ticket activo vuelve un resumen. Antes se contradecía con el párrafo del ticket activo.
- **La prueba de las reglas de cada capa**: cópiala encima desde `plugin/plantillas/reglas/verificar.tests.py`. Ahora apaga el bytecode, así que correrla a mano ya no deja `.claude/reglas/__pycache__/`.
- **La clave `"plantillas"`**: no la escribas a mano. La anota `--arreglar plantillas`, que corres después de fusionar las copias editadas: el arreglo no sabe si ya las fusionaste, y desde ahí el ítem sale OK.

En la `0.18.0`:

- **El `.githooks/pre-commit`**: cópialo encima desde `plugin/plantillas/pre-commit`. Si lo editaste, cambia `reglas.py` por `pre_commit.py` en la línea que comprueba que encontró el plugin (`[ ! -f "$plugin/scripts/reglas.py" ]`), y deja la última así: `exec "$python" "$plugin/scripts/pre_commit.py" --raiz "$raiz"`. El nuevo frena un `.env` (o un `.env.*`), una clave (`*.pem`, `*.key`, `id_rsa`, `id_ed25519`) o un `credentials*.json` stageado, salvo sus variantes `.example`, `.sample` y `.template`, y un archivo con una clave privada pegada; avisa, sin frenar, de las rutas personales (`/home/<usuario>/`, `/Users/<usuario>/`, `C:\Users\<usuario>\`). Después corre las pruebas de las reglas, como antes. Hasta que lo actualices, tu copia corre solo las pruebas.

En la `0.23.0`:

- **El `CLAUDE.md` de la raíz**: en «Ciclo de un ticket», el final del paso 5. Si lanzas varios writers en paralelo, al terminar el lote corres `writer_stop.py --solapes --desde <hora local del lanzamiento>`, que lista los archivos que tocó más de uno (ver [Varios writers en paralelo](tickets.md#varios-writers-en-paralelo)).
- **El `CLAUDE.md` de la raíz, una línea más en el paso 5**, debajo de la de `--solapes`: «Más que un ajuste mínimo en un archivo que no es de ninguna capa ⇒ el agente `writer-sin-capa`».

En la `0.24.0`:

- **La skill de cada capa y la de los criterios no se regeneran.** Son contenido de tu instancia: el bootstrap las escribe solo al crearlas, y el ítem `plantillas` del doctor no las mira. Para tener el texto nuevo, cópialo a mano:
  - en cada `.claude/skills/capa-<capa>/SKILL.md`, la sección `## Moldes`, con su texto y su tabla, desde `plugin/plantillas/capa.md`, sin tocar el bloque `no-negociables`;
  - en `.claude/skills/criterios/SKILL.md`, las dos líneas nuevas del Paso 0, desde `plugin/plantillas/criterios.md`: la de «Sin hermano» y la de una regla vigente que no coincide con el hermano.

En la `0.29.0`:

- **La prueba de las reglas de cada capa**: cópiala encima desde `plugin/plantillas/reglas/verificar.tests.py`. Ahora acepta el `sembrado` con la ubicación del incidente, de la que comprueba la forma, y la lista de sembrados (ver [Las formas del `sembrado`](capas-y-reglas.md#cuándo-bloquea-una-regla)). Hasta que la copies, tu suite da en rojo cada regla que use una de esas formas.
- **El `CLAUDE.md` de la raíz**: en «Skills del plugin», `graduar` entra en la lista de los rituales que escribe el usuario, y al final de la lista va la línea de `/odd-ws:graduar`, desde `plugin/plantillas/CLAUDE.md`. Con el perfil `controles`, el `CLAUDE.md` reducido cambia en «Cómo nacen las reglas»: son tres caminos, y el primero es `/odd-ws:graduar`, desde `plugin/plantillas/CLAUDE.controles.md`.

En la `0.35.0`:

- **El `CLAUDE.md` de la raíz**, desde `plugin/plantillas/CLAUDE.md`: el ejemplo de `writer_stop.py --solapes --desde` pide la fecha y la hora en ISO (por ejemplo, `2026-11-28T14:30`), y dos lugares aclaran que, dentro de un ticket, una corrección se gradúa al cerrarlo con `/odd-ws:cerrar`, y que `/odd-ws:graduar` es para una corrección fuera de todo ticket: el paso 7 del ciclo y la línea de `/odd-ws:graduar` en «Skills del plugin». El doctor detecta la copia vieja y te ofrece fusionarla.

En la `0.36.0`:

- **La plantilla de los tickets**, desde `plugin/plantillas/ticket.md`: la línea «Worktree y rama» termina con `` `base: <base>` ``, la rama de la que sale el ticket, que `/odd-ws:abrir` anota y `quitado.py --ticket` usa. Los tickets que ya existen siguen andando: sin esa parte, `quitado.py` usa la base de `origin/HEAD` y lo dice.

En la `0.39.0`:

- **El `CLAUDE.md` de la raíz**, desde `plugin/plantillas/CLAUDE.md`: en «Ciclo de un ticket», el paso 2 (los criterios se muestran antes de commitearlos) y el final del paso 3 (un sí por cada punto de «Lo que decidí yo», anotado en «Decisiones» con las palabras del usuario). El doctor detecta la copia vieja y te ofrece fusionarla.
- **La skill de los criterios no se regenera.** Para usar lo que se pide antes del código, copia a mano en `.claude/skills/criterios/SKILL.md`, desde `plugin/plantillas/criterios.md`, la sección `## Antes del código` con sus dos marcas, `<!-- antes-del-codigo -->` y `<!-- /antes-del-codigo -->`, y escribe entre ellas tus reglas, una por línea. Hasta que lo hagas, o con el bloque vacío, nada cambia. Qué hacen esas reglas está en [Hooks](hooks.md#lo-que-se-pide-antes-del-código).
- **El nombre `antes-del-codigo` queda reservado** para el primer toque de los criterios: una capa con ese nombre deja de cargar, y el ítem `config` del doctor sale en FALTA. Renómbrala con los pasos de `sin-capa` de [regenerar los writers](#después-de-actualizar-regenerar-los-writers), cambiando el nombre.

En la `0.41.0`:

- **El `CLAUDE.md` de la raíz**, desde `plugin/plantillas/CLAUDE.md`: en «Repos del equipo», la viñeta de los repos con `"own": true` suma qué pasa con un cambio chico que no es de ningún ticket, como una línea del `.gitignore`: se commitea en la rama donde está el repo, mostrando el diff y con el sí del usuario, y nunca va un push. El código de verdad sigue yendo por un ticket con su worktree. El doctor detecta la copia vieja y te ofrece fusionarla.

En la `0.42.0`:

- **El `CLAUDE.md` de la raíz**, desde `plugin/plantillas/CLAUDE.md`: en «Si también usas gentle-ai», la frase del espejo del ticket en engram (`odd/<id>/tasks`) suma que se actualiza al cerrar cada tarea, no en cada edición. El doctor detecta la copia vieja y te ofrece fusionarla.

En la `0.43.0`:

- **El `CLAUDE.md` reducido del perfil `controles`**, desde `plugin/plantillas/CLAUDE.controles.md`: suma «Los repos de código», que apunta al `CLAUDE.md` (o `AGENTS.md`) de cada repo y dice cómo dar con su proyecto de engram y guardar ahí desde la instancia. El doctor detecta la copia vieja y te ofrece reemplazarla o fusionarla.
- **La skill de cada capa no se regenera.** En `controles`, si la descripción de una `.claude/skills/capa-<capa>/SKILL.md` dice «La precargan writer-<capa> y revisor-<capa>», cámbiala a mano por «La lee quien edita un archivo de la capa»: ahí no hay writers ni revisores, y el registro de skills de gentle-ai copia esa descripción a sus subagentes.

En la `0.44.0`:

- **El `CLAUDE.md` de la raíz**, desde `plugin/plantillas/CLAUDE.md`: suma «Varios tickets a la vez» antes de «Ciclo de un ticket» (una sesión por ticket desde su carpeta, la raíz para orquestar, dos o tres frentes como mucho y nunca `claude --worktree` desde la raíz), y en «Repos del equipo» los commits de la instancia van por ruta y en un solo paso (`git add -- <rutas>` y `git commit -- <rutas>`), sin llevarse lo que otra sesión stageó. El doctor detecta la copia vieja y te ofrece fusionarla.
- **Los tickets que ya existen no llevan su `.code-workspace`.** `/odd-ws:abrir` lo escribe al crear un ticket con worktree. Para uno que ya tienes abierto, crea a mano `tickets/<carpeta>/<id>.code-workspace` con la carpeta del ticket primero y después cada worktree, o sigue abriéndolo desde su carpeta.

En la `0.45.0`:

- **El `.githooks/pre-commit`**: cópialo encima desde `plugin/plantillas/pre-commit`. El nuevo saca del PATH las carpetas de WindowsApps antes de probar `python3`, `python` y `py`, salvo la que tiene el alias de un Python de la Microsoft Store, así que no arranca Python por el alias del Instalador de aplicaciones ni por el del Python install manager. Si lo editaste, copia el bloque que arma `limpio` y las dos líneas que vuelven a poner el `PATH` después de elegir el intérprete.
- **Claude Code en Windows corre sus hooks con Git Bash.** Sin él no arranca ninguno y se frenan las herramientas. Si usas Claude Code sin Git para Windows, instálalo y abre una sesión nueva (ver [Lo que cada CLI no permite](hooks.md#lo-que-cada-cli-no-permite)).

En la `0.46.0`:

- **El `CLAUDE.md` de la raíz y la plantilla de los tickets**, desde `plugin/plantillas/CLAUDE.md` y `plugin/plantillas/ticket.md`: el ciclo de un ticket pide que el brief de cada writer cite tu sí al diseño que implementa y copie el `## Verificación` del ticket, y que la bitácora de cada tarea cerrada de un ticket grande pase a `bitacora/<ID>.md`; la plantilla del ticket suma `## Verificación` después de «Contexto técnico». El doctor detecta las copias viejas: las reemplaza si no las tocaste, o te ofrece fusionarlas.
- **Los tickets que ya existen no traen `## Verificación`.** Agrégalo a mano después de «Contexto técnico», con los comandos que verifican el ticket, si quieres que los briefs lo copien; si no, el orquestador te los pide una vez y los anota ahí.
- **Los writers** (`writer.md` v6, `writer-generico.md` v5) no arrancan sin la línea `Diseño aprobado` en su brief: regenéralos como dice la sección siguiente.

En la `0.47.0`:

- **Codex: confía de nuevo en los hooks de antes de editar y de un comando.** En `PreToolUse`, los tres handlers de antes (`verificar_capa`, `writer_guard` y `guard_comandos`) pasan a ser dos, y los dos corren `despachar.py`. Codex guarda la confianza por handler (`pre_tool_use:<grupo>:<índice>` en `[hooks.state]` de `~/.codex/config.toml`), así que hasta que entres a `/hooks` y los confíes no corre ninguno de los guards de antes de editar ni de antes de un comando. Quedan `pre_tool_use:0:0` (`apply_patch`) y `pre_tool_use:1:0` (`Bash`). La entrada de `pre_tool_use:2:0` ya no corresponde a ningún handler y la puedes borrar. `/odd-ws:doctor` lo avisa en `codex-hooks` mientras falte.
- **El `CLAUDE.md` de `controles`**, desde `plugin/plantillas/CLAUDE.controles.md`: dice que el fin del turno propone graduar un commit `fix(` o un bloqueo repetido de `guard_comandos`. El doctor detecta la copia vieja: la reemplaza si no la tocaste, o te ofrece fusionarla.
- **Tus repos de código, en el registro.** Para que los hooks encuentren la instancia cuando abres la sesión en un repo de la config, corre `/odd-ws:doctor`: `registro-repos` te da el comando de `bootstrap.py --registrar` con la ruta de tu instancia. En Claude Code, instala además el plugin en ese repo con `claude plugin install odd-ws@odd-workspace-template --scope local` y corre `/reload-plugins` en la sesión que tengas abierta ahí. En Codex y en Pi no hace falta nada más.

En la `0.48.0`:

- **Python 3.10 o más.** El ítem `python` del doctor da FALTA con un `python3` anterior a la 3.10 (antes, a la 3.7). Si es tu caso, actualízalo antes de seguir: los hooks y los scripts ya usaban cosas de la 3.10.
- **`instancia-eol` renormaliza con su propio sí.** `--arreglar instancia-eol` ya no repite `* text=auto eol=lf` y respeta una regla tuya que la pise; renormalizar pasa a `--arreglar instancia-eol --renormalizar`, que reescribe en el índice los archivos de texto con CRLF sin stagear lo que editaste.

En la `0.49.0`:

- **`.claude/registro/escapes.jsonl` es nuevo y se commitea** con la calibración: `cerrar`, `graduar` y `paquetes` lo suman a su commit. Si recalibras a mano con `reglas.py --calibrar … --guardar`, súmalo tú.
- **Las cifras por capa cuentan desde esta versión.** `--disparos` y `--medir` dicen `verificadas=N limpias=N` solo con las ediciones que el hook anotó desde la `0.49.0`; con un registro anterior, lo dicen en vez de dar un cero.
- **Si tu instancia se sembró antes de la `0.40.0`,** sus reglas sembradas no tienen la marca en `evidencia.md`, y `--medir` las cuenta en `sin la marca de sembrada`.

En la `0.50.0`:

- **`escapes.jsonl` guarda también los aciertos sin confirmar.** Cada `--guardar` escribe en él una línea por regla que tiene aciertos en bloqueo sin confirmar, aunque no haya escapes, así que puede aparecer tras la primera calibración y cambia en cada una: commitéalo con la calibración, como antes (`cerrar`, `graduar` y `paquetes` ya lo suman). La primera recalibración después de actualizar cuenta los escapes por número; desde la siguiente, uno por uno. Un plugin anterior lo lee igual.
- **`--renormalizar` pasa los blobs por la carpeta temporal del sistema,** así que necesita poder escribir en ella.

En la `0.52.0`:

- **Si tu instancia es de `controles`,** su `CLAUDE.md` cambió: es más corto y ya no supone gentle-ai. El doctor detecta la copia vieja y la reemplaza con tu sí, o te ofrece fusionarla si la editaste.
- **En un equipo, actualicen todos.** `graduar` escribe filas con el origen `sesion:<fecha>`, que un plugin anterior marca como mal formadas en `matriz.py`; sus chequeos corren igual.

En la `0.57.0`, solo si usas Claude Code y alguno de tus repos tiene un `AGENTS.md`. Claude Code lo lee solo si no hay un `CLAUDE.md` en esa carpeta ni más arriba, y la instancia trae uno. Mira dónde está tu instancia:

- **Al lado de tus repos:** no hay que hacer nada.
- **En la raíz de un repo:** agrega al final de su `CLAUDE.md` una línea con `@AGENTS.md`.
- **En una carpeta con tus repos adentro, o si hay otros `AGENTS.md` en subcarpetas:** abre `/config` y pon «Project instructions» en `claude-md-and-agents-md`. Es un ajuste tuyo, para todos tus proyectos, y Claude Code lo ignora si va en el de un repo ([su documentación](https://code.claude.com/docs/en/memory#agents-md)).

## Después de actualizar: regenerar los writers

Corre `/odd-ws:doctor` (en Codex, `$doctor`; en Pi, `/skill:doctor`). Si una versión cambia la plantilla de los writers, cada `writer-<capa>` sale en AVISO, con el motivo «está en la plantilla v1 y el plugin trae la v2» (o las versiones que toquen). Aplica su arreglo, `--arreglar writer-<capa>`. Si usas Codex, `codex-agentes` sale en FALTA porque sus TOML quedaron atrás: aplica también `--arreglar codex-agentes`. Si usas gentle-shell, lo mismo con `pi-agentes`: aplica `--arreglar pi-agentes`. Regenerar conserva la `description` y los bloques `<!-- instancia:... -->` de cada writer.

Desde la `0.23.0`, en el perfil completo el doctor suma el ítem `writer-sin-capa`, el writer de los archivos que no son de ninguna capa. Al actualizar sale en AVISO («falta `.claude/agents/writer-sin-capa.md`»): aplica `--arreglar writer-sin-capa` y, si usas Codex o gentle-shell, después `--arreglar codex-agentes` o `--arreglar pi-agentes`. El nombre `sin-capa` quedó reservado para ese writer: si tu config tiene una capa `sin-capa`, deja de cargar, y el ítem `config` del doctor sale en FALTA con un `cómo:` que te trae a estos pasos. Renómbrala en `workspace.config.json` y mueve lo que es tuyo al nombre nuevo: `.claude/skills/capa-sin-capa/` (en su `SKILL.md`, cambia `sin-capa` por el nombre nuevo), `.claude/reglas/verificar_sin-capa.py` y `verificar_sin-capa.tests.py`, y `.claude/agents/writer-sin-capa.md`, que después regeneras con `--arreglar writer-<nombre nuevo>`; en su `description` y en su bloque `identidad` el nombre viejo lo cambias tú. Borra `.claude/agents/revisor-sin-capa.md` y, si usas Codex o gentle-shell, `.codex/agents/revisor-sin-capa.toml` o `.pi/agents/revisor-sin-capa.md`, que el doctor no regenera: `/odd-ws:bootstrap` completa la instancia sin pisar lo que ya existe, y crea el revisor con el nombre nuevo y `writer-sin-capa`. Al final, si usas Codex o gentle-shell, `--arreglar codex-agentes` o `--arreglar pi-agentes`.

Desde la `0.39.0`, el nombre `antes-del-codigo` también está reservado, para el primer toque de lo que los criterios piden antes del código (ver [Hooks](hooks.md#lo-que-se-pide-antes-del-código)). Si tu config tiene una capa con ese nombre, el doctor te trae aquí: sigue los mismos pasos con los archivos de esa capa, `.claude/skills/capa-antes-del-codigo/`, `.claude/reglas/verificar_antes-del-codigo.py` y su prueba, `.claude/agents/writer-antes-del-codigo.md` y los `revisor-antes-del-codigo` que borras.

Mientras un writer siga en la plantilla vieja, la compuerta de cierre le pide lo que la plantilla nueva agrega. Por ejemplo, desde la plantilla 2 un writer de la plantilla 1 cierra sin `limites:`, se come el único bloqueo de la compuerta y pasa en el segundo cierre. No se traba, pero cada cierre gasta ese aviso hasta que lo regeneres.

## Después de actualizar: calibrar las reglas que bloquean

Si actualizas desde una versión anterior a la `0.12.0`, este paso es para ti. Desde la `0.12.0`, que trae `reglas.py --calibrar … --guardar`, una regla bloquea solo si está calibrada: ver [Cuándo bloquea una regla](capas-y-reglas.md#cuándo-bloquea-una-regla). Es un corte duro, para los módulos de tus capas y para los paquetes de reglas: al actualizar, todo `bloqueo` llega como aviso, con el motivo `sin calibrar` y el comando a correr, hasta que lo calibres. Ese aviso lo muestra el hook de después de editar. Los hooks de cierre (`writer_stop` y `revisar_turno`) solo muestran los hallazgos junto con un bloqueo, así que un bloqueo que pasó a aviso no les da ninguna señal hasta que la regla se calibre (ver [Hooks](hooks.md#cuándo-corre-cada-uno)). Para que una regla vuelva a bloquear:

1. **Suma su `sembrado`.** En `.claude/reglas/verificar_<capa>.py`, el objeto de la regla en `REGLAS` lleva un atributo `sembrado`: un texto con el defecto que la regla tiene que atrapar. Si la regla mira la ruta del archivo o una extensión que no es la primera de la capa, el `sembrado` lleva también la ruta, relativa al repo y con `/`, porque un texto solo le llega como `sembrado<primera extensión>` en la raíz:

   ```python
   types.SimpleNamespace(id="EJ-02", sembrado={"ruta": "Migrations/0001_alta.sql", "texto": "DROP TABLE t;"})
   ```

   Si el defecto ya pasó en un commit, el `sembrado` puede ser la ubicación de esas líneas, `{"ubicacion": "<repo>:<ruta>@<hash>:<ini>-<fin>"}`, que la calibración lee de git, y puede ser una lista de sembrados, que la regla tiene que atrapar todos. Un `sembrado` con otra forma es lo mismo que no tenerlo (ver [Las formas del `sembrado`](capas-y-reglas.md#cuándo-bloquea-una-regla)). Si el módulo no declara `REGLAS`, declárala; sin ella no se puede calibrar. Una regla de un paquete no se edita en la instancia: su `sembrado` lo declara el autor del paquete, en su repo, con una etiqueta nueva que traes con `/odd-ws:paquetes` (`actualizar`).
2. **Calibra la capa.** Corre, con una carpeta de código real de la capa (o una vacía, si todavía no hay código):

   ```text
   python3 "<plugin_root>/scripts/reglas.py" --calibrar <capa> <carpeta> --guardar
   ```

   El aviso de la regla trae este mismo comando, con el Python de tu máquina, la ruta del plugin y la carpeta ya puestas (la de una regla de la capa que ya se calibró o, si no hay ninguna, la del primer repo de la capa): cópialo y córrelo tal cual desde la raíz de la instancia, después de corregir lo que la regla marca en esa carpeta, porque la calibración cuenta también los archivos sin commitear. Calibra también los paquetes de la capa, cada uno con la huella de su lock; una capa que solo tiene paquetes también se calibra así. La salida dice qué regla puede bloquear y por qué no las demás: sin sembrado, no atrapa su sembrado, tiene aciertos en bloqueo en el corpus o está disputada.
3. **Commitea `.claude/registro/`**, junto con el módulo si le sumaste `sembrado`.

Cada cambio posterior del módulo deja vieja la calibración de su capa, y `actualizar` un paquete a otra etiqueta deja vieja la del paquete, así que se repiten los pasos 2 y 3. Si una regla calibrada bloquea algo que está bien, ábrele una disputa (`.claude/registro/disputas/<ID>.md`, ver [Las disputas](capas-y-reglas.md#las-disputas)): vuelve a avisar hasta que se arregle su chequeo. La prueba de la suite que comprueba los `sembrado` llega solo a las instancias nuevas: en una que ya existe, cópiala de `plugin/plantillas/reglas/verificar.tests.py`.

**Desde la `0.27.0`, una regla que usa ScriptDom lo declara** con `requiere=("scriptdom",)` en su objeto de `REGLAS` (ver [Lo que la regla necesita para correr](capas-y-reglas.md#cuándo-bloquea-una-regla)), y se recalibra con el paso 2. Antes de declararlo, actualiza el plugin en todas las máquinas que usan la instancia: una versión anterior a la `0.27.0` lee como roto un `calibracion.json` con `requiere`, y ahí ninguna regla bloquea.
