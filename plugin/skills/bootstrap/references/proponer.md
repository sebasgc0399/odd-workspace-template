# Lo que trae `--proponer` sin `--spec`

Es la detección en JSON, que no escribe nada. La usa `references/completo.md`.

- **`repos`:** los repos git que lista algún `.code-workspace` de la raíz o, sin él, los que están dentro de ella o al lado (los que se llaman parecido, si los hay, y nunca uno de otra instancia), con un nombre corto, su ruta y las extensiones de sus archivos versionados, de la más usada a la menos. Cada uno trae además:
  - `dueno_del_remoto`, `own` y `own_por`: el dueño que dice la URL de su remoto (`origin`, o el único que tenga) y si el repo es tuyo. `own` es `true` si el dueño es tu usuario de `gh` (`own_por`: `gh`) o, sin `gh`, si todos los commits recientes del repo son de ese dueño (`own_por`: `commits`); `false` si `gh` dice otro usuario y los commits no son de ese dueño; `null` si no se pudo saber (sin remoto, sin `gh` y con commits de otros, o `gh` dice otro usuario y los commits son del dueño). Se usan en «Lo que decides».
  - `reglas_escritas`: los archivos de reglas que el repo ya tiene versionados (su `CLAUDE.md` o `AGENTS.md`, un `CONTRIBUTING`, los agentes, skills o comandos de su `.claude/` y una carpeta de gotchas). Se usan en «Lo que sigue».
- **`mismo_lenguaje`:** los grupos de extensiones de esos repos que son de un mismo lenguaje, como `[".ts", ".mjs"]` o `[".kt", ".kts"]`. Son lo único que se ofrece sumar a una capa.
- **`repo_de_codigo`:** `true` si la raíz es la raíz de un repo git con archivos versionados y sin `workspace.config.json`: la ubicación se pregunta antes, con el paso 1 del `SKILL.md`.
- **`avisos`:** una carpeta del workspace que no es repo, un workspace que no se pudo leer, demasiados repos al lado para elegir, o un `AGENTS.md` que Claude Code va a dejar de leer. Pásaselos al usuario: van en «Lo que pide atención».
