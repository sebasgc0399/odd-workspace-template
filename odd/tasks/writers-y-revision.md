# Writers y revisión sin trabas (R39)

Objetivo: que un writer no quede trabado por un chequeo que no puede arreglar, que la revisión no cueste de más cuando solo pesa la capa, y los seguimientos del motor que encontró la prueba de uso real de la `0.34.0`. Rama `feat/r39-writers-y-revision`, desde `feat/r38-promesa-y-vista` (arrancó en `8ac1b2a`, el último commit de código de R38, y se pone al día con un fast-forward). Entrega: la `0.36.0`, sin push ni publicación hasta el ok del autor (L1). Pruebas: las suites `*.tests.py` de `plugin/scripts` y las `*.test.ts` del shim, que corre el pre-commit.

## Specs

- **S1** (I149, prioridad alta): **Writers, el chequeo que no pueden arreglar.** Cuando un chequeo en `bloqueo` pide renombrar un archivo, el writer puede renombrarlo dentro de su superficie, o el aviso le dice que cierre `partial` nombrando el renombre para que lo haga el orquestador, sin reintentar. `writer_guard.py:36-39` le prohíbe `git mv` y `git rm` al writer, y la pista de `guard_comandos.py:1405` solo cubre archivos que ya están en git. En la prueba, un chequeo de nombre de archivo bloqueó 17 ediciones seguidas de un writer, que cerró `partial` dos veces; el orquestador renombró a mano.
- **S2** (I151, prioridad media): **Revisar, la rápida cuando solo pesa la capa.** Cuando el único motivo del modo `completo` es la señal de capas y el conteo de consumidores no vale, `revisar` ofrece bajar a `rapido` sin depender de la respuesta a «¿va a un líder?». `triaje.py:439-442` invalida el conteo de consumidores fuera de T-SQL, así que todo cambio de otra capa va a `completo`. `revisar/references/recibo.md:28` pide ofrecer la bajada, pero el agente saltó la pregunta del líder y no la ofreció nunca. Cada corrida completa leyó de 3,8 a 4,2 M de tokens de caché.
- **S3** (P12, prioridad media): `recibo.py --check` después de un fast-forward propone un rechequeo con `--previo` que mete en el recibo un archivo de otro ticket (`recibo.py:61-64`)
- **S4** (P13, prioridad media): `quitado.py --repo` toma el merge-base con `origin/HEAD` aunque el ticket declare otra base, y metió 2 commits que no eran del ticket (`quitado.py:353`).
- **S5** (P14, prioridad baja): prioridad baja: el scratch de los writers cae en `%TEMP%`, donde el guard bloquea `rm -rf`, y limpiarlo terminó como tarea manual del usuario; `writer-generico.md` no dice dónde va
- **S6** (I156, prioridad baja): **El porqué, sin ruido en archivos nuevos.** El contexto del porqué después de editar no sale cuando el archivo no está en `HEAD`. «sin historia (no está en HEAD)» salió en las 20 ediciones de un writer sobre archivos nuevos (`porque.py:298`).
- **S7** (L7 de [promesa-y-vista](promesa-y-vista.md), el seguimiento que va con S2 porque toca el mismo código): «Seguimiento para R39: el `triaje.py` real tiene el mismo problema en una máquina cargada y debería usar `recibo.TIMEOUT_GIT`.»

Decisiones del orquestador, sobre el mapa de un explorador (L2):
- **S1**, por el mensaje y no habilitando `git mv`. `writer_guard` no tiene una superficie por writer contra la cual medir un renombre, y `git mv` no sirve con un archivo sin trackear, que fue justamente el caso del incidente. Cuando un writer queda frenado por un chequeo, el mensaje le dice que, si el arreglo es renombrar o mover el archivo, no reintente y cierre `partial` nombrando el renombre (de → a). Lo mismo dicen `writer_stop` y «Tus límites» de las plantillas.
- **S2**: el triaje calcula él mismo si cabe la bajada (`recibo.riesgos_reales`) y la deja en una clave `bajada` de `triaje.json` y en una línea de su salida. La skill la ofrece siempre junto con la pregunta del líder, y la compuerta real sigue en `recibo`.
- **S7**: el triaje corre los git de `verificar_capa` con su propio plazo de 120 s, con un cambio acotado a su llamada.
- **S3**: se saca de «fuera de lo revisado» el archivo cuyo blob en el índice es igual al de la base nueva, solo cuando la base vieja es ancestro de esa base. Se lo nombra con «la base se movió». Sin `origin/HEAD`, queda como hoy.
- **S4**: `abrir` anota la base entre backticks en «Worktree y rama», y `quitado.py --ticket <carpeta>` la usa. Si no está, cae en `origin/HEAD` y lo dice.
- **S5**: el scratch del writer va bajo `<temp>/claude/…`, donde el guard deja borrar, con un marcador `{{host:scratch}}` por host.
- **S6**: el porqué de después de editar calla con un archivo que no está en `HEAD`.

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| T1 | S1, S5, S6 | delegada (writer, unidad en paralelo): los writers y sus mensajes (`verificar_capa.py`, `writer_stop.py`, `odd_ws/porque.py`, las plantillas `writer.md` y `writer-generico.md`, el marcador `{{host:scratch}}` de los tres hosts) | hecha (L3) | `a167c5d` |
| T2 | S2, S7 | delegada (writer, unidad en paralelo): el triaje (`triaje.py`, `revisar/SKILL.md`, `revisar/references/recibo.md`); riesgo 3, una clave nueva en `triaje.json` | hecha (L5) | `b45e8e3` |
| T3 | S3, S4 | delegada (writer, unidad en paralelo): el recibo y la base del ticket (`recibo.py`, `quitado.py`, `plantillas/ticket.md`, `abrir/SKILL.md`, `cerrar/references/quitado.md`); riesgo 2, la compuerta del commit: verificador | hecha: verificador y rechequeo (L6 a L8) | `65ee784` |
| T4 | todas | inline: la versión `0.36.0` | hecha (L9) | |
| T6 | S3, S4 | delegada (writer): la tanda de corrección de la auditoría (L10), avisos 1, 2 y 3; los 5, 6 y 7, inline | hecha (L11) | `77abca5` |
| T5 | todas | la auditoría | ok de auditoría sobre el código (L10); falta el ok final sobre el commit que se mergea | |

## Log

- **L1** (2026-12-08) El autor, sobre el plan de seis versiones: «Vale, me parece bien, quiero que trabajes toda la noche en loop y trabaja con el auditor». El ok de publicar no está dado: sin push, sin tags, sin release.
- **L2** (2026-12-08) Un explorador mapeó S1 a S7 sobre el código de R38, con rutas y líneas. Está en el scratch del orquestador (`r39-mapa.md`), y las decisiones van arriba.
- **L3** (2026-12-08) T1 escrita, sin commitear.
  - S1: a un writer frenado por un chequeo se le suma «Si el arreglo es renombrar o mover un archivo, no reintentes… Cierra con `estado: partial` y nombra el renombre (de → a)», en `verificar_capa`, en `writer_stop` y en «Tus límites»; a cualquier otro agente el texto no le cambia.
  - S5: el marcador `{{host:scratch}}` es texto fijo y no la ruta de la máquina, para que el writer generado no quede atrasado en otro clon.
  - S6: el porqué calla con un archivo que no está en `HEAD`; FALLA sigue para un git que falla.
  - Las plantillas pasan a `writer.md` v5 y `writer-generico.md` v4.
  - Las once suites, en verde; el diferencial contra `8ac1b2a` solo muestra lo pedido.
  - Las ediciones de `Doc/` que propuso esperan el fast-forward (en el scratch del orquestador, `r39-doc-edits-t1.md`).
- **L4** (2026-12-08) T3 escrita, sin commitear.
  - S3: `base_que_se_movio` saca de «fuera» lo que ya está igual que el merge-base nuevo, solo si la base del recibo es su ancestro. Va en `--check`, `--sellar` y la compuerta del commit.
  - Desvío: el índice y `HEAD` se comparan con un diff por nombre y no con `_blobs_de`, que da `None` para un gitlink. Es más estricto.
  - S4: la base va como fragmento `` `base: <ref>` `` en «Worktree y rama». El prefijo hace que `entregas` y `auditar_ramas` no la tomen por una rama de entrega. `quitado.py --ticket` cae en `origin/HEAD` y lo dice.
  - El orquestador aplicó el `--ticket` en `cerrar/SKILL.md`: 13 286 bytes, bajo el tope de 13 312.
  - Riesgo residual que nombró el writer: un agente que mueve `refs/remotes/origin/main` con `update-ref` podría sacar archivos de «fuera».
  - Suites: `recibo` 131/131, `quitado` 34/34, `guard_comandos` 180/180, `ticket` 69/69.
  - Lanzado el verificador independiente (riesgo 2).
- **L5** (2026-12-08) T2 escrita, sin commitear.
  - S2: clave `bajada` en `triaje.json` (`rapido` o `null`, después de `sin_capa`) y la línea «bajada: ¿el cambio va a un líder? Si no va, puedes bajarlo a rapido…», que la skill ofrece siempre. La compuerta sigue en `recibo`. `revisar/SKILL.md` ocupa 17 390 de 17 408 bytes.
  - S7: `_con_el_plazo_del_triaje` pone 120 s en `verificar_capa.TIMEOUT_GIT` solo durante sus llamadas y lo devuelve, también con error. Con un `ls-tree` lento, la base sale con 2 y el candidato encuentra la contraparte.
  - `triaje.tests.py` 118/118, tres veces.
  - `quitado.tests.py` quedó en 33/34 por la edición de `cerrar/SKILL.md` que hizo el orquestador, que su control positivo no esperaba; se lo pidió a T3.
  - El orquestador aplicó en `recibo.md` las dos líneas de T3 sobre el fast-forward.
- **L6** (2026-12-08) El verificador independiente revisó T3, con repos de verdad, la CLI de `recibo` y `guard_comandos.correr`.
  - S4 pasa.
  - S3 tiene dos bloqueos en la compuerta del commit:
    - **B1**: un `--amend` cuando `HEAD` es el commit de upstream, después del fast-forward, pasa callado y absorbe el commit del otro ticket, porque la base nueva se resuelve contra `HEAD` y el amend cuelga de `HEAD^`.
    - **B2**: un cambio de modo en el worktree de un archivo que upstream cambió sale de «fuera», porque esa ruta solo compara blobs.
  - Avisos:
    - A1: la línea dice «no son de esta unidad», y es falso si la unidad hizo la misma edición o pusheó lo suyo; el riesgo residual de `update-ref` o `push` está por debajo de lo que el agente ya puede hacer.
    - A2: el arreglo no cubre una base sellada ni una rama sobre otra que no es la de `origin/HEAD`.
    - A3: singular o plural.
    - A4 y A5: los mensajes de `quitado` en los casos de respaldo.
  - Un solo lote de corrección para T3: B1, B2, A1, A3 y A4, más las sondas del verificador como pruebas. El writer trabaja en una copia, porque el pre-commit del commit de T1 corre sobre el árbol.
- **L7** (2026-12-08) T3 corrigió B1, B2, A1, A3 y A4. B1 y B2 pasaron de RED a GREEN.
  - B1: bajo `--amend`, la base nueva vale solo si es ancestro del padre del commit enmendado.
  - B2: además del blob, el archivo no puede salir en `git diff --name-only <nueva>`, que ve `core.fileMode`.
  - A1 y A3: la línea dice «ya está(n) así en origin/HEAD (la base se movió de X a Y); no se rechequea(n)».
  - Suites: `recibo` 134/134, `guard_comandos` 183/183, `quitado` 35/35.
  - El diferencial contra `8ac1b2a` queda idéntico en p17, p3w, p7 y p8.
  Sigue el rechequeo limitado a B1 y B2.
- **L8** (2026-12-08) El rechequeo, limitado a B1 y B2, pasa los dos.
  - B1: en las cuatro formas de `--amend` la compuerta pregunta igual que en la base, y el amend del commit propio sobre la base nueva calla.
  - B2: `c.txt` sigue fuera con `-am`, con `-- paths` y con `add -u`.
  - S3 sigue andando.
  - Suites: `recibo` 134/134, `quitado` 35/35, `guard_comandos` 183/183.
  - Aviso nuevo, que no abre otra corrección: el chequeo de B2 corre con `diff.autoRefreshIndex=false`, así que un archivo con el stat viejo queda fuera aunque su contenido sea igual. Es el lado seguro, como la base.
- **L9** (2026-12-08) Los commits de R39 sobre `553b42a`: `a167c5d` (T1), `b45e8e3` (T2), `65ee784` (T3) y el de la versión, que trae los docs, el roadmap (las ideas I149 a I158, la cola con R44 y R45 y la decisión de L6), los estudios [regla-medible](../estudios/regla-medible.md) y este documento. El estudio del pre-commit sigue en curso y no entra en esta versión. Cada pre-commit pasó en verde. Sigue T5, la auditoría.
- **L10** (2026-12-08) Auditoría de la `0.36.0` (`553b42a..5150a5d`, sesión «Auditor Release 0dd-ws»): **ok sobre el código, sin bloqueantes**; el ok final va sobre el commit que se mergea, con el commit de docs pendiente, el arreglo de Python 3.12 heredado de la `0.35.0` y el CI de ese commit en verde. Corrió 77 suites en Windows con 3.14 (una falla ambiental), las 16 tocadas con CPython 3.12.16 (solo falla el test heredado de `read_text(newline=)`), las de Linux por WSL (lo que falla es drvfs), sondas de la compuerta (merge sin ff, conflicto resuelto distinto, rebase, sellar tras el ff, historia reescrita, CRLF, amend del commit propio, commit con rutas) y 23 mutantes (sobreviven 6). Avisos: (1) con varios repos, `quitado --ticket` junta los fragmentos de todas las líneas de «Worktree y rama», así que un repo con `base: origin/feat-x` y otro con `base: origin/main` hacen que el primero vea «varias bases» y caiga en `origin/HEAD`; lo dice y propone `#BASE`; (2) con `origin/HEAD` repuntado a una rama local (`git symbolic-ref refs/remotes/origin/HEAD refs/heads/<rama>`), un commit sin revisar pasa callado, y la `0.35.0` preguntaba; (3) faltan pruebas que maten los mutantes R4 (commit con rutas tras el ff), R5 (`--amend` con un archivo de arriba stageado) y Q4 (la base declarada que avanzó), y los menores R9, Q3 y Q5; (4) defecto previo, igual en la base: tras un ff, si la unidad devuelve un archivo de arriba a su contenido viejo, la compuerta no pregunta; (5) «Lo que cambia para ti» nombra `quitado.py` en el título de un bullet; (6) `Doc/hooks.md`, «El commit y el recibo», no dice la excepción del ff; (7) una mayúscula después de un punto y coma en `Doc/diseno.md`; (8) la rama hereda el test de 3.13. Decisión del orquestador: entran 1, 2, 3, 5, 6, 7 y 8 en una tanda (T6); el 4 queda como seguimiento. La rama se rebasa sobre el commit final de la `0.35.0`, que trae el arreglo de 3.12. El scratch del Auditor, para que el autor lo limpie: `%TEMP%\audit-036.NCb7`.
- **L11** (2026-12-08) T6. La rama se rebasó sobre `089350e` (la `0.35.0` publicada): los cuatro commits pasaron limpios (`e724291`, `7875f06`, `6623963`, `e273fe4`) y el único conflicto, del stash, fue `Doc/actualizar.md`, con las entradas de la `0.35.0` y la `0.36.0` en orden. El writer hizo los avisos 1 a 3: (1) `quitado --ticket` toma la base de la línea que nombra el repo (su carpeta entre backticks; si ninguna, la que trae su rama y ninguna carpeta; si ninguna lo nombra, todas, como antes), leyendo cada línea con `entregas.fragmentos`; (2) `recibo._origin_head_en_un_remoto` exige que `git symbolic-ref` (sin `--short`, que sigue la cadena) resuelva bajo `refs/remotes/`, y si no, `base_que_se_movio` da `None` y todo se comporta como la `0.35.0`, en `--check`, `--sellar` y la compuerta; (3) pruebas que matan los mutantes R4 (sonda a10), R5 (sonda a9), R9, Q3, Q4 y Q5. RED de las pruebas nuevas en el código anterior; los seis mutantes del Auditor y ocho propios (F1a a F1e, F2a a F2c) fallan; diferencial contra `e273fe4` en 26 casos (19 de `quitado` con un solo repo y 7 de `recibo` tras un ff), sin diferencias. Suites con 3.14 y 3.12: `quitado` 39/39, `recibo` 135/135, `guard_comandos` 187/187; `triaje` 118/118 y `entregas` 11/11. Los avisos 5, 6 y 7 y los textos del writer (`Doc/diseno.md`, el CHANGELOG, `abrir/SKILL.md` y `cerrar/references/quitado.md`) van inline. Seguimientos: una ref remota forjada a propósito (`update-ref refs/remotes/origin/x` más un symbolic-ref) todavía activa la excepción; dos repos en «árbol principal» con la misma rama y sin carpeta entre backticks siguen cayendo en «varias bases» con el mensaje de siempre (el texto de `abrir` lo evita); y el aviso 4 de la auditoría (tras un ff, un archivo de arriba devuelto a su contenido viejo no pregunta, igual que en la base). Con Python 3.12, una corrida de `quitado.tests.py` dio 38/39 y la siguiente 39/39, con la máquina cargada: a revisar si hay una prueba inestable.
- **L12** (2026-12-08) Segunda pasada del Auditor sobre `089350e..e7802b0`: range-diff limpio (los cuatro commits auditados son iguales), las sondas a1 a a10 dan lo esperado (a4 ahora pregunta, como la `0.35.0`) y `quitado` con varios repos toma la base de cada uno. **Bloqueante:** `plugin/plantillas/huellas.json` perdió la `0.35.0`: el commit de la versión renombró la clave `"0.35.0"` a `"0.36.0"` en las 5 plantillas en vez de sumar la nueva, porque `tools/huellas.py` arma la tabla con las etiquetas que ve y se corrió antes de existir `odd-ws--v0.35.0`; el rebase conservó el hunk sin conflicto, y el CI no lo ve porque no trae etiquetas (el pre-push a main lo habría frenado). Una instancia anotada en `"plantillas": "0.35.0"` con una copia editada no habría encontrado la base de la fusión. Arreglo: `python tools/huellas.py` con la etiqueta ya presente (217 huellas de 47 versiones, de la 0.2.0 a la 0.36.0; +5 líneas). Avisos: (1) con un solo repo y la base en una sub-viñeta aparte de la línea que lo nombra, `quitado --ticket` ahora dice «el ticket no declara su base» y cae en `origin/HEAD` (en `e273fe4` la tomaba); se sale de la plantilla y lo dice, así que queda como seguimiento; (2) L10 traía un carácter de control en lugar de la barra de la ruta del scratch, y (3) L11 decía nueve mutantes propios y son ocho: corregidos.
