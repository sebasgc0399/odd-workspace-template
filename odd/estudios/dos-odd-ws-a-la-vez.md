# Dos odd-ws a la vez (I148)

Estudio del 2026-12-09, para la R42 (S6, T4). No cambia código: prepara el chequeo del doctor que pide la I148.
Fuentes: la documentación de Claude Code consultada el 2026-12-09 ([plugin loading](https://code.claude.com/docs/en/plugins/loading)); el CLI instalado, 2.1.337; cuatro corridas de `claude -p` con plugins de prueba; el código de odd-ws, y el transcript de la sesión que preparó el rodaje del 2026-12-07. Base: odd-ws `0.40.0`, rama `feat/r42-proyecto-personal`, commit `6844f36`.

Cómo leer las citas: `doctor` es `plugin/scripts/doctor.py`; `raiz` es `plugin/scripts/odd_ws/raiz_del_plugin.py`; `capa` es `plugin/scripts/verificar_capa.py`; `pre-commit` es `plugin/plantillas/pre-commit`. Las líneas son las de `6844f36`: otras tareas de esta ronda tocan `doctor.py`, y ahí pueden correrse.

## La pregunta

La I148 pide que el doctor avise cuando hay dos copias de odd-ws activas en la misma sesión, por ejemplo la instalada y un clon que se está probando. Su origen: en el rodaje, «la copia vieja instalada se cargaba junto al clon» y hubo que apagarla con `enabledPlugins` en la raíz y en la plantilla del ticket. Antes de escribir el chequeo hay que saber tres cosas: cómo decide odd-ws qué copia de sí mismo corre, qué hace Claude Code con dos copias del mismo plugin, y qué de eso puede ver el doctor.

## La respuesta corta

**Con el mismo nombre, Claude Code no deja correr los hooks de dos copias.** Una copia cargada con `--plugin-dir` reemplaza en silencio a la instalada del mismo nombre, y entre dos copias de `--plugin-dir` con el mismo nombre, los hooks son solo de la primera. Dos copias corren sus hooks a la vez solo si sus manifiestos tienen nombres distintos.

**odd-ws sí puede partirse en dos, pero no en los hooks.** El pre-commit de la instancia corre la copia que anota `plugin_root` en `workspace.local.json`, que puede ser otra que la de la sesión, y nada lo corrige cuando una de las dos es un clon.

**En el rodaje no se vio una carga doble.** La instalada se apagó por prevención, 14 s después del bootstrap, y según la documentación tampoco se habría cargado.

Confianza: alta en lo de Claude Code (la documentación y la prueba) y en lo del código; media en lo del rodaje (un transcript, sin log de `--debug`).

## La evidencia

### 1. Cómo elige odd-ws su copia

Hay dos caminos, y no se miran entre sí.

- **Los hooks y las skills** corren desde la copia que cargó Claude Code: los comandos de `plugin/hooks/hooks.json` (líneas 7 a 63) y los de las skills (por ejemplo, `plugin/skills/doctor/SKILL.md:11`) usan `${CLAUDE_PLUGIN_ROOT}`. La instancia no tiene hooks propios: el bootstrap solo escribe `enabledPlugins` en `.claude/settings.json` y en la plantilla del ticket (`plugin/scripts/bootstrap_instalacion.py:20-26`). Ninguna variable `ODD_WS_*` elige copia: las cinco que existen (`ODD_WS_DENYLIST`, `ODD_WS_HILOS`, `ODD_WS_PRUEBA`, `ODD_WS_PRUEBA_MARCAS`, `ODD_WS_DENTRO_DEL_CUPO`) son de otra cosa.
- **El pre-commit de git** no tiene `CLAUDE_PLUGIN_ROOT`: lee `plugin_root` de `workspace.local.json` (pre-commit:17-23) y corre `pre_commit.py` de esa carpeta (pre-commit:30), salvo que haya copia de emergencia en `.claude/plugin` (pre-commit:14-15). El `CLAUDE.md` de la instancia también lo usa, para `writer_stop.py --solapes` (`plugin/plantillas/CLAUDE.md:52-54`).

Quién escribe `plugin_root`:

- El bootstrap, con la copia que lo corre (`plugin/scripts/bootstrap.py:60` y `:267`).
- El arreglo `--arreglar plugin-root` del doctor, con la copia que corre el doctor (doctor:206, :292-293).
- El inicio de sesión, con `seguir_al_vigente` (capa:1245), solo cuando la copia anotada y la de la sesión son dos versiones de la caché: carpetas con nombre de versión y el mismo padre (raiz:44-47).

Así que sí: **los hooks de una sesión pueden correr una copia y el pre-commit otra.** Lo comprobé llamando a `seguir_al_vigente` sobre instancias falsas en el scratch:

| `plugin_root` anotado | Copia de la sesión | ¿Lo corrige el inicio de sesión? |
|---|---|---|
| la caché, `0.34.0` | un clon, `<clon>/plugin` | No: queda en la `0.34.0` |
| un clon, `<clon>/plugin` | la caché, `0.40.0` | No: queda en el clon |
| la caché, `0.34.0` | la caché, `0.40.0` | Sí, con el aviso de la versión vigente |

El doctor ya ve ese desfase: `plugin-root` da FALTA con «plugin_root = … es otra copia del plugin; el doctor corre desde …» (doctor:300-302). Pero su arreglo anota la copia que corre el doctor, sea cual sea: con un clon en prueba, el pre-commit queda en el clon, y cuando vuelves a la instalada nada lo devuelve (la fila 2).

### 2. Lo que dice la documentación de Claude Code

De [plugin loading](https://code.claude.com/docs/en/plugins/loading), citado tal cual:

- **El nombre que cuenta** («Find where a plugin came from»): una copia de `--plugin-dir` tiene el id `<name>@inline`, con el `name` de su manifiesto, y está «On for the session unless the manifest sets `defaultEnabled: false` or a settings file sets `"<name>@inline": false`».
- **La instalada contra la de `--plugin-dir`** («Name conflicts», punto 2): «It replaces a same-named installed marketplace plugin or skills-directory plugin». Para la instalada: «replaced silently. `claude plugin list` still shows the marketplace row as enabled, because that row reflects your settings. Only the log Claude Code writes under `~/.claude/debug/` when you start with `--debug` records `Plugin "<name>" from --plugin-dir overrides installed version`». Y: «Because the order compares manifest names».
- **Dos instaladas con el mismo nombre** («Hooks when two enabled plugins share a name»): «both appear as enabled in `/plugin`, but the hooks of one of them are left out». La pestaña **Errors** de `/plugin` lo dice con una nota que empieza «Its hooks.json hooks do not run» (desde la 2.1.296).
- **Apagar la de prueba** («Keep a session-only plugin from loading»): `"enabledPlugins": {"<name>@inline": false}`; así carga la instalada.
- **Habilitada en el proyecto, pero no instalada ahí** («Enabled in project settings but not installed»): «By default, a plugin enabled only in your project's `.claude/settings.json` doesn't load at session start until you install it on your machine». La instalación con `--scope project` se repite «in each of your clones».
- **Dónde vive cada copia** («In-place and copied plugins», «Find plugins on disk»): la de `--plugin-dir` carga en sitio; la instalada, desde `cache/<marketplace>/<plugin>/<version>/`, y `${CLAUDE_PLUGIN_ROOT}` apunta ahí.

### 3. La prueba con `claude -p`

Claude Code 2.1.337 en Windows, desde una carpeta vacía del scratch, fuera de todo repo y de toda instancia, sin instalar ni habilitar nada y sin tocar ningún `settings.json`. Tres plugins de prueba: A y B con el manifiesto `odd-sonda`, y C con `odd-sonda-clon`. Cada uno tiene un hook SessionStart y uno UserPromptSubmit que anotan en un archivo del scratch su copia, `CLAUDE_PLUGIN_ROOT` y `CLAUDE_PLUGIN_DATA`; A y B tienen además una skill `quien`. Cada corrida:

```
claude -p "responde solo: ok" --plugin-dir <scratch>/plugins/<X> --plugin-dir <scratch>/plugins/<Y> \
  --permission-mode default --setting-sources project --strict-mcp-config --no-session-persistence \
  --model haiku --max-turns 2 --output-format json --debug-file <scratch>/corrida<N>-debug.log
```

`--setting-sources project` y `--strict-mcp-config` dejan fuera tus hooks, plugins y servidores MCP, y las variables `CLAUDE*` se quitaron del entorno. `--debug-file` es `--debug` con el log en el scratch. Las cuatro corridas costaron 0,01 USD en total.

| Corrida | `--plugin-dir` | Hooks que corrieron | Lo que dice el log |
|---|---|---|---|
| 1 | A, B (mismo nombre) | solo los de A, los dos eventos | lee los dos `hooks.json`, carga los dos plugins y luego: «Skipping duplicate hook registration for plugin "odd-sonda" from odd-sonda@inline - already registered from another source» |
| 2 | B, A (mismo nombre) | solo los de B | lo mismo: gana el primero de la línea de comandos |
| 3 | A, C (nombres distintos) | los de A y los de C, los dos eventos, en paralelo (los SessionStart con 41 ms de diferencia) | nada sobre duplicados |
| 4 | B, A, con una skill cada uno | solo los de B | «Total plugin skills loaded: 2 (0 duplicate/user-owned entries skipped)»: las skills de las dos copias sí cargan |

Además, sin llamar al modelo:

- `claude --plugin-dir A --plugin-dir B plugin list` muestra **dos filas** `odd-sonda@inline`, cada una con su `Path` y «Status: ✔ loaded», aunque solo corren los hooks de una. Con A y C, una fila `odd-sonda@inline` y otra `odd-sonda-clon@inline`.
- `claude --plugin-dir B --plugin-dir A plugin details odd-sonda@inline` muestra un solo inventario, sin decir de qué carpeta.
- `CLAUDE_PLUGIN_ROOT` es la carpeta en sitio de cada copia, y `CLAUDE_PLUGIN_DATA` es `~/.claude/plugins/data/<name>-inline`, otra carpeta que la de la instalada, como ya decía `Doc/diseno.md:1791`. Claude Code la crea al arrancar aunque el hook no la use: las corridas dejaron `odd-sonda-inline` y `odd-sonda-clon-inline`, vacías.

**Lo que prueba.** Con el mismo nombre, las dos copias aparecen como cargadas, pero los hooks son de una sola, sin aviso fuera del log de `--debug`. Con nombres distintos son dos plugins y corren todos sus hooks: cada guard de odd-ws correría dos veces. Y entre dos copias con el mismo nombre, las skills de las dos llegan a la sesión: `/odd-ws:doctor` podría correr desde una copia mientras los hooks corren desde la otra.

**Lo que no prueba.** La instalada contra la de `--plugin-dir`: probarlo pedía habilitar en la prueba una instalación tuya, y eso quedó fuera de los límites del estudio. Eso lo dice la documentación. Tampoco muestra el panel `/plugin` interactivo ni su pestaña **Errors**, ni qué skill elige el modelo cuando hay dos con el mismo nombre.

### 4. Lo que pasó en el rodaje

El transcript de la sesión que armó el rodaje (Claude Code 2.1.336 y 2.1.337, con el clon de la `0.34.0` cargado con `--plugin-dir`) cuenta esto:

1. El bootstrap de la instancia de demo corrió desde el clon, así que `plugin_root` quedó en el clon. La hipótesis principal del orquestador, un `plugin_root` que apunta a la copia instalada, no aplica a este rodaje.
2. 14 s después, antes de cualquier toma, el agente puso `"odd-ws@odd-workspace-template": false` en la raíz y en la plantilla del ticket. Su razonamiento fue que la instalada «podría cargarse junto al clon», y seguía la receta de un rodaje anterior, que ya apagaba el plugin en la instancia. No hubo una prueba ni una observación de la carga doble.
3. El resumen de fricciones del final lo convirtió en «se cargaba junto al clon», y de ahí salió la I148.

La copia «vieja» era además una instalación con `--scope project` de otra carpeta: el registro de instalaciones de hoy no tiene ninguna de odd-ws para la carpeta de la demo. Según la documentación (la sección 2), no se habría cargado ahí; y si se hubiera cargado, el clon la habría reemplazado. El apagado no hacía daño, pero tampoco hacía falta.

## Qué puede ver el doctor y qué no

| Lo que se quiere saber | ¿Lo ve el doctor? | Cómo |
|---|---|---|
| Que el pre-commit corre otra copia que la de la sesión | Sí, ya lo ve | `plugin-root` (doctor:300-302) |
| Que el doctor corre desde una copia de prueba | Sí | su propia carpeta (doctor:206) no está bajo `<raíz de plugins>/cache/odd-workspace-template/odd-ws/<versión>`; la raíz de plugins es `~/.claude/plugins`, o `CLAUDE_CODE_PLUGIN_CACHE_DIR` si está definida |
| Que además hay una instalada para esta instancia | Sí, por inferencia | `installed_plugins.json` (una instalación con `--scope user`, o con `--scope project` y la carpeta de la instancia) y `enabledPlugins` en `true`; según la documentación, la de prueba la reemplaza |
| Que la sesión arrancó con `--plugin-dir` | No | ninguna variable lo dice; solo se infiere de la fila anterior |
| Qué copia ganó entre dos con el mismo nombre | No | solo lo dice el log de `--debug` |
| Dos copias con nombres distintos, las dos con hooks | No desde el doctor | lo ve solo un hook: cada SessionStart conoce su `CLAUDE_PLUGIN_ROOT` y el `session_id` |
| Lo mismo en Codex y en Pi | No aplica | cargan el plugin por otro camino |

Un dato más: con la instalada apagada en `enabledPlugins` y la sesión en un clon, el ítem `instancia-plugin` da AVISO con «sin el plugin, la instancia no tiene sus hooks» (doctor:655-659), aunque el doctor esté corriendo desde un plugin con hooks.

## La recomendación

1. **Que `plugin-root` diga cuál es cuál.** Si la copia que corre el doctor es de prueba (fuera de la caché) y la anotada es una versión instalada, o al revés, el detalle lo nombra: «el pre-commit corre la instalada 0.34.0; esta sesión, una copia de prueba en <ruta>». El arreglo te pregunta cuál quieres para el pre-commit en vez de anotar siempre la de la sesión, porque al volver a la instalada nada corrige un `plugin_root` que quedó en el clon (la sección 1).
2. **Un ítem informativo, no un AVISO,** cuando el doctor corre desde una copia de prueba y hay una instalada habilitada para la instancia: «esta sesión usa odd-ws desde <ruta>; la instalada <versión> no carga en esta sesión, porque Claude Code deja una sola copia por nombre». Con ese dato, `instancia-plugin` deja de decir «sin el plugin» cuando el doctor corre desde una copia de prueba.
3. **Si se quiere cubrir el caso de dos nombres** (un fork que cambió el `name`): que el SessionStart de `verificar_capa` deje una marca con su raíz en la carpeta de la sesión, dentro de `.claude/estado/`, y avise si encuentra la marca de otra raíz con el mismo `session_id`. Es el único lugar que ve dos copias con hooks a la vez. Como los dos SessionStart corren en paralelo, cada uno escribe su marca antes de leer las otras: así al menos uno ve las dos.
4. **La documentación:** donde se explica cómo probar un clon (hoy, la fila P4 de `Doc/diseno.md` nombra `--plugin-dir`), que no hace falta apagar la instalada para probar con `--plugin-dir`, y que para el pre-commit sí importa `plugin_root`.

No recomiendo un AVISO que dependa de detectar `--plugin-dir`: no hay cómo verlo, y una heurística que se equivoca enseña a ignorar el doctor.

## Lo verificado y lo que no

**Verificado:**

- Claude Code 2.1.337, con `-p`: entre dos copias de `--plugin-dir` con el mismo nombre, solo corren los hooks de la primera, sin aviso fuera del log de `--debug`; con nombres distintos, corren los de las dos; las skills de dos copias con el mismo nombre cargan las dos (las corridas 1 a 4).
- `claude plugin list` muestra como cargadas las dos copias con el mismo nombre.
- En el código de odd-ws, los hooks y el pre-commit pueden correr copias distintas, y el inicio de sesión solo lo corrige entre versiones de la caché (la tabla de la sección 1).
- En el rodaje, la instalada se apagó por prevención, no por una carga doble observada (el transcript).

**Sin verificar:**

- La instalada contra la de `--plugin-dir`, en una prueba: solo la documentación.
- El panel `/plugin` interactivo y su pestaña **Errors** con dos copias de `--plugin-dir`.
- Qué skill elige el modelo cuando dos copias traen la misma.
- Si en la máquina del rodaje, el 2026-12-07, había otra instalación de odd-ws que hoy no está en el registro.
- Versiones futuras de Claude Code: la regla de nombres es la de esta documentación y la de la 2.1.337.
