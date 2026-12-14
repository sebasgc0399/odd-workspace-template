# Lo que necesita un estudio primero (R49)

Objetivo: estudiar y después construir lo que la R47 dejó porque pedía un estudio: la instancia desde el repo (I178), proponer graduar en `controles` (I184), los hooks bajo carga con un solo despachador y el intérprete fijo (I188, prioridad alta por I202), los chequeos en el CI del repo de código (I196, solo estudio) y graduar una corrección como guard de comandos (I204). Rama `feat/r49-estudio-primero`, encadenada sobre la R48 (`111bcd3`); versión prevista `0.47.0`.
Entrega: primero los estudios, de solo lectura, y las decisiones del autor que salgan de ellos; después un commit por unidad y el de la versión. Pruebas con `tools/suites.py` (Python 3.12 para paridad con el CI).

## Specs

- **S1** (I178): «**La instancia desde el repo.** Desde un repo sin instancia, que el agente la cree, instale y deje un solo paso exacto; y estudiar que los hooks encuentren la instancia desde el repo.» Origen: «La instancia es otra ventana y otra sesión: se postergó unas 3 horas, y el esqueleto, las reglas de seguridad y el incidente de I176 pasaron sin guards. Amplía I175.»
- **S2** (I184): «**Proponer graduar en `controles`.** Una línea al final del turno cuando un commit `fix(` sigue a un informe de un verificador, o cuando el mismo bloqueo de un guard se repite.» Origen: «Hubo correcciones graduables (8 avisos de un verificador aplicados, código muerto después de un merge, el mismo bloqueo en dos writers) y el `CLAUDE.md` del repo pide proponer graduar: nunca pasó. Sube I180 e I176.»
- **S3** (I188, con I202): «**Los hooks bajo carga, lo que queda después de la `0.37.0`.** Fijar el intérprete de los hooks (en Windows, `python3` resuelve primero al alias de WindowsApps, que tarda el doble que el exe), no bloquear después de un `Read` (el contenido ya llegó), un solo despachador por evento en vez de un proceso por chequeo, y que el doctor mida el arranque en frío de los hooks.» Origen: «Con la máquina cargada (Gradle, Kotlin y Defender), en `0.36.0` los hooks con timeout de 10 s bloquearon 67 llamadas en 12 min, hasta `echo ok` y 21 `Read`, y un writer se detuvo; cada Bash lanza 2 procesos de Python y cada Edit 3. La `0.37.0` ya subió el timeout a 30 s.» Ya hecho: la medición del arranque en frío en el doctor (`hooks-arranque`, R47, `0.43.0`) y los hooks sin el alias de WindowsApps (la parte chica de I202, R52, `0.45.0`).
- **S4** (I196, estudio): «**Los chequeos en el CI del repo de código.** Un estudio de llevar los chequeos de la instancia al CI de un repo de código, donde corren sin el agente.» Origen: «Hoy todo el control rodea al agente. `triaje.chequear` ya hace cerca del 70 % de lo que haría un runner de CI, pero siempre sale con 0, y nada lo había estudiado.»
- **S5** (I204): «**Graduar una corrección como guard de comandos.** Que una corrección de la sesión pueda graduarse como guard de comandos, y no solo como regla de capa.» Origen: «Hoy `graduar` y `cerrar` solo escriben reglas de capa. El chequeo de secretos de la R47 ya ve lo que entra a un repo de código con los lectores de `add` y `commit` del recibo.»

## Tasks

| ID | Specs | Ruta | Estado | Commit |
|---|---|---|---|---|
| T1 | S1 | delegada: un explorador de solo lectura, en paralelo con T2 y T3 (estudio, por el volumen de lectura) | hecha (L4) | |
| T2 | S3 | delegada: un explorador de solo lectura, en paralelo con T1 y T3 (estudio) | hecha (L8) | |
| T3 | S2, S4, S5 | delegada: un explorador de solo lectura, en paralelo con T1 y T2 (estudio) | hecha (L3) | |
| T4 | todas | las decisiones del autor que salgan de los estudios, de a una; después, las tareas de construcción | hecha (L5 a L7 y L10) | |
| T5 | S1 | la búsqueda desde el repo: `config_loader` y `comun.raiz_de_instancia`, el registro `~/.odd-ws/instancias.json` con doble vía y los hooks de punta a punta en los tres hosts (T-a y T-b del L4). Riesgo: ítems 2 y 3, con verificador independiente. Delegada al writer A, en su propio worktree y en paralelo con T7 (Writer trigger a) | hecha y verificada (L11, L15) | `72f13d9` |
| T6 | S1 | el bootstrap registra y deja el paso exacto por host, con el scope local en Claude Code; el doctor avisa con el comando; la documentación (T-c a T-e del L4), más los avisos A1 y A2 del verificador de T5 (L15). Riesgo: ítems 2 y 3. Delegada al writer D, en su propio worktree y en paralelo con T8 y T13 (Writer trigger a) | hecha y verificada (L19, L21) | `13e469d` y `868d046` |
| T7 | S2 | los bloqueos de `guard_comandos` anotados en `.claude/medicion/bloqueos.jsonl` y la línea «proponer graduar» al final del turno en `revisar_turno` y `CLAUDE.controles.md` (U1 y U2 del L3). Riesgo: ítem 2. Delegada al writer B, en su propio worktree y en paralelo con T5 | hecha y verificada (L13, L16, L17) | `d6684e3` y la corrección de L17 |
| T8 | S5 | los guards propios: el destino `guard` en la matriz y `.claude/reglas/guards.json`, que `guard_comandos` lee para lo que entra a un repo (U3 del L3). Riesgo: ítems 2 y 3. Delegada al writer E, en su propio worktree desde `d6684e3` (después de T7, que toca el mismo archivo) y en paralelo con T6 y T13 | hecha y verificada (L16, L21) | `0fe0978` |
| T9 | S4 | la guía del CI en `Doc/` y la idea de O2 y O3 (U4 del L3). Delegada al writer F, en paralelo con T8, porque cada comando de la guía se prueba en un repo descartable | hecha (L15) | `43e5d36` |
| T10 | S3 | después de un `Read` no se bloquea: se quita el `onFailure` del `Read` en Claude Code y Pi deja de marcar `isError` en `read` (U1 del L8). Riesgo: ninguno, porque el cambio de contrato es justo lo que pide S3. Inline, porque son unas 60 líneas | hecha (L9) | `21d1926` |
| T12 | S3 | un solo despachador para los grupos de PreToolUse con dos o más chequeos, en los tres hosts (U2 del L8). Riesgo: ítems 2, 3 y 4, con verificador independiente. Delegada al writer C, en su propio worktree y en paralelo con T5 y T7 | hecha y verificada (L14, L16) | `abe1e9c` |
| T13 | S3 | el bytecode y la importación perezosa (U3 del L8), decidida en L10. Va después de integrar T5, T7 y T12, porque toca sus mismos módulos. Delegada al writer G, desde `abe1e9c` y en paralelo con T6 y T8; suma la búsqueda de la instancia una sola vez por proceso (A3 del verificador de T5). Riesgo: ítems 3 y 6 | hecha y verificada (L18, L21) | `e42b3f1` |
| T11 | todas | la versión `0.47.0`, el Auditor y la publicación | hecha (L20, L22, L23) | `9ccbf57`, tag `odd-ws--v0.47.0` |

## Log

- **L1** (2026-12-09) El autor, al partir la R47: «Sí, pártela así». I178, I184 e I188 pasan de la R47 a la R49. Ese mismo día I196 entra con la segunda revisión externa («Si me parece bien»), e I202 con «si anotarlo en R49». I204 sale de la T3 de la R47 (L13 de [controles-con-gentle-ai](controles-con-gentle-ai.md)). La parte chica de I202 pasó a la R52 (`0.45.0`).
- **L2** (2026-12-13) Arranca en paralelo con la auditoría de la `0.46.0` (el autor, 2026-12-12: «Vale, sigue con lo demás en paralelo»). Los tres estudios van primero y son de solo lectura, cada uno con su mapa y las decisiones que dejan para el autor.
- **L3** (2026-12-13) Estudio T3, sobre `111bcd3`, de solo lectura.
  - S2: al final del turno el único canal que aceptan los tres hosts es `Seguir`, que le cuesta al modelo una vuelta más (`EXPRESABLES` de cada adaptador). `revisar_turno` solo toma la foto de los repos de capas con reglas (`_raices`, `revisar_turno.py:148-155`), así que en `controles` con la matriz vacía no ve ningún commit. `guard_comandos` no anota sus bloqueos (`:2849`, `:2852`), y el verificador de gentle-ai no deja una señal igual en los tres hosts. Propuesta: un registro propio del HEAD de cada repo al empezar el turno; cualquier `fix(` del turno, sin merges ni commits de solo docs, con un `Seguir` por turno como máximo y nunca con `continuado`; los bloqueos, anotados en `.claude/medicion/bloqueos.jsonl` con una clave estable y el comando tapado. Un bloqueo repetido no tiene diff, y `graduar` lo manda a «Sin incidente», así que esa línea apunta a `cerrar memorias`.
  - S4: `triaje.main` sale siempre con 0 porque es un triaje para el orquestador, no un gate, y sin calibración todo hallazgo es aviso. Todo depende de la instancia, que es personal: en un CI, las reglas tienen que salir de un paquete. Opciones: O1, una guía en `Doc/`; O2, un modo `ci` que sale con 1 y funciona sin instancia con un paquete fijado; O3, una GitHub Action que corre O2. Propuesta: O1 en la `0.47.0`, y O2 y O3 como idea nueva.
  - S5: ningún guard se configura hoy, todos están en el código (`_capa_1`, `guard_comandos.py:1083-1135`), y `config_loader` no tiene una clave de guards. Dos clases: G1, lo que entra a un repo por nombre o contenido, que reusa `_secretos_que_entran` (`:2763-2811`) entero y es el incidente de I176; G2, un patrón de comando, que se salta con comillas y suma costo a cada Bash. Propuesta: solo G1, siempre `Preguntar`, nunca relajar un guard del plugin; formato B, un destino `guard` en la matriz con `.claude/reglas/guards.json`, por el origen y la evidencia, frente a A, una clave en la config.
  - Unidades si se acepta: U1, los bloqueos anotados (riesgo ítem 2); U2, la línea al final del turno en `revisar_turno` y `CLAUDE.controles.md`; U3, los guards propios (riesgo ítems 2 y 3), que toca `guard_comandos.py` como U1, así que van una después de la otra; U4, el doc del CI y la idea.
- **L4** (2026-12-13) Estudio T1 (I178), sobre `111bcd3`, de solo lectura.
  - Todos los hooks buscan la instancia subiendo desde `CLAUDE_PROJECT_DIR` o el cwd (`config_loader.py:77-90`, `comun.raiz_de_instancia`). Si no la encuentran, dejan pasar en silencio, capa 1 incluida. En un scratch, `git reset --hard` con cwd en el repo salió con 0; desde la instancia, con 2. No hay ningún puntero del repo hacia su instancia. `config_loader.repo_de` ya reconoce el repo y sus worktrees enlazados, así que una confirmación de doble vía es posible.
  - Por host: en Claude Code, el plugin con `--scope project` en la instancia ni carga en una sesión abierta en el repo; `--scope local` escribe `.claude/settings.local.json`, fuera de git, y `/reload-plugins` solo lo corre el usuario. En Codex, el plugin es de usuario y los hooks corren pero no hacen nada; sin verificar en su documentación si corren en un proyecto sin confianza. En Pi, el paquete es global y su shim sube igual; con un writer cierra todo.
  - Propuesta: un registro por usuario, `~/.odd-ws/instancias.json`, que va de la raíz principal del repo a la instancia. La búsqueda primero sube como hoy; si no encuentra nada, mira el registro, y la candidata vale solo si su `workspace.local.json` reclama el repo (doble vía). Un solo punto de cambio, `comun.raiz_de_instancia`, para los tres hosts. Si la entrada no se confirma, deja pasar y avisa una vez al inicio. En Claude Code, `claude plugin install … --scope local` en el repo con el sí del usuario, y luego `/reload-plugins`. Descartados: un marcador versionado en el repo (lo controla quien commitea, puede apuntar a una ruta UNC, y planta tooling en un repo del equipo), una variable de entorno (Codex no tiene variables por proyecto) y `git config --local` (un subproceso por hook choca con I188).
  - Decisiones del autor: buscar desde el repo, dónde vive el puntero, si bootstrap y doctor escriben en `~/.odd-ws`, `--scope local` en Claude Code, qué pasa con una entrada no confirmada, la búsqueda en TS de Pi (propuesta: no por ahora) y si aplica a `completo`.
  - Tareas si se acepta: T-a, la búsqueda en `config_loader` y `comun`; T-b, los hooks de punta a punta en los tres hosts; T-c, el bootstrap registra; T-d, el doctor con `instancias-registro`; T-e, la documentación. Riesgo: ítems 2 y 3, así que lleva verificador independiente.
- **L5** (2026-12-13) Decisión del autor sobre I178, a la pregunta de si el agente puede instalar odd-ws con scope local en el repo de código, con su sí en cada caso: «Sí, con mi sí (Recomendado)». Lo técnico lo decido yo, por hermano claro:
  - el puntero vive en `~/.odd-ws/instancias.json`, como las memorias y la lista negra;
  - el doctor sigue sin escribir fuera de la instancia (pregunta 3 de [mudar-la-instancia](../estudios/mudar-la-instancia.md)): avisa con el comando exacto, y el registro lo escribe el bootstrap;
  - una entrada sin confirmar deja pasar y avisa una vez al inicio;
  - el shim de Pi no copia la búsqueda en TS por ahora;
  - aplica también a `completo`.
- **L6** (2026-12-13) Decisión del autor sobre I204, a si los guards graduados cubren solo lo que entra a un repo o también patrones de comandos: «Solo lo que entra (Recomendado)». Queda G1, que siempre pide `Preguntar` y nunca relaja un guard del plugin. El formato lo decido yo: B, un destino `guard` en la matriz que escribe `.claude/reglas/guards.json`, porque guarda el origen y la evidencia igual que una regla de capa. Para S4 queda O1, una guía en `Doc/`, y O2 y O3 van como idea nueva: el spec pide solo el estudio.
- **L7** (2026-12-13) Decisión del autor sobre I184, a si la línea «proponer graduar» sale con cualquier `fix(` del turno o solo donde el host muestra el informe del verificador: «Cualquier fix( (Recomendado)». Sale como máximo una vez por turno, sin contar merges ni commits de solo docs, y nunca en un turno que ya se continuó.
- **L8** (2026-12-13) Estudio T2 (I188), sobre `111bcd3`, de solo lectura. Las mediciones quedaron en el scratch del estudio (`%TEMP%\claude\i188-*`), fuera del repo.
  - Lo que más pesa en cada hook es la importación (0,4 a 0,9 s por proceso), sobre todo la biblioteca estándar que trae `config_loader`: pathlib, dataclasses con inspect y urllib.parse. Arrancar el proceso cuesta unos 0,2 s: Python solo son 74 ms, y `sh` con el lanzador suman unos 125. Cada hook pone `sys.dont_write_bytecode = True`, así que recompila en cada lanzamiento. Los tres hosts corren en paralelo los hooks de un mismo evento. Bash lanza 2 procesos y Edit 3, en los tres hosts.
  - Propuestas:
    - U1: el `Read` sin bloqueo. Hoy solo «bloquea» una falla, y el contenido ya llegó.
    - U2: `despachar.py`, solo en los dos grupos de PreToolUse con dos chequeos (`Edit|Write`: `verificar_capa` y `writer_guard`; `Bash|PowerShell`: `writer_guard` y `guard_comandos`). Corre uno tras otro, sin cortocircuito y sin hilos. Abre la marca de `hooks-en-curso` de cada chequeo y lo importa de forma perezosa. Un chequeo que no importa bloquea en la fase pre, y una excepción interna deja pasar con el nombre del chequeo. Combina con `comun.combinar` y responde una vez con `hosts.atender`.
    - U3: el bytecode y la importación perezosa, la palanca más grande, sin contratos.
    - Fijar el intérprete ahorraría solo unos 60 ms.
  - Lo técnico lo decido yo, con lo que propone el estudio:
    - el despachador va solo en los grupos con dos o más chequeos, y en orden, uno tras otro;
    - cada host muestra lo mismo que hoy: Claude Code y Codex, el ganador; Pi, todos;
    - Pi también usa el despachador, por la paridad de la R52;
    - el PostToolUse de Edit/Write sigue bloqueando, porque es la única señal de que las reglas no corrieron;
    - «Fijar el intérprete» ya quedó cumplido con el lanzador de la R52, sin caché, salvo que `hooks-arranque` muestre que el recorrido del PATH pesa.
  - Consecuencia para quien actualiza: en Codex, la confianza va por handler, así que tras la `0.47.0` hay que volver a confiar en `/hooks`. U3 suma alcance que S3 no pide, así que se le pregunta al autor.
- **L9** (2026-12-13) La `0.46.0` salió mientras tanto, sobre `111bcd3`. T10 se hizo inline. RED: `test_los_hooks_de_claude_code_arrancan_por_odd_python_y_los_de_herramienta_bloquean_si_no_arrancan` falló, porque el `Read` tenía `onFailure`, y la prueba nueva del shim («despues de un read, una falla…») falló con `isError: true`. GREEN: las dos pasan, y `node --test plugin/shim/*.test.ts` da 126 pruebas, 125 en verde y 1 omitida, que ya se omitía antes. Tres pruebas del shim pasaban por `read` para probar el post con error; ahora pasan por `edit` o `bash`, con la misma intención. Docs: la tabla de `Doc/hooks.md` y tres párrafos de `Doc/diseno.md`.
- **L10** (2026-12-13) Decisión del autor sobre U3 del L8, a si se suma a la `0.47.0` el bytecode cacheado y las importaciones perezosas: «Sí, súmalo (Recomendado)». Queda como T13. En T10, el primer pre-commit dio rojo en `capacidades.tests.py`: `par_de_codex` también fija las claves de cada handler y esperaba `onFailure` en todo evento de herramienta. La regla pasa a un solo helper, `bloquea_si_falla`, que usan las dos pruebas: 38/38.
- **L11** (2026-12-13) T10 queda en `21d1926` (84/84). Entra T5, del writer A, con 555 líneas en 7 archivos:
  - `config_loader` suma `raiz_principal`, `registrar_instancia` y `buscar_instancia`;
  - `comun.raiz_de_instancia` usa la búsqueda;
  - el SessionStart de `verificar_capa` suma la línea del registro (en todo origen) y el aviso de una entrada sin confirmar (en startup, resume y fork).
  Evidencia:
  - RED y GREEN en las 18 pruebas nuevas, por ejemplo `git reset --hard` desde el repo: antes salía con 0 y ahora bloquea en los tres hosts;
  - el diferencial contra `e207dce` dio 200 casos sin diferencias;
  - mi chequeo puntual dio verde.
  Huecos que deja el writer:
  - las skills también encuentran la instancia desde un repo registrado, porque usan el mismo punto: es lo esperado, y lo documenta T6;
  - el doctor y el bootstrap siguen subiendo solos (T6);
  - desde un repo registrado, cada hook lee la instancia hasta tres veces, sin procesos nuevos: lo mide T13;
  - las suites que no aíslan HOME leen el registro real, pero sin efecto, porque sus repos temporales nunca están registrados.
- **L12** (2026-12-13) El commit de T5 dio rojo dos veces en el pre-commit (`guard_comandos.tests.py`), y en verde cuando corría sola con 3.12 y con 3.14.
  - La causa: git exporta `GIT_DIR` y `GIT_INDEX_FILE` a sus hooks, y la prueba nueva `test_desde_el_repo_reset_hard_bloquea_gracias_al_registro_en_los_tres_hosts` hacía `git init` con `os.environ` sin limpiarlas. Dentro del pre-commit, ese `git init` reinicializaba el repo real y dejaba `core.bare = true` en su config compartida. El repo `<repo>` de la prueba quedaba sin `.git`, y la búsqueda no lo encontraba.
  - Lo reproduje con `GIT_DIR` puesto. Restauré `core.bare = false`, porque la carpeta principal tiene working tree, y la prueba ahora quita las `GIT_*` salvo `AISLAMIENTO_GIT`, como las demás del archivo. Verificado con un `GIT_DIR` falso en el scratch: la prueba pasa y la config de ese repo falso queda intacta.
  - Las otras pruebas nuevas de T5 ya usaban helpers que limpian `GIT_*`. Idea nueva para la hoja de ruta: una prueba de las suites que marque un `git` lanzado con un entorno heredado sin limpiar.
- **L13** (2026-12-13) T5 queda en `72f13d9` (84/84), y su verificador independiente arranca sobre `21d1926..72f13d9`. Entra T7, del writer B, con 545 líneas en 6 archivos.
  - Cada bloqueo de `guard_comandos` anota en `.claude/medicion/bloqueos.jsonl` el momento, una clave estable por regla, el host, la sesión y el comando tapado.
  - `revisar_turno` guarda el HEAD de cada repo de la config al empezar el turno. Al terminar, solo en `controles`, da un `Seguir` con la línea de graduar: un `fix(` del turno apunta a `/odd-ws:graduar`, y una clave repetida, a `/odd-ws:cerrar memorias`.
  - Evidencia: RED y GREEN por regla, y un diferencial sin diferencias en 15 corridas.
  - Lo acepto del writer: el campo `sesion`, para no mezclar sesiones paralelas; el `fix(` literal del spec; y los nombres `/odd-ws:` en los tres hosts, como `SIN_FOTO`. La plantilla `CLAUDE.controles.md` queda en 60 líneas, el tope de `bootstrap_textos.tests.py`.
  - Lo corrijo al integrar: `revisar_turno` importaba `guard_comandos` entero solo para leer la ruta `BLOQUEOS`, y esa importación cuesta de 0,4 a 0,7 s (L8). La ruta pasa a `odd_ws/capas.py`, junto a `DISPAROS`. Las 4 pruebas de bloqueos y las suites de `revisar_turno` y `capas` dan verde.
- **L14** (2026-12-13) T7 queda en `d6684e3` (84/84). Entra T12, del writer C, con 330 líneas en 12 archivos más `despachar.py` (160) y `despachar.tests.py` (486).
  - **Qué cambia.** En los tres hosts, cada grupo de `PreToolUse` con dos chequeos corre un solo proceso, `despachar.py`. En Pi, `combinar_decisiones` convierte cada pregunta sin pantalla en bloqueo antes de combinar. En el doctor, `hooks-arranque` mide el despachador por la cadena real, y `hooks-host` cuenta los chequeos que corren dentro del despachador.
  - **Evidencia.** RED y GREEN por regla. El diferencial no dio diferencias en 15 casos de los tres hosts, y el `Edit` permitido bajó de 507 a 346 ms.
  - **Pruebas de cableado.** Siete pruebas fuera de su superficie fijaban los nombres de los scripts en los hooks (`guard_comandos`, `writer_guard`, `writer_stop`, `config_loader`, `verificar_capa`, `claude_code` y `odd_python`). El writer dejó el parche probado en su scratch, y lo apliqué.
  - **Integración.** Hubo un conflicto en `Doc/diseno.md`: dos párrafos combinan el texto del despachador con la excepción del `Read` de T10. `capacidades` (38/38), `despachar` y `pi` dan verde.
  - **Para la entrega.** En Codex, la confianza va por handler, así que hay que volver a confiar en `/hooks`. El texto está guardado para `Doc/actualizar.md`. En Codex cambia algo que ve el usuario: un chequeo que no importa ahora bloquea en la fase pre, como decidió L8, y un Python que no arranca deja pasar igual que antes.
- **L15** (2026-12-13) T12 queda en `abe1e9c` (85/85). El primer intento dio una suite en rojo de 85, con la máquina cargada por dos writers. Las 9 suites tocadas dieron verde solas, y el segundo intento pasó entero: fue una falla suelta, no del cambio.
  - **El verificador de T5** (`21d1926..72f13d9`) no encontró bloqueantes, y S1 cumple en lo que le toca a T5. El diferencial dio 0 diferencias en 10 lugares, fuera de los casos del registro. Sus avisos:
    - A1: una clave del registro en una ruta de red caída frena cada hook unos 21 s, también en un repo sin registrar, porque `_candidata` hace `realpath` de cada clave.
    - A2: una sola entrada inválida apaga el registro entero sin avisar.
    - A3: la búsqueda corre dos veces por hook.
    - A4: el doctor todavía sube solo.
    - A5: el contrato de que la clave es la raíz principal.
  - **Qué hago con los avisos.** A1, A2, A4 y A5 y sus sondas de regresión van a T6. A3 va a T13. Decidido para A2: se saltan solo las entradas inválidas, y el arranque avisa como con una entrada sin confirmar.
  - **T9**, del writer F (`Doc/ci.md`, 129 líneas). Arma una instancia descartable con `bootstrap.py` y un paquete de reglas, fijado a su etiqueta y con el `commit` del lock comprobado. Corre `triaje.py --json` y sale con 1 si `chequeos.corregir_antes_de_lanzar` es verdadero. Cada comando se probó en un repo descartable: un `breakpoint()` nuevo sale con 1, un cambio limpio con 0, un defecto que ya estaba en la base con 0, y un clon de un solo commit con 2. La guía dice sus límites: sin calibración todo hallazgo es aviso, no hay línea base y no revisa los docs. I222 (un modo `ci`) e I223 (una GitHub Action) quedan en la hoja de ruta. Para la entrega: `Doc/ci.md` fija la versión `0.46.0`, así que se suma a los docs que revisa `tools/entrega.py`.
  - **T6, T8 y T13** pasan a writers en paralelo, cada uno en su worktree, porque son unidades independientes de varios minutos (Writer trigger a). El verificador de T7 y T12 corre sobre `72f13d9..abe1e9c`.
- **L16** (2026-12-13) T9 queda en `43e5d36` (85/85). Entra T8, del writer E: 560 líneas en 12 archivos.
  - **Qué hace.** `matriz.py` suma el destino `guard` de la instancia, que apunta a `.claude/reglas/guards.json`. `capas.leer_guards` lo valida estricto: una clave desconocida lo deja roto, así que ninguna clave relaja un guard del plugin. `guard_comandos` mira los guards propios dentro de `_secretos_que_entran`, con los mismos lectores de `add` y `commit`, y solo pregunta.
  - **Evidencia.** RED y GREEN por regla: `capas` pasó de 19/22 a 22/22, `matriz` de 74/79 a 79/79, y las pruebas de guards propios de 1/7 a 7/7. Con 3.12 da verde. El diferencial contra `d6684e3` hizo 450 corridas, y sus 21 diferencias son todas pedidas: un guard que coincide o un `guards.json` roto, en un `add` o un `commit` hacia un repo de código.
  - **Lo acepto del writer:**
    - una pregunta no se anota en `bloqueos.jsonl`, como dice `Doc/hooks.md`;
    - un `guards.json` roto pregunta en cada repo donde algo entra, y en Codex eso es un bloqueo hasta arreglarlo; deja una falla que el doctor muestra;
    - un guard de contenido relee el archivo, para no tocar la lectura del plugin.
  - **Al integrar.** S5 nombra también `cerrar`, así que `cerrar/references/memorias.md` suma el destino `guard` a sus listas.
  - **Huecos.** No hay un ítem del doctor para `guards.json`: la falla del hook ya llega al doctor. Una regex del usuario no tiene tope de tiempo: idea para la hoja de ruta.
  - **El verificador de T7 y T12** (`72f13d9..abe1e9c`). S3 cumple: el diferencial dio 217 de 218 decisiones idénticas, y la que cambia es el texto de Codex que L8 eligió. S2 tiene un bloqueante: B1, `bloqueos.jsonl` guarda en claro la contraseña de una URL, un `Bearer`, `AWS_SECRET_ACCESS_KEY=` y `PGPASSWORD=`, porque `intentar_tapar` conoce solo siete formas de token.
  - **Decidido para B1.** El registro deja de guardar el comando, porque nadie lo lee: `revisar_turno` usa la clave y la sesión. Ensanchar `secretos.PATRONES` cambiaría la salida de `recibo`, `rescatar`, `triaje` y `tapar`.
  - **Los avisos que corrijo** en el mismo lote:
    - A5: el registro rota como `disparos.jsonl`.
    - A4: la línea de un bloqueo repetido decía que fuera a `cerrar memorias`, pero ese modo lee solo memorias. Ahora dice que el bloqueo quede primero como memoria del proyecto.
  - **Los que quedan como límite documentado:**
    - A1: dos sesiones en paralelo comparten los commits del turno, porque git no sabe de sesiones.
    - A3: un turno sin Stop pasa su inicio al siguiente, igual que la foto de antes.
  - **Los que siguen L8:** A2, A6 y A7.
- **L17** (2026-12-13) T8 queda en `0fe0978` (85/85). La corrección de T7 es inline, y hago el lote yo.
  - **Qué cambia.**
    - `_anotar_el_bloqueo` ya no guarda el comando.
    - El registro rota a `bloqueos.1.jsonl` en el tope de los disparos (`BLOQUEOS_ANTERIORES` en `odd_ws/capas.py`). `_bloqueos_repetidos` ya lee desde 0 si el archivo quedó más corto que su marca.
    - La línea de un bloqueo repetido propone dejarlo como memoria del proyecto, y que `cerrar memorias` la gradúe.
    - `Doc/hooks.md` lo explica, junto con los límites A1 y A3.
  - **Las sondas del verificador quedan como pruebas.** Ninguno de los cuatro secretos de B1 llega al registro. Un comando bloqueado solo toca la medición. La clave es la misma en otras formas del comando. El registro rota.
  - **Evidencia.** Con la base `43e5d36`, la prueba de los secretos, la de la rotación y la del registro sin el comando dan RED; las otras dos ya pasaban, porque fijan conducta que existía. Con el cambio, las cinco dan GREEN, y también `revisar_turno` (2 min 42 s) y `capas`. La recheck se limita a B1.
- **L18** (2026-12-13) La corrección de T7 queda en `5586a32` (85/85). El verificador la volvió a comprobar solo para B1 y quedó cerrado: 24 comandos bloqueados en los tres hosts, Pi con y sin pantalla; el registro rotó byte a byte; cada línea tiene solo `momento`, `clave`, `host` y `sesion`; y ningún secreto aparece en ningún archivo de la instancia.
  - **Entra T13**, del writer G: 404 líneas en 16 archivos. Medianas de 11 corridas intercaladas, con la máquina cargada:

    | Caso | Antes | Después |
    |---|---|---|
    | SessionStart | 628 ms | 399 ms |
    | `despachar` con un Edit | 608 ms | 363 ms |
    | `despachar` con un Bash | 617 ms | 364 ms |
    | PostToolUse de un Edit | 1154 ms | 867 ms |
    | `writer_stop` | 623 ms | 378 ms |
    | Stop de `revisar_turno` | 443 ms | 334 ms |

    - **El bytecode.** Va en el `__pycache__` de los módulos del plugin. Lo escribe `comun.guardar_bytecode` al final de la corrida, después de responder, y solo si el `.pyc` está viejo y la carpeta se puede escribir.
      - Nunca escribe en la instancia, la biblioteca estándar, los repos ni el script principal, y respeta `-B`.
      - Con la carpeta del plugin de solo lectura queda de 2 a 8 % más rápido que antes. La primera versión, sin ese chequeo, era más lenta.
      - El `sys.dont_write_bytecode` venía de `recibo.py` (`17157de`), sin un porqué anotado.
    - **Las importaciones perezosas.**
      - `hashlib` queda solo donde se calcula la huella.
      - `shutil` queda solo en los Stop; en 3.14 trae `bz2`, `lzma` y `zstd`.
      - `subprocess` y `threading` salen del camino del Bash.
      - `difflib` y `tempfile` salen de todos los caminos.
    - **A3.** `comun.con_una_busqueda` recuerda la búsqueda de la instancia durante una corrida, con clave en el cwd pedido, el del proceso y el entorno: de 2 búsquedas por proceso a 1.
  - **Evidencia.**
    - RED y GREEN: `comun` pasó de 68/70 a 70/70; las 4 pruebas nuevas de `despachar` fallan en la base y pasan con el cambio.
    - El diferencial corrió 65 payloads de los tres hosts, en frío, en caliente y con 3.12. Fuera de la hora y los ids, no dio diferencias ni en las salidas ni en los 274 archivos del mundo.
    - Al integrar, sobre T8 y la corrección de T7, `comun` y `despachar` dan verde.
  - **Lo que queda.**
    - `dataclasses` sigue en cada camino, porque las pruebas de `eventos` fijan su contrato.
    - `pathlib` también, porque la búsqueda de T6 lo usa.
    - El script principal se compila siempre: evitarlo cambia el comando de los hooks, y en Codex obliga a confiar otra vez.
  - **Riesgo:** ítems 3 y 6. Lo revisa el verificador independiente de T6, T8 y T13, al final.
- **L19** (2026-12-13) T13 queda en `e42b3f1` (85/85). Entra T6, del writer D: 887 líneas en 19 archivos.
  - **Qué cambia.**
    - **El registro.** Al aplicar, el bootstrap registra cada repo de git de la config que no está dentro de la instancia, y en una instancia que ya existe lo hace `bootstrap.py --registrar --raiz <instancia>`. Sale con 1 si un repo no se registró, y con 2 si la raíz no es una instancia.
    - **El paso por host.** En Claude Code, `claude plugin install odd-ws@odd-workspace-template --scope local` en el repo, con el sí del usuario, y después `/reload-plugins`. En Codex y en Pi, ninguno: la confianza de Codex es por handler y de usuario, y el shim de Pi les pasa `ctx.cwd` a los hooks.
    - **El doctor.** Encuentra la instancia como los hooks y suma un chequeo que avisa con el comando exacto, sin escribir fuera de la instancia.
    - **A1.** La búsqueda ya no hace `realpath` de ninguna clave: la clave se escribe con la ruta real.
    - **A2.** Se saltan solo las entradas inválidas, y el inicio avisa si el registro no se puede leer o trae entradas inválidas, nunca en compact ni en clear.
    - **Las sondas 1 a 5 del verificador de T5** quedan como pruebas.
  - **Evidencia.**
    - El writer escribió el código antes que las pruebas, así que el RED lo observó después, contra una copia de `abe1e9c`: cada regla nueva falla ahí y pasa con el cambio, y las sondas 1 a 4 fijan conducta que ya existía.
    - Con 3.12 dan verde `config_loader` (151), `bootstrap` (250), `doctor` (333), `verificar_capa` (271), `guard_comandos` (231) y `writer_guard` (136).
    - Su diferencial de 130 casos dio 30 diferencias, todas pedidas salvo una: el id que propuso el estudio, `instancias-registro`, ensanchaba la columna de cada fila del doctor de 17 a 20 caracteres.
  - **Al integrar.**
    - El chequeo pasa a llamarse `registro-repos`, así que ninguna fila cambia de ancho.
    - Registrar un repo que apuntaba a otra instancia la reemplazaba en silencio. Ahora la línea termina con `antes apuntaba a <otra>`, y la skill se lo dice al usuario. RED sin el ajuste y GREEN con él.
    - `bootstrap`, `doctor`, `config_loader`, `verificar_capa` y `bootstrap_textos` dan verde.
  - **Huecos.**
    - Una clave escrita a mano por un junction solo la encuentra una sesión que entre por ese mismo junction.
    - Desde un repo con el registro ilegible, el doctor no dice nada; el inicio sí avisa.
    - El shim de Pi en TS sigue subiendo solo, como decidió L5.
  - **Riesgo:** ítems 1 y 3. El bootstrap escribe y reescribe `~/.odd-ws/instancias.json`, y la lectura del registro pasa a ser entrada por entrada. Lo revisa el verificador de T6, T8 y T13.
- **L20** (2026-12-13) T11: la entrega `0.47.0` se prepara en un worktree aparte desde `13e469d`, mientras corre el verificador de T6, T8 y T13.
  - **Qué entra.**
    - La versión en `package.json`, los dos `plugin.json`, el README, `Doc/uso.md`, `Doc/actualizar.md` y `Doc/ci.md`.
    - `tools/entrega.py` revisa también la versión de `Doc/ci.md`. RED sin el cambio (la guía con otra versión daba «entrega limpia») y GREEN con él.
    - La línea de `CLAUDE.controles.md` que decía cómo graduar un bloqueo ahora dice que llega a la matriz una vez guardado como memoria; sigue en 60 líneas. `tools/huellas.py` suma su texto al historial.
    - El bloque «En la `0.47.0`» de `Doc/actualizar.md`: volver a confiar los hooks de Codex, la plantilla de controles y registrar los repos.
    - La hoja de ruta: la R49 hecha, I178, I184, I188, I196, I202 e I204 al día, e I224 e I225 nuevas.
    - La sección `## 0.47.0` del CHANGELOG, con el resultado del verificador por llenar.
  - **Evidencia.** `entrega`, `huellas`, `bootstrap_textos`, `barrido` y `registro` dan verde.
- **L21** (2026-12-13) El verificador de T6, T8 y T13, sobre `43e5d36..13e469d`, no encontró bloqueantes: S1, S3 y S5 se cumplen.
  - **Lo que midió.**
    - Diferenciales contra la base: 135 casos de hooks con el registro (27 diferencias, todas pedidas), 240 de guards propios en los tres hosts (60, todas un `git add` o un `commit` con un guard que aplica o un `guards.json` roto), el doctor y el bootstrap.
    - Un `SessionStart` desde un repo sin registrar tardaba 21,42 s con una clave en una ruta de red caída en la base, y 0,26 s con el cambio.
    - Las 80 suites con 3.12 dan 4055 de 4057; las dos que faltan piden un checkout de git, y en uno pasan.
  - **Advertencias.**
    - **A1, corregida en `868d046`.** Cuatro `bootstrap.py --registrar` a la vez dejaron 2 de 4 entradas en una de 6 rondas, y los cuatro salieron con 0. `registrar_instancia` ahora lee y reescribe con el candado de `fallas`, que expone el candado por ruta (`fallas.candado`), sobre `instancias.json.candado`; si no lo toma en 2 s, lanza `RegistroRoto` y el bootstrap dice `no se registró`. RED: con el candado tomado, registrar escribía igual. Tras el cambio, 10 rondas de la misma carrera: 0 entradas perdidas y 0 salidas con error.
    - **A2, corregida en `868d046`.** `--scope local` vale por carpeta: la skill del bootstrap, `Doc/uso.md` y `Doc/hooks.md` dicen que un worktree enlazado necesita su propia instalación.
    - **A3, A5 y A8** pasan a la hoja de ruta como I226, I227 e I228. **A6** ya era I225.
    - **A4** (un registro anidado 100.000 veces da `RecursionError` al registrar y silencio al arrancar) queda fuera del dominio: el archivo no se pisa y el hook sale con 0.
    - **A7** (un `.pyc` con el mismo segundo y el mismo tamaño que un fuente editado) es la regla de CPython, y solo pesa con `--plugin-dir` en un clon.
  - **Las sondas, como pruebas (`b50781a`).** El `-B` y 12 hooks a la vez sin bytecode, en `despachar`; la búsqueda recordada vuelve a `None` también tras una excepción, en `comun`; las entradas que se conservan con la del repo escrita de otra forma y las seis formas de registro ilegible, en `bootstrap`. La sonda 6 ya la fijaba `test_una_entrada_invalida_se_salta_las_validas_siguen_y_el_inicio_la_nombra`, y la 7 es el RED del candado.
  - **Riesgo:** ítem 1 por el candado del registro, con su RED y la carrera repetida; ítem 3 por `fallas.candado`, que deja igual las llamadas de `fallas` (su suite da verde).
- **L22** (2026-12-13) La entrega queda en `8edd72c` (85/85), con un reintento: el filtro de guards pidió que I225 e I227 dijeran por qué quedan abiertas. El CI de la rama dio verde en Ubuntu y rojo en macOS y en Windows, y el Auditor lo confirmó.
  - **El rojo, en las pruebas y no en el producto.** Dos pruebas de `config_loader` escribían a mano la clave del registro con la ruta del temporal sin resolver: `/var/...` en macOS y `C:/Users/RUNNER~1/...` en Windows. Desde un worktree, git da la ruta real, y la búsqueda no resuelve claves (A1 de T5). Una de `comun` comparaba lo que sale de `os.getcwd()`, real en macOS, contra la base sin resolver. En `f6b0732` las claves pasan a la ruta real, como las escribe el bootstrap; la base de la de `comun` se resuelve; y una prueba nueva registra desde la ruta sin resolver y busca desde el repo y sus worktrees. Con TEMP por un junction, Windows reproduce en local el rojo de las dos de `config_loader` antes del cambio, y pasan con él.
  - **Avisos del Auditor.**
    - A1: la prueba del bytecode no quitaba `PYTHONDONTWRITEBYTECODE` del entorno, como sus hermanas. Fallaba con la variable heredada y pasa sin ella (`f6b0732`).
    - A2: las notas, `Doc/capas-y-reglas.md` y la skill `graduar` decían que un guard propio nunca bloquea; en Codex, y en Pi sin pantalla, la pregunta sale como un bloqueo. Corregido.
    - A3: el script de `Doc/ci.md` registraba el repo en el `~/.odd-ws/instancias.json` de quien lo corre, apuntando a una instancia temporal. Ahora el bootstrap del script corre con `HOME` y `USERPROFILE` en su carpeta temporal. Probado en el scratch con un HOME falso: con la línea vieja escribía ahí, con la nueva no, y la instancia queda armada igual.
    - A4: una clave escrita a mano que no es la ruta real no se encuentra desde un worktree. `Doc/hooks.md` lo dice junto al contrato de la clave.
  - **Riesgo:** ninguno nuevo. Las pruebas no cambian el producto; el script de la guía solo cambia dónde escribe el registro, y es documentación.
- **L23** (2026-12-14) La `0.47.0` salió con el ok final del Auditor sobre `9ccbf57`: main pasó de `111bcd3` a `9ccbf57`, con el tag anotado `odd-ws--v0.47.0`, y gh-pages de `66b2320` a `7392fe6`. Antes del ok, `9ccbf57` corrigió el A5 del Auditor: las notas decían que el rojo del CI fue solo en macOS, y fue en macOS y en Windows. En verde: la release (corrida `49205326421`), el CI de main en los tres sistemas (`49205326850`) y el deploy de la página (`49205342737`). La poscomprobación del Auditor salió limpia, sin hallazgos.
