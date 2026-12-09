# Los archivos locales del worktree

Detalle del paso 6 de `/odd-ws:abrir`. Un worktree nuevo trae lo versionado y no lo que git ignora: un repo que necesita un `.env` para correr falla en el worktree, o toma sin avisar el del árbol principal. En un ticket real, la suite del worktree falló con `auth/invalid-api-key` porque faltaba el `.env`, y cada corrida tomó el del checkout principal.

## Qué archivos

Los que lista `repos.<repo>.local_files` en `workspace.config.json`: rutas relativas al repo, con `/` (por ejemplo, `[".env", "config/local.json"]`). Sin la clave, este paso no dice nada. Si la clave está rota, `/odd-ws:doctor` dice por qué: no propongas nada hasta que se arregle.

Son archivos con secretos. Muestra solo los nombres: nunca leas ni muestres su contenido, ni lo pases a un comando que lo imprima.

## Enlazar, y copiar solo si el usuario lo elige

Por cada archivo, propón un **enlace** del worktree al archivo del árbol principal: los dos usan el mismo archivo, y un cambio se ve en ambos. **La copia** va solo si el usuario lo elige: no sigue los cambios del original y deja un segundo archivo con secretos.

Antes de enlazar o copiar, el comando comprueba que el worktree lo ignora con `git -C "<worktree>" check-ignore -q "<archivo>"`, que sale con 0 si git lo ignora, con 1 si no y con 128 si falló. Si no lo ignora, no se enlaza ni se copia: quedaría a un `git add` de entrar a un commit. Díselo al usuario, que decide si su repo lo ignora. Así el archivo nunca se commitea, ni en el worktree ni en la instancia.

`<repo>` es la ruta de `workspace.local.json` (`repos.<repo>.path`), y `<worktree>`, la del worktree del paso 6. Cada comando comprueba primero que el original exista y que git lo ignore, no pisa un archivo que ya está en el worktree y, si no hace nada, imprime `no se enlazó <archivo>` (o `no se copió`):

- **macOS, Linux o WSL:**

  ```bash
  test -f "<repo>/<archivo>" && git -C "<worktree>" check-ignore -q "<archivo>" && ln -s "<repo>/<archivo>" "<worktree>/<archivo>" || echo "no se enlazó <archivo>"
  ```

- **Windows, en PowerShell.** El enlace simbólico puede pedir el modo de desarrollador o una terminal de administrador: si falla por permisos, dilo y ofrece la copia, que el usuario elige o no. En Git Bash de Windows, `ln -s` copia el archivo en lugar de enlazarlo, sin avisar: no lo uses ahí.

  ```powershell
  git -C "<worktree>" check-ignore -q "<archivo>"; if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath "<repo>\<archivo>")) { New-Item -ItemType SymbolicLink -Path "<worktree>\<archivo>" -Target "<repo>\<archivo>" } else { "no se enlazó <archivo>" }
  ```

- **La copia, solo si el usuario la elige**, con las mismas comprobaciones. `Copy-Item` pisa lo que encuentra, así que también se comprueba que el destino no exista:

  ```bash
  test -f "<repo>/<archivo>" && test ! -e "<worktree>/<archivo>" && git -C "<worktree>" check-ignore -q "<archivo>" && cp "<repo>/<archivo>" "<worktree>/<archivo>" || echo "no se copió <archivo>"
  ```

  ```powershell
  git -C "<worktree>" check-ignore -q "<archivo>"; if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath "<repo>\<archivo>") -and -not (Test-Path -LiteralPath "<worktree>\<archivo>")) { Copy-Item -LiteralPath "<repo>\<archivo>" -Destination "<worktree>\<archivo>" } else { "no se copió <archivo>" }
  ```

Si sale `no se enlazó` o `no se copió`, mira cuál de las comprobaciones falló: que el original exista en el árbol principal, que el destino no exista ya y el `check-ignore` solo.

## Quién corre el comando

- **En un repo del equipo, lo corre el usuario:** dale el comando de su sistema, uno por archivo, y que te diga qué salió.
- **En un repo con `"own": true`**, córrelo tú, después del `worktree add`, y muestra lo que salió. Si falla, muestra el error y no lo reintentes de otra forma.

Lo que quedó enlazado o copiado va a «Contexto técnico», en una línea aparte y solo con los nombres: `- Archivos locales: <archivo> (enlace o copia), …`.
