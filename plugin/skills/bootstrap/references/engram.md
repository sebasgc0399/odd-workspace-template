# Las memorias de bugfix en engram

Con `controles`, antes del cierre del paso 6, mira si engram ya tiene memorias de bugfix de los repos de la instancia. Si las tiene, la matriz no tiene por qué esperar: el cierre propone sembrarla con `/odd-ws:cerrar memorias`. Solo lees: no guardes ni cambies nada en engram.

1. **Las herramientas.** En Claude Code, las `mem_*` pueden llegar diferidas: búscalas con ToolSearch (por ejemplo, `mem_search`). Si después de buscarlas no aparecen, la línea no va y el cierre sigue como siempre.
2. **El proyecto de cada repo.** `mem_current_project` con la ruta del repo como `cwd` (o `directory`), la de `local.repos.<repo>.path` en la spec. Si la `path` que devuelve no es la del repo, o el proyecto sale ambiguo (con `available_projects` o con la fuente `ambiguous`) o vacío, salta ese repo: no adivines el proyecto.
3. **Sus memorias de bugfix.** `mem_search` con ese `project`, `query: "bugfix"`, `type: "bugfix"`, `scope: "project"` y `limit: 1`. La búsqueda de engram también mira el tipo de cada memoria, así que si el repo tiene una memoria de bugfix, la trae.
4. **La línea.** Si al menos un repo trajo una, antes del texto fijo y en una línea aparte (después de la de `claude`, si va) escribe «`<repo>` ya tiene memorias de bugfix en engram: siémbralas hoy en la matriz con `/odd-ws:cerrar memorias`, que propone cuáles graduar.», tal cual. Con varios repos, nómbralos separados por coma, con «y» antes del último, y con «ya tienen». Si ningún repo trajo una, la línea no va.
