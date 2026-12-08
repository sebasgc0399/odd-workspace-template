# Lo que se promete y lo que se ve (R38)

Objetivo: que odd-ws diga lo que hace: los textos que engañan, el primer toque que nombra lo que carga y los errores chicos que encontró una prueba de uso real de la `0.34.0`. Rama `feat/r38-promesa-y-vista`, desde `docs/ideas-prueba-uso-real`. Entrega: la `0.35.0`, sin push ni publicación hasta el ok del autor (L1). Pruebas: las suites `*.tests.py` de `plugin/scripts`, que corre el pre-commit.

## Specs

- **S1** (I146, prioridad alta): **Primer toque, lo que carga a la vista.** El aviso del primer toque nombra las reglas que carga (por ejemplo, «no negociables de capa-sql cargados: SQL-01») y se lee como lo que es, una carga antes de escribir, no como un error. Hoy dice «este Write no se aplicó… reintentar el mismo cambio, ajustado a ellos» y no nombra ninguna regla (`verificar_capa.py:846-849`). En el rodaje, la única prueba de que SQL-01 se cargó en el ticket siguiente fue la paráfrasis del modelo; el agente reintentó el mismo `Write`, que ya cumplía. Ampliada el 2026-12-08: los chequeos de la capa también se ven antes de escribir, en el primer toque y en la skill que precargan los writers (el ID y una línea). En la prueba, un chequeo de nombre de archivo no estaba en la skill de la capa y el primer toque solo mostró las reglas pasivas; el agente lo pisó en el brief del writer.
- **S2** (I150, prioridad alta, estudio): **Guards, preguntar en modo bypass.** Un estudio: qué hace Claude Code con un `ask` de un hook PreToolUse cuando la sesión corre con `bypassPermissions`. Si lo deja pasar sin preguntar, los casos que hoy preguntan pasan a frenar, o se documenta que en ese modo no preguntan. En la prueba, `guard-comandos` preguntó porque el repo tenía un recibo abierto, y el comando corrió 3 s después sin ningún turno del usuario, en una sesión con `bypassPermissions`. Sin verificar todavía: no está claro si fue el harness o una aprobación que no quedó en el transcript. Entrega: un estudio en `odd/estudios/` con la evidencia (la documentación de Claude Code y, si se puede, una prueba reproducible) y una recomendación; sin implementación.
- **S3** (P1): `reglas.py --calibrar` dice «puede bloquear» de chequeos que declaran su modo `aviso`, y el bloqueo sigue a `modo_efectivo` (`calibracion.py:408-421`).
- **S4** (P2): `--desde` pide una fecha ISO completa y la plantilla dice «hora local del lanzamiento» (`plantillas/CLAUDE.md:48` contra `writer_stop.py:381-389`).
- **S5** (P3): `revisar/references/recibo.md:90` dice «carpeta de la unidad» y `--quedan` pide el nombre de la ronda.
- **S6** (P4): el «otra vez… con `--repo`» de `cerrar/SKILL.md:106` lleva a combinar `--repo` con `--memorias`, que el parser rechaza.
- **S7** (P5): «reglas `TS-01`…» del bootstrap se lee como si ya hubiera reglas (`bootstrap/SKILL.md:75,92`).
- **S8** (P6): del código de R25: `--solapes` marca como solape los auxiliares de un scratchpad compartido (`writer_stop.py:473-488`).
- **S9** (P7): de R25: cinco writers declararon su presupuesto de corrección después de editar (`writer-generico.md:62-66`) y el orquestador no lo dijo.
- **S10** (P8): del código de R34: `--legado` se niega por archivos sin trackear que ningún chequeo mira.
- **S11** (P9): el freno de `guard-comandos` dice siempre «y así se salta el chequeo de la capa», aunque la capa solo tenga reglas pasivas (`guard_comandos.py:1403`).
- **S12** (P10): `memorias.py` sale con 2 cuando un repo no tiene carpeta de memoria (`SinMemorias`, `memorias.py:435-437`) y el cierre lo muestra como falla, cuando no tener memorias es normal.
- **S13** (P11): prioridad media: dentro de un ticket, después de una corrección, el agente sugirió `/odd-ws:graduar`; la plantilla dice que graduar es «sin ticket» (`plantillas/CLAUDE.md:163`), pero usa el mismo verbo en «candidatos a graduar» (`:57`).
- **S14** (A1 del Auditor de la `0.34.0`, L2): «Si la carpeta del corpus está entera bajo una ruta ignorada, el corpus queda con 0 archivos y todas las reglas salen como «puede bloquear». En la 0.33.0 solo avisaba. Hoy el mensaje engaña.»
- **S15** (A2 del Auditor, junto con S10): «si dentro del corpus hay una junction, --legado la rechaza como cambio sucio y nombra src/sp/junta/e.sql, aunque S16 ya dejó ese archivo fuera del corpus por ser un enlace. Además el doc dice que un archivo sin trackear cuenta como cambio «porque está en el corpus», y eso ya no es cierto.»
- **S16** (el Auditor, L2): «Las dos pruebas que fallan bajo carga, triaje y reglas.tests.py: te recomiendo arreglarlas en R38. El loop depende del pre-commit, y un fallo intermitente a medianoche mete ruido en cada versión.»
- **S17** (L4): `plugin/shim/pi.test.ts` falló en el pre-commit con la máquina cargada (cuatro unidades corriendo suites en paralelo) y pasó sola: 87 de 87 en 146 s. Igual que S16: hacerla determinista bajo carga sin debilitar lo que afirma.

Supuestos:
- **A-1** (S1): el mecanismo no cambia. El primer `Write` o `Edit` de la capa se sigue frenando, porque es lo que asegura que el agente lea antes de escribir; cambia el texto, que nombra lo que carga y deja de leerse como un error.
- **A-2**: L6 de [presentacion](presentacion.md), el README y la página, espera la decisión del autor y no entra. La línea de versión del README sí se actualiza, como en cada versión.
- **A-3**: P12 a P14 van en R39, como aprobó el autor.

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| T1 | S1 | delegada (writer, unidad en paralelo); riesgo 3, el texto de un hook que consumen los agentes: verificador | hecha: verificador y rechequeo (L8, L11, L12) | `8301718` |
| T2 | S3, S10, S14, S15, S16 (`reglas.tests.py`) | delegada (writer, unidad en paralelo); toca la calibración: commit propio y verificador | hecha: verificador y rechequeo (L8, L9, L12) | `b4d791a` |
| T3 | S4 a S9, S11 a S13, S16 (`triaje`) | delegada (writer, unidad en paralelo) | escrita (L7); S9 a medias: la plantilla sí, la marca en `writer_stop.py` no | `8ac1b2a` |
| T4 | S2 | delegada (estudio: lectura más el documento) | hecha: [preguntar-en-modo-bypass](../estudios/preguntar-en-modo-bypass.md) (L3) | |
| T7 | S17 y las pruebas sensibles a la carga de L6, L7 y L8 (A7) | delegada (writer) | hecha (L10): `pi.test.ts` 87/87, `verificar_capa` 212/212, `guard_comandos` 179/179, también bajo carga | en `8301718` y `8ac1b2a` |
| T5 | todas | inline: la versión `0.35.0` (CHANGELOG con «Lo que cambia para ti», números de versión, `huellas.json`, roadmap) | hecha (L13) | el commit de la versión |
| T6 | todas | la auditoría de la sesión «Auditor Release 0dd-ws» | pendiente | |

Ruta: el contexto del orquestador pasó el respaldo de ~150k, así que las unidades van delegadas (disparador de contexto), en paralelo y con superficies disjuntas; el orquestador maneja git y corre los pre-commits de a uno.

## Log

- **L1** (2026-12-08) El autor, sobre el plan de seis versiones: «Vale, me parece bien, quiero que trabajes toda la noche en loop y trabaja con el auditor». El ok de publicar no está dado: sin push, sin tags, sin release.
- **L2** (2026-12-08) El Auditor suma A1, A2 y las dos pruebas que fallan bajo carga (S14 a S16); A4, los mutantes que sobreviven, va en la versión que toque esos archivos. Audita sin CI: la suite local en Windows, la suite en Linux por WSL y su propia pasada; su ok dirá «ok de auditoría, falta CI en 3 SO».
- **L3** (2026-12-08) T4 hecha. En `bypassPermissions`, el `ask` de un hook PreToolUse no se aprueba solo: con nadie para contestar se niega, y con un host que contesta le llega a él (la documentación de hooks y de permission-modes, y 9 corridas de `claude -p` 2.1.337 con un control positivo). En la sesión de la prueba, ese `ask` quedó como una aprobación manual de una vez (`source: user_temporary`, `grantScope: once`), 3 s después. Recomendación del estudio: documentarlo en `Doc/hooks.md` (la pregunta sale también en bypass y en auto; donde nadie contesta se niega; donde otro contesta por ti puede pasar sin que la veas) y no frenar en bypass. El texto para `Doc/hooks.md` lo suma el orquestador al cerrar T1.
- **L4** (2026-12-08) El commit del roadmap con I149 a I157 falló en el pre-commit: `suite en rojo: plugin/shim/pi.test.ts`, con cuatro unidades corriendo suites a la vez. Sola pasó (87 de 87, 146 s). Ese cambio del roadmap pasó a esta rama (sin commitear, igual byte a byte que el de `docs/ideas-prueba-uso-real`) para no repetir un pre-commit de 40 minutos con la máquina cargada; entra en el primer commit de R38.
- **L5** (2026-12-08) T1 escrita, sin commitear. El primer toque nombra los IDs que carga, que son los del bloque con el `rule_prefix` de la capa o el prefijo de un paquete, y lista los chequeos vivos de la capa leídos con `matriz.cargar_matriz`. Su texto dice «No es un error: es la carga de antes de escribir en la capa…»; el freno del primer `Write` no cambia (A-1). Decisiones del writer que acepta el orquestador, por ser lo que pide S1:
  - un writer con la skill precargada recibe una vez solo lo que su skill no trae (los paquetes y los chequeos);
  - una capa con chequeos pero sin no negociables ahora tiene primer toque; antes no tenía ninguno. Se revierte con una condición en `_tocar` si el autor no lo quiere.
  Pendiente del orquestador, cuando termine T2, dueña de `Doc/diseno.md`: las cuatro ediciones que propuso T1 para `Doc/diseno.md` (líneas 52, 66, 131 y 1560) y la nota del estudio de T4 en `Doc/hooks.md`.
- **L6** (2026-12-08) T2 escrita, sin commitear.
  - S3: «SQL-03 puede bloquear si un acierto pide bloqueo; su sembrado no pide bloqueo» (B1 del verificador, L8: el modo se elige por acierto).
  - S14: con el corpus vacío porque todo quedó fuera (ignorado o enlace), `--guardar` sale con 2, no escribe y lo explica. Una carpeta de verdad vacía sigue guardando. El writer eligió negarse en vez de solo cambiar el mensaje, porque una calibración guardada sobre nada dejaría al hook bloquear igual. El orquestador lo acepta: es una de las dos salidas que ya planteó el Auditor («avisar fuerte, o negarse»). Cambia un código de salida, así que entra en el verificador y en la auditoría.
  - S10 y S15: el freno de `--legado` mira todos los cambios trackeados, como antes, y solo los sin trackear que tienen un acierto en `bloqueo` de esta calibración; los ignorados y los enlaces no están en el corpus.
  - S16: la prueba de la suite colgada daba el plazo de 2 s a las tres suites; ahora solo a la que se cuelga.
  - Hueco que ya existía y no se tocó: un repo git anidado dentro del corpus nunca frena `--legado`.
  - Otra prueba sensible a la carga, fuera de T2: `verificar_capa.tests.py` `test_linea_base_ausente_ambigua_o_sin_rama_es_nuevo` falló una vez con 24 procesos quemando CPU y pasa sola. Se suma a T7.
  El orquestador aplicó a `Doc/diseno.md` las cuatro ediciones de T1.
- **L7** (2026-12-08) T3 escrita, sin commitear: S4, S5, S6, S7, S8, S11, S12, S13 y la mitad `triaje` de S16.
  - S9, a medias. Las plantillas del writer dan el orden numerado («Primero declaras el presupuesto… Después editas»), y por eso suben a `writer.md` v4 y `writer-generico.md` v3: el doctor va a marcar los writers de cada instancia como viejos, como en la `0.34.0`. Marcar una declaración tardía en `writer_stop.py` no se puede, porque solo lee el bloque `## Resultado`; haría falta que los hosts expongan el texto en orden. Queda como seguimiento.
  - S8: `--solapes` cuenta solo archivos de un repo de la config, de un worktree suyo o de la raíz de la instancia (`config_loader.repo_de`). El writer había hecho salir con 2 a una config rota; el orquestador pidió volver a lo de la base en ese caso, porque nadie lo pidió.
  - S16, mitad `triaje`: la contraparte corre git con el plazo de 5 s del hook (`verificar_capa.TIMEOUT_GIT`). La prueba usa ahora el de 120 s del triaje.
  - Seguimiento para R39: el `triaje.py` real tiene el mismo problema en una máquina cargada y debería usar `recibo.TIMEOUT_GIT`.
  - Otro punto sensible a la carga, para T7: `guard_comandos.tests.py`, `test_entrega_*`, con el plazo de 8 s de `en_claude`.
  El orquestador aplicó lo que T3 propuso fuera de su superficie: `doctor.tests.py` (plantilla v3), `GOLDEN_DEL_WRITER` de `bootstrap_agentes.tests.py`, y `Doc/uso.md` y `Doc/diseno.md` (el filtro de `--solapes` y la carpeta de memoria que falta).
- **L8** (2026-12-08) El verificador independiente revisó T1 y T2 sin ver los resúmenes de los writers, y encontró dos bloqueos y nueve avisos.
  - Bloqueos:
    - **B1 (S3).** «solo avisa» se deducía de los aciertos del sembrado, pero el módulo elige el `modo` acierto por acierto. Una regla que bloquea solo en una subcarpeta, o solo con un token, quedaba marcada como «solo avisa» y el hook la bloqueaba.
    - **B2 (S1).** Los chequeos de un paquete (`paquetes/<p>/matriz.csv`), que también corren después de cada edición, no se listan.
  - Pasan: A-1, S14, S10/S15 (la propiedad de seguridad de `--legado` en 23 casos) y S16.
  - Avisos:
    - A1: IDs nombrados que solo aparecen mencionados en la prosa.
    - A2: se promete que los chequeos corren aunque no exista `verificar_<capa>.py`.
    - A3: a un writer se le dice que delegue en sí mismo.
    - A4: una matriz con BOM o en UTF-16 deja la lista vacía sin avisar; está documentado.
    - A5: una línea de `Doc/hooks.md` sobre las capas sin `rule_prefix`.
    - A6: un repo anidado dentro del corpus entra al legado; ya pasaba en la base.
    - A7: dos pruebas más de `verificar_capa` sensibles a la carga.
    - A8: un archivo nuevo de T3, que no es suyo.
    - A9: los chequeos llegan por el primer toque y no en la skill, que es como lo lee L5.
  - Un solo lote de corrección:
    - T2 corrige B1 sin afirmar nunca que una regla no puede bloquear (queda «puede bloquear», con la aclaración de que su sembrado solo pide aviso), en el texto, el `--help` y los dos docs, y commitea las sondas del verificador como pruebas;
    - T7 suma A7;
    - T1, cuando T7 suelte `verificar_capa.tests.py`, corrige B2 (los chequeos del paquete, solo ID y severidad, sin su prosa, por I127), A1, A2, A3 y A5.
    Después, un rechequeo limitado a B1 y B2.
- **L9** (2026-12-08) B1 corregida por T2. El veredicto queda «puede bloquear si un acierto pide bloqueo; su sembrado no pide bloqueo» y nunca dice que la regla no puede bloquear. RED y después GREEN; una prueba nueva compara el veredicto con el hook real. Las sondas del verificador quedaron como pruebas. `reglas.tests.py` 145/145. El diferencial contra `ac5e153` solo cambia el texto: los JSON y el hook son idénticos. El orquestador ajustó el CHANGELOG.
- **L10** (2026-12-08) T7 hecha; solo cambió pruebas.
  - El forzado: con cada plazo de menos de 60 s vencido a la vez, dependían de un plazo corto 43 de 87 pruebas de Pi, 134 de 212 de `verificar_capa` y 117 de 179 de `guard_comandos`. Ahora 0.
  - Las pruebas de E2E de Pi le sirven al shim la lista real de hooks con plazos largos.
  - `Mundo` sube los cinco plazos internos del hook.
  - `guard_comandos` usa un `correr` con 120 s.
  - Pruebas cuyo significado cambió, para el Auditor:
    - el vencimiento del recibo mueve el plazo a «ahora» en vez de dormir;
    - el tope de 5 s del hook escala con su propia medición;
    - `demora < 1` mide CPU (`process_time`);
    - el plazo de los paquetes se mide desde el vencimiento.
  - Seguimientos de producto para R39, sin tocar:
    - `hooks.pi.json` corta en 10 s (`--plazo 8`), y con la máquina cargada un hook tardó de 4 a 13 s;
    - los topes internos del hook (git 5 s, porqué 1,5 s, entregas 4 s) callan el chequeo;
    - `guard_comandos --plazo 8` deja pasar un commit sin comprobar el recibo.
- **L11** (2026-12-08) T1 corrigió B2 y los avisos A1, A2, A3 y A5.
  - B2: los chequeos de cada paquete se listan con su ID y su severidad, sin su prosa.
  - A1: un ID se nombra solo si su matriz legible lo carga.
  - A2: «corren después de cada edición» solo sale si existe el verificador.
  - A3: `writer-<capa>` no se manda a delegar en sí mismo.
  - A5: los docs.
  Pruebas: `verificar_capa.tests.py` 217/217, hosts 48/42/73, `doctor` 280/280, `pi.test.ts` 87/87. El diferencial contra `ac5e153` solo cambia los textos buscados. Sigue el rechequeo limitado a B1 y B2.
- **L12** (2026-12-08) El rechequeo, limitado a B1 y B2, pasa los dos.
  - B1: en los seis casos de `modo` por acierto, el veredicto coincide con lo que hace el hook.
  - B2: los chequeos del paquete salen con ID y severidad, el freno ocurre una sola vez y el reintento pasa en los tres hosts.
  - A2 y A3 quedan corregidos.
  Dos avisos nuevos, que no abren otra corrección y quedan como seguimientos:
  - el filtro de A1 deja de nombrar un ID real cuando una matriz legible no tiene su fila; sería mejor excluir solo los IDs que la matriz marca como `chequeo` o `descarte`;
  - una regla con `modo` inválido recibe la línea condicional, sin aviso de que su `modo` es inválido.
- **L13** (2026-12-08) Los commits de R38 sobre `ac5e153`:
  - `8301718`, T1 con lo de T7 en `verificar_capa.tests.py` y `pi.test.ts`;
  - `b4d791a`, T2;
  - `8ac1b2a`, T3 con lo de T7 en `guard_comandos.tests.py`;
  - el de la versión, con los docs, el estudio de T4, el roadmap y este documento. Los docs van juntos para no sumar otro pre-commit de ~45 minutos.
  Cada pre-commit pasó en verde. Sigue T6, la auditoría.
- **L14** (2026-12-08) Auditoría de la `0.35.0` (`d6eca57..553b42a`): ok de auditoría, falta CI en 3 SO; sin bloqueantes. Windows: 77 suites, con dos fallas ambientales. Linux por WSL: 70 suites, con 14 ambientales (drvfs, sin dotnet, sin node), iguales a la base nombre por nombre. Los mutantes de T2: mueren 12 de 14. Los avisos 1, 4, 5 y 6 se corrigen antes de publicar: la sección «En la `0.35.0`» de `Doc/actualizar.md`, el CHANGELOG contado por lo que ve el usuario, el freno nuevo del writer con la skill precargada y el paso siguiente del estudio del modo bypass. El 7, la fila de seguimientos en el roadmap y su cabecera, va en el roadmap de R39, que es el acumulado. Los mutantes que siguen vivos y las pruebas que faltan pasan a otras versiones: S12, S14, S20 y T4 (`reglas.py`, con el NFC y el `casefold` que promete el Detalle técnico) y T10 (el corpus vacío en una capa sin módulo) a R45, que toca `reglas.py`; V7 (`verificar_capa.py`) a R44; P6 (`paquetes.py`) sigue esperando. Seguimientos de esta versión: los dos avisos de L12, la marca tardía de S9 y el repo anidado de A6.
