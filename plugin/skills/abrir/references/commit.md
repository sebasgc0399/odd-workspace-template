# El commit del ticket

Detalle del paso 8.4 de `/odd-ws:abrir`, que también siguen los commits que lo citan: renombrar, partir y la siembra. Los pasos que se citan son los del `SKILL.md`.

Así el ticket tiene historia desde el primer día, y el commit de `cerrar` no se lleva todo de una vez: en un ticket real, el cierre barrió 151 archivos. `git add` explícito, nunca `-A`, y en el mismo comando `git commit` con las mismas rutas: la carpeta del ticket, sin su `.code-workspace` si quedó sin trackear (paso 6), y el `.code-workspace` de la raíz si este `abrir` le sumó el worktree y git ya lo sigue (`git ls-files -- ':/<archivo>.code-workspace'` lo imprime); si no lo sigue, queda así, como lo dejó el bootstrap. Nunca hagas push.

**macOS, Linux, WSL o Git Bash:**

```bash
git add -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] [':/<archivo>.code-workspace'] && git commit -m "chore(<id>): abre el ticket" -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] [':/<archivo>.code-workspace']
```

**Windows, en PowerShell**, que no acepta `&&`:

```powershell
git add -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] [':/<archivo>.code-workspace']; if ($LASTEXITCODE -eq 0) { git commit -m "chore(<id>): abre el ticket" -- ':/<ticket>' [':!/<ticket>/<id>.code-workspace'] [':/<archivo>.code-workspace'] }
```

- **Por ruta, en un solo comando.** `git commit -- <rutas>` lleva solo esas rutas: lo que otra sesión tenga stageado se queda en el índice y no entra con tu mensaje, así que no saques nada del índice.
- **Si git no puede crear `index.lock`**, mira de cuándo es. Con más de diez minutos, casi siempre es de un commit que se cortó: dile al usuario su ruta y su fecha, para que lo borre si nadie más está commiteando ahí; tú no lo borres. Si es más nuevo, otra sesión está usando el índice, casi siempre con un commit, y su pre-commit corre las pruebas de las reglas, que pueden tardar: espera a que ese commit termine, que es cuando git borra el lock (no más de un par de minutos), y reintenta el mismo comando una vez. Si vuelve a fallar, muestra el error y detente, sin borrar el lock.
- **«Nada para commitear» es un aviso** (`nothing to commit` o `no changes added to commit`): dilo en una línea, con lo que respondió git, y no digas que commiteaste.
- Si el pre-commit de la instancia falla, muestra su salida: no lo saltees con `--no-verify`.
