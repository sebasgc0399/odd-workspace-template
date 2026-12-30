# Quitar odd-ws

Los pasos para cuando el usuario pregunta cómo quitarlo o te pide que lo hagas. Sus reglas y sus tickets son archivos de su instancia, la carpeta que tiene `workspace.config.json`: se quedan, y no la borras tú.

**Un solo sí.** Primero mira. Después dile en pocas líneas qué encontraste y qué vas a quitar, y pide un sí para los pasos 1 y 2: se deshacen volviendo a instalar. Dale en el mismo mensaje lo que hace él, los pasos 3 y 4: el guard de comandos sigue activo en esta sesión y te frena el borrado de una carpeta.

Si solo quiere apagar una parte, no hace falta quitarlo: un hook se apaga con `disabled_hooks` en `workspace.config.json`, y una regla, abriendo su disputa en `.claude/registro/disputas/<ID>.md`.

## Mira, sin cambiar nada

- **Dónde está el plugin.** En Claude Code, `claude plugin list --json` dice en qué carpetas (`projectPath`) y con qué `scope`: en la instancia con `project`, y en cada repo de código con `local`.
- **Un repo no está limpio porque git no muestre nada.** Si su `.claude/settings.local.json` tiene `odd-ws@odd-ws` o `odd-ws@odd-workspace-template` en `enabledPlugins`, el plugin está encendido ahí, y sus hooks siguen corriendo en ese repo aunque borres la carpeta de las reglas. Mira igual el `.claude/settings.json` de la instancia: si lo tiene y `claude plugin list` no la nombra, quita esa clave a mano.
- **Si hay otra instancia.** `~/.odd-ws/instancias.json` dice de cuál es cada repo, y `~/.odd-ws/aceptadas.json`, cuáles hay: cuenta las carpetas que todavía existen. Si hay más de una, pide el sí solo para esta: el paso 1, el `uninstall` del paso 2, en ella y en sus repos, y borrar sus entradas en esos dos archivos. No le des a elegir entre esta y todas: dile que la otra sigue encendida y que, para quitarla también, te la nombre. No corras `marketplace remove` ni le des el comando del paso 4: apagan también la otra.

## Los pasos, si es la única instancia

1. **Suelta el pre-commit de la instancia, siempre,** aunque te parezca que no está puesto: `git -C <instancia> config --unset core.hooksPath .githooks`. Si no estaba, sale con 5 y no pasa nada. Sin el plugin, ese hook frena todos sus commits. Si lo llama husky, lefthook o pre-commit, quita también esa línea.
2. **Quita el plugin** en cada CLI que use:
   - **Claude Code:** `claude plugin uninstall odd-ws@odd-ws --scope project` en la instancia, y con `--scope local` en cada repo y worktree donde esté. Al final, `claude plugin marketplace remove odd-ws`. En ese orden: si quitas antes el marketplace, `odd-ws` queda en el `enabledPlugins` de cada repo y se borra a mano.
   - **Codex:** `codex plugin remove odd-ws@odd-ws` y `codex plugin marketplace remove odd-ws`.
   - **gentle-shell (Pi):** `gentle-shell remove <la fuente que instalaste>`, con `--link` si la instaló así.

   **Mira antes con qué nombre lo tiene.** Si lo instaló antes de la `0.77.0`, en esos comandos van los nombres viejos: `odd-ws@odd-workspace-template` y, para el marketplace, `odd-workspace-template`. Si tiene los dos, quita los dos.
3. **Reinicia las sesiones abiertas.** Lo hace él: hasta entonces siguen con los hooks cargados.
4. **Dale este comando, tal cual,** y que lo corra él: borra lo que queda en su carpeta de usuario.

   ```bash
   rm -rf ~/.odd-ws/instancias.json ~/.odd-ws/instancias.json.candado ~/.odd-ws/aceptadas.json ~/.odd-ws/aceptadas.json.candado ~/.odd-ws/sin-python ~/.odd-ws/memorias ~/.claude/plugins/cache/odd-ws ~/.claude/plugins/cache/odd-workspace-template
   ```

   En PowerShell:

   ```powershell
   Remove-Item -Recurse -Force -ErrorAction Ignore ~/.odd-ws/instancias.json, ~/.odd-ws/instancias.json.candado, ~/.odd-ws/aceptadas.json, ~/.odd-ws/aceptadas.json.candado, ~/.odd-ws/sin-python, ~/.odd-ws/memorias, ~/.claude/plugins/cache/odd-ws, ~/.claude/plugins/cache/odd-workspace-template
   ```

   Con Codex, también las tablas `[hooks.state."odd-ws@…"]` de `~/.codex/config.toml`.

**Si la instancia está dentro de su repo de código,** nómbrale lo que odd-ws dejó ahí, para que decida qué borra: `.claude/reglas/`, `.claude/registro/`, `.claude/skills/capa-*`, `.githooks/pre-commit`, `workspace.config.json`, `workspace.local.json`, las líneas que sumó a `.gitattributes` y a `.gitignore`, y su `CLAUDE.md`, que sigue hablando de hooks que ya no corren. Las reglas escritas le pueden servir igual en ese `CLAUDE.md`.

**No borres** `~/.odd-ws/denylist.txt`, que escribió él, ni el `.claude/settings.local.json` de un repo, que puede tener otras claves suyas.

Al terminar, dile que ya no corre ningún guard ni chequeo. En una instancia de equipo, si solo se va él, que no commitee el cambio de su `.claude/settings.json`.
