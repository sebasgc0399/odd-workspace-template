# I111 a I123: medir antes de construir la línea base

> Borrador de estudio para que el autor decida. No trae cambios de código. Base: odd-ws 0.26.0 (`b01b9ea`).
> Las ideas están en `odd/roadmap.md` (I111 a I123), y las cinco primeras en R29.

## 1. De dónde sale

Una revisión externa del proyecto, en seis rondas el 2026-12-01, con el README, el CHANGELOG y `Doc/diseno.md`.
Cada afirmación se verificó contra `b01b9ea`. Lo que no se sostuvo está en §7.

Lo que la revisión vio como lo más fuerte del proyecto es la calibración: el sembrado es el control positivo,
el corpus el negativo, y una regla solo bloquea si pasa los dos. Lo que vio como el riesgo es que el proyecto
crezca puliendo bordes en vez de medir si cumple su promesa.

## 2. El problema

- **La calibración castiga el legado.** Una regla bloquea solo si atrapa su sembrado, da cero aciertos en el
  corpus y su módulo no cambió (`0.12.0`). `--calibrar` pasa todos los archivos como nuevos. Si el defecto
  aparece en código viejo que no se puede tocar, como el de un repo del equipo, la regla nunca bloquea.
- **No se sabe cuánto pesa eso.** En la instancia de la que nació odd-ws, 23 de 261 filas de la matriz son
  `chequeo` y 147 son `skill`, contexto inyectado. Pero esa instancia nunca corrió la calibración, así que el
  legado no pudo frenar ahí ninguna regla: solo se puede estimar. Por eso primero el diagnóstico (§3), y la
  línea base (§4) solo si el diagnóstico la pide.

## 3. El diagnóstico (I115)

Treinta filas `skill` al azar de esa instancia, cada una con su categoría, las mismas de I114:

| Categoría | Qué quiere decir |
|---|---|
| (a) | No es determinista por naturaleza. |
| (b) | Lo sería, pero escribirla sin AST es caro. |
| (c) | Lo sería, pero el legado no la deja calibrar. |
| (d) | Podría ser chequeo y queda pendiente. |
| (e) | Es conocimiento para escribir, no para frenar: un molde, un catálogo. |

- **(c) se decide con un número.** Para cada fila determinista, cuántos archivos del legado cumplen y cuántos
  no. Así, (c) es «determinista y con aciertos en el legado», y no una opinión.
- **El instrumento también puede mentir.** Un «0 no cumplen» cuenta solo si el mismo comando encontró antes un
  caso conocido que no cumple. Un SQL guardado en UTF-16LE da cero en `git grep` sin avisar.
- **Sin número, la fila queda «sin medir»** y no cuenta en ningún lado. Si la mayoría queda así, el diagnóstico
  dice «no concluyente» y la línea base sigue esperando.
- **Treinta filas** alcanzan para ver una categoría dominante, no para separar dos parejas: el margen es de unos
  18 puntos al 95 %.

Qué decide:

| Si domina | Sigue |
|---|---|
| (c) | La línea base (I116) con la regla aislada (I117). |
| (b) | ast-grep (I121) sube. |
| (a) o (e) | El 9 % está cerca de su techo, y lo que cambia es cómo lo cuenta la presentación (I120). |

## 4. La línea base (I116), si el diagnóstico la pide

Los aciertos que ya existen se confirman y la regla bloquea solo lo nuevo.

- **La clave es (regla, ruta, fragmento normalizado), con un conteo.**
  - El fragmento, no la línea: el hook ya descarta un hallazgo cuyo fragmento estaba en una línea quitada del
    mismo hunk, y lo cuenta (`verificar_capa.py:276`). La línea base es ese mismo cupo, llevado del hunk al
    archivo. Con la línea entera, renombrar una columna obligaría al agente a arreglar un error que no le tocaba.
  - Se normalizan los espacios y los fines de línea; las mayúsculas, solo si la regla lo pide.
  - Un conteo, no un conjunto: si un archivo tiene tres apariciones aceptadas, una cuarta igual es nueva. Así
    funcionan las supresiones masivas de ESLint (`eslint-suppressions.json`, un conteo por archivo y por regla).
  - La ruta en la clave, y los renombres resueltos con `git diff -M` desde el commit del corpus.
    `git status --porcelain=v2` trae la ruta original solo si el renombre está en el índice; un archivo movido
    sin `git mv` ya cuenta hoy entero como nuevo, así que eso no lo trae la línea base.
- **Solo baja.** Una entrada que deja de aparecer se borra al recalibrar y no vuelve sin confirmarse otra vez.
  El doctor muestra la deuda por regla.
- **Se confirma por grupo,** por fragmento distinto, no uno por uno. Un conteo alto es señal de que la regla es
  demasiado amplia: antes de aceptar el legado, se propone acotarla.

### Las reglas de ausencia

Un defecto de ausencia («esta consulta no filtra por activo») no vive en ninguna línea: el fragmento es la
consulta entera y cambia con cualquier edición. Y forzar la corrección es peor que salirse del alcance: agregar
el filtro a una vista vieja cambia lo que devuelve y puede romper a sus consumidores.

- **Un `ancla` opcional en el hallazgo:** la identidad del defecto, no su ubicación. Para el filtro que falta,
  el objeto que contiene la consulta y la tabla que no se filtra. La regla ya lo calculó para saber que falta.
  Sin ancla, vale el fragmento, y las reglas de presencia quedan como hoy.
- **`compara="hallazgos"` en `REGLAS`:** la regla corre sobre la base y sobre el texto actual, y es nuevo lo que
  aparece por (regla, ancla) más veces que en la base. Es una sola comparación con tres bases:
  - en el hook, HEAD, que es lo que hace hoy `armar_ctx` (`verificar_capa.py:225`). Con el texto previo a cada
    edición, un defecto sin commitear se volvería legado en la edición siguiente, y en el PostToolUse ese texto
    ya no está en el disco;
  - al terminar el turno, la foto;
  - en la calibración, el commit calibrado.
- **El costo** es correr la regla dos veces por edición; por eso es opcional por regla. Con ScriptDom,
  `precalcular` analiza la base y el texto nuevo en una sola invocación.
- **La estabilidad se prueba, no se asume.** El sembrado trae variantes: una edición que no toca el defecto da
  la misma ancla, y la versión corregida no da ningún hallazgo.
- **No un normalizador por regla.** Es un ancla implícita, y falla hacia el lado peligroso: uno demasiado
  agresivo acepta defectos nuevos como conocidos, y nadie se entera. El ancla es un texto que se muestra al
  confirmar y se lee en `calibracion.json`.
- **La granularidad:** el ancla responde «qué habría que cambiar para arreglarlo». Un ancla muy gruesa esconde
  un intercambio (se arregla una consulta y aparece otra igual en el mismo objeto); una muy fina vuelve a ser
  inestable.

## 5. La regla aislada (I117)

- **Hoy:** el módulo de una capa es `REGLAS` con un solo `verificar(ctx)` (`plugin/plantillas/reglas/verificar.py`),
  la huella es la del módulo, y el motor aísla el módulo entero: una regla que revienta calla a sus hermanas
  (`verificar_capa.py:393-398`).
- **Propuesta:** cada regla con su función. Su huella es la de su función más la del código común: editar una
  regla descalibra solo esa, y editar lo común las descalibra a todas, como hoy.
- **La forma vieja sigue valiendo,** porque los paquetes usan el mismo contrato.
- **La migración no repite el corte de la `0.12.0`:** si la huella guardada del módulo coincide con la actual,
  la calibración se reparte por regla sin recalibrar.
- **Va con I116,** porque las dos cambian `calibracion.json`, que ya existe en cada instancia.

## 6. Los ayudantes (I112, I121)

- **Un defecto de hoy (I112).** Fuera de Windows, sin `-Dll`, ScriptDom sale con `sin_dll`, y
  `tsql.analizar` devuelve `sin_helper` (`Doc/diseno.md:1592`). Fuera de `tsql.py`, nada en el plugin le dice
  a una regla qué hacer con ese motivo. Si la regla no avisa, devuelve `[]` y calla: una regla calibrada en
  Windows no dice nada en una Mac.
- **Cada regla declara su ayudante** (`requiere=("scriptdom",)` en `REGLAS`), la calibración lo guarda, y el
  doctor da NO APLICA si ninguna regla lo usa y FALTA si alguna lo usa y falta.
- **ast-grep (I121), con el mismo contrato.** Sus pruebas de reglas son YAML con casos `valid` e `invalid`, que
  encajan con el corpus y el sembrado. Opcional para el plugin, que sigue pidiendo solo `python3`, y
  obligatorio para la instancia que tenga una regla que lo use: si no, a una persona la regla le bloquea y a
  otra le avisa. Su versión va en `calibracion.json`, porque la semántica de un patrón puede cambiar entre
  versiones. Se instala con `pip install ast-grep-cli`, y su binding (`ast_grep_py`) evitaría lanzar un
  proceso en cada edición. Primero un estudio.

## 7. Lo que la revisión dijo y no se sostuvo

- «Retirar una regla no existe»: existe desde la `0.24.0` (`descarte` con `reemplazada por <ID>`).
- «La latencia no se mide»: se mide y se fija con pruebas (`writer_guard.tests.py`, S10 y S13).
- «`git status` trae el renombre»: solo si está en el índice. La revisión lo aceptó.
- «El contador va por sesión» (lo propusimos nosotros): los subagentes comparten el `session_id`, así que va
  por `<sesión>/<agente>`, la clave de los writers y no la de las fotos, que van solo por sesión.
- «En el hook, la base es el texto previo» (también nuestro): es HEAD (§4).

## 8. Lo que decide el autor

- El orden de R29 (I111 a I115), que salió de la revisión. Lo aprobó el 2026-12-03, con R30 a R32 detrás.
- Si se construyen I116 e I117, que depende del diagnóstico (§9).
- El nombre del repo y un README en inglés (I123).

## 9. El resultado del diagnóstico (2026-12-03)

Treinta filas `skill` de la instancia, con la semilla `20261203`: las filas ordenadas por `id` y `random.Random(20261203).sample(filas, 30)`. Se midieron contra el commit vigente de los tres repos de la instancia, solo con lecturas de git. El detalle fila por fila, con cada comando, queda en la instancia.

| Categoría | Filas | % | IC 95 % (Wilson) |
|---|---|---|---|
| (a) | 11 | 37 | 22 a 55 |
| (b) | 2 | 7 | 2 a 21 |
| (c) | 8 | 27 | 14 a 44 |
| (d) | 2 | 7 | 2 a 21 |
| (e) | 7 | 23 | 12 a 41 |
| sin medir | 0 | | |

- **Domina (a) más (e):** 18 de 30, el 60 % (de 42 a 75 %). Por la tabla de §3, lo que cambia es cómo lo cuenta la presentación (I120).
- **Pero (c) no es marginal.** De las 10 filas deterministas, 8 tienen casos que no cumplen en el legado: convertir una fila `skill` en `chequeo` casi siempre va a pedir la línea base. Dos de esas 8 son reglas de posición en el diff, como «lo nuevo va al final»: sus casos están en la historia de altas y no en el código de hoy, así que `--calibrar`, que pasa todo como nuevo, las dejaría sin aciertos en vez de frenarlas. Sin ellas, (c) baja a 6, el 20 %.
- **El margen:** con treinta filas, unos 18 puntos al 95 %. (a) sola y (c) no se separan.
- **Los controles positivos:** los 10 pasaron. Dos primeros intentos fallaron y se corrigieron antes de contar. Un `git grep` sin `-i` no veía un identificador de T-SQL escrito con otras mayúsculas. Y un incidente de origen que nunca se commiteó se reemplazó por una mutación en memoria de un hermano real que cumple. Un regex demasiado ancho daba 19 falsos positivos, y se acotó antes de contar.
- **Ejemplos, en genérico:**
  - (a): partir un view-model que comparten dos pantallas cuando dejan de depender entre sí, o quitar de una consulta un filtro que el flujo ya garantiza.
  - (b): la forma de cada acción de un controlador HTTP en C#, que pide los límites del método, o el orden de las llamadas sobre un objeto en Java, que pide el tipo del receptor.
  - (c): las comprobaciones de existencia con `EXISTS (SELECT TOP(1) 1 …)` en T-SQL (19 archivos no cumplen), un conjunto fijo de códigos de error (32) y las propiedades de los modelos en camelCase en C# (51).
  - (d): la variable de resultado declarada sin valor inicial en T-SQL (0 de 79), y las vistas declaradas con su tipo concreto en Android (0 de 369).
  - (e): notas para el revisor sobre lo que no debe reportar, un molde para registrar dependencias y cómo renombrar una clave de configuración ya desplegada.

**Lo que sigue lo decide el autor (§8).** Leída al pie de la letra, la tabla de §3 sube I120. El peso de (c) entre las deterministas dice otra cosa: si algún día se gradúan filas `skill` a `chequeo`, la línea base (I116, I117) va a hacer falta. Las dos filas (d) son los candidatos directos a chequeo.
