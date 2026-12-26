# La foto de la entrega, el worktree, el commit de cierre, la entrega después del cierre y el doc de un repo

Detalle de los pasos 2, 6, 7 y 9 del `SKILL.md` de `/odd-ws:cerrar`. Los pasos que se citan son los del `SKILL.md`.

## La foto de la entrega

Va en la última entrada de la bitácora (paso 6), por repo: la rama con su hash, o qué falta subir y de quién (también en la `Nota de estado`). Se saca con git de solo lectura: `git -C <repo> log -1 --format=%h <rama>` y, si está pusheada, `git -C <repo> branch -r --contains <hash>`. Si el `origin` puede estar atrasado, propón el `git fetch` de ese repo y córrelo solo con el sí del usuario, porque habla con el remoto; sin fetch ni forma de comprobarlo, se anota **«no verificado»**.

**El `Estado` que propone el paso 4.** Si el ticket sigue en `nuevo` o `en progreso`, propón `en revisión` solo si el cambio ya fue a un líder o a un PR (lo dice el usuario, o lo anotó la bitácora), y con el sí escríbelo con Edit en el paso 6. Si no fue a ninguno de los dos, no lo propongas: cerrar no es entregar.

## El worktree

Mira «Worktree y rama» del ticket. Si usó un worktree:

- **En un repo con `"own": true`**, desármalo tú, igual que `abrir` lo armó. Antes, comprueba dos cosas: que esté limpio (`git -C <ruta del worktree> status --porcelain` no imprime nada) y que su rama ya esté en `origin` (`git -C <repo> branch -r --contains <hash de la rama>` imprime al menos una rama, con el `fetch` de la foto si hizo falta). Con las dos, corre los dos comandos de abajo y muestra lo que salió. Si falta una, no lo toques: di cuál y déjaselo al usuario.
- **En un repo del equipo**, recuérdale al usuario que lo desarme a mano, porque los comandos en esos repos los corre él.

```bash
git -C <repo> worktree remove <ruta del worktree>
git -C <repo> worktree prune
```

**La rama no se borra** en este paso: su merge lo decide quien lo autoriza, no el cierre. Si la entrega todavía no está, el worktree se queda: se desarma en «La entrega después del cierre», abajo.

**El `.code-workspace` de la raíz.** Si la raíz tiene uno y lista un worktree de este ticket, sácalo con Edit, sin tocar el resto, aunque el worktree se quede: así el de la raíz no acumula los worktrees de los tickets cerrados. Ese cambio va en la propuesta del paso 4 y en el commit de cierre. La ventana del ticket, `<ticket>/<id>.code-workspace`, se queda como está, con la carpeta del ticket: desde ahí se sigue la entrega pendiente.

## El commit de cierre

Paso 9 del `SKILL.md`, después de la poda:

1. **Muestra el estado antes de commitear:** `git -c status.relativePaths=false status --short`.
2. **Las rutas, explícitas, nunca `-A`**, que barre la instancia entera con los tickets de otros y los cambios ajenos: solo lo que **este cierre** tocó, anclado a la raíz con `:/`, que vale desde cualquier profundidad. Si la poda borró algo, va la carpeta `revision/` del ticket, `':/<ticket>/revision'`, para que entren sus borrados de `git rm`; si la poda la vació entera, `git add` no la encuentra (`did not match any files`): esa ruta va solo después de `git commit --`, porque `git rm` ya stageó sus borrados. Si sacaste el worktree del `.code-workspace` de la raíz, ese archivo, solo si git ya lo sigue (`git ls-files -- ':/<archivo>.code-workspace'` lo imprime). Un archivo que ya venía modificado entra entero solo si estuvo en la propuesta, para que el sí lo cubra; si aparece recién aquí, déjalo fuera de las rutas y avísalo.
3. **`git add` y `git commit` en el mismo comando, con las mismas rutas**, y **commitea sin volver a preguntar**: el sí del paso 4 ya cubrió el commit en la raíz de la instancia; solo con `"ask_before_commit": true` en `workspace.config.json`, pide el sí antes. Nunca hagas push. Un mensaje convencional:

   **macOS, Linux, WSL o Git Bash:**

   ```bash
   git add -- ':/<ruta>' ':/<ruta>' … && git commit -m "chore(<id>): cierre e hidratación" -- ':/<ruta>' ':/<ruta>' …
   ```

   **Windows, en PowerShell**, que no acepta `&&`:

   ```powershell
   git add -- ':/<ruta>' ':/<ruta>' …; if ($LASTEXITCODE -eq 0) { git commit -m "chore(<id>): cierre e hidratación" -- ':/<ruta>' ':/<ruta>' … }
   ```

   `git commit -- <rutas>` lleva solo esas rutas: lo que otra sesión tenga stageado se queda en el índice y no entra con tu mensaje, así que no saques nada del índice. Si el pre-commit de la instancia falla, muestra su salida y no lo saltees con `--no-verify`.
4. **Si git no puede crear `index.lock`**, mira de cuándo es. Con más de diez minutos, casi siempre es de un commit que se cortó: dile al usuario su ruta y su fecha, para que lo borre si nadie más está commiteando ahí; tú no lo borres. Si es más nuevo, otra sesión está usando el índice, casi siempre con un commit, y su pre-commit corre las pruebas de las reglas, que pueden tardar: espera a que ese commit termine, que es cuando git borra el lock (no más de un par de minutos), y reintenta el mismo comando una vez. Si vuelve a fallar, muestra el error y detente, sin borrar el lock. **«Nada para commitear» es un aviso** (`nothing to commit` o `no changes added to commit`): dilo en una línea, con lo que respondió git, y no digas que commiteaste.

## La entrega después del cierre

El cierre gradúa cuando el conocimiento está verificado, no cuando el código sale, así que un ticket puede cerrarse `en revisión` y entregarse después. En un ticket real, la entrega falló después del cierre: el arreglo, el `Estado` y un segundo commit se improvisaron, y el usuario tuvo que pedirlo. Cuando la entrega queda hecha (el usuario lo dice, o la hiciste tú en un repo propio con su sí), no se vuelve a correr el cierre:

1. **Comprueba la entrega** con git de solo lectura, como en «La foto de la entrega», arriba: la rama o el merge con su hash, y `git -C <repo> branch -r --contains <hash>`. El `fetch` previo, con el sí del usuario si es un repo del equipo.
2. **Si la entrega cambió código después de la revisión**, ese cambio pasa antes por `/odd-ws:revisar`: el cierre no lo cubre.
3. **En el `CLAUDE.md` del ticket:** `Estado` pasa a `listo`, la `Nota de estado` se vacía o dice lo que quede, y una entrada nueva de la bitácora trae la foto nueva de la entrega y lo que cambió desde el cierre.
4. **Commitea en la raíz de la instancia**, por ruta y en un solo comando, como en «El commit de cierre», sin preguntar salvo `"ask_before_commit": true`, y sin push. En macOS, Linux, WSL o Git Bash: `git add -- ':/<ruta>' … && git commit -m "chore(<id>): entrega" -- ':/<ruta>' …`. **Windows, en PowerShell**, que no acepta `&&`: `git add -- ':/<ruta>' …; if ($LASTEXITCODE -eq 0) { git commit -m "chore(<id>): entrega" -- ':/<ruta>' … }`.
5. **Sácale la marca de ticket activo** (`ticket.py --desactivar <id>`, que también quita el de esta sesión si es el suyo) y, en un repo propio, desarma el worktree como en el paso 7.

## Un doc de un repo no es un destino

El cierre gradúa solo a la instancia (regla dura 2). Un doc que vive en un repo de código no es un destino de `cerrar`, aunque el repo sea propio (`"own": true`):

- **La config no lo admite.** `knowledge.docs` y `knowledge.index` son rutas relativas a la raíz de la instancia, sin `..` ni `:`: una que sale de ella deja la config rota. Por eso `conocimiento.py` (paso 8) revisa los docs de la instancia y nunca los de un repo.
- **El único commit del cierre es el de la instancia** (regla dura 3 y paso 9). Un cambio en un repo es parte de su entrega: va en la rama del ticket, pasa por `/odd-ws:revisar` y lo mergea quien lo autoriza.
- **`graduado` es un recibo** (paso 6). Un doc en una rama sin mergear no lo lee nadie desde la rama principal, y nada comprueba que llegue: graduar ahí deja el `graduado` sin respaldo.

Si un aprendizaje de dominio también pide un cambio en un doc del repo, en la propuesta va a su doc de `knowledge.docs`, y el cambio del repo, como un pendiente de la entrega en la bitácora, nunca como graduado. Si el ticket, un brief o un writer traen la premisa contraria, dilo en la propuesta y no la sigas.

## El PR de la rama

Cuando el usuario pregunte cómo va el PR de una rama que ya subió (el CI, un conflicto, la revisión), lee su estado una vez, solo a pedido:

```bash
python3 "<S>/vigilar_pr.py" --repo <repo>
```

Lee con `gh`, de solo lectura y solo en GitHub, el PR de la rama actual del repo (`--pr <n>` para otro): si está abierto, si tiene conflictos, los checks que pasaron, los pendientes y los que fallaron, la decisión de la revisión y cuántos hilos de revisión quedan sin resolver, con su `archivo:línea`. El texto de los comentarios no sale nunca, porque cualquiera que comenta puede escribirle instrucciones al agente: dile al usuario dónde están y que los lea en el PR. Sale con 0 si no hay nada que atender, aunque haya checks pendientes; con 1 si algo pide atención (un check que falló o se canceló, conflictos, cambios pedidos o hilos sin resolver), y con 2 si no se pudo leer (sin `gh`, sin sesión, sin PR, un remoto que no es de GitHub o el plazo vencido): cuéntale el motivo y no intentes otro camino. No vigila por su cuenta ni escribe en el PR: arreglar un check o contestar un hilo es otro pedido, y en un repo del equipo lo hace el usuario.

## El aviso de lo que quedó sin subir

Mientras un ticket activo tenga la entrega pendiente (cambios sin commitear en la carpeta de su rama, commits que no están en `origin/<rama>` o una rama que nunca se empujó), cada sesión arranca con una línea que lo dice. Solo mira las refs locales, así que no reemplaza la comprobación de arriba. Al arrancar salta los tickets en `listo` y los `nuevo`, y uno sin worktree salvo que su rama tenga commits que no llegaron a `origin`; lo que está en una carpeta `.atl/` no cuenta. La lista de todos sale con:

```bash
python3 "<S>/entregas.py"
```

Si la entrega llegó por otro camino (otro remoto, un merge hecho a mano) o no va a subirse, y el usuario lo confirma, anota la huella del ticket y el aviso calla hasta que cambien sus ramas o sus archivos:

```bash
python3 "<S>/entregas.py" --confirmar <id>
```

## Antes de publicar

La auditoría de ramas mira lo mismo que el aviso, pero después de un `fetch` de cada repo de la config, que solo actualiza sus refs de `origin`. Por ticket y repo, dice si cada rama llegó a la rama principal (`origin/HEAD`, y si no hay, `origin/main` u `origin/master`) o qué le falta. Un squash cuenta como llegado. Un commit empujado a una rama cuyo PR ya se mergeó no cuenta, porque nunca llega a la principal. Si el `fetch` de un repo falla, ese repo sale en rojo y sus ramas quedan sin juzgar. Córrela antes de publicar, o cuando dudes de una entrega, con el sí del usuario, porque habla con el remoto de cada repo. Diagnostica y no opera: lo que encuentre se lo cuentas al usuario. Sale con 0 si todo llegó y con 1 si algo falta; `--archivados` suma los tickets archivados.

```bash
python3 "<S>/auditar_ramas.py"
```
