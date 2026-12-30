# Mudar la instancia a otro computador

Cuando cambias de computador, tus repos de código se vuelven a clonar desde su remoto, pero la instancia suele ser un repo solo local. Esta guía dice qué viaja con ella, qué se queda en la máquina vieja y en qué orden llevar cada cosa. Si es la instancia de un equipo, lo de [Trabajar en equipo](equipo.md#al-clonar-la-instancia) vale igual: aquí está lo que suma una mudanza.

## Si solo moviste la carpeta

Le cambiaste el nombre o el lugar en el mismo computador, y al abrir una sesión sale «odd-ws: el registro ~/.odd-ws/instancias.json apunta este repo a…» o, si la abres en esa carpeta, que esta máquina «no ha aceptado» sus reglas. No perdiste nada, porque tus reglas están en la carpeta. Devuélvela a su lugar o corre esto dentro de la carpeta nueva. Si también se movieron tus repos, corrige antes sus rutas en `workspace.local.json`:

```text
python3 "<plugin_root>/scripts/bootstrap.py" --registrar
claude plugin install odd-ws@odd-ws --scope project
```

`<plugin_root>` es la ruta que dice su `workspace.local.json`. El primero acepta la carpeta en esta máquina y registra tus repos otra vez. El segundo es solo de Claude Code, y enciende odd-ws en las sesiones que abras ahí. Si lo instalaste antes de la `0.77.0`, ahí va tu nombre: `odd-ws@odd-workspace-template`.

**Si también se movió el repo,** ahí no se revisa nada hasta que lo registres. Si conserva su nombre, al abrir una sesión en él sale «odd-ws: aquí no corre ninguna regla, porque este repo no está en el registro», con lo que hay que hacer. Si le cambiaste el nombre, no sale nada. Tampoco sale siempre en Claude Code, que instala odd-ws por carpeta: después de mover un repo, regístralo aunque nadie te avise.

## Llévala como un clon, no como un zip

La instancia es un repo git, así que llévala como un clon, por uno de estos dos caminos:

- **Un remoto privado que tu organización permita para este contenido.** La instancia guarda tickets, bitácoras y notas de tu proyecto, y en ella no corre ningún barrido de confidencialidad: si el contenido es de tu empleador, súbelo solo adonde su política lo permita, y en un repo privado.
- **`git bundle`, sin pasar por ningún servidor.** En la máquina vieja:

  ```text
  git bundle create instancia.bundle --all
  ```

  Lleva el archivo a la máquina nueva y clónalo. El clon trae como locales solo la rama activa; las demás quedan bajo `origin`, que apunta al archivo. Bájalas como ramas locales antes de quitar el `origin`, y vuelve a la rama en la que trabajabas:

  ```text
  git clone instancia.bundle <carpeta>
  git -C <carpeta> fetch --update-head-ok origin "+refs/heads/*:refs/heads/*"
  git -C <carpeta> remote remove origin
  git -C <carpeta> checkout <tu-rama>
  ```

  Una carpeta sincronizada en la nube también es un host: pasa el archivo por un medio que tu organización permita.

Mientras la instancia no tenga remoto, su disco es la única copia: `/odd-ws:doctor` lo avisa en el ítem `instancia-remoto` en cuanto tiene un ticket, archivados incluidos. El doctor solo mira `git remote`, así que una instancia que llegó por bundle, y a la que le quitaste el `origin`, sigue con ese aviso.

**Por qué no un zip.** Un zip lleva también `workspace.local.json` y `.claude/estado/`, con las rutas y el estado de la máquina vieja, que parecen válidos. Si una ruta vieja no existe en la máquina nueva, el doctor lo marca; si existe y es otra carpeta, nada lo avisa, porque solo se comprueba que la carpeta exista. Un clon llega limpio, con la historia y con el pre-commit ejecutable.

## Qué viaja y qué no

Viaja todo lo commiteado: la config, las reglas, las skills, los agentes, el `CLAUDE.md`, los tickets y sus recibos ([la lista](equipo.md#qué-viaja-y-qué-no)). Lo demás se queda en la máquina vieja:

| Lo que no viaja en el clon | Cómo llega a la máquina nueva |
|---|---|
| `workspace.local.json`: la ruta de cada repo y `plugin_root` | El doctor: `--arreglar plugin-root`, y las rutas a mano |
| `core.hooksPath`, que es config de git | El doctor: `--arreglar instancia-hooks` |
| Que esta máquina la aceptó, en `~/.odd-ws/aceptadas.json` | El doctor: `--arreglar instancia-aceptada` |
| `.claude/settings.local.json`, si lo tienes | Lo copias tú, o lo vuelves a escribir |
| `.claude/estado/`: el ticket activo y el estado de las sesiones | `ticket.py --activar <id>` |
| La instalación del plugin en la instancia y en cada repo, el registro `~/.odd-ws/instancias.json`, y la confianza del proyecto y de los hooks en Codex y en Pi | Instalas y confías de nuevo |
| La memoria de Claude Code, de la instancia y de cada repo, y el registro de las memorias vistas (`~/.odd-ws/memorias/`) | La copias tú (abajo) |
| La base de engram y el estado de gentle-ai, que viven en tu home | Con su propio mecanismo; el doctor te muestra el `rdd` |
| Las ramas sin empujar de tus repos de código, y sus worktrees | Las empujas antes y recreas los worktrees |
| Lo que no commiteaste en la instancia | Lo commiteas antes |
| `~/.odd-ws/denylist.txt`, solo si colaboras en el plugin | Lo copias tú, sin abrirlo |

**El atajo que más arregla:** usa en la máquina nueva las mismas rutas absolutas para la instancia y para los repos (por ejemplo `C:\code\mi-repo`, fuera de la carpeta de tu usuario). Las rutas de la config, los sellos de revisión, la confianza de Codex y la carpeta de la memoria se comparan por ruta, así que siguen valiendo.

## La memoria, sin depender de la ruta

Claude Code guarda la memoria de un proyecto en una carpeta que sale de su ruta: `~/.claude/projects/<la ruta, con cada carácter que no es letra ni dígito ASCII cambiado por ->/memory`. Con otra ruta, la memoria nueva empieza vacía.

Para que no dependa de la ruta, fija la carpeta con `autoMemoryDirectory` en `.claude/settings.local.json` de la instancia, con una ruta que empiece con `~/` o absoluta. odd-ws la respeta en `/odd-ws:cerrar memorias`:

```json
{
  "autoMemoryDirectory": "~/memorias/mi-instancia"
}
```

Desde ahí, Claude Code guarda la memoria en esa carpeta: copia antes lo que ya había en la de siempre. Si creas el archivo a mano, súmalo a `.gitignore`, porque es tuyo y no de la instancia. Al mudarte, copia esa carpeta a la misma ruta en la máquina nueva.

odd-ws no copia la memoria ni escribe fuera de la instancia para eso: la copias tú. El registro de las memorias vistas, `~/.odd-ws/memorias/<nombre>.json`, lleva el nombre de la ruta de la instancia, igual que la carpeta de siempre: con otra ruta, cópialo con el nombre nuevo, o lo visto vuelve a salir como nuevo.

## Antes de irte

1. **Commitea todo en la instancia,** hasta que `git status` quede limpio: lo sin commitear no viaja en un clon.
2. **Anota la base de cada ticket en curso.** Los sellos de revisión guardan la ruta de cada repo: con otra ruta, el triaje del ticket vuelve al merge-base y revisa de más. Anota en la bitácora la base que muestra el triaje (`repo … (base …, sellada en revision/…)`).
3. **Decide qué pasa con cada worktree en curso** de tus repos de código (`git worktree list`): las ramas sin empujar no viajan. El push es tuyo, con destino explícito.
4. **Lleva lo que vive en tu home:** la carpeta de la memoria (la de `autoMemoryDirectory`, o la de cada proyecto), `~/.odd-ws/memorias/` y engram, con su propio mecanismo (por ejemplo, `engram sync`).
5. **Sube la instancia** a su remoto privado, o crea el bundle.

## Al llegar

1. **Clona tus repos de código,** si puedes en las mismas rutas.
2. **Clona la instancia.** Con el bundle, baja todas las ramas y después quita el `origin`, como dice arriba.
3. **Instala el plugin** desde la raíz de la instancia, como en [Al clonar la instancia](equipo.md#al-clonar-la-instancia); en Codex o en Pi, como dice la guía de uso ([Codex](uso.md#usarlo-desde-codex), [gentle-shell](uso.md#usarlo-desde-gentle-shell)).
4. **Copia la memoria y su registro** a su lugar, y confirma el proyecto de engram con `mem_current_project`. Si la instancia quedó sin remoto, mira que sea el mismo de antes.
5. **En Codex, confía el proyecto y los hooks** en `/hooks`; en Pi, el proyecto con `/trust`.
6. **Recrea los worktrees** con el comando de `/odd-ws:abrir`, y corrige la línea «Worktree y rama» del ticket, el `.code-workspace` de la raíz y el del ticket (`<ticket>/<id>.code-workspace`) si las rutas cambiaron.
7. **Marca el ticket en curso:** `ticket.py --activar <id>`. En su primera revisión, pasa la base que anotaste: `--repo <ruta>#<base>`.
8. **Comprueba que cada ruta sea la raíz de su repo,** porque el doctor solo mira que la carpeta exista: `git -C <ruta> rev-parse --show-toplevel` tiene que devolver esa misma ruta.
9. **Corre `/odd-ws:doctor`** (en Codex, `$odd-ws:doctor`; en Pi, `/skill:doctor`) y aplica sus arreglos de a uno: primero `--arreglar instancia-aceptada`, porque en una máquina nueva sus reglas no corren hasta que la aceptas; después, `--arreglar plugin-root`, las rutas a mano en `workspace.local.json` y `--arreglar instancia-hooks`. Si apagaste el RDD de gentle-ai en la instancia, el ítem `rdd` te dice si sigue así. Repite hasta que no quede ninguna FALTA.
10. **Enciende odd-ws en tus repos de código,** con el paso 5 de [Al clonar la instancia](equipo.md#al-clonar-la-instancia). Sin eso, en ellos no corre ningún guard.
