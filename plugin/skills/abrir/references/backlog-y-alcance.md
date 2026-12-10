# El backlog y el alcance que cambia

Detalle de `/odd-ws:abrir` para un ticket que va al backlog, para retomar uno del backlog y para un ticket cuyo alcance cambia: otro slug, o una parte que se va a otro ticket. Los pasos que se citan son los del `SKILL.md`, y `<S>` quiere decir lo mismo que ahí. `ticket.py` no corre git: lo que toca los repos lo corre el usuario.

## Abrir un ticket para el backlog

Un ticket de backlog se anota ahora y se trabaja después. En el paso 2, el ensayo y la corrida llevan `--backlog`:

```bash
python3 "<S>/ticket.py" <id> <slug> --ensayo --backlog
python3 "<S>/ticket.py" <id> <slug> --backlog
```

La salida suma la línea `backlog: no queda como ticket activo`: el ticket activo sigue siendo el que era. Lo demás es como en el paso 2, con los mismos códigos de salida. Después:

- la cabecera lleva `Estado: nuevo` (paso 3);
- el worktree se decide al retomarlo: «Worktree y rama» queda pendiente y el paso 6 no se hace;
- al final (paso 8.5), no digas que quedó como ticket activo: se marca al retomarlo.

## Retomar un ticket del backlog

Un ticket cuyo `Estado` es `nuevo` es del backlog (el caso «Una» del paso 2): se anotó antes, y su objetivo o su fuente pueden haber cambiado. En un ticket real, `abrir` arrancó leyendo una fuente vieja hasta que el usuario lo frenó. **Antes de leer ninguna de sus fuentes:**

1. Muestra su Objetivo y su línea `Fuente:` tal cual, y pregunta si siguen valiendo.
2. Si el usuario corrige alguno, muéstralo corregido y pide el sí antes de escribirlo.
3. Con el sí, márcalo como activo (`python3 "<S>/ticket.py" --activar <id>`) y pasa su `Estado` a `en progreso` con Edit, sin tocar el resto.
4. Sigue desde el paso 3 solo con lo que el ticket todavía no tiene (las secciones que siguen como las trae la plantilla, y el worktree si «Worktree y rama» quedó pendiente), sin pisar lo escrito. Lo nuevo pasa por el paso 8 como en un ticket nuevo, y su commit es `chore(<id>): retoma el ticket`.

## Renombrar un ticket

Cuando el alcance se reencuadra y cambia el slug, la carpeta se mueve con `ticket.py`, nunca a mano: el script corrige también la marca de ticket activo, las entregas que sigue el aviso de lo que quedó sin subir y los enlaces relativos de los otros tickets hacia esta carpeta.

1. **El ensayo** no escribe nada. Muestra su salida tal cual:

   ```bash
   python3 "<S>/ticket.py" --renombrar <id> <slug> --ensayo
   ```

   Lista lo que haría (`movería …`, `actualizaría …`, `reescribiría …`), las líneas `rama:` y `ensayo: no se movió ni se escribió nada`.
2. **Con el sí**, el mismo comando sin `--ensayo`:

   ```bash
   python3 "<S>/ticket.py" --renombrar <id> <slug>
   ```

   Termina con `ticket: <ruta>`: esa es la carpeta del ticket de ahora en adelante.
3. **Los códigos de salida:**
   - **1:** el pedido no se puede cumplir, y el mensaje dice por qué: el id no tiene carpeta o tiene varias (lístalas y pregunta, como en el paso 2), el id o el slug es inválido, la carpeta ya se llama así, el destino ya existe u otro renombre quedó a medias (el mensaje dice con qué comando terminarlo).
   - **2:** error de uso o de entorno. Si la carpeta no se pudo mover, el mensaje dice qué cerrar (una sesión, un editor o una terminal abiertos en ella). Si se movió y quedaron pasos sin hacer, los lista como `pendiente:`: corrige la causa y vuelve a correr el mismo comando, que retoma lo que falta.
4. **La rama la renombra el usuario**, en cualquier repo, también en uno con `"own": true`. Pásale tal cual el comando de la línea `rama: renómbrala tú, ticket.py no corre git: git -C "<repo>" branch -m <vieja> <nueva>`. Con `rama: <rama> no lleva «<slug>»: se queda como está`, no hay nada que hacer. Cuando el usuario diga que lo corrió, cambia la rama en la línea «Worktree y rama» del ticket con Edit: sin eso, el aviso de lo que quedó sin subir deja de seguirla.
5. **Lo que el script no toca:** el `CLAUDE.md` raíz y el `.code-workspace` de la raíz; el del ticket se mueve con su carpeta y no cambia. Búscales la carpeta vieja con Grep y, si la nombran, muéstrale al usuario el cambio y, con su sí, corrígelo con Edit.
6. **El commit**, como en el paso 8.4: por ruta y en un solo comando. Si el ticket todavía no tenía commit (lo renombraste antes del paso 8), el commit del paso 8 ya lleva la carpeta nueva. Si lo tenía, van la carpeta vieja, la nueva (sin su `.code-workspace` si quedó sin trackear), cada archivo `reescrito` y lo que corregiste en el paso 5:

   **macOS, Linux, WSL o Git Bash:**

   ```bash
   git add -- ':/<carpeta vieja>' ':/<carpeta nueva>' [':!/<carpeta nueva>/<id>.code-workspace'] [':/<reescrito>' …] && git commit -m "chore(<id>): renombra el ticket a <slug>" -- ':/<carpeta vieja>' ':/<carpeta nueva>' [':!/<carpeta nueva>/<id>.code-workspace'] [':/<reescrito>' …]
   ```

   **Windows, en PowerShell**, que no acepta `&&`:

   ```powershell
   git add -- ':/<carpeta vieja>' ':/<carpeta nueva>' [':!/<carpeta nueva>/<id>.code-workspace'] [':/<reescrito>' …]; if ($LASTEXITCODE -eq 0) { git commit -m "chore(<id>): renombra el ticket a <slug>" -- ':/<carpeta vieja>' ':/<carpeta nueva>' [':!/<carpeta nueva>/<id>.code-workspace'] [':/<reescrito>' …] }
   ```

## Partir un ticket

Cuando una parte del alcance se va a otro ticket, `--partir` crea ese ticket como de backlog, sin marcarlo activo, e imprime las dos líneas de enlace recíproco sin escribirlas:

```bash
python3 "<S>/ticket.py" --partir <id> <id-nuevo> <slug> --ensayo
python3 "<S>/ticket.py" --partir <id> <id-nuevo> <slug>
```

1. **El id nuevo** se propone como en el paso 1 (sin tracker, con `--siguiente`), y el slug, como en el paso 2.
2. **El ensayo** muestra lo que crearía, `backlog: no queda como ticket activo` y dos líneas `enlace para <ticket>/CLAUDE.md: [<otro>](<ruta relativa>)`: cada una lleva el enlace que va en ese ticket. Muéstralo tal cual, junto con lo que vas a escribir en cada uno:
   - **en el de origen**, una línea en «Seguimientos», `- <fecha>: <lo que se separó> → <su enlace>`, y lo que se separó sale de su Alcance y de sus criterios;
   - **en el nuevo**, la cabecera con `Estado: nuevo` y el Objetivo con lo que se separó, con `Fuente:` su enlace al de origen. Lo demás queda como lo trae la plantilla hasta que se retome.
3. **Con el sí**, corre el comando sin `--ensayo` y escribe con Edit lo que mostraste, con los enlaces que imprimió esa corrida. Los códigos de salida son los del paso 2, y también sale con 1 si el id nuevo es el de origen.
4. **El commit**, como en el paso 8.4: por ruta y en un solo comando. Si el de origen todavía no pasó por el paso 8, su línea va al borrador y ese commit lleva las dos carpetas. Si ya estaba escrito:

   **macOS, Linux, WSL o Git Bash:**

   ```bash
   git add -- ':/<carpeta de origen>/CLAUDE.md' ':/<carpeta nueva>' && git commit -m "chore(<id>): separa <id-nuevo>" -- ':/<carpeta de origen>/CLAUDE.md' ':/<carpeta nueva>'
   ```

   **Windows, en PowerShell**, que no acepta `&&`:

   ```powershell
   git add -- ':/<carpeta de origen>/CLAUDE.md' ':/<carpeta nueva>'; if ($LASTEXITCODE -eq 0) { git commit -m "chore(<id>): separa <id-nuevo>" -- ':/<carpeta de origen>/CLAUDE.md' ':/<carpeta nueva>' }
   ```
