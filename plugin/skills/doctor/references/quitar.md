# Quitar odd-ws

Los pasos para cuando el usuario pregunta cómo quitarlo o te pide que lo hagas. Sus reglas y sus tickets son archivos de su instancia, la carpeta que tiene `workspace.config.json`: se quedan, y no la borras tú.

**Cada paso cambia su máquina y lleva su propio sí.** Primero mira y dile qué encontraste; después ofrece los pasos de a uno, en este orden. Avísale desde el principio que lo del paso 4 lo borra él: el guard de comandos sigue activo en esta sesión y te frena el borrado de una carpeta.

Si solo quiere apagar una parte, no hace falta quitarlo: un hook se apaga con `disabled_hooks` en `workspace.config.json`, y una regla, abriendo su disputa en `.claude/registro/disputas/<ID>.md`.

## Mira, sin cambiar nada

- **Dónde está el plugin.** En Claude Code, `claude plugin list --json` dice en qué carpetas (`projectPath`) y con qué `scope`: en la instancia con `project`, y en cada repo de código con `local`.
- **Un repo no está limpio porque git no muestre nada.** Si su `.claude/settings.local.json` tiene `odd-ws@odd-workspace-template` en `enabledPlugins`, el plugin está encendido ahí, y sus hooks siguen corriendo en ese repo aunque borres la carpeta de las reglas.
- **De quién es cada repo.** `~/.odd-ws/instancias.json` dice de qué instancia es cada uno. Si hay más de una, haz solo el paso 1 y el `uninstall` del paso 2, en esta y en sus repos, y del registro borra solo sus entradas. No corras `marketplace remove`: desinstala odd-ws también de la otra.

## Los pasos, si es la única instancia

1. **Suelta el pre-commit de la instancia:** `git -C <instancia> config --unset core.hooksPath .githooks`. Sin el plugin, ese hook frena todos sus commits. Si lo llama husky, lefthook o pre-commit, quita también esa línea.
2. **Quita el plugin** en cada CLI que use:
   - **Claude Code:** `claude plugin uninstall odd-ws@odd-workspace-template --scope project` en la instancia, y con `--scope local` en cada repo y worktree donde esté. Al final, `claude plugin marketplace remove odd-workspace-template`. En ese orden: si quitas antes el marketplace, `odd-ws` queda en el `enabledPlugins` de cada repo y se borra a mano.
   - **Codex:** `codex plugin remove odd-ws@odd-workspace-template` y `codex plugin marketplace remove odd-workspace-template`.
   - **gentle-shell (Pi):** `gentle-shell remove <la fuente que instalaste>`, con `--link` si la instaló así.
3. **Reinicia las sesiones abiertas.** Lo hace él: hasta entonces siguen con los hooks cargados.
4. **Dale el comando para borrar lo que queda en su carpeta de usuario,** y que lo corra él: `~/.odd-ws/instancias.json`, su `.candado`, `~/.odd-ws/memorias/` y `~/.claude/plugins/cache/odd-workspace-template/`. Con Codex, también las tablas `[hooks.state."odd-ws@…"]` de `~/.codex/config.toml`.

**Si la instancia está dentro de su repo de código,** nómbrale lo que odd-ws dejó ahí, para que decida qué borra: `.claude/reglas/`, `.claude/registro/`, `.claude/skills/capa-*`, `.githooks/pre-commit`, `workspace.config.json`, `workspace.local.json`, las líneas que sumó a `.gitattributes` y a `.gitignore`, y su `CLAUDE.md`, que sigue hablando de hooks que ya no corren. Las reglas escritas le pueden servir igual en ese `CLAUDE.md`.

**No borres** `~/.odd-ws/denylist.txt`, que escribió él, ni el `.claude/settings.local.json` de un repo, que puede tener otras claves suyas.

Al terminar, dile que ya no corre ningún guard ni chequeo. En una instancia de equipo, si solo se va él, que no commitee el cambio de su `.claude/settings.json`.
