# Actualizar el plugin

**Al actualizar no pierdes tus reglas:** son archivos de tu instancia, no del plugin. La versión está fijada en `plugin.json` y se actualiza a mano, entre tickets. Qué trae cada versión está en el [CHANGELOG](../CHANGELOG.md).

**¿Lo instalaste antes de la `0.77.0`?** Lo tienes con otro nombre: usa [los comandos de abajo](#si-lo-instalaste-antes-de-la-0770).

## En Claude Code

```text
claude plugin marketplace update odd-ws
claude plugin update odd-ws@odd-ws
```

**Corre el segundo comando en la instancia y también en cada repo y worktree donde esté odd-ws:** actualiza solo la carpeta en la que estás. `claude plugin list --json` dice en cuáles está y con qué versión.

Después, `/plugin` dentro de una sesión debe mostrar la versión nueva, con la pestaña de errores vacía. Sin el primer comando, el segundo puede no ver la versión nueva, y no avisa.

Si prefieres que se actualice solo, préndelo en `/plugin` → Marketplaces. Ten en cuenta que los hooks pueden cambiar de una sesión a otra sin que lo decidas.

## Si lo instalaste antes de la `0.77.0`

El marketplace se llamaba `odd-workspace-template`, y ahora se llama `odd-ws`. Las otras secciones de esta página usan el nombre nuevo.

**En Claude Code, sigue con el nombre viejo.** Actualiza con tus comandos de siempre, el segundo en la instancia y en cada repo:

```text
claude plugin marketplace update odd-workspace-template
claude plugin update odd-ws@odd-workspace-template
```

No instales `odd-ws@odd-ws` encima: con los dos, Claude Code corre los hooks de uno solo, que puede ser el que no actualizas. Si ya te pasó, corre esto en cada carpeta que tenga los dos, y abre otra sesión:

```text
claude plugin disable odd-ws@odd-workspace-template --scope local
```

No commitees el `.claude/settings.local.json` que escribe. Desde ahí, actualiza con el nombre nuevo.

**¿Lo estás instalando con un video o una guía vieja y te falló el segundo comando?** Es por el nombre. Corre `claude plugin install odd-ws@odd-ws --scope project`.

**En Codex, pásate una vez al nombre nuevo,** con estos cuatro comandos:

```text
codex plugin remove odd-ws@odd-workspace-template
codex plugin marketplace remove odd-workspace-template
codex plugin marketplace add sebasgc0399/odd-ws --ref odd-ws--v0.76.0
codex plugin add odd-ws@odd-ws
```

No te saltes el primero: sin él quedan los dos nombres, y cada hook corre dos veces. Después, abre `codex` en la instancia y vuelve a confiar los hooks en `/hooks`. Hasta que lo hagas y abras una sesión, los commits de la instancia fallan.

**En gentle-shell (Pi), quita el paquete viejo antes de instalar el nuevo:**

```text
gentle-shell remove git:github.com/sebasgc0399/odd-workspace-template
gentle-shell install git:github.com/sebasgc0399/odd-ws@odd-ws--v0.76.0
```

Después, corre `/skill:doctor` en la instancia y acepta el arreglo de `plugin-root`: hasta entonces, sus commits fallan. Si usas `--link`, ponlo en los dos comandos.

## En Codex

Con su etiqueta (`--ref`), Codex se queda en la versión que instalaste. Para pasar a la actual:

```text
codex plugin marketplace remove odd-ws
codex plugin marketplace add sebasgc0399/odd-ws --ref odd-ws--v0.76.0
codex plugin add odd-ws@odd-ws
```

Después, abre `codex` y vuelve a confiar los hooks en `/hooks`. **Hazlo cada vez que actualices:** desde Codex 0.177 ningún hook corre hasta que lo apruebas otra vez. Si se te pasa, el doctor lo dice en `codex-hooks`.

**No le quites el `--ref`.** Sin él, Codex actualiza `odd-ws` solo cada vez que lo abres. No te avisa, y tus hooks dejan de correr hasta que los apruebas otra vez.

## En gentle-shell (Pi)

Instalado por git, Pi fija la etiqueta de la versión, y `pi update` no la mueve. Para pasar a la versión actual, vuelve a instalar con su etiqueta:

```text
gentle-shell install git:github.com/sebasgc0399/odd-ws@odd-ws--v0.76.0
```

Usa `gentle-shell --link install …` si trabajas con el home de `~/.pi/agent`. Reinstalar reemplaza la entrada y pone el clon en la etiqueta nueva. Si lo instalaste desde un clon tuyo, actualiza el clon y corre `/reload` en gentle-shell.

## Después de actualizar: el doctor

Corre `/odd-ws:doctor` (en Codex, `$odd-ws:doctor`; en Pi, `/skill:doctor`) y dile que sí a los arreglos que te ofrece. Cubre casi todo, vengas de la versión que vengas: las plantillas, los writers, la configuración de Codex y de Pi, y `plugin_root`, que la primera sesión en la instancia ya pone al día sola.

**Lo que el doctor no hace por ti.** Lee las versiones que te saltaste:

| Desde | Qué hacer | Solo si |
|---|---|---|
| `0.12.0` | Calibrar las reglas que bloquean: sin eso, solo avisan ([los pasos](#después-de-actualizar-calibrar-las-reglas-que-bloquean)) | Tienes reglas de antes |
| `0.24.0` | Copiar a mano la sección `## Moldes` de `plugin/plantillas/capa.md` a cada `.claude/skills/capa-<capa>/SKILL.md`, y, de `plugin/plantillas/criterios.md` a la skill `criterios`, los dos párrafos del Paso 0 que empiezan por «Sin hermano» y «Si una regla vigente y el hermano no coinciden» | Usas `completo` |
| `0.39.0` | Copiar a la skill `criterios` la sección `## Antes del código`, con sus dos marcas, y escribir ahí tus reglas ([para qué sirve](hooks.md#lo-que-se-pide-antes-del-código)) | Quieres pedir algo antes del código |
| `0.41.0` | Sacar `.rules` y `.rego` de `sin_capa` y darles una capa: son reglas de seguridad | Las habías puesto ahí |
| `0.43.0` | Cambiar, en la descripción de cada skill de capa, «La precargan writer-… y revisor-…» por «Las reglas llegan solas al leer o editar un archivo de la capa»: ahí no hay writers | Usas `controles` |
| `0.45.0` | Tener [Git para Windows](https://git-scm.com/download/win): sin él no arranca ningún hook y se frenan las herramientas | Usas Claude Code en Windows |
| `0.46.0` | Agregar `## Verificación`, con sus comandos, después de «Contexto técnico» | Tienes tickets abiertos |
| `0.47.0` | Encender odd-ws en cada repo de código: el comando de `registro-repos` y, en Claude Code, `claude plugin install odd-ws@odd-workspace-template --scope local` ahí y en cada worktree donde abras una sesión | Solo lo tenías en la instancia |
| `0.48.0` | Tener Python 3.10 o más | |
| `0.49.0` | Commitear `.claude/registro/escapes.jsonl` junto con la calibración | Calibras a mano |
| `0.52.0` | Actualizar todos a la vez: `graduar` escribe filas que un plugin anterior marca como mal formadas | Trabajas en equipo |
| `0.57.0` | Hacer que tu `AGENTS.md` se siga leyendo ([cómo](#si-tus-repos-usan-agentsmd)) | Tienes uno y usas Claude Code |
| `0.59.0` | Si al abrir tu instancia el agente dice que esta máquina no la ha aceptado, acéptala con el doctor: mientras tanto, sus reglas no corren. Se reconocen solas las que instalaste en Claude Code con `--scope project` y las que tienen un repo en el registro | |
| `0.64.0` | Actualizar todos el mismo día: lo que commitea alguien con una versión anterior no pasa por los chequeos nuevos ([por qué](equipo.md#todos-en-la-misma-versión)) | Trabajas en equipo |
| `0.64.0` | Reinstalarlo una vez con su etiqueta ([los comandos](#si-lo-instalaste-antes-de-la-0770)): sin ella se actualiza solo y apaga sus hooks | Usas Codex |
| `0.75.0` | Quitar `"porque_al_editar": "todo"` de `workspace.config.json`: ese modo ya no existe y corre como `"indice"` | La habías puesto |
| `0.75.0` | Quitar de su `CLAUDE.md` la mención de `/odd-ws:eval-reviewers`: la skill ya no existe | Editaste ese archivo y no lo fusionaste |

### Si tus repos usan AGENTS.md

Claude Code lo lee solo si no hay un `CLAUDE.md` en esa carpeta ni más arriba, y la instancia trae uno. Mira dónde está tu instancia:

- **Al lado de tus repos:** no hay que hacer nada.
- **En la raíz de un repo:** agrega al final de su `CLAUDE.md` una línea con `@AGENTS.md`.
- **En una carpeta con tus repos adentro, o si hay otros `AGENTS.md` en subcarpetas:** abre `/config` y pon «Project instructions» en `claude-md-and-agents-md`. Es un ajuste tuyo, para todos tus proyectos, y Claude Code lo ignora si va en el de un repo ([su documentación](https://code.claude.com/docs/en/memory#agents-md)).

## Después de actualizar: las plantillas de la instancia

La instancia tiene copias de archivos del plugin: el `CLAUDE.md` de la raíz, `tickets/_plantilla/CLAUDE.md`, `.githooks/pre-commit` y la prueba de las reglas de cada capa. No se pisan solas, porque pueden tener cambios tuyos. El ítem `plantillas` del doctor te dice cuáles cambiaron desde la versión anotada en `"plantillas"` de `workspace.config.json`:

- **Sin tocar: se reemplaza.** No tiene nada tuyo, y `--arreglar plantillas` la cambia por la de esta versión.
- **Editada: fusiónala.** El doctor te ofrece hacerlo con `plugin/scripts/fusionar_plantillas.py`: te muestra qué cambió la plantilla (`--diff <copia>`), te propone la fusión (`--fusionar <copia>`) y la escribe solo con tu sí (`--fusionar <copia> --escribir`).

  Si tu cambio y el de la plantilla chocan, entra todo lo demás, ahí queda tu versión, y te muestra lo que quedó fuera para que copies lo que quieras. Si la copia es código (el `.githooks/pre-commit` o la prueba de una capa), con un choque no escribe nada, porque una fusión a medias puede romperlo: te dice cómo poner la plantilla nueva y te muestra tus cambios, para que los vuelvas a poner.
- **La versión se anota cuando no falta ninguna.** Mientras a una editada le falte lo nuevo, el doctor te lo sigue diciendo.
- **Si la dejas como está, o ya la fusionaste a mano,** corre `--arreglar plantillas --dejar-editadas`: anota la versión, reemplaza las sin tocar y no cambia las editadas. Vale para todas las editadas que queden, así que termina antes con las que quieras fusionar.

**Si antes de la `0.58.0` corriste `--arreglar plantillas` sin fusionar una editada,** el ítem sale OK y a tu copia le falta lo nuevo. Pon en `"plantillas"` la versión que tenía (`git log -p workspace.config.json`) y corre el doctor: te la vuelve a ofrecer.

## Después de actualizar: regenerar los writers

Si una versión cambia la plantilla de los writers, cada `writer-<capa>` sale en AVISO, y si usas Codex o gentle-shell, también `codex-agentes` o `pi-agentes`. Aplica sus arreglos: regenerar conserva la `description` y los bloques `<!-- instancia:... -->` de cada writer. Un writer viejo sigue andando, pero gasta un aviso cada vez que cierra.

**Una capa que se llama `sin-capa` o `antes-del-codigo` ya no carga,** porque esos nombres quedaron reservados (desde la `0.23.0` y la `0.39.0`). Para renombrarla:

1. Cambia su nombre en `workspace.config.json`.
2. Mueve al nombre nuevo `.claude/skills/capa-<capa>/`, `.claude/reglas/verificar_<capa>.py` con su prueba y `.claude/agents/writer-<capa>.md`. Dentro de esa skill, y en la `description` y el bloque `identidad` del writer, cambia el nombre viejo a mano.
3. Borra `.claude/agents/revisor-<capa>.md` y, si usas Codex o gentle-shell, su copia en `.codex/agents/` o `.pi/agents/`.
4. Corre `/odd-ws:bootstrap`, que crea lo que falta sin pisar nada, y después el doctor.

## Después de actualizar: calibrar las reglas que bloquean

Solo si vienes de antes de la `0.12.0`. Desde ahí, una regla bloquea si está calibrada, y al actualizar todas llegan como aviso, con el motivo `sin calibrar`:

1. **Ponle a cada regla su `sembrado`,** el error que tiene que atrapar ([las formas](capas-y-reglas.md#cuándo-bloquea-una-regla)).
2. **Corre el comando que trae el aviso** (`reglas.py --calibrar <capa> <carpeta> --guardar`) desde la raíz de la instancia. Dice qué regla puede bloquear y por qué no las demás.
3. **Commitea `.claude/registro/`** junto con las reglas.

Una regla que usa ScriptDom lo declara con `requiere=("scriptdom",)` desde la `0.27.0`. Antes de declararlo, actualiza el plugin en todas las máquinas que usan la instancia: uno más viejo lee la calibración como rota, y ahí ninguna regla bloquea.
