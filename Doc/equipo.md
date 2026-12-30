# Trabajar en equipo

Una instancia se comparte como cualquier repo: las convenciones viajan con ella, se revisan en un pull request y llegan a cada dev con `git pull`. No hace falta un servidor. Lo que es de cada máquina (las rutas, la instalación del plugin, el estado de las sesiones) queda fuera del repo.

**Si lo usas solo tú, tus compañeros no instalan nada.** Con la instancia en una carpeta aparte, en el repo no cambia ningún archivo versionado, y a ellos no les corre nada. Esta guía es para cuando quieren compartir las reglas y la instancia ya existe. Para crearla, empieza por la [instalación](../README.md#instalación).

## Qué viaja y qué no

| Viaja en el repo de la instancia | Queda en cada máquina |
|---|---|
| `workspace.config.json`: los repos, las capas y los CLI | `workspace.local.json`: la ruta de cada repo y `plugin_root`. El bootstrap lo pone en `.gitignore` |
| `.claude/reglas/`: `matriz.csv`, `evidencia.md` y `verificar_<capa>.py` con su prueba, y los paquetes de reglas con su lock (`paquetes/` y `paquetes.json`) | `.claude/estado/`: el estado de las sesiones, también en `.gitignore` |
| `.claude/skills/` (`capa-<capa>` y `criterios`) y `.claude/agents/` | `core.hooksPath`: es config de git, y `git clone` no la copia |
| `.githooks/pre-commit` y `.gitattributes`, que deja en LF toda la instancia y el hook | La instalación del plugin: Claude Code la registra para la carpeta donde la hiciste, la instancia y cada repo. También `~/.odd-ws/instancias.json`, que dice de qué instancia es cada repo |
| `.claude/settings.json`, con el plugin habilitado | Las memorias de cada uno, y el registro de las que ya viste en `/odd-ws:cerrar memorias` |
| `CLAUDE.md` y `tickets/` | `.atl/`, el registro de skills que gentle-ai crea en cada sesión: va en `.gitignore` |

Lo mismo vale si te mudas de computador: la lista completa de lo que se queda y cómo llevarlo está en [Mudar la instancia](mudanza.md).

## Al clonar la instancia

Cada dev hace esto una vez por clon, y también tú en la máquina nueva si te mudas ([Mudar la instancia](mudanza.md)):

1. **Instala el plugin en tu clon.** El plugin ya viene habilitado en `.claude/settings.json`, pero la instalación es de cada máquina y de cada carpeta. Desde la raíz del clon:

   ```text
   claude plugin marketplace add sebasgc0399/odd-ws
   claude plugin install odd-ws@odd-ws --scope project
   ```

   No cambia ningún archivo del repo: `git status` sigue limpio. La excepción es una instancia creada con el nombre viejo, `odd-ws@odd-workspace-template`: antes de la `0.77.0`, o después por alguien que lo conserva. La instalación le agrega el nuevo a su `.claude/settings.json`. Commitea ese cambio una vez y [deja los dos](#si-la-instancia-tiene-el-nombre-viejo).

   Si `marketplace add` falla porque ya está registrado con otra fuente, sigue con `plugin install`.
2. **Abre `claude` en la raíz, corre `/odd-ws:doctor` y acepta la instancia.** Un clon trae reglas que son código, así que no corre ninguna hasta que lo digas: es el ítem `instancia-aceptada`, y vale para esa carpeta en tu máquina. Corre otra vez el doctor, que ahora marca tres FALTA:

   | Ítem | Qué falta | Cómo se arregla |
   |---|---|---|
   | `plugin-root` | `workspace.local.json` no existe, así que el pre-commit no encuentra el plugin | `--arreglar plugin-root`: crea el archivo con la ruta del plugin |
   | `config` | La ruta de cada repo en tu máquina | A mano, en `workspace.local.json` (abajo) |
   | `instancia-hooks` | `core.hooksPath`: sin él, en tu clon no corre el pre-commit | `--arreglar instancia-hooks` |

   El doctor arregla de a un ítem, con tu sí.
3. **Agrega tus rutas.** Por cada repo de `workspace.config.json`, su carpeta en tu máquina, con ruta absoluta:

   ```json
   {
     "plugin_root": "<la que escribió el doctor>",
     "repos": {
       "app": { "path": "D:/code/app" }
     }
   }
   ```

4. **Corre el doctor otra vez** hasta que no quede ninguna FALTA. `git status` tiene que seguir limpio: `workspace.local.json` está en `.gitignore`.
5. **Enciende odd-ws en tus repos de código.** Corre el comando que da el doctor en `registro-repos` y, en Claude Code, `claude plugin install odd-ws@odd-ws --scope local` en cada repo. Sin esto, en una sesión abierta en el repo no corre nada, tampoco el guard de comandos, y el doctor solo lo dice como AVISO.

## Graduar una regla

Gradúa quien cierra el ticket, con `/odd-ws:cerrar`, o quien corre `/odd-ws:cerrar memorias` o `/odd-ws:graduar`. La skill escribe la fila de la matriz, la regla en su destino y su evidencia, y deja un commit en la rama en la que estás. No empuja: el push y el pull request son tuyos.

**Gradúa desde un `main` al día.** El ID de la regla nueva es el siguiente libre de la matriz de tu rama. Si dos devs gradúan a la vez, el segundo pull request choca en `matriz.csv` y en `evidencia.md`, porque las dos reglas van al final. Si es la misma capa, además sacan el mismo ID.

**Si choca y las filas son de capas distintas, deja las dos.** Quita las marcas de git de `matriz.csv` y de `evidencia.md`, con las dos filas y las dos líneas, y commitea el merge. Si son las primeras reglas de cada capa, chocan también `calibracion.json` y, si aceptaron código viejo, `linea-base.json`: quédate con el mismo lado en los dos y corre `/odd-ws:doctor`, que prueba otra vez la otra capa con tu sí y te dice si falta aceptar código viejo.

**Si son de la misma capa, no unas las dos filas.** Quedarían dos reglas con el mismo ID, y el pre-commit de la instancia frena el commit. Tampoco te quedes solo con la tuya: se pierde la de tu compañero, y también lo frena. Rehaz la graduación sobre el `main` nuevo:

1. Trae `main` (`git fetch origin`).
2. Deja tu rama sin el commit de la graduación. Si la rama solo tenía ese commit: `git reset --hard origin/main`.
3. Vuelve a correr `/odd-ws:cerrar`. Calcula el siguiente ID libre con la matriz de `main`.
4. Empuja tú la rama otra vez, porque el guard no deja que el agente fuerce un push: mira dónde quedó la remota (`git log origin/<tu rama>`) y corre `git push --force-with-lease=<tu rama>:<sha que esperas> origin <tu rama>`, con el sha que viste.

## Si la instancia tiene el nombre viejo

Hasta la `0.76.0`, el plugin se instalaba como `odd-ws@odd-workspace-template`. Quien lo tenga así en Claude Code sigue igual y [actualiza con los comandos de siempre](actualizar.md#si-lo-instalaste-antes-de-la-0770). Quien llega ahora instala `odd-ws@odd-ws`.

**Deja los dos nombres en el `.claude/settings.json` de la instancia.** Cada uno enciende la copia de quien la tiene con ese nombre, y el otro no le estorba. Si alguien borra el viejo y lo commitea, a quien todavía lo usa se le apagan los hooks en la instancia al bajar el cambio, y Claude Code no lo avisa. Tampoco le abre `/odd-ws:doctor` ahí: tiene que correrlo desde un repo donde odd-ws siga encendido, y lo dice en `instancia-plugin`.

**El nombre nuevo también va en `tickets/_plantilla/.claude/settings.json` y en el de cada ticket abierto.** Una sesión abierta en un ticket lee el suyo, no el de la raíz. A quien lo usa, el doctor le dice en cuáles falta.

**En una misma máquina, usa uno solo.** Con los dos instalados corren los hooks de uno, que puede ser el que no actualizas. Si ya te pasó, corre `claude plugin disable odd-ws@odd-workspace-template --scope local` en cada carpeta que tenga los dos, y abre otra sesión. No commitees el `.claude/settings.local.json` que escribe. Desde ahí, actualiza con el nombre nuevo.

## Todos en la misma versión

**[Actualicen](actualizar.md) todos el mismo día.** Las reglas corren igual con versiones distintas, pero cada versión nueva comprueba más, y solo en la máquina que la tiene. Lo que commitea alguien con una anterior no pasa por esos chequeos, y si rompe o pierde una regla, a los demás les llega con el `git pull`. Y si la anterior no entiende un archivo que escribió la nueva, en esa máquina las reglas solo avisan hasta actualizar.

Con una anterior a la `0.62.0`, además, recalibrar después de renombrar una carpeta borra el código viejo que el equipo aceptó.

Quien se queda atrás casi nunca se entera solo. Desde la `0.64.0`, el doctor le dice que actualice si la instancia ya tiene un writer o las plantillas de una versión más nueva. A quien tenga una anterior, díselo tú.

## Revisar la matriz en un pull request

El pre-commit de la instancia corre las pruebas de las reglas, que dicen una sola línea si pasan, y comprueba lo que el commit le hace a la matriz: frena si repite un ID, agrega una regla que no está en su lugar, deja sin correr una que corría o pierde una sin retirarla, y avisa de las que dejan de bloquear. Lo que se rompió por otro camino, como un merge hecho en el servidor, lo dice `/odd-ws:doctor`. Quien revisa el pull request mira lo que un código no puede:

- [ ] La severidad de la fila es la misma que la de la regla.
- [ ] La regla dice lo que el equipo quiere exigir, y su destino es el que corresponde (un chequeo, los no-negociables, el revisor…).
- [ ] La fila, la regla y la evidencia no copian nada que no deba quedar en el repo. En la instancia no corre ningún barrido de confidencialidad: lo que se aprueba es lo que queda escrito.

**Después del merge,** cada dev recibe las reglas con `git pull`: la primera edición en una capa le entrega sus no-negociables, con las reglas nuevas.

## Paquetes de reglas

Un [paquete de reglas](capas-y-reglas.md#paquetes-de-reglas) viaja en el repo como las demás. Lo importa uno, con `/odd-ws:paquetes` y desde una URL, y lo sube en un pull request. Quien lo revisa lee su código, sobre todo `verificar.py` y su suite: corren en la máquina de cada dev, y esa lectura es la barrera. Los demás lo reciben con `git pull`, sin importarlo de nuevo ni tener acceso al repo del paquete.

## Con engram

engram es la memoria del agente, y puede compartirla entre los devs. odd-ws no sincroniza nada: [`/odd-ws:cerrar memorias`](tickets.md#graduar-las-memorias-del-proyecto) vuelve reglas las memorias que lo merecen, y las reglas viajan por git. Dos cosas que importan en equipo:

- **El proyecto es el mismo en todos los clones.** engram lo saca del remoto de git, no del nombre de la carpeta, así que dos clones con carpetas distintas consultan el mismo proyecto.
- **El origen de la fila es el `sync_id` de la memoria** (`memoria:engram-obs-…`), que es el mismo en todas las máquinas. El número de la memoria (`#12`) no: es de cada máquina, y la misma memoria tiene otro en la de un compañero. Una fila escrita antes con el número solo se reconoce como graduada en la máquina que la escribió.

Esto se probó compartiendo las memorias con `engram sync` entre dos almacenes. engram cloud no se probó.
