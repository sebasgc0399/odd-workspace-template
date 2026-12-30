# Usar odd-ws

**Español** · [English](uso.en.md)

Esta guía es para el día a día. Si todavía no lo instalaste, empieza por el [inicio rápido](../README.md#inicio-rápido).

Todo lo de aquí va con el perfil `controles`, el que te propone el montaje. Los tickets y los agentes que escriben o revisan son del perfil `completo`: están en [Tickets](tickets.md).

Los comandos van como en Claude Code. En Codex, `/odd-ws:graduar` se escribe `$odd-ws:graduar`; en gentle-shell, `/skill:graduar`. En Windows, si usas solo Codex o Pi, escribe `python` donde dice `python3`.

| Tu pregunta | Dónde está la respuesta |
|---|---|
| ¿Por qué frenó a mi agente? | [Qué hacer cuando frena o avisa](#qué-hacer-cuando-frena-o-avisa) |
| ¿Cómo hago que un error no se repita? | [Corrige y gradúa](#corrige-y-gradúa) |
| Mi regla solo avisa, ¿cómo hago que bloquee? | [Hacer que una regla bloquee](#hacer-que-una-regla-bloquee) |
| ¿Cómo lo apago? | [Apagar una regla, un hook o todo](#apagar-una-regla-un-hook-o-todo) |
| No pasa nada, ¿está funcionando? | [Si no corre nada](#si-no-corre-nada) |
| ¿Cómo lo uso con otro CLI? | [Codex](#usarlo-desde-codex) o [gentle-shell](#usarlo-desde-gentle-shell) |

## Dónde vive cada cosa

Todo está en tu carpeta de reglas, la que preparó `/odd-ws:bootstrap` y que tiene `workspace.config.json`. En esta guía y en los mensajes se llama **instancia**: es lo mismo. En tus repos de código no se commitea nada, salvo que pongas la instancia dentro de uno.

Nadie sube la instancia por ti: ponla en un remoto privado, o tus reglas quedan en un solo disco.

| Qué | Qué es | Dónde está |
|---|---|---|
| Capa | Los archivos que comparten reglas, por extensión y por repo. Por ejemplo, `sql` | `layers`, en `workspace.config.json` |
| Chequeo | Una regla que corre sola después de cada edición | `.claude/reglas/verificar_<capa>.py` |
| No-negociables | Las reglas que el agente recibe antes de su primera edición en la capa | `.claude/skills/capa-<capa>/SKILL.md` |
| Matriz | La lista de todas tus reglas, con el origen de cada una | `.claude/reglas/matriz.csv` |
| Calibración | La prueba de cada chequeo contra tu código, que decide si puede bloquear | `.claude/registro/calibracion.json` |
| Rutas | Dónde está cada repo en tu máquina. No se commitea | `workspace.local.json` |

## El día a día

### Corrige y gradúa

Cuando le corrijas al agente algo que no quieres que repita, escribe `/odd-ws:graduar` en esa misma sesión. El agente escribe la regla, la prueba contra tu código y te muestra un ensayo. Este es el ensayo si escribió `fetch` y le pediste usar `cliente.pedir()`. El agente te lo cuenta más corto, y te lo muestra entero si se lo pides:

```text
Ensayo de TS-01: no se escribió nada.

El error, tal cual:
  src/servicios/pedidos.ts
    const respuesta = await fetch(`${URL_API}/pedidos/${id}`);

La regla: llama a la API con cliente.pedir(), no con fetch
Busca `\bfetch\(` en cada línea nueva, solo en src/servicios.
Atrapa el error. Corre en los .ts, .tsx, .mts, .cts, .js, .jsx, .mjs, .cjs, .vue y .svelte. Se probó en «panel»: en 16 archivos salta 3 veces.
Desde ahora bloquea lo nuevo; lo que ya estaba (3 lugares) no se frena:
  src/servicios/clientes.ts:5: const respuesta = await fetch(`${URL_API}/clientes?buscar=…`);
  src/servicios/pedidos.ts:7: const respuesta = await fetch(`${URL_API}/pedidos${filtro}`);
  src/servicios/pedidos.ts:17: const respuesta = await fetch(`${URL_API}/pedidos/${id}/despacho`, {
Si prefieres corregir lo que ya estaba, hazlo y repite el ensayo.
```

Con tu sí queda en un commit de tu instancia, sin push, y tu código no cambia. Si algo falla, todo queda como estaba. Se corre desde la instancia o desde el repo de código, y vale aunque el error no haya llegado a un commit. Antes de decir que sí, mira que el error sea el que corregiste, porque la regla se prueba contra ese texto. Después mira qué va a hacer la regla:

- **Bloquea lo nuevo.** El mismo error en código que ya estaba commiteado no se frena: tu sí lo acepta como viejo, y el ensayo te lo lista. Si son más de 5 lugares, muestra 5 repartidos por toda la lista: mira si alguno es de código que no es tuyo, como `vendor/`, y pide dejar esa carpeta fuera. Si son 10 lugares o más, te hace elegir: acotar la regla, si marca código que está bien, o aceptarlos ([La línea base](capas-y-reglas.md#la-línea-base)).
- **Solo avisa,** si queda algo por corregir. El ensayo dice qué, y lo repites después.
- **Pregunta antes de un `git add`.** Es para un archivo que no debía entrar a un repo, como un JSON de credenciales. Se llama [guard](hooks.md#tus-guards-de-lo-que-entra-a-un-repo).

**Si ningún código puede comprobar la corrección,** no hay ensayo. El agente te propone una línea para el `CLAUDE.md` de ese repo, o su `AGENTS.md` si no tiene `CLAUDE.md`, y con tu sí la escribe ahí, sin commit, para que la revises. Si la línea ya estaba y el agente la incumplió, queda como una regla que se le recuerda antes de escribir en la capa. No frena nada.

El agente no gradúa por su cuenta, aunque a veces te lo recuerde: escribes `/odd-ws:graduar` cuando quieres que una corrección quede. Si lo que corriges es de gusto o de producto, y no algo que se pueda comprobar, muchas veces basta la memoria de tu agente.

Para no empezar de cero, [`/odd-ws:cerrar memorias`](tickets.md#graduar-las-memorias-del-proyecto) propone las reglas que ya están en las memorias del proyecto, y [`/odd-ws:paquetes`](#odd-wspaquetes) trae las de otro repo.

### Qué hacer cuando frena o avisa

Casi siempre, nada: el agente lee el mensaje y lo resuelve. Te toca a ti en tres casos:

- **`guard-comandos pregunta antes de correr el comando:`** El comando necesita tu sí, por ejemplo porque mete un `.env` en un repo. Di que sí solo si es lo que pediste. En Codex llega como un bloqueo, porque ahí un hook no puede preguntar.
- **`odd-ws frenó el comando`.** No corrió, y no hay un permiso para una sola vez. Si lo quieres de verdad, córrelo tú en tu terminal.
- **`odd-ws: 1 problema en …`, sobre algo que está bien.** La regla se equivoca: [corrígela](#apagar-una-regla-un-hook-o-todo).

Para cualquier otro mensaje, búscalo por cómo empieza en [El agente me dice que algo lo frenó](hooks.md#el-agente-me-dice-que-algo-lo-frenó).

### Hacer que una regla bloquee

Calíbrala: un chequeo bloquea cuando atrapa su error y no salta en tu código. `/odd-ws:graduar` ya lo hace por ti. Si después la regla vuelve a avisar, por ejemplo porque editaste a mano el archivo de los chequeos, el aviso lo dice:

```text
odd-ws: 1 aviso en src/servicios/bodegas.ts. El cambio ya quedó escrito y no se frenó nada; el agente corrige lo que sea suyo.
- línea 11, «const respuesta = await fetch(…)»: llama a la API con cliente.pedir(), no con fetch (TS-01)
TS-01 debería frenar y hoy solo avisa: cambió su código y falta probarla otra vez.
Para que frene, corrige lo de arriba y después corre /odd-ws:doctor y acepta que la pruebe otra vez.
```

1. Corrige primero lo que marcó. La prueba lee el código como está en el disco, y ese error contaría en contra.
2. Corre `/odd-ws:doctor` y acepta el arreglo de `linea-base`.
3. Commitea `.claude/registro/` en la instancia. Hasta que lo hagas, `/odd-ws:graduar` no guarda otro chequeo.

Las condiciones exactas están en [Cuándo bloquea una regla](capas-y-reglas.md#cuándo-bloquea-una-regla), y cuánto frenan tus reglas, en [Medir si funciona](capas-y-reglas.md#medir-si-funciona).

### Apagar una regla, un hook o todo

Elige lo más chico que te sirva:

- **Una regla que bloquea algo correcto.** Díselo al agente y pídele que la corrija con `/odd-ws:graduar`: te muestra el cambio y, con tu sí, queda corregida y sigue bloqueando. Si la regla ya no va, pídele que la retire. Y si no puedes arreglarla ahora, abre una [disputa](capas-y-reglas.md#las-disputas): la regla solo avisa hasta que la cierres, también de los errores de verdad.
- **Un hook,** que es un script que el CLI corre solo antes o después de cada acción del agente. Pon su nombre en `workspace.config.json`: `"disabled_hooks": ["revisar_turno"]`. Los nombres y lo que deja pasar cada uno están en [Apagar un hook](hooks.md#apagar-un-hook).
- **Todo.** Ve a [Desinstalar](#desinstalar).

### Si no corre nada

Si no pasa nada, o si el agente repitió un error que ya tiene regla, corre `/odd-ws:doctor` en la carpeta donde estás trabajando.

- **Acabas de instalarlo.** Instalar no crea nada: falta correr `/odd-ws:bootstrap` ([Inicio rápido](../README.md#inicio-rápido)).
- **El comando no existe.** El plugin no está en esa carpeta: en Claude Code se instala también en cada repo, y un worktree cuenta como otra carpeta ([Reglas de la instalación](#reglas-de-la-instalación)). Si la sesión ya estaba abierta cuando lo instalaste, corre `/reload-plugins`.
- **El doctor marca `config` en FALTA.** Con la config rota, tus reglas no corren. La fila dice qué corregir en `workspace.config.json` o en `workspace.local.json`: lo arreglas tú y corres otra vez el doctor. Si solo falta la carpeta de un repo, corren en los demás.
- **El doctor marca `capas-cobertura`.** El archivo puede no ser de ninguna capa: suma su extensión a una. O renombraste, en tu código, la carpeta que miraba una capa o una regla: la fila dice cuál, y cómo corregirla.
- **Moviste o renombraste la carpeta de la instancia.** [Dile a odd-ws dónde quedó](mudanza.md#si-solo-moviste-la-carpeta).
- **El doctor marca `registro-repos`.** Los hooks no saben de qué instancia es tu repo. Corre el comando que te da ([Desde un repo de código](hooks.md#desde-un-repo-de-código)).
- **El doctor marca `linea-base`.** Esa regla hoy solo avisa: la fila dice por qué.
- **Dice que «esta máquina no ha aceptado» las reglas.** Es una protección: son código de quien las escribió, y corren con tus permisos. Si confías en esa carpeta, acéptalas con el doctor. Si no, no hagas nada.
- **Usas Codex.** Confía los hooks desde `/hooks`: sin eso no corren.
- **Todo está en orden.** La regla busca otra forma del error. Corrígele ese caso al agente y corre `/odd-ws:graduar`.

### Lo que tus reglas no frenan

- **La edición ya está escrita cuando el chequeo la bloquea.** El mensaje le pide al agente que la corrija. Al terminar el turno hay una vuelta más y, si sigue mal, el turno cierra igual.
- **Corren en la sesión del agente.** No miran lo que editas y commiteas sin él. Para el CI de tu repo hay otra guía: [Los chequeos en el CI](ci.md).
- **No miran un archivo sin capa** ni uno que git ignora.
- **No detienen a un agente que las esquiva a propósito.** Para eso está el sandbox de tu sistema.

## Skills

| Comando | Cuándo usarla | Quién la dispara |
|---|---|---|
| `/odd-ws:bootstrap` | Para crear la instancia o completarla | Solo tú |
| `/odd-ws:doctor` | Cuando algo no corre, al estrenar máquina o después de actualizar | Tú o el agente |
| `/odd-ws:graduar` | Cuando corriges algo que no quieres ver de nuevo | Solo tú |
| `/odd-ws:paquetes` | Para traer, actualizar o sacar las reglas de otro repo | Solo tú |
| `/odd-ws:enlaces` | Para revisar o abrir los enlaces de un `.md` | Tú o el agente |
| `/odd-ws:conocimiento` | Para encontrar docs vencidos o con enlaces rotos | Solo tú |
| [`/odd-ws:cerrar memorias`](tickets.md#graduar-las-memorias-del-proyecto) | Para volver reglas las memorias del proyecto | Solo tú |
| [`/odd-ws:abrir`](tickets.md#abrir-un-ticket) | Al empezar un ticket | Solo tú |
| [`/odd-ws:revisar`](tickets.md#revisar-antes-del-commit) | Antes de commitear un cambio de un ticket | Tú o el agente |
| [`/odd-ws:cerrar`](tickets.md#cerrar-un-ticket) | Al terminar un ticket | Solo tú |

Las tres últimas son del perfil `completo`. «Solo tú» quiere decir que el agente no la dispara por su cuenta, aunque Codex no respeta esa marca. Todas las de esta guía te muestran lo que van a escribir y esperan tu sí.

### `/odd-ws:bootstrap`

Crea la instancia, o completa la que ya existe sin pisar ningún archivo. Te dice qué va a vigilar, en qué repos y qué hace desde hoy, y te hace una sola pregunta. Puedes corregirlo con tus palabras («también el CSS», «ese repo no»):

- **Los repos.** Propone los de tu `.code-workspace`, o los que están al lado de la carpeta: los que se llaman parecido y, si ninguno se parece, todos. Pregunta solo si no encuentra ninguno o si hay más de cuatro.
- **La carpeta.** Usa una aparte, al lado de tus repos. En la raíz de un repo de código te pregunta antes: ahí, sus archivos entran al historial de ese repo, también un `.claude/settings.json` que le enciende odd-ws a quien lo baje, y si ya usa husky, lefthook o pre-commit, [falta llamar al pre-commit de odd-ws desde ahí](hooks.md#si-ya-usas-husky-lefthook-o-pre-commit). En una subcarpeta de un repo se queda sin su propio git, sin su pre-commit y sin el primer commit.
- **Las capas,** una por cada lenguaje con al menos el 10 % del código de un repo. Los `.vue` y `.svelte` van con TypeScript o JavaScript. Te nombra lo que deja sin vigilar, también el YAML y los Dockerfile, y anota en `sin_capa` lo que el doctor te avisaría después.
- **El perfil** es `controles`. Si quieres tickets, o agentes que escriban y revisen, pídelo: es `completo`. Se puede pasar después, pero no volver.

Tu sí cubre el primer commit de la instancia, sin push, y encender odd-ws en cada repo, con `claude plugin install … --scope local`, salvo en uno que lo tenga apagado en su configuración. Si se corta, el mismo comando termina lo que falta. Al final corre el doctor y te muestra solo lo que falta.

Si un repo ya tiene reglas escritas (un `CLAUDE.md`, un `CONTRIBUTING`), ahí están bien: el agente las lee y casi siempre las cumple. Te ofrece un chequeo solo para las que un código puede comprobar y que no tienen vuelta atrás, como borrar datos o publicar una clave, o que el agente ya incumplió. Vuelve a correrlo si sumas una capa a `workspace.config.json`: crea lo que falta.

Otras claves de ese archivo que puedes cambiar:

| Clave | Qué cambia |
|---|---|
| `repos.<repo>.agent_readonly` | Con `true`, el agente pregunta antes de todo git que no sea de lectura en ese repo, salvo `fetch` y `worktree add`, y antes de un `gh` que no sea de lectura. |
| `ask_before_commit` | Con `true`, las skills te piden otro sí antes de cada commit en la instancia. En `graduar`, el sí al ensayo ya cubre el commit. |
| `disabled_hooks` | Los hooks que no corren. |
| `sin_capa` | Las extensiones que van sin capa a propósito, como `[".png", ".xml"]`. El doctor deja de avisarte de ellas. |
| `porque_al_editar` | Con `"apagado"`, el agente ya no te pregunta antes de tocar una desviación conocida. Por defecto es `"indice"`, que sí pregunta. |

### `/odd-ws:doctor`

Te dice qué falta en tu máquina y en la instancia, y cuántas cosas están en orden. Si las quieres ver todas, pídele la salida completa (`--todo`). Una FALTA hay que arreglarla; un AVISO lo decides tú. Si la fila trae `arreglo:`, el agente lo aplica con tu sí. Si solo trae `cómo:`, te toca a ti.

Estos avisos piden una decisión:

- **`linea-base`:** hay reglas que deberían frenar y hoy solo avisan. Dice cuáles, por qué y qué hacer con cada una. Si cambió su código, acepta el arreglo, que la prueba otra vez, y commitea `.claude/registro/`.
- **`capas-cobertura`:** hay archivos versionados que ninguna regla mira. Suma su extensión a una capa si es código, o a `sin_capa` si no lo es. Las reglas de seguridad (`.rules`, `.rego`) nunca van en `sin_capa`: dales una capa propia.
- **`hooks-fallas`:** un hook falló y dejó pasar lo que le tocaba revisar. Ve a [Si un hook falla](hooks.md#si-un-hook-falla).
- **`plugin-root`:** al commitear en la instancia sale «no se encuentra el plugin odd-ws». Acepta su arreglo, que anota dónde está en esta máquina.
- **`instancia-hooks`:** el pre-commit de la instancia no corre. Si ya usas husky, lefthook o pre-commit, el `cómo:` trae la línea que lo llama desde ahí.
- **`hooks-de-repos`:** un repo tiene hooks propios, como un formateador. Corren solo si abres la sesión en ese repo, no en la instancia.
- **`plantillas`:** el plugin cambió un archivo que la instancia copió. Ve a [Actualizar](actualizar.md#después-de-actualizar-las-plantillas-de-la-instancia).

### `/odd-ws:conocimiento`

Revisa los docs de tu proyecto y te lista los problemas: enlaces rotos, docs que el índice no nombra, docs vencidos (los que llevan `verificado: AAAA-MM-DD` en el frontmatter, el bloque entre `---` del comienzo, y pasaron 90 días) y citas `ruta:línea` que ya no existen. Solo lee.

Antes, dile dónde están en `workspace.config.json`. Son rutas dentro de la instancia: no puede mirar los docs de un repo de código.

```json
"knowledge": {"docs": "docs", "index": "CLAUDE.md"}
```

### `/odd-ws:enlaces`

Lista los enlaces de un `.md`, con los rotos aparte, y abre el que elijas. Pásale la ruta, por ejemplo `/odd-ws:enlaces docs/guia.md`, o el id de un ticket.

Marca con `(ruta de la máquina)` los que solo sirven en tu computador, como `C:\…` o `~/…`. En una sesión remota no abre nada y te deja la ruta.

### `/odd-ws:paquetes`

Trae las reglas de una capa desde otro repo git, fijadas a una etiqueta. Te pide la URL, la etiqueta y la capa, y te muestra el plan. Lee el código copiado antes del commit, porque corre con tus permisos, y calíbralo: hasta entonces, sus reglas solo avisan. El detalle, y cómo publicar uno, está en [Paquetes de reglas](capas-y-reglas.md#paquetes-de-reglas).

## El perfil `controles`

Trae los hooks, las reglas por capa y el doctor. Cómo trabajas y quién revisa lo decides tú. `/odd-ws:abrir`, `/odd-ws:revisar` y el cierre de un ticket no aplican: lo dicen y se detienen.

Lo fija `"profile": "controles"` en `workspace.config.json`. Sin esa clave, el perfil es `completo`.

**Si usas gentle-ai,** la revisión sigue siendo la suya ([cómo se reparten el trabajo](#junto-a-gentle-ai-y-engram)).

### Pasar a `completo`

Pasa si quieres [una carpeta por tarea, y agentes que escriben y revisan](tickets.md). No hay un comando para volver: lo que el bootstrap crea para `completo` (la carpeta de tickets, los agentes, las skills) lo borrarías a mano.

1. Quita `"profile": "controles"` de `workspace.config.json` y commitea ese cambio.
2. Borra el `CLAUDE.md` de la raíz de la instancia. Si lo editaste, guarda antes tus cambios.
3. Corre `/odd-ws:bootstrap`. Crea lo que falta y no toca tus reglas.

## Usarlo en otro proyecto

Cada proyecto puede tener su propia carpeta de reglas. Crea una nueva y sigue el [inicio rápido](../README.md#inicio-rápido), con un comando más antes de `claude plugin install`:

```text
claude plugin marketplace update odd-ws
```

Sin él, Claude Code instala la versión que tu máquina ya tenía guardada, que puede ser vieja.

**¿Instalaste odd-ws antes de la `0.77.0`?** En esa máquina se llama `odd-ws@odd-workspace-template`. Sigue con ese nombre también aquí: los comandos de un nombre no actualizan los proyectos instalados con el otro, y aun así contestan que está al día. En el paso 1 del inicio rápido, en vez de los comandos `claude plugin`, corre estos:

```text
claude plugin marketplace update odd-workspace-template
claude plugin install odd-ws@odd-workspace-template --scope project
```

Así todos tus proyectos se actualizan con [los mismos comandos](actualizar.md#si-lo-instalaste-antes-de-la-0770).

## Usarlo desde Codex

Es [experimental](../README.md#dónde-funciona). Codex usa la misma instancia y las mismas reglas. Las skills se llaman con `$` y su nombre completo, como `$odd-ws:graduar`.

1. **Instala el plugin en Codex:**

   ```text
   codex plugin marketplace add sebasgc0399/odd-ws --ref odd-ws--v0.77.0
   codex plugin add odd-ws@odd-ws
   ```

   Con `--ref` se queda en esa versión. Sin eso, Codex actualiza `odd-ws` solo al abrirse, y sus hooks dejan de correr sin que lo hayas decidido.
2. **Abre `codex` en la carpeta de reglas y confía los hooks.** Puede ser la que ya tienes, o una nueva al lado de tu repo, como `mi-repo-ws`. Acepta confiar en la carpeta y en los hooks de `odd-ws` cuando te lo pida, o desde `/hooks`. Sin esa confianza no corren, y Codex la vuelve a pedir cada vez que actualizas.
3. **Prepara la instancia:**
   - **Si es nueva,** corre `$odd-ws:bootstrap` y dile que usas Codex.
   - **Si ya existe,** pon los dos CLI en `workspace.config.json`, `"hosts": ["claude-code", "codex"]`. Después corre `$odd-ws:doctor` y acepta el arreglo `codex-config`. En `completo`, también `codex-agentes`. Al terminar, cierra Codex y ábrelo otra vez.
4. **Si tenías una sesión abierta en tu repo, ciérrala y retómala.** Hasta entonces no recibe las skills ni los chequeos.

Dos cosas cambian. Lo que en Claude Code te pregunta, en Codex se bloquea, y lo corres tú a mano. Y si Python no arranca, todo pasa sin chequeo. El resto está en [Lo que cada CLI no permite](hooks.md#lo-que-cada-cli-no-permite). Los writers piden más configuración: [Writers en Codex](tickets.md#writers-en-codex).

## Usarlo desde gentle-shell

gentle-shell es Pi con subagentes. Es [experimental](../README.md#dónde-funciona). Usa la misma instancia y las mismas reglas, y las skills se llaman con `/skill:`, como `/skill:graduar`.

1. **Instala gentle-shell y el paquete de `odd-ws`.** Necesitas `npm` en el PATH.

   ```text
   npm i -g gentle-pi
   gentle-shell install git:github.com/sebasgc0399/odd-ws@odd-ws--v0.77.0
   ```

   Si abres gentle-shell con `--link`, instala con `gentle-shell --link install …`.
2. **Prepara la instancia.** Abre gentle-shell en la carpeta de reglas, la que ya tienes o una nueva al lado de tu repo, como `mi-repo-ws`:
   - **Si es nueva,** corre `/skill:bootstrap` y dile que usas Pi.
   - **Si ya existe,** pon Pi en `workspace.config.json`: `"hosts": ["claude-code", "pi"]`.
3. **Corre `/skill:doctor`.** Si marca `pi-confianza`, corre `/trust`: sin esa confianza no llegan las skills de la instancia. En `completo`, acepta el arreglo `pi-agentes`.
4. **Si tenías una sesión abierta en tu repo, ciérrala y retómala.** Hasta entonces no recibe las skills ni los chequeos.

Los guards cubren sus herramientas de shell: `bash`, `bash_background`, `monitor` y `powershell`.

**Si el doctor no arranca,** córrelo a mano desde la raíz de la instancia: `python3 <paquete>/plugin/scripts/doctor.py`. `<paquete>` es `~/.gentle-shell/agent/git/github.com/sebasgc0399/odd-ws`. Con `--link`, empieza con `~/.pi/agent`.

Antes de lanzar un writer, lee [Writers en gentle-shell](tickets.md#writers-en-gentle-shell).

## Junto a gentle-ai y engram

Si no usas [gentle-ai](https://github.com/Gentleman-Programming/gentle-ai) ni [engram](https://github.com/Gentleman-Programming/engram), sáltate esta sección. `odd-ws` no reemplaza a ninguno de los dos, y ninguno es obligatorio:

| Herramienta | De qué se encarga |
|---|---|
| gentle-ai | Cómo trabaja el agente: el flujo, la delegación y la revisión |
| engram | Qué recuerda el agente entre sesiones |
| odd-ws | Qué se exige en cada proyecto: las reglas y los chequeos |

- **Con engram,** `/odd-ws:cerrar memorias` lee las memorias del proyecto y te muestra cuáles vale la pena convertir en reglas.
- **Con gentle-ai y el perfil `controles`,** la revisión sigue siendo la suya. El doctor te avisa si está apagada en uno de tus repos (`rdd-<repo>`), porque ahí nadie más revisa.
- **Con gentle-ai y el perfil `completo`,** revisa `odd-ws`. El doctor te propone apagar la revisión automática de gentle-ai solo en el clon de la instancia, con tu sí (`--arreglar rdd`). En tus repos de código no la toca: te avisa si sigue encendida.

## Requisitos de la máquina

Necesitas Python, Git y tu CLI, en las versiones del [README](../README.md#instalación). `/odd-ws:doctor` revisa cada uno.

**En Windows, revisa `python3`:** si un comando de esta guía abre la Store en vez de correr, mira qué Python instalar en [Si Python no arranca](hooks.md#si-python-no-arranca).

Lo demás es opcional:

| Herramienta | Para qué |
|---|---|
| PowerShell | Las reglas que analizan T-SQL. Sin él no encuentran nada, y el doctor lo marca si una regla calibrada lo pide. |
| Un `credential.helper` de git | Empujar a GitHub sin escribir la clave. |
| gentle-ai 4.2.0, engram 3.5.0 y jq | Ningún hook los necesita. Si los usas, esas son las versiones mínimas; si no, el doctor no avisa. |

## Reglas de la instalación

En Claude Code, el plugin se instala por carpeta:

- **En la instancia, con `--scope project`.** Sin esa opción queda para tu usuario, y los hooks corren en todos tus proyectos.
- **En cada repo de código, con `--scope local`.** Así los hooks corren en una sesión abierta en el repo, y no se versiona nada en él. El bootstrap lo hace con tu sí. Para hacerlo después, corre esto en el repo, y en cada worktree donde abras una sesión:

  ```text
  claude plugin install odd-ws@odd-ws --scope local
  ```

  En una sesión que ya estaba abierta ahí, corre después `/reload-plugins`. Si instalaste odd-ws antes de la `0.77.0`, usa `odd-ws@odd-workspace-template`: [tu nombre es ese](actualizar.md#si-lo-instalaste-antes-de-la-0770).

Además, cada repo tiene que estar en `~/.odd-ws/instancias.json`, que le dice a los hooks cuál es su instancia. Lo escribe el bootstrap y, si falta, el doctor te da el comando en `registro-repos` ([Desde un repo de código](hooks.md#desde-un-repo-de-código)).

También puedes trabajar desde la instancia: abre la sesión ahí con `claude --add-dir <repo>`, o en VS Code pon la carpeta de la instancia primero en el `.code-workspace`. Las sesiones de un ticket tienen sus propias reglas: [Abrir la sesión de un ticket](tickets.md#abrir-la-sesión-de-un-ticket).

## Desinstalar

Tus reglas y tus tickets son archivos de tu instancia: se quedan. Si le preguntas al agente cómo quitar odd-ws, `/odd-ws:doctor` hace los pasos 1 y 2 con un solo sí, y te da el comando del 3.

**Si tienes otra instancia,** haz solo el paso 1 y el `uninstall` de Claude Code en esta y en sus repos, y borra solo las entradas de esta en `~/.odd-ws/instancias.json` y en `~/.odd-ws/aceptadas.json`. Lo demás lo comparten.

Si es la única, sigue este orden:

1. **Suelta el pre-commit de la instancia:** `git -C <instancia> config --unset core.hooksPath .githooks`. Sin el plugin, ese hook frena todos sus commits. Si lo llama husky, lefthook o pre-commit, quita también esa línea.
2. **Quita el plugin** y reinicia las sesiones abiertas:

   | CLI | Comandos |
   |---|---|
   | Claude Code | `claude plugin uninstall odd-ws@odd-ws --scope project` en la instancia, y con `--scope local` en cada repo y worktree donde esté. Al final, `claude plugin marketplace remove odd-ws` |
   | Codex | `codex plugin remove odd-ws@odd-ws` y `codex plugin marketplace remove odd-ws` |
   | gentle-shell (Pi) | `gentle-shell remove <la fuente que instalaste>`, con `--link` si la instalaste así |

   **Si lo instalaste antes de la `0.77.0`,** en esos comandos van los nombres viejos: `odd-ws@odd-workspace-template` y, para el marketplace, `odd-workspace-template`. Si tienes los dos, quita los dos.

   En Claude Code, `claude plugin list --json` dice en qué carpetas está (`projectPath`) y con qué `scope`. Si quitas antes el marketplace, `odd-ws` queda en el `enabledPlugins` de cada repo y lo borras a mano.
3. **Borra tú lo que queda en tu carpeta de usuario** (al agente se lo frena el guard mientras su sesión siga abierta):

   ```bash
   rm -rf ~/.odd-ws/instancias.json ~/.odd-ws/instancias.json.candado ~/.odd-ws/aceptadas.json ~/.odd-ws/aceptadas.json.candado ~/.odd-ws/sin-python ~/.odd-ws/memorias ~/.claude/plugins/cache/odd-ws ~/.claude/plugins/cache/odd-workspace-template
   ```

   En PowerShell:

   ```powershell
   Remove-Item -Recurse -Force -ErrorAction Ignore ~/.odd-ws/instancias.json, ~/.odd-ws/instancias.json.candado, ~/.odd-ws/aceptadas.json, ~/.odd-ws/aceptadas.json.candado, ~/.odd-ws/sin-python, ~/.odd-ws/memorias, ~/.claude/plugins/cache/odd-ws, ~/.claude/plugins/cache/odd-workspace-template
   ```

   Con Codex, borra también las tablas `[hooks.state."odd-ws@…"]` de `~/.codex/config.toml`.

**Si tu instancia está dentro de tu repo de código,** quedan ahí `.claude/`, `.githooks/`, `workspace.config.json`, `workspace.local.json`, unas líneas en `.gitattributes` y `.gitignore`, y su `CLAUDE.md`. Borra lo que no quieras, y mira antes si `.claude/` tiene algo tuyo.

**No borres sin mirar** `~/.odd-ws/denylist.txt`, que escribiste tú, ni el `.claude/settings.local.json` de un repo, que puede tener otras claves tuyas.

**Después,** ningún guard ni chequeo corre solo. Las pruebas de tus reglas corren a mano (`python3 .claude/reglas/verificar_<capa>.tests.py`), salvo las que importan `odd_ws`. En una instancia de equipo, si solo te vas tú, no commitees el cambio de su `.claude/settings.json`.

El detalle de cada pieza está en [`Doc/diseno.md`](diseno.md): [Bootstrap](diseno.md#bootstrap-bootstrappy-t8), [el doctor](diseno.md#6-fuera-del-plugin), [graduar](diseno.md#graduar-sin-ticket-graduar), [el perfil `controles`](diseno.md#el-perfil-controles-profile-i62), [Codex](diseno.md#empaquetado-para-codex-codex-pluginpluginjson-y-hookshookscodexjson-f1c) y [Pi](diseno.md#shim-de-pi-pluginshim-hookshookspijson-f2b).
