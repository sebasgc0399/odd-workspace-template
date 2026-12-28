# Dos fallas del guard (R84)

**Objetivo:** cerrar dos huecos de la `0.74.0`, y nada más. **Rama:** `fix/v0741`, sobre la `0.74.0`. **Pruebas:** `python tools/suites.py plugin/scripts/guard_comandos.tests.py`, todas al final, y el CI de Linux y macOS.

## Specs

- **S1. Un borrado de PowerShell se frena igual con la ruta pegada a su parámetro que suelta.** `Remove-Item -Path:$dir -Rec -Fo` pasaba sin aviso, y `Remove-Item -Path $dir -Rec -Fo` se frenaba. Es de la `0.58.0`: desde ahí, el guard fallaba por dentro al leer esa ruta, y al fallar solo frena lo que reconoce a simple vista, que no incluye las opciones abreviadas ni `rd` o `rm` con esas opciones de PowerShell. Pasaba solo si la ruta empezaba por una variable.
- **S2. Un secreto no entra sin la pregunta porque git no pudo leer el repo.** El guard le pregunta a git qué entraría y, si git fallaba, lo leía como «no entra nada»:
  - **la carpeta todavía no existe,** porque la crea el mismo comando: `mkdir -p docs && cd docs && git add -A ..`. Ahora se mira desde la raíz del repo que la contiene;
  - **git falla por otra cosa,** como un índice dañado, un repo de otro dueño o un `diff.orderFile` que apunta a un archivo que ya no está: ahora pregunta, con el aviso que ya existía, y queda en `hooks-fallas`. Vale para las dos lecturas, la del repo y la de lo que ya está en el índice.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1 | en línea | hecha: rojo antes, verde después |
| T2 | S2 | en línea | hecha: rojo antes, verde después |

## Log

- **L1** (el autor, 2026-12-28, verbatim): «Sí, arregla ahora solo esos dos huecos, cada uno con su prueba, y publícalos con el ok del Auditor. No metas ahí lo demás que esperaba en la 0.75.0.»
- **L2, de dónde sale** (2026-12-28): una revisión externa preguntó qué pasa cuando el guard falla por dentro. Las dos formas las encontró un verificador, y se repitieron como proceso real de `hooks.json`. Ninguna aparece así en los 23.293 comandos reales del estudio.
- **L3, lo que no entra:** que una falla interna del guard deje pasar el comando sin anotarla. Se decide aparte. La `0.75.0` (`feat/v075`) sigue esperando y se rehace sobre esta.
- **L4, tres verificadores sobre el arreglo** (2026-12-28): los tres, «resiste». En 23.016 comandos reales, el arreglo no cambia ninguna decisión. De sus reparos entraron los de estas dos fallas: la lectura que falla se anota una vez por comando y no cuatro, su fila en `Doc/hooks.md`, y tres pruebas más firmes.
- **L5, la lectura del Auditor** (2026-12-28): sin bloqueantes. La lectura de lo que ya está en el índice tenía la misma falla; se cerró con su prueba, que en la `0.74.0` se repite en el primer commit de una rama nueva con un `diff.orderFile` que no existe.
- **L6, un límite conocido** (2026-12-28): `git worktree add wt && cd wt && git add -A`, o crear una carpeta y hacerle `git init` en el mismo comando, pregunta por el `.env` sin ignorar del repo de arriba, aunque no vaya a entrar. Es prudente y raro, y se deja así.
