# Los estudios decididos: el RDD honesto, vigilar el PR, los moldes y el mapa, las reglas que cambian, la mudanza y los documentos al día (R26)

Objetivo: llevar a código y a texto lo que el autor decidió de los estudios el 2026-11-29 ([decisiones-pendientes](../estudios/decisiones-pendientes.md)), con lo chico primero, y dejar el README, los documentos y la página al día antes del video del primer ticket.
Rama: `feat/estudios-decididos`, en `D:/Project/odd-ws-wt/estudios-decididos`, desde la punta de la `0.23.0`. Antes de publicar, la rama integra la `0.23.0` publicada (L1). Entrega: un commit por unidad. Sale en la `0.24.0`; se publica con el ok del autor, el ok final del auditor y el CI en verde.
Pruebas: `python plugin/scripts/<script>.tests.py` y `python tools/<herramienta>.tests.py` (en Linux y macOS, `python3`), y `node --test plugin/shim/*.test.ts`. El pre-commit corre todas las suites, con el `GIT_INDEX_FILE` del commit en el entorno.

## Specs

El origen es el alcance que aprobó el autor (L1), sacado de las respuestas que aceptó en la página de decisiones. Lo marcado como **decisión de diseño** sale de esa página o del mapa del explorador (L2), y queda a ratificar por el autor.

- **S1** (I63 con I80, la A). «RDD (A): los textos honestos sobre qué cubre apagarlo, el comando de instalación del doctor para la v5, y que el doctor lea el estado del RDD de cada repo, sin tocarlo.»
  - **Decisión de diseño:** el doctor corre `gentle-ai review mode status --cwd <repo> --json` por cada repo declarado, una línea por repo con el id `rdd-<repo>`, `unavailable` como aviso y sin arreglo para los repos del equipo; sin instancia, sin repos o sin gentle-ai, no suma filas. Los textos dicen que apagar el RDD con el doctor cubre solo el clon de la instancia y que el RDD automático corre solo con riesgo `high`.
- **S2** (I100, la v0). «Vigilar el PR (v0): a demanda, solo lectura, solo GitHub.»
  - **Decisión de diseño:** un script nuevo, `plugin/scripts/vigilar_pr.py`, con `gh pr view --json`, `gh pr checks` y `gh api graphql` para contar y ubicar los hilos sin resolver, sin traer el texto de ningún comentario; su paso va en `cerrar/references/entrega.md`, y su fila en la tabla de `SECURITY.md`. Fuera de GitHub lo dice claro.
- **S3** (I100, el guard temporal). «Con su fila en `SECURITY.md` y el guard temporal de `gh` en los repos `agent_readonly`.»
  - **Decisión de diseño:** en un repo con `agent_readonly: true`, la sesión principal pregunta ante todo `gh` fuera de una lista corta de lecturas (`pr view/checks/list/diff`, `run view/list`, `api` sin campos ni método); un `$(gh …)` o un `-R owner/repo` preguntan.
- **S4** (I21 con I78 e I79, los pasos 0 a 2). «Moldes y mapa (pasos 0 a 2): el texto honesto del bootstrap sobre `propio`, la tabla de `## Moldes` y la receta del mapa.»
  - **Decisión de diseño:** el bootstrap deja de prometer que `propio` compara contra los moldes de la instancia; `## Moldes` de la plantilla de capa pasa a una tabla (pieza, molde vigente, lo que no se imita, dónde se registra lo nuevo) con la línea «Medido en `<repo>@<hash>`»; `criterios` suma la línea de «sin hermano» y la de precedencia; la receta va en `abrir/references/mapa.md`, con una línea en `abrir` y una viñeta en el cierre del bootstrap. `Doc/actualizar.md` avisa que esas skills son de la instancia y no se regeneran.
- **S5** (I22). «Reglas que cambian: la regla de las filas y O2 (`matriz.py` valida «reemplazada por»).»
  - **Decisión de diseño:** el sentido de `resumen` nunca cambia en el lugar; retirar es `destino` a `descarte` con `reemplazada por <ID>` en `motivo`, y O2 valida que ese ID exista en la misma capa.
- **S6** (I45). «Mudanza: la guía `Doc/mudanza.md`.»
  - **Decisión de diseño:** un archivo propio, enlazado desde el README y `Doc/equipo.md`, sin nombrar un host, con `git bundle` como alternativa y `autoMemoryDirectory` para que la memoria no dependa de la ruta.
- **S7** (O6). «El consolidado: desglosa `destino` por acuerdo y severidad, para la alarma de O6.»
- **S8** (I101). «Opcional: I101, el cuelgue del guard con muchos `git -c`, si sale chico.»
  - **Decisión de diseño:** el mapa encontró la causa (dos alternativas que se pisan en la regex `PUSHES`) y un arreglo de dos líneas; entra.
- **S9** (los documentos al día). «Por cierto me gustaria que revisaramos el Readme o documentacion o la pagina si esta desactualizada»
  - Lo que hay que corregir sale de la revisión de solo lectura (L3).
- **S10** (la versión). El CHANGELOG de la `0.24.0`, la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`, el roadmap y `huellas.json`. Después, un verificador independiente y la auditoría.

## Tareas

| ID | Specs | Qué | Ruta | Estado | Commit |
|----|-------|-----|------|--------|--------|
| T0 | todas | Este documento, su espejo en engram y R26 en el roadmap | inline | hecha | `6e92634` |
| T1 | S1 | El RDD en el doctor | writer A, en paralelo (motivo: superficies disjuntas, de varios minutos cada una) | hecha (L4) | `dc1931d` |
| T2 | S2 | Vigilar el PR | writer B, en paralelo | hecha (L4) | `14603ce` |
| T3 | S8, S3 | El cuelgue de `git -c` y el guard de `gh` | writer C, en paralelo (un solo dueño de `guard_comandos.py`) | hecha (L4) | `6e92634` |
| T4 | S5 | Las reglas que cambian | writer D, en paralelo | hecha (L4) | `180ae36` |
| T5 | S4 | Moldes y mapa | writer E, en paralelo | hecha (L4) | `0564914` |
| T6 | S6, S7 | La guía de mudanza y el desglose del consolidado | un writer de documentos con T7 (motivo: el respaldo del contexto largo) | hecha (L5) | `f499007` |
| T7 | S9 | Los documentos al día | el mismo writer de documentos | hecha (L5) | `f499007` |
| T8 | S10 | El CHANGELOG, la versión, el verificador y la auditoría | docs inline; verificador delegado | en curso (L5) | |

## Log

- **L1** (2026-11-29) El autor:
  - sobre el video y el paralelo: «Pensaba esperar la version 0.24.0, para el video, por eso queria que si podemos avanzar con wortrees o tenemos que esperar»;
  - aprobó el alcance propuesto: «Sí, va ese alcance»;
  - pidió revisar los documentos: «Por cierto me gustaria que revisaramos el Readme o documentacion o la pagina si esta desactualizada»;
  - recordó la auditoría: «No olvides al auditor».
- **L2** (2026-11-29) El mapa del explorador, sobre la punta de la `0.23.0` (engram `odd/estudios-decididos/mapa`). Los núcleos de `cerrar` y `revisar` no tienen lugar, así que lo nuevo va a `references/`. Los choques: `guard_comandos.py` (S3 y S8, un solo writer), y `Doc/diseno.md`, `Doc/uso.md`, el README y `SECURITY.md`, que los toca el orquestador al final.
- **L3** (2026-11-29) La revisión de solo lectura del README, los documentos y la página, sobre la punta de la `0.23.0` (engram `odd-ws/revision-docs-2026-11-29`), con 18 hallazgos para S9.
  - **Lo que engaña:** en Pi, el README dice que corras `/skill:bootstrap`, pero sin decirle que usas Pi la instancia queda solo de Claude Code; lo mismo en la página, y en Codex la indicación está escondida. Lo de `SECURITY.md` (en Codex la red de un subagente bloquea) se corrige en la `0.23.0`.
  - **Lo que falta o sobra:**
    - `SECURITY.md` en la tabla de documentos y en la página;
    - `.pi/agents` en la tabla del bootstrap;
    - que el guard compara cada commit con el recibo;
    - las claves opcionales de la config;
    - un paso «corre el doctor» que el bootstrap ya hace;
    - restos de versiones viejas («anterior a la `0.12.0`», «pendiente X7»);
    - la forma de Pi de `/skill:doctor` en `Doc/actualizar.md`;
    - los nombres reservados `general` y `diseno`;
    - el commit del sello en la página;
    - el infinitivo de la descripción de `revisar`.
  - **La descripción del plugin:** el autor aprobó la frase nueva: «Sí, me sirve esa frase nueva». Queda «Que tu agente no vuelva a cometer el mismo error: lo que le corriges se vuelve un chequeo que corre solo», en los dos `plugin.json` y en `marketplace.json`.
- **L4** (2026-11-29) Los cinco writers, en paralelo en este árbol, desde `df350c1`, cada uno en su superficie.
  - **T1, writer A (S1):** el doctor sugiere `go install …/gentle-ai/v5/…@latest` y suma `rdd-<repo>` por cada repo de la config, de solo lectura. Apagado da OK; encendido, AVISO sin arreglo (en `controles`, OK); `unavailable` o ilegible, AVISO sin arreglo. Sin repos, instancia ni gentle-ai no suma filas. `gentle-ai review mode status --json` no tiene un campo «unavailable»: es un exit distinto de 0 con un estado sin resolver, igual en la 4.2.0 y la 5.1.0. `doctor` 265/265, nueve mutantes.
  - **T2, writer B (S2):** `vigilar_pr.py`, a pedido, de solo lectura y solo en GitHub, con su paso en `cerrar/references/entrega.md` y su fila en `SECURITY.md`. La consulta GraphQL va por stdin (`--input -`) para no usar campos; nunca sale el texto de un comentario. Sale con 0, 1 o 2; los checks pendientes no son error. 16/16, nueve mutantes.
  - **T3, writer C (S8 y S3):**
    - **S8:** la regex que proponía el mapa también se colgaba con opciones largas (`--?[\w-]+` se parte de dos maneras) y dejaba de ver un push forzado real. `PUSHES` ahora lee las opciones globales como git: `-c`, `-C`, `--git-dir`, `--work-tree` y `--namespace` siempre toman la palabra siguiente. Con 200 `-c`, el hook tarda menos de un segundo. El único cambio a propósito: `git -C push …` ya no cuenta como push.
    - **S3:** en un repo `agent_readonly`, la sesión principal pregunta ante todo `gh` fuera de la lista corta de lecturas, y también con `-R`, `--repo` o `GH_REPO`. Va después de la pregunta del recibo y antes de I37.
    - `guard_comandos` 118/118. La diferencial dio 51.063 evaluaciones: 1.635 son las preguntas nuevas de `gh` y 55 el cambio de `git -C push`, sin ninguna otra. Nueve mutantes.
  - **T4, writer D (S5):** `matriz.py --destinos` valida `reemplazada por <ID>` al comienzo del `motivo` de un `descarte`: el ID tiene que existir en la misma matriz y capa. Es FALLA, como el chequeo del descarte. `matriz` 72/72, siete mutantes.
  - **T5, writer E (S4):**
    - el bootstrap ya no promete que `propio` cambia la revisión, y sigue proponiendo `repo`;
    - `## Moldes` es una tabla con la línea «Medido en»;
    - `criterios` suma «sin hermano» y la precedencia;
    - la receta queda en `abrir/references/mapa.md`, con su viñeta en el cierre del bootstrap;
    - `abrir/SKILL.md` quedó en 17.403 bytes, a 5 del tope blando de 17 KiB;
    - 218/218 en bootstrap, ocho mutantes.
  - **Decisiones que se aceptan y quedan a ratificar por el autor:**
    - **T4:** una cadena de reglas retiradas que termina en una regla viva pasa, y un ciclo falla, porque una reversión no puede editar la fila vieja. El `motivo` cita `viva en <hash>`, el commit de antes del retiro, porque el que la retira todavía no existe cuando se escribe la fila. Una fila viva cuyo `motivo` empieza con la marca falla, como un retiro a medias.
    - **T3:** `git -C push …` deja de contar como push.
    - **T1:** en `controles`, un RDD encendido en un repo es OK.
  - **Los documentos:** como el contexto del orquestador ya es largo, T6 y T7 van a un writer de documentos, con los textos de diseño y las líneas que pidió cada writer (`scratchpad/r26-docs-brief.md`). `SECURITY.md` queda para después de integrar la `0.23.0`, que también lo cambia.
  - **Scratch de los writers, para la limpieza del autor:**
    - writer A: `%TEMP%\estudios-t1-Vc8l`, con carpetas `con` que hay que borrar desde Git Bash; también `%TEMP%\estudios-t1-real-*`, `%TEMP%\estudios-t1-sonda-*` y `%TEMP%\doctor-vbx7m0gb`;
    - writer B: `%TEMP%\vigilar-pr-egBG6w`;
    - writer C: `%TEMP%\oddws-t3-34niEZ`;
    - writer D: `%TEMP%\writerD-lJOx`;
    - writer E: `%TEMP%\tmp.lmi0Q9UF0w`.
- **L5** (2026-11-29) Los documentos, el merge y la versión.
  - **T6 y T7, el writer de documentos:** la guía `Doc/mudanza.md`, el desglose de `destino` en `revisar/references/recibo.md`, los textos de diseño de T1 a T5, las líneas que pidió cada unidad y 17 de los 18 hallazgos de la revisión, con la frase nueva del plugin. Lo que corrigió con razón: en Pi la pregunta del guard es un bloqueo solo sin pantalla, y `autoMemoryDirectory` tiene que ser absoluto o empezar con `~/`. Sin enlaces rotos, con todas las suites tocadas en verde.
  - **Los commits por unidad, de a uno:**
    - el documento con T3 en `6e92634`;
    - T1 en `dc1931d`;
    - T2 en `14603ce`;
    - T4 en `180ae36`;
    - T5 en `0564914`;
    - T6 y T7 en `f499007`.
  - **La `0.23.0` publicada** (`b8aeebe`) se integró en `d3e687c`, con dos conflictos de los dos lados: «Quién» de `Doc/hooks.md` y la descripción de la skill del doctor. `Doc/capas-y-reglas.md` pasó a nombrar `sin-capa` como reservado.
  - **La `0.24.0`:**
    - el CHANGELOG;
    - la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`;
    - `SECURITY.md`: el `gh` de la sesión principal y `review mode status --cwd`;
    - el roadmap: R26 e I101 hechas, y lo hecho de I21, I22, I45, I63, I78, I79, I80 e I100;
    - `huellas.json` regenerada después del merge. Ninguna plantilla que el doctor sigue cambia.
  - **Al roadmap, como ideas:** I104 (el rastro de W2 sin evento y la carga de `recibo` sin tickets) e I105 (los detalles de la salida de `--solapes`), que vienen del verificador y el auditor de la `0.23.0`.
  - **Sigue:** el verificador independiente sobre toda la rama, después la auditoría, el CI y la página.
- **L6** (2026-11-29) El verificador independiente y la auditoría, sobre `d3c1b67` contra `b8aeebe`.
  - **El verificador:** S1, S2 y S4 a S10 pasan, y el merge también; las 68 suites de Python dan verde (3043 pruebas) y las de Node 110/110. Encontró un bloqueante, B1 en S3: en un repo que no es protegido, un `gh` que escribe preguntaba (y en Codex bloqueaba) si el texto entre comillas de un argumento nombraba una ruta que contiene a un repo protegido, como `-t "Bug in / page"`. La regla usaba las menciones de la Capa 2 sobre todo el comando; el git no lo hace con un `git commit -m`.
  - **La auditoría:** «PUBLICABLE CON NOTAS», sin bloqueantes. Su W1, solo texto: con la configuración rota, la sesión principal pregunta ante un `gh` que escribe aunque no haya repos `agent_readonly`, y los documentos decían lo contrario.
  - **La tanda de corrección, una sola:**
    - **B1, un writer:** el `gh` se ubica por la carpeta de trabajo y los pasos del mismo comando (`cd`, `pushd`, `git -C`, `GIT_DIR` y los demás), como el git de la Capa 2, y no por las rutas del texto de sus argumentos; `-R`, `--repo`, `GH_REPO` y la configuración rota preguntan como antes. Las cinco órdenes del bloqueante salen iguales, byte a byte, a las de la `0.23.0`. 121/121 y doce mutantes.
    - **El aviso 1 del verificador, con B1:** `PUSHES` suma `--config-env` y `--attr-source`, que git real también lee con valor, así que `git --config-env a=B push origin +main` bloquea.
    - **W1 del auditor:** `Doc/hooks.md` y el CHANGELOG dicen lo de la configuración rota.
    - **W3:** `vigilar_pr.tests.py` sin `missing_ok`, de Python 3.8.
    - **W4:** dos rutas del L4 que un heredoc había convertido en caracteres de control.
    - **Avisos del verificador en documentos:**
      - los pasos del bundle de `Doc/mudanza.md` dejaban solo la rama activa; ahora bajan todas, y se probaron;
      - `defaults` entre las claves opcionales de la config;
      - el CHANGELOG avisa que `--destinos` puede dar FALLA en un `motivo` viejo que empieza con «reemplazada por»;
      - `SECURITY.md` dice «fuera de una lista corta de lecturas».
    - **Al roadmap:** I106 suma lo que el verificador vio que pregunta de más (`GH_REPO` en un texto y el valor de una opción que empieza con `-R`).
  - **Quedan como notas:**
    - `vigilar_pr.py` no reconoce un alias de ssh de GitHub;
    - el agente conoce `vigilar_pr.py` solo desde `cerrar`;
    - un valor por defecto futuro «off» de gentle-ai saldría como `unavailable`;
    - los caracteres de control de gentle-ai en `rdd-<repo>`;
    - `abrir` y `revisar` quedan a 5 y 4 bytes de su tope;
    - el `gh` detrás de `env -C <dir>` o de una asignación entre comillas no se ve (ya pasaba).
  - **Scratch, para la limpieza del autor:**
    - verificador: `%TEMP%\tmp.rLU6lW8H0T`;
    - auditor: `%TEMP%\audit-024.Ojgp`;
    - writer de B1: `%TEMP%\oddws-b1-jvYu`.
- **L7** (2026-11-29) El rechequeo de la tanda, sobre `2f1e770`.
  - **El verificador:** B1 corregido. Las órdenes del bloqueante salen como en la `0.23.0`, la regla sigue preguntando en el repo protegido, tras un `cd` o un `git -C` hacia él, con `-R`, `--repo` o `GH_REPO`, con la configuración rota y con `$(gh …)` adentro; las únicas diferencias contra `d3c1b67` son las buscadas.
  - **La auditoría:** ok final sobre `2f1e770`, con el CI en verde. Su W6, que no condiciona el ok: desde el arreglo de B1, una carpeta que el mismo comando arma con una variable, un `for` o una sustitución (`D=../db; cd $D; gh pr create`) ya no se ve, y el `gh` pasa; la pregunta del git de la Capa 2 sí lo ve, así que «como el git de la Capa 2» del commit y de L6 no es exacto. No empeora nada frente a la `0.23.0`, donde ningún `gh` preguntaba.
  - El orquestador le planteó al autor publicar ya (A) o sumar antes la línea en los documentos (B), recomendando A. El autor: «b».
  - **Lo que entra:** la línea en «Lo que no ve» del `gh` de `Doc/hooks.md`, y la idea I107 en el roadmap para resolver esas carpetas en el código.
