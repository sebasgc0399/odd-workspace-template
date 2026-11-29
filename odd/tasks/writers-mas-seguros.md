# Writers más seguros: los solapes después de un lote en paralelo, las herramientas que un writer de Pi no declaró, la red de un revisor ajeno y un writer para lo que no es de ninguna capa (R25)

Objetivo: que trabajar con writers en paralelo sea seguro de punta a punta: ver qué archivos tocó más de uno (I50), que en Pi un writer no use una herramienta que no declaró (I48), que un subagente que no es writer no salga a la red con la sesión del usuario sin su sí (I37), y que los archivos sin capa tengan un writer con la misma compuerta (I29).
Rama: `feat/writers-mas-seguros`, en `D:/Project/odd-ws-wt/writers-seguros`, desde `0ad6e65` (la `0.21.0`). En paralelo con la R24 en otro worktree; antes de publicar, la rama integra la `0.22.0` publicada (L1). Entrega: un commit por unidad. Sale en la `0.23.0`; se publica con el ok del autor, el ok final del auditor y el CI en verde.
Pruebas: `python plugin/scripts/<script>.tests.py` y `python tools/<herramienta>.tests.py` (en Linux y macOS, `python3`), y `node --test plugin/shim/*.test.ts`. El pre-commit corre todas las suites, con el `GIT_INDEX_FILE` del commit en el entorno.

## Specs

El origen es el plan que aprobó el autor (L1). Cada Spec cita su idea del roadmap. Lo marcado como **decisión de diseño** lo decidió el orquestador con la autonomía del loop, y queda a ratificar por el autor.

- **S1** (I50). «`writer_stop.py --solapes`: después de un lote de writers en paralelo, lista los archivos que tocó más de uno.»
  - **Lo verificado** (L2): la bitácora de un writer vive en `.fotos/` y se borra al cerrarlo; sobrevive su archivo de estado, `.claude/estado/writers/<sesion>/<agent_id>.json`, con `archivos`, `escritos_por_bash`, `agent_type` y `momento`. En Pi, cada writer tiene su propia sesión.
  - **Decisión de diseño:**
    - `writer_stop.py --solapes [--desde <ISO>] [--sesion <S>]` lee todos esos archivos de estado, sin cambiarlos, y el lote se define por `momento`, no por sesión;
    - cada archivo se compara por `normcase(realpath)`, sobre `archivos` y `escritos_por_bash`;
    - un writer que dejó `.fotos/` sin archivo de estado (se cortó) sale como «sin datos»;
    - la indicación de correrlo va en el paso de los writers en paralelo de `plantillas/CLAUDE.md`, no en `writer.md`, para no subirle la versión a la plantilla del writer.
- **S2** (I48). «En Pi, un writer bloquea toda herramienta que no declara su `.pi/agents/<writer>.md`.»
  - **Lo verificado** (L2): el shim marca solo a los writers y manda a los guards solo las herramientas de `hooks.pi.json`; una herramienta que suma un overlay no llega a ningún guard.
  - **Decisión de diseño:**
    - el chequeo vive en el shim (`pi.ts`): al fijar la identidad de un writer, lee una sola vez `<raíz>/.pi/agents/<writer>.md` y bloquea toda herramienta fuera de su `tools:`;
    - falla cerrado: sin el archivo, ilegible o sin `tools:`, bloquea todo;
    - se lee una sola vez, para que un writer no pueda ampliar su lista editando su `.md`;
    - `bash_background` y `monitor` cuentan como `bash` si el writer declaró `bash`.
- **S3** (I37). «Un revisor que no es de odd-ws y tiene Bash no usa servicios externos (`gh`, `curl`) con la sesión del usuario sin su sí.»
  - **Lo verificado** (L2): `guard_comandos` no distingue hoy a un revisor; la identidad solo exime a los writers. En Pi, un hijo que no es writer no tiene nombre.
  - **Decisión de diseño:**
    - «un revisor» es un subagente (con `agent_id`) que no es writer: un `gh`, `curl` o `wget` como primera palabra de un segmento (también dentro de un `bash -c`) pregunta, aunque no haya repos protegidos. Va después de la Capa 1;
    - en Codex y Pi una pregunta es un bloqueo, y los docs lo dicen;
    - Pi queda fuera de esta versión, porque el shim no nombra a esos hijos: lo dice el documento de hooks, como límite.
- **S4** (I29). «Un writer genérico, con la misma compuerta, para los archivos que no son de ninguna capa.»
  - **Decisión de diseño** (L2):
    - se llama `writer-sin-capa` (L9; antes era `writer-general`), que ya cabe en `WRITER_RE` y en los matchers de los hooks, sin cambiar ningún contrato;
    - el nombre de capa `sin-capa` queda reservado: el bootstrap y la config rechazan una capa con ese nombre;
    - tiene su propia plantilla, `writer-generico.md`, así `writer.md` sigue en v2 y no hay que regenerar los writers de las instancias;
    - la compuerta es la misma `writer_stop`, y además `writer_guard` le frena un Edit o Write sobre un archivo que sí es de una capa, con «delega a writer-<capa>»;
    - el doctor suma su ítem, y el bootstrap lo crea en el perfil completo.
- **S5** (la versión). El CHANGELOG de la `0.23.0`, la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`, y `huellas.json`. Después, un verificador independiente y la auditoría.

## Tareas

| ID | Specs | Qué | Ruta | Estado | Commit |
|----|-------|-----|------|--------|--------|
| T0 | todas | Este documento, su espejo en engram y R25 en el roadmap | inline | hecha | |
| T1 | S3 | La red de un subagente que no es writer | un writer, en paralelo con T2 (motivo: superficies disjuntas, de varios minutos cada una) | hecha (L4) | `f7e59b4` |
| T2 | S1 | Los solapes después de un lote | un writer, en paralelo con T1 | hecha (L3) | `f28ee9e` |
| T3 | S2 | Las herramientas que un writer de Pi no declaró | un writer, en paralelo con T1 desde que cerró T2 (superficies disjuntas con T1; comparte `pi.py` y las pruebas del doctor con T4) | hecha (L5) | `40afd3c` |
| T4 | S4 | El writer general | un writer, después de T3; el renombre de L9, otro writer | hecha (L10) | `2a6cc46` y el commit del renombre |
| T5 | S5 | El CHANGELOG, la versión, el verificador y la auditoría | docs inline; verificador delegado | en curso (L9) | |

## Log

- **L1** (2026-11-28) El autor:
  - aprobó el plan: «Sí, va ese orden»;
  - dio el ok para publicar: «tienes el ok para publicar las proximas versiones»;
  - pidió trabajar de noche: «vas a trabajar toda la noche alcanzas a sacar todas las version 0.23.0 y las de Estudio. sin version tambien»;
  - autorizó el paralelo: «este fin de semana puedes avanzar en conjunto con worktrees hazlo, para avanzar mas rapido».
- **L2** (2026-11-28) El mapa del explorador, sobre `0ad6e65` (engram `odd/writers-mas-seguros/mapa`). Las colisiones: T1 es independiente; T2 es el único que toca la plantilla `CLAUDE.md` (con sus huellas, su historial y `Doc/actualizar.md`); T3 y T4 comparten `hosts/pi.py` y `doctor.tests.py`, y van de a uno. T1 toca `guard_comandos.py`, que en la R24 también cambia (I1): el merge con la `0.22.0` publicada lo resuelve.
- **L3** (2026-11-28) T2, un writer, desde `0ad6e65`, en paralelo con T1. Cubrió S1.
  - `writer_stop.py --solapes [--desde <ISO>] [--sesion <S>] [--raiz <R>]` es un modo de línea de comandos del mismo script; sin `--solapes`, el hook de cierre lee stdin igual que antes.
  - Lee los archivos de estado de todas las sesiones, sin cambiarlos, porque en Pi cada writer tiene su sesión; el lote se define por `momento`. Compara con `config_loader.canonica`. Una ruta relativa de `escritos_por_bash` sale aparte, «sin comparar», para no inventar solapes entre worktrees; un writer cortado o un estado ilegible sale como «sin datos». Sale con 0 sin solapes, 1 con solapes y 2 por un error de uso o de entorno.
  - La indicación va en el paso 5 de la plantilla `CLAUDE.md`, con su nota en `Doc/actualizar.md` («En la `0.23.0`») y en `Doc/uso.md`. Las huellas se mueven al subir la versión, porque `tools/huellas.py` toma la plantilla del árbol solo si la versión no tiene etiqueta.
  - **Las pruebas,** cada regla vista en RED y después GREEN, en el entorno normal y con un `GIT_INDEX_FILE` ajeno: `writer_stop` 70/70. Cinco mutantes, atrapados. El modo hook, contra `0ad6e65`: 20 de 20 iguales.
  - **Descartado:** guardar la carpeta de cada comando en el archivo de estado, porque cambiaría cómo se escribe y el modo hook queda igual a propósito.
  - **El orquestador integró el texto de T2 en `Doc/diseno.md`** («Writers: la compuerta de cierre»).
  - **Risk: none** para el modo hook (el diferencial da igual); el modo nuevo solo lee.
  - **Scratch del writer:** `%TEMP%\t2-solapes-KR57oY`. Va a la limpieza del autor.
- **L4** (2026-11-28) T1, un writer, desde `0ad6e65`, en paralelo con T2 y después con T3. Cubrió S3 en Claude Code y en Codex.
  - Un subagente que no es writer y corre `gh`, `curl`, `wget`, `Invoke-WebRequest` (`iwr`) o `Invoke-RestMethod` (`irm`) como el programa de una parte del comando recibe una pregunta, aunque no haya repos marcados. Corre al final de `decidir`, así que lo que ya bloqueaba o preguntaba sale byte a byte igual. En Codex la pregunta es un bloqueo.
  - **Lo nuevo que se supo:** el shim de Pi manda `agentId` para cualquier hijo, writer o no, así que Pi queda fuera por el nombre del host (`HOSTS_CON_SUBAGENTES`), no por la falta del id. S3 ya lo decía como límite; cambia solo el porqué.
  - **Las pruebas,** cada regla vista en RED y después GREEN, en el entorno normal y con un `GIT_INDEX_FILE` ajeno: `guard_comandos` 93/93, los adaptadores (`claude_code` 42/42, `codex` 48/48, `pi` 71/71), `inventario_de_red` 5/5 (con una prueba nueva: el porqué de cada excepción nombra cada verbo de red que lee) y `registro` 8/8. Siete mutantes, atrapados.
  - **La diferencial contra `0ad6e65`:** 612 casos en los tres hosts; 574 iguales, y los 38 distintos son todos de un subagente en Claude Code o Codex ante un comando de red, que pasaron de permitir a preguntar o bloquear. En Pi, el principal, el writer y `--agent`, ninguna diferencia.
  - **Decisiones del writer que se aceptan:**
    - entra PowerShell (`Invoke-WebRequest`, `iwr`, `Invoke-RestMethod`, `irm`), por el mismo parser de segmentos;
    - si el análisis vence el plazo o falla, pregunta solo si el comando nombra uno de esos programas;
    - no pregunta por comillas ambiguas, para no frenar a un subagente que busca `"curl"`; queda como límite, igual que la evasión deliberada;
    - no preguntan `command -v` ni el programa con un `--version` o un `--help` solo;
    - un heredoc es código solo si lo lee un shell;
    - si coinciden la Capa 2 y la red, gana el mensaje de la Capa 2, byte a byte.
  - **El orquestador integró el texto de T1 en `Doc/diseno.md`** («La red de un subagente»).
  - **Risk: ítems 2 y 3.** Una pregunta nueva del guard para los subagentes, y `decidir` suma un parámetro opcional. Lo revisa el verificador.
  - **Scratch del writer:** `%TEMP%\odd-t1-TRew7p`. Va a la limpieza del autor.
- **L5** (2026-11-28) T3, un writer, desde `0ad6e65`, en paralelo con T1 desde que cerró T2. Cubrió S2.
  - En el hijo, al fijar la identidad de un writer, el shim lee una sola vez `<raíz>/.pi/agents/<writer>.md` y bloquea todo `tool_call` fuera de su `tools`, antes de los guards; `bash_background` y `monitor` cuentan como `bash` si declaró `bash`. Lee el `tools` como gentle-pi. Falla cerrado: sin instancia, sin el archivo, ilegible, sin `tools` o vacía, con un nombre que `pi.md` rechazaría o sin la regex de los writers, bloquea todo.
  - **La herramienta para terminar:** no hay. En gentle-pi 4.8.0 el reporte de un hijo es su último mensaje; gentle-shell le suma a todo hijo que declara herramientas `subagent_parent_message`, que no hace falta para terminar, y queda bloqueada en un writer, con una prueba.
  - **Lo nuevo que se supo:** gentle-pi también carga `.pi/subagents/<nombre>.md` después de `.pi/agents` y lo reemplaza, y los overlays también salen de `<cwd>/.pi/gentle-ai/tools.json`. Como el shim lee el `.md` que genera odd-ws y valida `pi-agentes`, ninguno de los dos le amplía la lista a un writer.
  - **Las pruebas,** cada regla vista en RED y después GREEN: `pi.test.ts` 85/85, `nucleo` y `corredores` 23/23, y con un `GIT_INDEX_FILE` ajeno `pi` 71/71, `doctor` 251/251, `capacidades` 37/37 y `registro` 8/8. Cuatro mutantes, atrapados.
  - **La diferencial contra `0ad6e65`:** 7 escenarios por 14 eventos, con un plugin eco y con los hooks reales de la base: 54 filas iguales (hijos que no son writer, una marca ajena, el padre, las herramientas declaradas y todo el post) y 44 distintas, todas una herramienta no declarada que ahora se bloquea.
  - **Decisiones del writer que se aceptan:**
    - `subagent_parent_message` queda bloqueada en un writer; si le falta algo, lo dice en su bloque de resultado;
    - un hijo `writer-*` fuera de una instancia, o con una marca y sin la regex `writer` en `hooks.pi.json`, tiene todo bloqueado;
    - un `.md` escrito a mano que declara `bash_background` habilita solo esa herramienta;
    - «una sola vez» es por proceso: una continuación (`subagent_continue`) es otro proceso y lo vuelve a leer;
    - cambia el texto de la línea `pi-agentes` del doctor (P7 y `SIN_OVERLAYS`).
  - **El orquestador integró el texto de T3 en `Doc/diseno.md`** («Identidad del writer y compuerta de cierre en gentle-shell»).
  - **Risk: ítems 2 y 3.** Un guard nuevo que falla cerrado en el shim de Pi, y cambia la conducta de un writer de Pi y una línea del doctor. Lo revisa el verificador.
  - **Scratch del writer:** `%TEMP%\tmp.BleL12K6eu`, `%TEMP%\tmp.oCCfPkWVqe` y `%TEMP%\t3-notas` (vacía). Van a la limpieza del autor.
  - **Para los commits por unidad:** antes de lanzar T4, el orquestador guardó en su scratchpad una foto de los archivos cambiados (`r25-foto-antes-de-t4`), así el commit de T3 sale de esa foto y el de T4 del árbol.
- **L6** (2026-11-28) T4, un writer, desde el árbol con T1 a T3. Cubrió S4.
  - `writer-general`, con su propia plantilla `writer-generico.md` en la versión 1, así `writer.md` sigue en la v2. Sale por el mismo camino de `plantilla_writer` (el bloque de resultado, los textos de cada host, la huella y la versión), precarga solo `criterios` y tiene su texto de arranque en los tres hosts.
  - `config_loader` y el bootstrap rechazan una capa `general`. El bootstrap lo crea en el perfil completo, justo antes de `revisor-diseno`, en los tres hosts; en `controles` no sale. El doctor suma el ítem `writer-general`, y en Pi su `.md` pasa el chequeo del shim de T3.
  - `writer_guard` le frena un Edit, un Write, un parche de Codex o una escritura por shell sobre un archivo de una capa, con «…el orquestador lo delega a writer-<capa>»; un bloqueo no toma foto ni anota la bitácora. `writer_stop` lo trata como a cualquier writer.
  - **Las pruebas,** cada regla vista en RED y después GREEN, en el entorno normal y con un `GIT_INDEX_FILE` ajeno: `plantilla_writer` 38/38, `bootstrap_agentes` 58/58, `bootstrap` 215/215, `bootstrap_e2e` 29/29, `config_loader` 124/124, `writer_guard` 135/135, `writer_stop` 70/70, `doctor` 254/254, `capas` 17/17, `capacidades` 37/37, los tres hosts, `registro` 8/8 y `pi.test.ts` 87/87. Diez mutantes, atrapados.
  - **La diferencial contra `0ad6e65` y el árbol de antes de T4:** en el perfil completo, los únicos archivos nuevos son `writer-general` y sus copias de Codex y Pi; `controles`, igual. De 162 casos de `writer_guard`, 147 iguales; los 15 distintos son todos de `writer-general` sobre un archivo de capa.
  - **Fuera de su superficie:** `bootstrap_cli.tests.py` fija la lista exacta de archivos del bootstrap y fallaba 5 pruebas. El orquestador aplicó el parche que dejó el writer (19/19), y sumó `writer-general` a la skill del doctor.
  - **Decisiones del writer que se aceptan:**
    - una instancia con una capa `general` queda con la config rota al actualizar, y `Doc/actualizar.md` dice cómo renombrarla;
    - `writer-general` va justo antes de `revisor-diseno`;
    - unas 650 líneas, más que lo previsto: unas 400 son pruebas que fijan las listas de archivos y el orden de los ítems del doctor, más la plantilla de 96 líneas; el código del producto son unas 100.
  - **Límite conocido, de antes de T4:** en Claude Code, `hooks.json` no le manda `MultiEdit` a `writer_guard`, así que vale para todo writer. Queda como advertencia.
  - **El orquestador integró el texto de T4 en `Doc/diseno.md`** («Writer general»).
  - **Risk: ítems 2 y 3.** Un bloqueo nuevo de `writer_guard`, y cambian la salida del bootstrap y del doctor y la validación de la config. Lo revisa el verificador.
  - **Scratch del writer:** `%TEMP%\t4-general-rfeoz5` y `%TEMP%\dif-x-1poiyod7`. Van a la limpieza del autor.
- **L7** (2026-11-29) T5, la versión, inline.
  - Los commits por unidad, de a uno: T2 con el documento en `f28ee9e`, T1 en `f7e59b4`, T3 en `40afd3c` y T4 en `2a6cc46`. Antes de T4 el orquestador guardó una foto de los archivos de T1 a T3, y así cada commit lleva solo lo suyo. Un reinicio del equipo cortó el primer pre-commit de T4; el índice quedó entero y se relanzó.
  - **La `0.22.0` publicada se integró** en `fc4f5dc`. Los conflictos fueron cinco: `guard_comandos.py` (quedan las funciones de la `0.22.0` con la firma de `decidir` de la R25 y, al final de `decidir`, primero la pregunta del recibo y después la red), sus pruebas, `Doc/hooks.md`, `Doc/diseno.md` y el roadmap, con los dos lados.
  - **Lo que pidió el auditor de la `0.22.0`** (engram `odd-ws/auditoria-0-22-0`): W2, una falla interna de la comprobación del recibo se anota en el rastro de fallas y deja en pie la decisión de la Capa 2 (la prueba se vio en RED antes); W3, `Doc/uso.md` dice que en un archivo grande o binario el pre-commit solo busca la clave privada; W1, una línea del costo en el CHANGELOG. W4 ya estaba en `Doc/hooks.md`.
  - **La costura entre la `0.22.0` y la R25:** una prueba nueva fija que, si un subagente commitea y sale a la red en el mismo comando, gana la pregunta del recibo.
  - **La `0.23.0`:** el CHANGELOG, la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`, el roadmap (R25, I29, I37, I48 e I50 hechas; los estudios, decididos) y `huellas.json`, regenerada después del merge, que suma la huella nueva de la plantilla `CLAUDE.md`.
  - **Los estudios:** el autor dijo «sí a todo» a la página de decisiones y tomó las cuatro decisiones que eran suyas (la sección «Decidido» de la página).
  - **Sigue:** el verificador independiente sobre toda la rama, después la auditoría, el CI y la página.
- **L8** (2026-11-29) El verificador independiente, sobre `df350c1` contra `c25e53e`, en copias aisladas.
  - S1 a S4, W2 y el merge pasan, sin bloqueantes. El merge dejó la conducta del recibo de la `0.22.0` igual, byte a byte, y la regla de la red igual que en `2a6cc46`. Las 68 suites de Python dan verde (2987 pruebas) y las de Node 110/110. En la diferencial del guard, 4280 casos: las 741 diferencias son todas de un subagente que no es writer, en Claude Code y en Codex.
  - **Lo que se corrige acá, en documentos:**
    - `SECURITY.md` decía que la red de un subagente pregunta también en Codex, donde bloquea, y no nombraba `Invoke-WebRequest` ni `Invoke-RestMethod` (lo había visto la revisión de los documentos);
    - la línea del costo en el CHANGELOG, más exacta: las dos décimas sin recibo son por cargar la comprobación en cada proceso del hook, aunque no haya tickets (lo midió el auditor con el hook real; los 0,001 s del verificador eran en un solo proceso, con los módulos ya cargados);
    - «Lo que no ve» de la red de un subagente suma `cmd /c`, `wsl`, `find -exec`, `coproc` y un tercer shell anidado;
    - la nota de actualizar para una capa vieja llamada `general` suma `verificar_general.tests.py` y los agentes de Codex y Pi que quedan huérfanos.
  - **Advertencias que pasan a la `0.24.0`:**
    - la entrada de W2 en el rastro de fallas no lleva el nombre del evento, porque recibe el evento leído y no el payload crudo;
    - cargar `recibo` después de mirar si hay tickets activos, para que un `git commit` sin tickets no pague las dos décimas (lo propuso el auditor);
    - detalles de la salida de `--solapes`: los milisegundos de `--desde`, la sesión en la línea, una `--sesion` que no existe y el código de salida con «sin datos»;
    - un hijo marcado que no es writer en un `hooks.pi.json` sin la regex `writer` queda bloqueado (fuera de dominio: el archivo publicado siempre la trae).
  - **Probes del verificador:** `%TEMP%\tmp.aNY6B3UD1D`, con las copias en `%TEMP%\tmp.kRQPuUEcgd` y `%TEMP%\tmp.FLNjlfHLlO`, para la limpieza del autor. Una línea suya corrió por error en otra carpeta, solo de lectura.
- **L9** (2026-11-29) La auditoría de `df350c1` dio «PUBLICABLE CON NOTAS, sin bloqueantes», y el ok final sobre `33245ea` con el CI en verde. Su W1 era para decidir antes de publicar: `general` es un nombre de capa plausible, y reservarlo rompe al actualizar la config de quien ya tenga esa capa (el doctor da FALTA y cada git de escritura en la instancia pregunta por la config rota).
  - El orquestador le planteó al autor dejarlo (A) o renombrarlo a `writer-sin-capa` (B), recomendando B, porque el nombre reservado es para siempre y antes de publicar es el momento más barato. El autor: «Usemos la B». Y después: «Ya con eso puedes seguir».
  - Se reescribe S4 y se reabre T4: `writer-sin-capa`, con la capa `sin-capa` reservada. La plantilla sigue siendo `writer-generico.md`, porque el nombre del archivo es interno.
  - Con el renombre entran W2 (la ayuda del doctor ante una config rota por el nombre reservado apunta a `Doc/actualizar.md`) y W3 (`Doc/hooks.md` dice que la red de un subagente vale para todo subagente que no es writer, también los revisores de odd-ws y un `Explore`).
- **L10** (2026-11-29) El renombre, un writer, sobre `33245ea`. Cubrió S4 reescrito, W2 y W3.
  - `writer-general` pasa a `writer-sin-capa` y la capa reservada a `sin-capa`, en el código, los tres hosts (la clave `{{host:arranque-writer-sin-capa}}`), el doctor, el bootstrap, `writer_guard`, las pruebas, los documentos y el CHANGELOG. La plantilla sigue en `writer-generico.md`, versión 1, porque nunca se publicó. `config_loader` no limita los nombres de capa más que por el reservado, así que el guion vale.
  - **W2:** el error del nombre reservado es su propia clase, `CapaReservada` (hija de `ConfigRota`), y el ítem `config` muestra una ayuda que apunta a `Doc/actualizar.md`; los demás errores de config siguen con la de siempre. La prueba se vio en RED (255/256) y después en GREEN.
  - **W3:** `Doc/hooks.md` dice que la red de un subagente vale para todo subagente que no es writer, también los revisores de odd-ws (que en Codex leen con la shell) y un `Explore`.
  - **Lo nuevo que se supo:** los pasos viejos de `Doc/actualizar.md` para una capa con el nombre reservado dejaban `agentes-skills` en FALTA, porque el writer y el revisor movidos precargan la skill vieja y el doctor nunca regenera un revisor. Los pasos nuevos (mover la skill y las reglas, `--arreglar` del writer, borrar los tres `revisor-sin-capa` y correr `/odd-ws:bootstrap` otra vez) se probaron de punta a punta.
  - **Las pruebas:** las 70 suites de Python dan verde (3014 pruebas) y las de Node 110/110; las 16 suites tocadas también con un `GIT_INDEX_FILE` ajeno. Seis mutantes, atrapados.
  - **La diferencial contra `33245ea`,** normalizada por el nombre:
    - el bootstrap, 212 de 212 iguales;
    - `writer_guard`, 1602 de 1602;
    - `writer_stop`, 35 de 35;
    - el doctor, 655 de 658: la ayuda de W2 dos veces, y un espacio de relleno por el largo del nombre.
  - **La actualización desde la `0.22.0`:**
    - una instancia común suma `writer-sin-capa` con `--arreglar` y sus copias de Codex y Pi;
    - una capa `general` ahora carga como cualquier otra;
    - una capa `sin-capa` da `config` en FALTA, con la ayuda de W2.
  - **`huellas.json` regenerada,** con un texto nuevo en `historial/`. El texto anterior de la `0.23.0`, que nunca se publicó, queda en el historial: `tools/huellas.py` solo suma y nunca borra, y ninguna prueba lo pide.
  - **Risk: ítem 3.** Cambian el nombre del agente, el de la capa reservada y el id del ítem del doctor. Como la `0.23.0` no se publicó, solo afecta la actualización desde la `0.22.0`.
  - **Scratch del writer:** `%TEMP%25-sincapa-cRIqDm`, para la limpieza del autor.
