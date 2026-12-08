# Estudio: un pre-commit de 15 minutos o menos

> Borrador de estudio para que el autor decida. No trae cambios de código. Base: odd-ws `0.35.0` más `b45e8e3`, rama `feat/r39-writers-y-revision`, medido el 2026-12-08.
> Las líneas citadas son las de `b45e8e3`. «Medido» quiere decir sacado de los logs del CI o de esta máquina; el método está al final.

## 1. La pregunta

Cada commit de este repo corre el pre-commit entero. En Windows ya no son los «unos 20 minutos» que anota `CONTRIBUTING.md:18` (escrito el 2026-11-23, L7 de `odd/tasks/readme-y-pagina.md`): R30 anotó unos 40 y R38 unos 45 (`odd/tasks/medir-antes-de-construir.md:33`, `odd/tasks/promesa-y-vista.md:122`). Esta mañana dos pre-commits reales tardaron 55.7 y 57.3 minutos de punta a punta (medido). En un loop de varias versiones, donde los commits van de a uno y cada uno paga el gate completo, ese es el cuello de botella.

La pregunta: ¿cómo baja el pre-commit a 15 minutos o menos sin aflojar lo que protege?

**La respuesta corta:** corriendo las mismas suites en paralelo, con un corredor chico en `tools/` que conserva el contrato del hook. El análisis estático no encontró estado compartido entre suites: ninguna escribe en el árbol del repo, en el home o en la config global de git, y ninguna usa una ruta temporal o un puerto fijo. Lo que sí puede fallar en paralelo es el reloj, en unas diez pruebas que todavía tienen topes de pocos segundos. Con 6 hilos, el cálculo sobre los tiempos del CI da un piso de 4.7 minutos; con la carga del loop, en la que esta máquina tarda el doble que el runner del CI, la estimación es de unos 12 minutos (entre 10 y 15). Es una estimación: el prototipo del corredor quedó listo, pero no hubo un hueco sin pre-commit para medirlo (sección 3.7). Correr solo las suites afectadas no se recomienda: una parte grande de los commits toca código o texto que leen casi todas las suites.

## 2. Cómo corre hoy

| Paso | Qué hace | Cita |
|---|---|---|
| Elegir el intérprete | El primero que arranca de `python3`, `python` y `py` | `.githooks/python.sh` |
| Barrido | La autoprueba y el barrido de lo stageado | `.githooks/pre-commit:3-4` |
| Marcadores | Los marcadores de conflicto de lo stageado | `.githooks/pre-commit:5` |
| Suites de Python | Las 74 `*.tests.py` de `git ls-files`, de a una, con stdout a `/dev/null`; en la primera roja imprime `suite en rojo: <ruta> (correla a mano para ver el detalle)` y sale con 1 | `.githooks/pre-commit:6-8` |
| Suites de TypeScript | Si hay `*.test.ts` y `node` no corre TypeScript sin flags, frena; si corre, las 3 suites de a una con `node --test` | `.githooks/pre-commit:9-18` |

Lo que el hook protege, en sus términos:

- Ningún commit entra con una suite en rojo, de Python o de TypeScript.
- Si hay suites `.test.ts` y `node` no las puede correr, frena: nunca las saltea (`Doc/diseno.md:318`).
- La salida es un contrato fijado por una prueba: `plugin/shim/corredores.test.ts:175-207` copia el hook a un repo de prueba, lo corre y exige el exit 1, las dos formas exactas de `suite en rojo: …` en stdout, y el mensaje de `node` en stderr sin ninguna `suite en rojo`.

Lo que hoy no hace, y pesa en la pregunta:

- **Corta en la primera roja.** Si hay dos, la segunda aparece en el commit siguiente, otro gate entero después.
- **No tiene plazo.** Una suite colgada cuelga el commit.
- **Corre sobre el working tree, no sobre lo stageado.** Es así desde antes y ninguna opción lo cambia, pero cuenta para la opción O3.
- **En esta máquina, `"$python"` es el alias de WindowsApps** (sección 3.4).

El CI (`.github/workflows/pruebas.yml:28-53`) corre las mismas suites en Ubuntu, Windows y macOS, también de a una, pero sin cortar en la primera roja: anota cada roja con `::error` y cuenta las fallas.

## 3. Los datos

### 3.1 Dónde se va el tiempo

El CI imprime `ok    <suite>` al terminar cada una, y cada línea del log trae la hora de GitHub: la diferencia entre dos líneas es la duración de la suite (medido). Tres corridas de Windows (las de `cf2f01f`, `7a5db82` y `d6eca57`), y Ubuntu y macOS de la última.

| # | Suite | Windows, 3 corridas (s) | Ubuntu (s) | macOS (s) | Parte del total de Windows | Acumulado |
|---|---|---|---|---|---|---|
| 1 | `guard_comandos.tests.py` | 264 / 228 / 233 | 24 | 96 | 15.6% | 15.6% |
| 2 | `triaje.tests.py` | 220 / 191 / 194 | 14 | 64 | 13.0% | 28.6% |
| 3 | `verificar_capa.tests.py` | 161 / 144 / 147 | 15 | 54 | 9.5% | 38.1% |
| 4 | `recibo.tests.py` | 156 / 142 / 145 | 9 | 48 | 9.3% | 47.4% |
| 5 | `tools/entrega.tests.py` | 92 / 83 / 84 | 9 | 29 | 5.5% | 52.8% |
| 6 | `paquetes.tests.py` | 74 / 69 / 71 | 9 | 27 | 4.3% | 57.2% |
| 7 | `odd_ws/afirmaciones.tests.py` | 60 / 57 / 71 | 23 | 35 | 3.5% | 60.7% |
| 8 | `shim/pi.test.ts` | 48 / 43 / 44 | 17 | 23 | 2.8% | 63.5% |
| 9 | `writer_stop.tests.py` | 44 / 40 / 40 | 11 | 19 | 2.6% | 66.2% |
| 10 | `reglas.tests.py` | 42 / 39 / 30 | 7 | 14 | 2.5% | 68.7% |
| | Las otras 67 | | | | 31.3% | 100% |
| | **Total** | **28.2 / 25.8 / 25.7 min** | **4.2 min** | **11.3 min** | | |

- **Muy concentrado.** Cuatro suites son la mitad del gate. Las 17 de 30 s o más son el 83% (1411 s); las 37 de menos de 3 s suman 26 s entre todas.
- **Lo caro es lanzar procesos en Windows, no calcular.** Los runners de Windows y de Ubuntu tienen la misma máquina (4 vCPU y 16 GB, según la documentación de GitHub), y Windows tarda 6.6 veces más; en las cuatro primeras, entre 10.5 y 16.6 veces. Esas cuatro arman repos git de prueba y corren el hook como proceso en casi cada prueba.
- **Las de TypeScript** suman 56 s, 48 de ellos de `pi.test.ts`.

### 3.2 La tendencia

| Fecha | Versión | Job de Windows en el CI | Pruebas (Python + TS) |
|---|---|---|---|
| 2026-11-10 | `0.3.1` | 5.7 min | 1790 |
| 2026-11-15 | `0.6.0` | 7.0 a 7.7 min | 2080 |
| 2026-11-17 | `0.8.0` | 8.3 a 9.7 min | 2233 |
| 2026-11-22 | `0.13.0` | 15.3 min | 2737 |
| 2026-11-26 | `0.18.0` | 19.0 min | 3076 |
| 2026-11-30 | `0.26.0` | 23.2 min | 3323 |
| 2026-12-07 | `0.34.0` | 28.5 min | 3569 |

Las pruebas se duplicaron y el tiempo se multiplicó por cinco: la media por prueba en Windows pasó de 0.19 s a 0.47 s, porque las nuevas son de punta a punta. El gate crece casi un minuto de CI por día (22.8 minutos en 27 días). Un ahorro de factor fijo se lo come esa pendiente en semanas, así que la recomendación tiene que bajar el tiempo y además dejar visible cuánto cuesta cada suite.

### 3.3 Lo que tarda en esta máquina

Observé dos pre-commits reales, cada uno el `sh .githooks/pre-commit` hijo de un `git commit`: el primero de 08:43:43 a las 09:39 (**55.7 minutos**) y el segundo de 09:40:08 a las 10:37 (**57.3 minutos**). Los observé casi sin sumar carga: una consulta de procesos cada 2 s, que anota cuándo arranca cada suite del hook, separada de las ajenas por la cadena de procesos. Del primero vi 31 suites, que tardaron 37.1 minutos contra 18.3 en el CI de Windows; del segundo, 48, que tardaron 53.6 contra 26.3. **Las dos veces, 2.0 veces el runner del CI** (2.03 y 2.04).

| Suite | Aquí, 1.ª (s) | Aquí, 2.ª (s) | CI de Windows (s) |
|---|---|---|---|
| `guard_comandos.tests.py` | | 506 | 264 |
| `triaje.tests.py` | 362 | 469 | 220 |
| `verificar_capa.tests.py` | 279 | 348 | 161 |
| `recibo.tests.py` | 325 | 267 | 156 |
| `tools/entrega.tests.py` | 196 | 171 | 92 |
| `paquetes.tests.py` | 167 | 128 | 74 |
| `shim/pi.test.ts` | 136 | 125 | 48 |
| `bootstrap_e2e.tests.py` | | 107 | 40 |
| `odd_ws/afirmaciones.tests.py` | | 103 | 60 |
| `writer_stop.tests.py` | 90 | 91 | 44 |

Entre las dos, 50 de las 77 suites tienen tiempo local; las 27 que faltan son chicas (112 s entre todas en el CI) y corrieron antes de que empezara a observar. Una misma suite varía hasta un 30% de un pre-commit al otro (`triaje`, 362 y 469 s): la carga ajena no es pareja.

La proyección cuadra: 28.2 minutos del CI por 2.03 dan 57, y los hooks tardaron 55.7 y 57.3. Mientras corría el primero, otras sesiones corrían suites sueltas (`guard_comandos`, `recibo`, `verificar_capa`, `ticket` y `doctor`): contando por la cadena de procesos, en Windows hubo de media 1.0 suite ajena viva a la vez (máximo 3, y alguna el 81% del tiempo), más una auditoría que corría suites en WSL desde las 07:06. La CPU estuvo entre 50% y 88%. Un portátil de 8 núcleos que tarda el doble que un runner de 4 vCPU dice que el gate de esta mañana se pagó compartido: la pregunta no es solo cuánto tarda el gate, sino cuánto tarda con la máquina ocupada por el propio loop.

### 3.4 La máquina

- AMD Ryzen 7 7435HS: 8 núcleos y 16 hilos. 32 GB de RAM, de los que quedaban 3.9 GB libres al medir.
- Defender con protección en tiempo real.
- Arrancar un proceso, mediana de 15 arranques con la máquina entre 60% y 80% (medido):

| Proceso | Mediana | Mínimo |
|---|---|---|
| `python3`, el alias de WindowsApps | 277 ms | 247 ms |
| `python.exe`, el intérprete real | 64 ms | 58 ms |
| `python.exe -I -S` | 50 ms | 46 ms |
| `git --version` | 51 ms | 45 ms |
| `git rev-parse HEAD` en un repo | 53 ms | 48 ms |
| `node -e ""` | 101 ms | 84 ms |

`.githooks/python.sh` elige `python3` primero, y en esta máquina es el alias de ejecución de WindowsApps, que arranca otro proceso: 213 ms de más en cada uno de los unos 80 lanzamientos del hook, unos 17 s por commit. Las suites no lo pagan adentro, porque lanzan con `sys.executable`. El doctor ya lo avisa en su ítem `python` (`plugin/scripts/doctor.py:862-864`). Es poco, pero gratis.

La escala: con 50 ms por git y 64 ms por Python, una prueba de punta a punta que arma un repo y corre el hook como proceso cuesta entre 1 y 3 s. Esa es la media por prueba de las lentas en el CI de Windows: `paquetes` 2.7 s, `entrega` 2.0, `triaje` 1.9, `guard_comandos` 1.4 y `recibo` 1.2.

### 3.5 ¿Se pueden correr a la vez?

Busqué en las 77 suites lo que dos procesos podrían pisarse. Lo que encontré:

| Estado compartido | Qué busqué | Qué hay | Riesgo en paralelo |
|---|---|---|---|
| Rutas temporales fijas | `gettempdir`, `/tmp/`, `TEMP` | Todas crean su carpeta con `mkdtemp` o `TemporaryDirectory`. Las rutas fijas que aparecen (`/tmp/claude-1000`, `C:\Users\ana`) son texto que se pasa a funciones puras. `odd_ws/afirmaciones.tests.py:1365` mira que el guion vaya a la carpeta temporal, con nombre único | ninguno |
| Escrituras en el árbol del repo | `write_text`, `mkdir`, `unlink` y `open(..., "w")` bajo `AQUI`, `PLUGIN`, `REPO` y `RAIZ_DEL_REPO` | Ninguna. Solo el `__pycache__` de los módulos importados; 29 suites lo apagan, e importlib escribe el `.pyc` con un reemplazo atómico y se calla si falla. Las copias del plugin con `copytree` excluyen `__pycache__` (`verificar_capa.tests.py:573`, `odd_ws/hosts/codex.tests.py:481`, `odd_ws/comun.tests.py:265`, `tools/entrega.tests.py:705`, `plugin/plantillas/pre-commit.tests.py:332`) o copian carpetas sin Python (`doctor.tests.py:3487`: `hooks`, `shim` y `skills`) | ninguno |
| El home: `~/.odd-ws` y la lista negra | `expanduser`, `Path.home`, `HOME`, `ODD_WS_DENYLIST` | La lista negra va por `ODD_WS_DENYLIST` a un temporal (`tools/barrido.tests.py:17`, `tools/entrega.tests.py:111`, `plugin/plantillas/pre-commit.tests.py:298`); `memorias` usa un home temporal. El doctor y `rescatar` leen el home real y no escriben | ninguno |
| Config global de git | `--global`, `GIT_CONFIG_*` | 35 suites la aíslan en su temporal. La única que escribe `--global` lo hace aislada (`bootstrap.tests.py:2837`). 11 suites corren git sin aislarla: leen la del usuario y no la escriben | ninguno en paralelo; en reproducibilidad, uno que ya existía |
| Variables de entorno | `os.environ[...] =` | Cada suite es su propio proceso: no salen de él | ninguno |
| Puertos fijos | `socket`, `bind`, `http.server` | Un solo servidor, en el puerto 0 (`auditar_ramas.tests.py:461`) | ninguno |
| El cwd | `os.chdir` | 7 suites lo cambian y lo devuelven, dentro de su proceso. Todas se lanzan desde la raíz, como hoy | ninguno |
| Cachés entre procesos | `lru_cache`, cachés en disco | Solo dentro del proceso, como `_PLANTILLA` de `triaje.tests.py:128` | ninguno |
| Procesos de la máquina | `tasklist`, `ps`, `cpu_count` | Ninguna suite cuenta procesos ajenos | ninguno |
| El reloj | topes de tiempo y plazos cortos | La sección 3.6 | **el riesgo real** |

**Clasificación:** las 77 son seguras de paralelizar en cuanto a estado compartido; ninguna necesita aislamiento extra ni correr sola. Lo que puede fallar en paralelo es una prueba que mide tiempo, y eso no se arregla separando suites sino dándole a esas pruebas un tope que aguante la carga, como hizo R38.

### 3.6 Lo que todavía depende del reloj

R38 T7 (`8301718` y `8ac1b2a`) arregló las que fallaron bajo carga en esa ronda (L6 a L10 de `odd/tasks/promesa-y-vista.md`): `PLAZO_HOLGADO` (120 s en `guard_comandos.tests.py:35`, 240 en `verificar_capa.tests.py:30`, 300 en `plugin/shim/pi.test.ts:26`) y `tope_con_carga` (`guard_comandos.tests.py:44`), que escala el tope con una medición de referencia tomada en el momento. Quedan estas:

| Prueba | Qué mide | Tope | Riesgo con 6 hilos |
|---|---|---|---|
| `writer_guard.tests.py:751` y `:860` | ms por comando de `analizar`, reloj de pared | < 5 ms | medio: es CPU pura, y con más procesos que núcleos se estira |
| `writer_guard.tests.py:1988` | 5000 heredocs | < 2 s | medio |
| `revisar_turno.tests.py:711-713` | la revisión con `plazo=2` | < 4 s | medio: incluye git |
| `writer_stop.tests.py:1051` | la compuerta | < plazo + 2 s | medio |
| `vigilar_pr.tests.py:404-408` | `--plazo 1.5` contra un `gh` colgado | < 4.5 s | medio: incluye arrancar Python |
| `odd_ws/entregas.tests.py:269` | el pool respeta el plazo | < 2 s | medio |
| `paquetes.tests.py:531-538` | un protocolo fuera de la lista falla rápido | < 5 s | medio: lanza git |
| `writer_stop.tests.py:1068-1072` | `--plazo 3`: la diferencia entre la verificación lenta y la rápida | < 5 s | bajo: resta el arranque |
| `plugin/shim/nucleo.test.ts:271` | | < 15 s | bajo |
| `guard_comandos.tests.py:789` | `process_time`, tiempo de CPU | < 1 s | bajo: la contención no suma CPU propia |
| Hooks corridos como proceso con `--plazo 8`: `correr_hook` de `odd_ws/hosts/pi.tests.py:1330` (18 llamadas) y `writer_guard.tests.py:429`, `:1445`, `:2097` y `:2104`; `revisar_turno.tests.py:861` con `--plazo 5` | si el hook se pasa del plazo, degrada y la prueba falla | 8 s y 5 s | bajo a medio |
| Adentro del hook: `verificar_capa.TIMEOUT_GIT` de 5 s (`verificar_capa.py:35`) | cada git del hook | 5 s | ya falló una vez con 24 procesos quemando CPU (L6 de `odd/tasks/promesa-y-vista.md:60`) |

La lista sale de buscar asserts con `<` sobre un tiempo y `--plazo` cortos en las suites; una llamada en proceso que usa el plazo por defecto de 8 s (`odd_ws/comun.py:23`) sin nombrarlo no aparece en esa búsqueda.

### 3.7 El corredor paralelo: lo que se probó y lo que falta medir

Escribí un prototipo de unas 70 líneas en un scratch fuera de todo worktree: `ThreadPoolExecutor` con N hilos, cada suite en su proceso con stdout y stderr a archivos temporales, `CREATE_NEW_PROCESS_GROUP`, plazo por suite y `taskkill /T /F` al vencer. Lo que sí se comprobó (medido, con suites falsas y con las chicas del repo):

- Las 8 suites más cortas del repo, con 2 hilos: en verde, exit 0, 1.3 s.
- Una suite roja: su línea `suite en rojo: … (correla a mano para ver el detalle)` y exit 1, sin cortar a las demás.
- Una suite colgada que lanza un nieto: vence a los 3 s, sale su línea, y el nieto ya no existe después (`taskkill /T` mató el árbol).
- La salida necesita `reconfigure(encoding="utf-8")`: sin eso, «pasó» sale roto en la consola de Windows.

**Lo que no se midió: la aceleración real.** Toda la mañana hubo un pre-commit real corriendo: uno de 08:43 a 09:39, el siguiente de 09:40:08 a 10:37, y a las 10:37:42 y 10:37:45 arrancaron dos más a la vez. Los huecos fueron de unos 45 y 15 s. Una corrida completa con 6 hilos arrancó a las 09:40:00, 8 s antes que el segundo; un vigía que corta la medición cuando aparece un pre-commit ajeno la cortó a los 31 s (se solaparon unos 23 s, durante el barrido del otro). Desde ahí no corrí suites.

**La estimación, y de dónde sale.** El orden «la más larga primero» sobre los tiempos del CI de Windows da estos pisos, que suponen cero contención:

| Hilos | Piso con los tiempos del CI | Piso con la carga del loop (× 2.03) |
|---|---|---|
| 1 | 28.2 min | 57 min |
| 4 | 7.0 min | 14.3 min |
| 6 | 4.7 min | 9.5 min |
| 8 | 4.4 min (lo fija `guard_comandos`) | 8.9 min |

Con 6 hilos los dos límites coinciden: el total entre 6 (9.5 minutos aquí) y la suite más larga (`guard_comandos`, 506 s en el segundo pre-commit). Sumar 6 procesos propios a la carga que ya había estira cada suite; con un estiramiento de 1.1 a 1.5, queda entre 10 y 15 minutos, y unos 12 en el medio. Con la máquina sola, el piso del CI (5 a 7 minutos) es la mejor referencia, pero el factor local sin carga no lo medí.

Cómo medirlo en un hueco, con el gate de hoy como control: copiar `HEAD` a un scratch con `git archive`, hacer `git init` y un commit ahí (las suites piden un checkout), aislar `GIT_CONFIG_GLOBAL` y `GIT_CONFIG_SYSTEM` en archivos del scratch, y correr el prototipo con 4, 6 y 8 hilos, una corrida por vez y con el vigía. Las 33 suites medianas (639 s en el CI, entre ellas casi todas las de la sección 3.6) son una prueba corta de unos 4 minutos que ya dice el estiramiento y si aparece alguna roja por el reloj.

## 4. Las opciones

### O1. Un corredor paralelo en `tools/`

- **Qué cambia:** `tools/suites.py` toma la lista de `git ls-files`, igual que hoy, y corre las suites con N procesos a la vez, las de Python y las de TypeScript en la misma cola. Empieza por las más largas, con las duraciones de la corrida anterior guardadas dentro de `.git` (nunca en el árbol). Cada suite escribe su stdout y su stderr a archivos; al terminar en rojo, el corredor imprime su stderr y la misma línea de hoy. Corre todas, sin cortar en la primera roja, y cierra con un resumen en el orden de `git ls-files`. Tiene un plazo por suite (hoy no hay ninguno), y al vencer mata el árbol de procesos.
- **Tiempo:** el piso, con los tiempos del CI y el orden «la más larga primero», es 7.0 minutos con 4 hilos, 4.7 con 6 y 4.4 con 8, donde ya manda `guard_comandos` sola. Aquí, con la carga del loop, unos 12 minutos con 6 hilos, entre 10 y 15 (estimado, sección 3.7).
- **Riesgo para lo que protege:** ninguno si conserva el contrato: corre las mismas suites sobre lo mismo. Gana dos cosas: lista todas las rojas de una vez y frena una suite colgada.
- **Inestabilidad bajo carga:** el riesgo principal. Son las pruebas de la sección 3.6, y la carga que el corredor suma a la que ya trae el loop (sección 3.3).
- **Esfuerzo:** chico. Unas 150 líneas, sus pruebas y la línea del hook.
- **Lo propio de Windows:** matar el árbol con `taskkill /T /F` (un `subprocess.run(timeout=)` mata solo al hijo directo), salidas a archivo y no a pipe (un nieto que hereda el pipe deja colgado `communicate`), `CREATE_NEW_PROCESS_GROUP`, y stdout en UTF-8 como hacen las suites. Lanzar con `sys.executable` se ahorra el alias de la sección 3.4.
- **Contrato con otros:** las dos líneas `suite en rojo: …`, el exit 1 y el mensaje de `node` quedan iguales, así que `corredores.test.ts` sigue valiendo, pero tiene que copiar también el corredor al repo de prueba. Cambian `CONTRIBUTING.md:18` (el tiempo y la nota de carga) y `Doc/diseno.md:318` («de a uno»). El CI no cambia: puede seguir en serie como control. El auditor ve lo mismo que hoy, más el resumen.

### O2. La concurrencia propia de `node --test`

- **Qué cambia:** `node --test a.test.ts b.test.ts c.test.ts` en una sola llamada. Node corre cada archivo en su proceso, con `os.availableParallelism() - 1` a la vez por defecto; adentro de un archivo, las pruebas van de a una aunque se pase `--test-concurrency` (documentación de Node 24, «Test runner execution model»).
- **Tiempo:** como mucho los 8 s de `corredores` y `nucleo` en el CI; `pi.test.ts` sigue mandando con 48 s.
- **Riesgo:** ninguno, pero tampoco ahorro. Para paralelizar `pi.test.ts` adentro haría falta la opción `concurrency` en sus `test()`, y esas pruebas lanzan hooks de Python: es justo la inestabilidad que R38 acaba de arreglar.
- **Veredicto:** dentro de O1 sale gratis, porque las TS entran a la misma cola. Sola no vale la pena.

### O3. Solo las suites afectadas en el pre-commit, todas en el CI

- **Qué cambia:** un grafo de lo stageado a las suites que lo importan o lo leen; el resto queda para el CI.
- **Lo que dicen los datos:**
  - 51 de los 65 scripts de `plugin/scripts/` importan `odd_ws`, y 42 de las 77 suites leen texto del repo (`Doc/`, `skills/`, `plantillas/`, `hooks.json`, `plugin.json`), algo que un grafo de imports no ve.
  - De los 163 commits con código o plantillas desde el 2026-11-20, 42 tocaron `odd_ws/` (lo que importa casi todo) y 101 tocaron `plantillas/`, `skills/` o `hooks/` (lo que leen 42 suites): 114 (70%) tocaron al menos una de las dos.
  - De los 129 commits que cambiaron una suite, 52 cambiaron una cuyo módulo no se tocó. Ejemplos: `a167c5d` (los hosts y `porque.py` movieron `doctor`, `bootstrap_agentes` y `plantilla_writer`), `cf2f01f` (`writer-generico.md` movió las mismas tres) y `8301718` (`verificar_capa.py` movió `pi.test.ts`). Es una cota de arriba, porque una suite también cambia por su cuenta, pero muestra que el acople entre módulos es la regla.
  - Las 6 corridas rojas del CI en las últimas 100 fueron de macOS y de Ubuntu (diferencias de plataforma). Ninguna de Windows: hoy el gate local atrapa todo lo de Windows antes de que salga.
- **Tiempo:** muy variable. Un commit en `odd_ws/` o en una plantilla elige casi todo; uno en un script suelto, poco.
- **Riesgo:** alto. El selector es un instrumento nuevo cuyo negativo («ninguna suite afectada») no es evidencia hasta probar que sabe decir que sí (principio 4, `Doc/diseno.md:16`). Lo que se escape aparece en el CI de Windows, 25 a 28 minutos después del push y con más commits encima. Y como el hook corre sobre el working tree (sección 2), elegir por lo stageado deja afuera lo que se cambió sin stagear.
- **Esfuerzo:** mediano a grande, y hay que mantener a mano el mapa de lo que se lee como texto.
- **Una variante chica, O3b:** saltar las suites cuando todo lo stageado está bajo `odd/`. Ninguna suite lee el `odd/` del repo (las menciones que hay son de rutas temporales o de texto), y fueron 22 de los 202 commits desde el 2026-11-20 (11%). El barrido y los marcadores corren igual. Necesita su control positivo: una prueba que falle si una suite empieza a nombrar `odd/` del repo. Ahorro: el gate entero en esos commits; riesgo bajo.

### O4. Acelerar o partir las suites lentas

- **Qué cambia:** primero un perfil por prueba de las cuatro primeras, y después lo que diga. Los candidatos que se ven en el código:
  - `guard_comandos.tests.py`: `Mundo` (`:538-570`) crea tres repos con `git init`, un commit y uno o dos worktrees en cada uno de sus 33 usos, y varias pruebas corren el guard como proceso (`guard_como_proceso`, `:760`). Un mundo de plantilla armado una vez y copiado por prueba es lo que ya hace `triaje.tests.py:138-151`.
  - `recibo.tests.py` y `tools/entrega.tests.py`: de punta a punta con hooks reales; ahí se puede compartir un repo base entre las pruebas que solo leen.
  - Partir una suite en dos procesos: una variable `ODD_WS_PARTE=i/n` en el `main()` de las dos o tres más largas, que ya recorren `globals()` (`guard_comandos.tests.py`, `main()` al final del archivo).
- **Tiempo:** con 6 hilos, partir solo no cambia nada: el piso es el total entre 6 (282 s en el CI) y `guard_comandos` dura 264. Partir sirve recién con 8 hilos o más, y hay que partir las dos primeras para que el piso baje de 220 s. Acelerar sí baja el total y frena la pendiente de la sección 3.2; cuánto, lo dice el perfil. Con la carga del loop, `guard_comandos` sola tardó 8.4 minutos (sección 3.3): acelerarla es lo que deja margen debajo de los 15.
- **Riesgo:** medio. Una plantilla compartida mal copiada hace que una prueba vea el estado de otra, y cambiar fixtures de 4000 líneas puede tapar lo que la prueba miraba.
- **Esfuerzo:** mediano por suite, y al final del camino.

### O5. La máquina

- **El alias de `python3`:** unos 17 s por commit (sección 3.4). Con O1 desaparece para las suites; para el resto, el arreglo del doctor (apagar el alias o poner `%LOCALAPPDATA%\Python\bin` antes de WindowsApps) es del autor, no del repo.
- **Un cupo de máquina:** la carga del loop duplicó el gate, y O1 con 6 hilos suma más. Dos pre-commits a la vez con 6 hilos cada uno son 12 procesos pesados en 8 núcleos. Un cupo con candados de archivo en la carpeta temporal (`msvcrt.locking` en Windows, `fcntl.flock` en POSIX, biblioteca estándar) limita el total de la máquina: cada suite toma un lugar libre antes de arrancar, y el sistema lo suelta si el proceso muere. No ve la carga que no es del corredor, como una auditoría en WSL.
- **Defender y Dev Drive:** las pruebas crean miles de archivos chicos en `%TEMP%`, y Windows 11 ofrece Dev Drive con el antivirus en modo de rendimiento. No lo medí; es una decisión de la máquina, no del repo.

### Resumen

| Opción | Tiempo aquí, con la carga del loop | Riesgo para lo que protege | Inestabilidad | Esfuerzo | Cambia el contrato |
|---|---|---|---|---|---|
| Hoy | 56 a 57 min (medido) | | la de R38, ya arreglada | | |
| O1 con 6 hilos | unos 12 min, entre 10 y 15 (estimado) | ninguno; gana todas las rojas y el plazo | media, hasta endurecer la sección 3.6 | chico | no; `corredores.test.ts` copia un archivo más |
| O2 sola | − 8 s | ninguno | ninguna | muy chico | no |
| O3 | variable; casi nada en el 70% de los commits con código | alto | ninguna | mediano a grande | sí: el gate deja de ser completo |
| O3b | 0 min en el 11% de los commits | bajo, con control positivo | ninguna | chico | poco |
| O4 | lo que diga el perfil; frena la pendiente | medio | ninguna | mediano por suite | no |
| O5 cupo | evita el doble de la carga cruzada | ninguno | la baja | chico, dentro de O1 | no |

## 5. Recomendación

1. **Endurecer primero la sección 3.6** con el patrón de R38: `PLAZO_HOLGADO` donde la prueba no mide el plazo, y `tope_con_carga` donde sí lo mide. Es lo único que el corredor necesita antes de prenderse.
2. **O1 con 6 hilos por defecto** (`min(6, núcleos lógicos / 2)`), con `ODD_WS_HILOS` para cambiarlo y `ODD_WS_HILOS=1` como salida de emergencia, que es el gate de hoy. Seis y no ocho, porque con 8 el piso ya no baja (lo fija `guard_comandos`) y la carga sí sube.
3. **El cupo de máquina dentro de O1,** con 8 lugares para toda la máquina, porque el loop corre commits en varios worktrees y las demás sesiones corren suites sueltas.
4. **El CI queda en serie,** como control: una suite que falla solo en el paralelo local y pasa en serie en el CI es inestabilidad del reloj, no un defecto.
5. **O3b si los commits de `odd/` siguen siendo uno de cada diez.** Es aparte y chico.
6. **No hacer O3.** El ahorro es incierto y el riesgo, alto: el acople entre módulos es la regla en este repo.
7. **O4 después,** guiado por las duraciones que el corredor deja en `.git`: es la única opción que frena la pendiente.

**Minutos esperados:**

| Situación | Hoy | Con 1 a 3 |
|---|---|---|
| Con la carga del loop | 56 a 57 min (medido) | unos 12 min, entre 10 y 15 (estimado) |
| Con la máquina sola | sin medir; el CI de Windows tarda 26 a 28 | 5 a 8 min (estimado sobre el CI) |
| El CI de Windows, si algún día usa el corredor con 4 vCPU | 26 a 28 min (medido) | 7 a 10 min (estimado) |

La meta de 15 minutos se cumple con margen chico bajo la carga del loop, y ese margen se lo come la pendiente en unas semanas. Por eso el paso 7 no es opcional a mediano plazo.

**Lo que necesita tu decisión:**

1. ¿Corre todas las suites y lista todas las rojas, o corta en la primera como hoy? Propuesta: todas; con N hilos el tiempo extra es poco, y te ahorra un gate entero por cada roja que hoy aparece de a una.
2. ¿6 hilos por defecto y un cupo de 8 para la máquina? Propuesta: sí, y que las corridas sueltas de los agentes también pasen por el corredor (`python3 tools/suites.py <suite>`) para que tomen su lugar del cupo.
3. ¿O3b, saltar las suites en un commit que solo toca `odd/`? Propuesta: sí, con su control positivo.
4. ¿El CI pasa al corredor? Propuesta: no por ahora; en serie es el control de la inestabilidad.

## 6. Esbozo de implementación

### Archivos

| Archivo | Cambio |
|---|---|
| `tools/suites.py` (nuevo) | El corredor. Lee `git ls-files -z -- '*.tests.py' '*.test.ts'`. Si hay `.test.ts` y `node` no corre TypeScript, imprime el mensaje de hoy en stderr y sale con 1 antes de correr nada. Ordena por duración anterior (las nuevas primero). Lanza con `sys.executable` o `node --test`, cwd en la raíz y el entorno heredado, salidas a archivos temporales y `stdin` cerrado. Plazo por suite, 1800 s por defecto. Imprime cada roja al terminar y un resumen al final. Escribe las duraciones en `git rev-parse --git-path odd-ws/suites.json`. Exit 1 si hay alguna roja o vencida |
| `tools/suites.tests.py` (nuevo) | Las pruebas de abajo |
| `.githooks/pre-commit` | Las líneas 6-18 pasan a `"$python" tools/suites.py \|\| exit 1` |
| `plugin/shim/corredores.test.ts` | El repo de prueba copia también `tools/suites.py` |
| Las suites de la sección 3.6 | Topes que aguantan la carga |
| `CONTRIBUTING.md:18` y la sección «Las pruebas» | El tiempo nuevo, `ODD_WS_HILOS`, y que la nota de carga ahora la cubre el cupo |
| `Doc/diseno.md:318` | «de a uno» pasa a «en paralelo, con el mismo mensaje» |

### Pruebas que fijan el corredor

Todas con suites falsas en un repo temporal, sin topes de reloj:

1. Todas en verde: exit 0, y nada en stdout contiene `suite en rojo`.
2. Una de Python en rojo: exit 1, la línea exacta, y las demás corren igual (una verde posterior deja su marca).
3. Una de TypeScript en rojo: su línea exacta, con «correla a mano con node --test».
4. El stderr de una roja aparece, el de una verde no, y el stdout de ninguna.
5. Una colgada que lanza un nieto: vence, sale su línea, y el PID del nieto (que escribe en un archivo) ya no existe.
6. La concurrencia sin reloj: la suite A espera un archivo que crea B, con su propio límite. Con `--hilos 2` las dos quedan en verde; con `--hilos 1`, A queda en rojo. Prueba que hay paralelo y que 1 es serie.
7. El resumen sale en el orden de `git ls-files`, aunque terminen en otro orden.
8. Sin `node` y con suites TS: el mensaje, exit 1 y ninguna suite corrida.
9. Las duraciones van a `.git`: `git status --porcelain` queda vacío.
10. El cupo: dos corredores a la vez con cupo 2; cada suite falsa anota cuántas hay vivas al arrancar, y el máximo nunca pasa de 2.

`tools/temporales_de_las_pruebas.tests.py` va a revisar estas pruebas también: borrar con `_borrar` y `onexc`, como las demás.

### Plan de entrega

1. **Commit A:** endurecer la sección 3.6. Prueba de estrés antes de seguir: 3 corridas del corredor del prototipo con 8 hilos, todas en verde.
2. **Commit B:** `tools/suites.py` y sus pruebas, sin tocar el hook. Medir 3 commits con 4 y 6 hilos y uno con otro pre-commit corriendo a la vez.
3. **Commit C:** el hook llama al corredor, `corredores.test.ts` lo copia, y los docs. `ODD_WS_HILOS=1` queda documentado como salida de emergencia.
4. **Una semana después,** con las duraciones de `.git` en la mano: decidir O4, y si el CI pasa al corredor (ahí bajaría de unos 28 a entre 7 y 10 minutos en Windows, con 4 vCPU).

## 7. Cómo medir que funcionó

- **El tiempo:** el resumen del corredor da el total de cada commit. Meta: 15 minutos o menos en 9 de cada 10 commits del loop, y 8 o menos con la máquina sola.
- **La inestabilidad:** cada roja que pasa al volver a correr sin cambios se anota con su prueba. Meta: cero en los primeros 10 commits. Si aparece una, se arregla la prueba con el patrón de R38; bajar los hilos es la salida de emergencia, no el arreglo.
- **El control:** el CI sigue en serie. Una suite roja solo en local y verde en los tres sistemas del CI es del reloj.
- **La pendiente:** las duraciones de `.git` dan, versión a versión, cuánto suma cada suite. Con 6 hilos, el paralelo da cerca de un quinto del serie (12 de 57 minutos, estimado): cuando la suma de las duraciones pase de unos 70 minutos aquí, el gate vuelve a los 15, y toca O4.

## 8. Riesgos

- **La carga.** Es el riesgo principal: la sección 3.6 en el corredor, y la carga cruzada de varios worktrees. El cupo limita la del corredor; la de una auditoría en WSL o una suite suelta de otra sesión, no.
- **Un error del corredor que esconda una roja,** por ejemplo leer mal un código de salida. Lo cubren sus pruebas y `corredores.test.ts`, que corre el hook de verdad.
- **El plazo por suite.** Uno corto vuelve roja una suite lenta bajo carga; por eso 1800 s, que solo atrapa lo colgado.
- **El stderr de una roja llega al final de esa suite,** no en vivo como hoy. Con el resumen, se lee mejor que hoy, pero llega después.
- **La memoria.** Seis suites con sus git son poco para 32 GB, pero al medir quedaban 3.9 GB libres. No lo medí.
- **La pendiente se come el ahorro.** Al ritmo de la sección 3.2, en unas cuatro semanas el serie del CI ronda los 52 minutos, y el paralelo con 6 hilos aquí, con la carga del loop, pasaría de 15 (unos 22). O1 compra tiempo; O4 es lo que lo sostiene.

## 9. Lo que no se verificó

- **La aceleración real del corredor en esta máquina.** No hubo un hueco sin pre-commit (sección 3.7). Los minutos de O1 son una estimación sobre el CI, el factor de carga medido y un estiramiento supuesto de 1.1 a 1.5.
- **Que las 77 suites pasen en paralelo.** La independencia sale del análisis estático; no corrí las 77 juntas ni una vez. Las pruebas de reloj de la sección 3.6 salen de buscar asserts y plazos cortos; una que use el plazo por defecto sin nombrarlo puede faltar.
- **El tiempo del gate con la máquina sola.** Toda la mañana hubo carga del loop; el factor 2.03 es el de esa carga.
- **El tiempo local de 27 suites chicas** (112 s en el CI): corrieron antes de que empezara a observar.
- **El perfil por prueba de las suites lentas.** Los candidatos de O4 salen de leer los fixtures, no de medirlos.
- **Defender, Dev Drive y la memoria** con 6 suites a la vez.
- **El corredor en Linux y macOS.** El prototipo solo corrió en Windows; la rama POSIX (`start_new_session` y `killpg`) no se ejecutó.
- **Cuánto tarda el barrido y los marcadores** dentro del hook. Corren antes de las suites y no los separé: el CI no los corre, y la observación empezó después.

## Cómo se midió

- **Duración por suite en el CI:** `gh run view --job <id> --log` de los jobs de Windows de las corridas de `cf2f01f`, `7a5db82` y `d6eca57` (las tres en verde, del 2026-12-06 y 2026-12-07), y de Ubuntu y macOS de la de `d6eca57`. La duración de una suite es la diferencia entre la hora de su línea `ok    <suite>` y la de la anterior; la primera, contra el último `##[endgroup]` antes de ella. La suma da el tiempo del paso «Todas las suites» con menos de 5 s de diferencia.
- **La tendencia:** la duración del job de Windows en una de cada ocho de las 171 corridas verdes entre las últimas 200, y las pruebas contadas con `git grep` (`def test_` y `test(`) en las etiquetas publicadas.
- **Las rojas del CI:** las 6 corridas rojas de las últimas 100 de `pruebas.yml`, con `gh run view --log-failed`.
- **El pre-commit local:** los dos `sh .githooks/pre-commit` cuyo padre era `git commit`, de 08:43:43 a 09:39 y de 09:40:08 a 10:37. Una consulta `Get-CimInstance Win32_Process` cada 2 s anotó el arranque y el último momento visto de cada proceso con `.tests.py` o `.test.ts` en la línea de comandos, con su cadena de padres. La duración de una suite del hook es la diferencia entre su arranque y el de la siguiente. Las ajenas se separan por la cadena de padres.
- **El arranque de procesos:** 15 lanzamientos de cada comando con `subprocess.run` y `time.perf_counter`, con la máquina entre 60% y 80% de CPU.
- **La independencia de las suites:** búsquedas con `grep` sobre las 77 suites de `b45e8e3`, por cada fila de la tabla de la sección 3.5, y lectura de cada coincidencia.
- **El acople entre módulos:** `git log --since=2026-11-20 --name-only` sobre 202 commits sin merges, clasificando los archivos por ruta.
- **Los pisos del paralelo:** el orden «la más larga primero» (LPT) simulado sobre las duraciones del CI de Windows de `d6eca57`.
- **El prototipo y sus pruebas** corrieron en un scratch hecho con `git archive HEAD`, con `GIT_CONFIG_GLOBAL` y `GIT_CONFIG_SYSTEM` apuntando a archivos del scratch.
