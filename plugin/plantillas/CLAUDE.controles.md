# {{nombre}} — guía de trabajo

<!-- odd-ws:perfil controles -->

Instancia de **{{nombre}}** con el perfil `controles` de `odd-ws` (`"profile": "controles"` en
`workspace.config.json`): lo que el usuario te corrige se vuelve una regla. Cómo se trabaja y quién revisa lo
decide él.

## Qué controla

- **Los comandos peligrosos** (`guard_comandos`): bloquea un force push, un `reset --hard`, un `clean -f` y los
  borrados recursivos fuera del scratch. En un repo con `"agent_readonly": true`, pregunta antes de cualquier
  git que no sea de lectura.
- **Las ediciones en una capa** (`verificar_capa`): si la capa ya tiene reglas, te las da antes de tu primera
  edición, que se bloquea si no las leíste; después de cada una corren sus chequeos.
- **El fin del turno** (`revisar_turno`): las reglas corren sobre lo que cambió en el turno, aunque se haya
  escrito por la terminal.
- **El commit de la instancia** (`.githooks/pre-commit`): corre las pruebas de las reglas.

`/odd-ws:doctor` revisa que todo esté bien instalado. Un hook se apaga con `"disabled_hooks"` en
`workspace.config.json`.

## Cómo nace una regla

El usuario te corrige algo y escribe `/odd-ws:graduar`: ve la regla y, con su sí, queda guardada. Cada regla es una
fila de `.claude/reglas/matriz.csv`, con su evidencia en `.claude/reglas/evidencia.md`, y se cumple en un chequeo
(`.claude/reglas/verificar_<capa>.py`) o en los no-negociables de `capa-<capa>`. Para cambiar una, el usuario
escribe `/odd-ws:graduar` y dice cuál: editada a mano, deja de bloquear.

Hay dos atajos: `/odd-ws:cerrar memorias` propone reglas desde las memorias del proyecto, y `/odd-ws:paquetes` trae
las de otro repo git.

## Los repos de código

La instancia es su propio repo de git, así que lo de cada repo no carga solo aquí. Antes de trabajar en uno, lee su
`CLAUDE.md` (o `AGENTS.md`), en la ruta que da `workspace.local.json`: sus reglas valen también desde aquí.

Si usas engram, la memoria de cada repo vive en su propio proyecto: el que da `mem_current_project` con la ruta del
repo como `cwd`. Busca también ahí, y guarda con `mem_save`, ese `project` y sin `session_id`.

## Pasar a `completo`

El perfil `completo` suma tickets, writers, revisores y recibos. Sin él no aplican `/odd-ws:abrir`,
`/odd-ws:revisar`, `/odd-ws:eval-reviewers` ni `/odd-ws:cerrar` sin `memorias`. Para pasar, el usuario quita
`"profile": "controles"` de `workspace.config.json` y commitea ese cambio, borra este archivo (si lo editó, guarda
antes sus cambios) y corre `/odd-ws:bootstrap`, que completa lo que falta sin pisar nada. Después no se puede
volver a `controles`.
