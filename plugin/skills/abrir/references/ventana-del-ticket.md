# La ventana del ticket

Detalle del paso 6 de `/odd-ws:abrir`: el `.code-workspace` del ticket y el de la raíz, cuando el ticket lleva al menos un worktree.

## El `.code-workspace` del ticket

Si el ticket lleva al menos un worktree, escribe `<ticket>/<id>.code-workspace` con la carpeta del ticket primero y después cada worktree, con su ruta de «Worktree y rama» escrita para que se resuelva desde la carpeta del ticket. VS Code resuelve una ruta relativa desde la carpeta del `.code-workspace`, no desde el repo ni desde la raíz, así que no la copies tal cual: escríbela absoluta y con `/` como separador (`D:/repos/app-T-1`, porque en JSON una `\` sin escapar rompe el archivo), o relativa, calculada desde la carpeta del ticket.

```json
{
  "folders": [
    { "path": "." },
    { "path": "<ruta del worktree>" }
  ]
}
```

Si ya existe (un ticket que se retoma), suma el worktree con Edit, sin tocar el resto. Abierto en VS Code, la carpeta del ticket es el directorio principal, con su `CLAUDE.md` y su `.claude/settings.json`, y los worktrees entran como directorios adicionales: una ventana por ticket. Sigue la regla del bootstrap, como el de la raíz: con rutas relativas en todas sus carpetas, entra al commit con el ticket; con alguna absoluta (una letra de unidad, `/`, `\` o `uri`), solo vale en esta máquina y queda sin trackear, así que el commit del paso 8.4 lo deja afuera.

## El `.code-workspace` de la raíz

**Si la raíz tiene un `.code-workspace`** (el usuario trabaja desde VS Code), suma el worktree como carpeta, después de la raíz, con Edit y sin tocar el resto, y avisa que VS Code lo toma al recargar la ventana. Así la sesión de la raíz puede editarlo sin pedir permiso. `/odd-ws:cerrar` lo saca al cerrar el ticket.
