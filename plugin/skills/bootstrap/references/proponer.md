# Lo que trae `--proponer`

Los campos de la detección del paso 2 que no están en el `SKILL.md` (`repo_de_codigo` y `proyecto` sí están ahí), y para qué se usa cada uno.

- **`repos`:** los repos git que lista algún `.code-workspace` de la raíz, con un nombre corto, su ruta y las extensiones de sus archivos versionados, de la más usada a la menos. Cada uno trae además:
  - `dueno_del_remoto`, `own` y `own_por`: el dueño que dice la URL de su remoto (`origin`, o el único que tenga) y si el repo es tuyo. `own` es `true` si el dueño es tu usuario de `gh` (`own_por`: `gh`) o, sin `gh`, si todos los commits recientes del repo son de ese dueño (`own_por`: `commits`); `false` si `gh` dice otro usuario y los commits no son de ese dueño; `null` si no se pudo saber (sin remoto, sin `gh` y con commits de otros, o `gh` dice otro usuario y los commits son del dueño). Se usan en «Lo que decides», en `completo` (paso 3).
  - `reglas_escritas`: los archivos de reglas que el repo ya tiene versionados (su `CLAUDE.md` o `AGENTS.md`, un `CONTRIBUTING`, los agentes, skills o comandos de su `.claude/` y una carpeta de gotchas). Se usan en «Lo que sigue», en `completo` (paso 6).
- **`mismo_lenguaje`:** los grupos de extensiones de esos repos que son de un mismo lenguaje, como `[".ts", ".mjs"]` o `[".kt", ".kts"]`. Son lo único que se ofrece sumar a una capa (paso 3).
- **`gentle_ai`:** `true` si esta máquina tiene gentle-ai, con la misma detección que el ítem `gentle-ai` del doctor. Se usa en «Lo que sigue», en `controles` (paso 6): no decide el perfil.
- **`avisos`:** una carpeta del workspace que no es repo, un workspace que no se pudo leer. Pásaselos al usuario: van en «Lo que pide atención» (paso 3).
