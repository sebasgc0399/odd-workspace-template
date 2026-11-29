# Estudio: el mapa de arquitectura y el patrón vigente (I78 e I79)

Borrador para que el autor decida. No cambia código. Base: odd-ws 0.22.0 (`c25e53e`); el texto es del 2026-11-28. Va junto con el [estudio de `mold_source`](mold-source.md): I79 es, casi palabra por palabra, la lista `no_molde` de D2.

Cómo leer las citas: las plantillas están en `plugin/plantillas/` y los scripts en `plugin/scripts/`; `bootstrap`, `abrir`, `cerrar` y `revisar` son el `SKILL.md` de cada skill en `plugin/skills/`; `prompt` es `plugin/skills/revisar/references/prompt.md`; `diseno` es `Doc/diseno.md`; `roadmap` es `odd/roadmap.md`. Lo medido en el proyecto de origen está fuera de este repo y va sin nombres.

## 1. La pregunta

Las dos ideas, tal cual en el roadmap (`roadmap:129-130`):

> **I78** (2026-11-22). Fuente: La conversación con Maik en el Discord (2026-11-20, cuatro audios y el hilo).
> **Qué:** **Onboarding, calidad.** Un paso guiado para extraer el mapa de arquitectura de un repo que ya existe y dejarlo en la skill de capa: sus capas internas (por ejemplo, las de MVVM), los conectores y las convenciones.
> **Qué se recicla:** La práctica de Maik: en un proyecto ajeno, lo primero es extraer la arquitectura y dársela al agente como skill; con ese mapa, el agente hace cambios puntuales, con lo que el sistema ya tiene y sin sobreingeniería. Hoy odd-ws solo sugiere, al cerrar el bootstrap, que el primer ticket siembre las reglas que el repo ya tiene escritas, y no guía a un repo sin docs. A estudiar: ¿una skill o un molde de ticket?, ¿dónde vive el mapa?, y cuánto pesa en el prompt (R11). Ojo con el nombre: en odd-ws una «capa» es una tecnología, y las capas de una arquitectura son otra cosa.

> **I79** (2026-11-22). Fuente: La misma conversación (I78).
> **Qué:** **Calidad.** La skill de capa dice qué patrón está vigente y cuál no se imita.
> **Qué se recicla:** Con `mold_source: repo`, los revisores comparan cada cambio con el código que ya está en el repo. En un repo que mezcla código viejo con helpers o patrones nuevos, el agente copia la convención vieja y el revisor la da por buena, porque coincide con lo que hay. Un bloque de la skill de capa, o filas de la matriz, que nombre el patrón vigente de cada cosa y los que ya no se imitan, evitaría ese retrabajo.

Lo que este estudio responde:

1. Qué tiene hoy una instancia nueva sobre la arquitectura de un repo, qué lee el agente y cuándo, y dónde se queda corto en un repo que mezcla patrones viejos y nuevos.
2. Qué produciría un paso guiado, dónde viviría, quién lo corre y cómo se mantiene honesto.
3. Cómo encaja I79 en la skill de la capa, en los writers y los revisores, en `mold_source` (I21) y en la matriz.
4. Las opciones, con su costo de contexto, su mantenimiento, el riesgo de un mapa viejo y el esfuerzo.
5. Una primera versión mínima y lo que decide el autor.

**El nombre.** Acá «capa» es lo que es en odd-ws: una tecnología, un juego de extensiones con convenciones propias (`bootstrap:72`). Las partes de una arquitectura (la vista, el ViewModel, el caso de uso, el repositorio) son **tipos de pieza**, la palabra que ya usa el revisor de diseño («pieza nueva», `revisor-diseno.md:58-65`). El mapa de I78 es el mapa de las piezas *dentro* de una capa.

## 2. Lo que hay hoy

### 2.1 Lo que trae una instancia nueva

| Artefacto | Qué trae al nacer | Quién lo lee y cuándo |
|---|---|---|
| `capa-<capa>` (`capa.md`) | El bloque `no-negociables` con su texto de relleno (`capa.md:13-17`), `## Convenciones` con tres viñetas de guía (`:19-25`) y `## Moldes`: «un archivo vigente de la capa que sirve de modelo para lo nuevo, con su ruta, y qué se calca de él y qué no» (`:27-30`). El bootstrap lo genera solo con la capa y la fecha (`bootstrap_agentes.py:92-101`), y no lo regenera (`capa.md:10`). | Entero: cada writer y cada revisor de la capa (`writer.md:5-7`, `revisor.md:5-7`; en Codex y Pi lo leen al arrancar, `odd_ws/hosts/codex.py:55-58`). Solo el bloque: la sesión principal, en el primer toque. |
| `criterios` (`criterios.md`) | El Paso 0: el hermano vigente es «un archivo que hoy resuelve algo equivalente», y «lo nuevo calca su forma» (`:17-18`); el consumidor de cada dato (`:19-20`); la evidencia `ruta:línea`, con control positivo para cada negativo (`:31-32`). | Writers, revisores de capa y el revisor de diseño (`revisor-diseno.md:5-6`). |
| La matriz (`.claude/reglas/matriz.csv`, `odd_ws/capas.py:8`) | Vacía, «y es lo normal» (`bootstrap:224`). Seis tipos, entre ellos `CR`, contexto de repos (`matriz.py:19`), y siete destinos (`:20`). | Ningún agente en tiempo de ejecución: `matriz.py --destinos` comprueba que cada ID esté una sola vez en su destino (`matriz.py:226-255`). |
| `mold_source` | `repo` por defecto, con la promesa de que «los revisores comparan cada cambio contra el código que ya está en el repo» (`bootstrap:76`). | Nadie: `molde_de` (`config_loader.py:516`) solo lo llaman los tests (`config_loader.tests.py:168-169`). Sigue como lo dejó el estudio de I21. |
| `--proponer` | Los repos del `.code-workspace`, cada uno con hasta 20 extensiones, de la más usada a la menos (`bootstrap.py:23`, `:721-730`, `:758-792`), y los grupos de un mismo lenguaje, que hoy son solo la familia TS/JS (`bootstrap.py:24`). | El bootstrap, para proponer una capa por tecnología (`bootstrap:52-53`, `:72`). El agente mira solo los manifiestos de la raíz, «sin recorrer el repo entero» (`bootstrap:57`). |
| El cierre del bootstrap | «Si alguno de los repos ya tiene reglas escritas [...] que el primer ticket sea sembrarlas» (`bootstrap:226`), por un ticket, porque la matriz cita la bitácora (`:229`). | El usuario. Un repo sin docs no recibe ninguna guía. |

### 2.2 Qué lee cada agente y cuándo

| Quién | Qué carga | Qué hace con el hermano |
|---|---|---|
| Sesión principal (un ajuste mínimo, `CLAUDE.md:45-47`) | El `CLAUDE.md` raíz, siempre. Al primer `Read` de un archivo de capa, el bloque `no-negociables` (`diseno:50`, `Doc/hooks.md:16-17`); si el bloque es el relleno, nada (`Doc/hooks.md:98`, `odd_ws/capas.py:115-121`). | Anota el hermano en el Paso 0 (`CLAUDE.md:41-44`, `abrir:116`). Nunca ve `## Moldes`. |
| `writer-<capa>` | `criterios` y `capa-<capa>`, enteras (`writer.md:5-7`, `:19-20`). Un agente que precarga la skill no recibe el bloque otra vez (`diseno:99`). | «Abre el molde que nombra la skill de la capa» (`writer.md:45`) y reporta «las divergencias con el molde» (`:56`). |
| `revisor-<capa>` | Las mismas dos (`revisor.md:5-7`). | Aplica la skill a cada archivo, y `criterios` al cambio entero: el hermano de cada pieza nueva (`revisor.md:33-34`). |
| `revisor-diseno` | Solo `criterios` (`revisor-diseno.md:5-6`), más lo que le copia el prompt: las decisiones, las desviaciones conocidas y lo que ya encontraron los chequeos (`prompt:20-27`). | Elige el hermano por búsqueda, entre al menos dos candidatos (`:62-65`); con dos vigentes que discrepan, SUGGESTION sin elegir (`:71-72`); si su idea choca con el hermano, «gana el hermano» (`:73-74`); y «la buena práctica genérica no le gana al hermano» (`:141-142`). |

### 2.3 Dónde se queda corto en un repo con patrones viejos y nuevos

1. **Nada dice cuál de dos hermanos es el vigente.** Un archivo viejo «resuelve algo equivalente» (`criterios.md:17`) igual que uno nuevo. El writer elige con su propia búsqueda, porque `## Moldes` nace vacía (`capa.md:27-30`).
2. **El revisor de diseño defiende lo que hay.** Con «gana el hermano» (`revisor-diseno.md:73-74`) y la buena práctica que no le gana (`:141-142`), si el writer calcó el patrón viejo, la tabla del paso 2 sale «igual» y no hay hallazgo. El sesgo del hermano mal elegido (`:151-152`) solo salta si *toda* la tabla dice «igual».
3. **La discrepancia vuelve en cada revisión.** Con dos vigentes, la SUGGESTION sale sin elegir (`:71-72`), y como la elección no queda escrita en ningún lado, la siguiente revisión la repite.
4. **La perilla que debería decidirlo no la lee nadie** (`config_loader.py:516`, `bootstrap:76`).
5. **La estructura no tiene destino.** `cerrar` gradúa solo a lo que ya existe (`cerrar:18`). Un mapa es «cómo funciona algo del proyecto», que va a un doc de `knowledge.docs` (`cerrar:37`), y ese doc no lo leen ni el writer ni los revisores. La skill de la capa solo recibe filas de la matriz con destino `skill` o `pasiva` (`cerrar:39`, `matriz.py:177-179`), y `## Moldes` no tiene camino de graduación (punto 8 del estudio de I21, `mold-source.md:69`).
6. **El bootstrap ve extensiones, no estructura.** Que un repo tenga cientos de `.kt` no dice qué es un ViewModel ni dónde se registra uno nuevo. Y la siembra solo cubre lo que el repo ya tiene escrito (`bootstrap:226`).

### 2.4 Lo que muestra el proyecto de origen

- **Los hermanos que discrepan son frecuentes.** En la mayoría de los tickets con revisiones guardadas aparecen dos hermanos que discrepan, repetidos en varios reportes. Es el hueco 3, en vivo.
- **Las skills de capa crecen.** Las de ese proyecto, solo con reglas, ya rondan o pasan, una de ellas por mucho, los 17 KiB a partir de los cuales el doctor avisa en una instancia (`doctor.py:116`). La más grande abre con una sección de módulos y paquetes que hace de mapa (dónde va cada tipo de pieza, con conteos de archivos), y sus reglas de molde dicen qué se calca del molde y qué no: el I79 hecho a mano, sin estructura que lo sostenga.
- **El nombre de los archivos ya es un inventario.** En un repo de miles de archivos, unos pocos sufijos de nombre cubren la gran mayoría, y nombran las piezas de MVVM (la vista, el caso de uso, el ViewModel y el repositorio) y los conectores de la inyección de dependencias. Sale de `git ls-files`, como las extensiones de `--proponer`, y no inventa nada. Lo que no dice es cuál variante es la vigente.

## 3. El paso guiado (I78)

### 3.1 Qué produce

Una tabla por capa, con una fila por tipo de pieza:

```markdown
## Moldes

Medido en `<repo>@<hash>` el <fecha>; lo confirmó <quién>.

| Pieza | Dónde vive | Molde vigente | No se imita | Lo nuevo se registra en |
|---|---|---|---|---|
| ViewModel | `app/**/viewmodel/` | `app/perfil/viewmodel/PerfilViewModel.kt` | `BaseViewModelViejo`: usa `BaseViewModel` | `app/di/ViewModelModule.kt` |
```

Cada columna tiene su consumidor, que es la regla de `criterios` para cualquier dato (`criterios.md:19-20`):

- **Pieza:** la clave. La usan el Paso 0 y el paso 2 del revisor de diseño.
- **Dónde vive:** el writer al explorar; el revisor de capa, para ver un archivo fuera de lugar.
- **Molde vigente:** lo que el writer ya busca en la skill (`writer.md:45`).
- **No se imita:** I79 (sección 4).
- **Lo nuevo se registra en:** los conectores dentro de la capa (la inyección, las rutas, un menú). Olvidar el registro es el error típico de una pieza nueva, y es un consumidor que el revisor de diseño rastrea en su paso 3.

Lo que **no** va en la tabla:

- **Los conteos.** Envejecen rápido y ningún agente los usa al trabajar: son la evidencia para que la persona elija, y van en la bitácora del ticket.
- **El relato de la arquitectura.** Si hace falta, va en `references/mapa.md` de la skill, y la tabla dice cuándo leerlo.
- **Los IDs de las reglas.** Un ID aparece una sola vez en su destino (`matriz.py:250-252`); si la tabla repite el ID de una regla de `## Convenciones`, `matriz.py --destinos` falla.
- **Los conectores entre capas** (un endpoint que consume otra capa). Son del revisor de diseño, que los rastrea en el paso 3, y su lugar es un doc de dominio o `criterios`, que sí admite `references/` como destino (`matriz.py:186-190`).

### 3.2 Dónde vive

| Lugar | Cuándo se carga | A favor | En contra |
|---|---|---|---|
| `## Moldes` del `SKILL.md` | Entero, en cada corrida de writer o de revisor de la capa | Ya lo leen, sin tocar ninguna plantilla del plugin (`writer.md:45`, `revisor.md:33`), y vale igual en los tres hosts | Cuenta para los 17 KiB de `carga-entera` (`doctor.py:116`); no puede repetir IDs (`matriz.py:250-252`) |
| `capa-<capa>/references/mapa.md` | A pedido | No cuenta para el tope (`diseno:1576`) | Alguien tiene que decir cuándo leerlo; `matriz.py` no lo mira (`matriz.py:177-179`) |
| Un doc de `knowledge.docs` | Cuando `abrir` lo elige por el índice (`abrir:67-73`) | Es el destino de hoy en `cerrar` (`cerrar:37`), y `conocimiento.py --claims` puede verificar sus afirmaciones contra el código (`diseno:957-960`) | Solo si la instancia declara `knowledge`, que el bootstrap pregunta solo si lo mencionas (`Doc/uso.md:269`); writers y revisores no lo leen |
| Filas `CR` de la matriz, con destino `skill` | Como la skill | Cada fila con su origen, su evidencia y su validación | Una fila, una evidencia y un ID por pieza (`cerrar/references/matriz.md:51`): caro para un mapa, que describe y no prescribe |

**El costo de contexto.** Una tabla de 10 a 15 filas pesa unos 3 KiB, unos 1 000 tokens, por cada corrida de writer o de revisor de la capa. Es poco al lado de un reporte de revisor, de 14 000 a 27 000 caracteres (`prompt:36`), y cero en la sesión principal y en el revisor de diseño. Lo que de verdad cuesta es el tope: la tabla compite con las reglas por los 17 KiB, y en el proyecto de origen las reglas solas ya lo pasan (sección 2.4). Por eso la tabla va corta y el relato, si lo hay, a `references/`.

### 3.3 Quién lo corre

| Quién | Cómo | A favor | En contra |
|---|---|---|---|
| El bootstrap | Un paso más, después de aplicar | Llega el día 1 | Rompe la «una sola parada» (`bootstrap:11`); el mapa necesita leer código y el bootstrap mira solo manifiestos (`bootstrap:57`); en `controles` no hay writers ni revisores que lo lean (`bootstrap_agentes.py:96-99`). Su lugar justo es una viñeta en «Lo que sigue», como la siembra (`bootstrap:226`). |
| Un ticket de mapa | El primero o el segundo, con una receta: un explorador de solo lectura por capa, la evidencia en la bitácora y el sí del usuario | Cero código, el mismo camino que la siembra de I16 (`diseno:1042`); la evidencia queda con su hash; la persona decide dentro del ticket | Cada capa cuesta una exploración, y rehacer el mapa es otro ticket |
| Una skill nueva, `/odd-ws:mapa` | Inventario determinista, exploración, propuesta y sí | Repetible; con `disable-model-invocation` no pesa en el prompt hasta que la invocas (`diseno:358`) | Lo más caro: skill, script, pruebas, docs y los tres hosts; y un ritual más en la lista de I39 (`diseno:62`) |
| `/odd-ws:doctor` | No extrae: diagnostica con un script y avisa (`plugin/skills/doctor/SKILL.md:8-12`) | Es el lugar de la frescura: un AVISO si un molde de la tabla ya no existe en su repo, como proponía I21-C (`mold-source.md:98`) | No sirve para extraer: no lee código con criterio |

### 3.4 Cómo se mantiene honesto

1. **Cada celda con su evidencia.** En la bitácora del ticket, la ruta con su commit (`<repo>:<ruta>@<hash>`), como la siembra (`bootstrap:226-229`). Cada «no hay» con su búsqueda y su control positivo (`criterios.md:31-32`).
2. **El vigente lo elige una persona.** El explorador propone con señales (la fecha del último commit de cada variante, cuántos archivos cambiados en el último año usan cada una, lo que digan los docs del repo), pero no elige. Es la regla del revisor de diseño con dos vigentes (`revisor-diseno.md:71-72`) y es D6: el sistema no se certifica con sus propios resultados (`diseno:1537`).
3. **Nada que no esté en el código.** Un tipo de pieza entra con al menos dos archivos; un molde, si existe; un «no se imita», si hoy tiene usos. Un patrón que el repo todavía no tiene es un molde sintético, que D2 deja para `propio` (`diseno:1530`) y el estudio de I21, para una persona en `cerrar` (`mold-source.md:138`).
4. **El mapa describe; las reglas prescriben.** Lo que bloquea o se reporta con severidad pasa por una fila de la matriz, con origen y evidencia (principio 2, `diseno:12`).
5. **La fecha y el hash, a la vista.** La línea «Medido en `<repo>@<hash>`» dice desde cuándo puede estar viejo. Sin conteos en la skill, lo que envejece son las rutas, y eso se puede chequear (opción F).

## 4. Cómo encaja I79

### 4.1 Una columna, no un bloque aparte

Un patrón que no se imita solo tiene sentido junto a su reemplazo, así que «No se imita» es una columna de la misma tabla, en la fila de su pieza. Admite dos formas:

- **Un archivo:** un hermano que existe y no es molde. Es la lista `no_molde` de D2 (`diseno:1529`).
- **Un patrón:** un helper, una API o una forma que sigue en archivos vigentes por todo lo demás. Es el caso de I79, los «helpers o patrones nuevos» mezclados con los viejos, y va con su reemplazo: «`HttpViejo`: usa `ApiClient`».

**No va en el bloque `no-negociables`.** El bloque es lo que «un cambio nunca puede romper» (`capa.md:14-15`), se inyecta en cada primer toque y su texto de relleno se compara con la plantilla (`odd_ws/capas.py:115-121`, `CHANGELOG.md:686`): por eso cambiar `capa.md` no puede tocar el bloque. Un «no se imita» que de verdad no puede volver sube al bloque como fila `pasiva`, uno por uno.

### 4.2 Cómo lo usan los writers y los revisores

| Quién | Hoy | Con la columna | ¿Toca una plantilla del plugin? |
|---|---|---|---|
| `writer-<capa>` | Abre el molde de la skill (`writer.md:45`) | Abre el de su pieza y evita lo listado; calcar algo listado es una divergencia que reporta (`:56`) | No: ya precarga la skill |
| `revisor-<capa>` | Aplica la skill (`revisor.md:33`) | Usar algo listado en una línea nueva es hallazgo, con la severidad de su fila si la tiene | No |
| `revisor-diseno` | «Gana el hermano» (`revisor-diseno.md:73-74`) | Un hermano listado vale como contrato, no como forma; con dos vigentes, vale el de la tabla y la SUGGESTION no sale | Sí, o el prompt: no precarga ninguna skill de capa (`:5-6`) |
| Sesión principal | Solo el bloque | Igual: lo atrapa la revisión | No |

**Las dos mitades de I79 tienen dueños distintos.** El revisor de diseño deja las convenciones de capa al revisor de esa capa (`revisor-diseno.md:153-154`). La mitad «patrón» (el helper viejo contra el nuevo) es del revisor de capa, que ya lee la skill: funciona con solo escribir la columna. La mitad «archivo» (cuál es el molde de una pieza) es del revisor de diseño, y necesita un canal.

**El canal del revisor de diseño** puede ser la plantilla o el prompt:

- **La plantilla.** Cambiar `revisor-diseno.md` sube su versión (`odd-ws-plantilla: 1`, `revisor-diseno.md:7`), y cada instancia la ve atrasada hasta regenerarla, como el cambio del writer que espera en `roadmap:44`.
- **El prompt.** Un script de solo lectura copia la tabla de cada capa tocada, como `desviaciones.py` copia las desviaciones (`prompt:23-24`, `:38-44`). Es la razón por la que el ID de la regla va en el prompt: «un cambio de plantilla no llega a los revisores ya generados» (`prompt:46`). La línea tiene que nombrar la regla que matiza («gana el hermano»), como las decisiones nombran el CRITICAL que las contradice (`prompt:20-21`). Todo el texto va en `references/prompt.md`: al núcleo de `revisar` le quedan 3 bytes (17 405 de 17 408, `recibo.tests.py:1701`, `:1748-1750`).

Propuesta: el prompt.

### 4.3 Con `mold_source` (I21)

La tabla son las dos listas de D2 escritas como contenido, que es la opción C del estudio de I21 (`mold-source.md:96-101`):

- con `repo`, todo hermano es molde salvo lo de «No se imita» (`diseno:1529`);
- con `propio`, solo lo de «Molde vigente» es molde, y el resto es contrato (`diseno:1530`).

Una sola tabla sirve para los dos valores: la perilla cambia solo lo que vale un hermano **que no está** en la tabla. Dicho de otra forma: I79 es I21-C con `repo`; I78 llena la tabla en un repo que ya existe; e I21 decide qué significa una celda vacía.

- **El mismo canal.** La línea `Molde de <capa>: repo | propio` del brief (I21-B2, `mold-source.md:62-63`) y la copia de la tabla viajan juntas en el prompt de la corrida de diseño: un script y un párrafo.
- **La base «sin hermano»** que pedía el estudio de I21 (`mold-source.md:77-79`) también se apoya en la tabla: un tipo de pieza con «Molde vigente» vacío lo dice en voz alta.
- **El tamaño relativo** (`revisor-diseno.md:131-134`), con un hermano listado, se mide contra el molde vigente y no contra el viejo.

### 4.4 Con la matriz

- **La tabla no lleva IDs** (sección 3.1).
- **Un «no se imita» con consecuencia se vuelve regla.** Pasa por `cerrar`, con su fila: destino `skill`, para que lo reporte el revisor de capa, o `chequeo` sobre las líneas agregadas (`ctx["agregadas"]`, `Doc/capas-y-reglas.md:6`), que no salta sobre el código viejo y solo bloquea después de calibrarse (`diseno:1532`). Para un símbolo, es la forma fuerte de I79, y la única que llega a `controles`, donde las reglas se cumplen solo en el chequeo o en el bloque (`CLAUDE.controles.md:27-29`).
- **Lo que un ticket quita ya vuelve como regla** (I91, `Doc/capas-y-reglas.md:16`). Cuando un ticket de migración borra el último uso del patrón viejo, su línea de la columna se vuelve ese chequeo o desaparece.
- **Con I22, las reglas que cambian.** El día que el equipo cambia una convención, la vieja pasa a «No se imita» y su fila, a `descarte` con «reemplazada por X» (`roadmap:73`). Un `descarte` no puede aparecer en ningún destino (`matriz.py:232-236`), así que la columna nombra el patrón, nunca el ID viejo. El estudio de I21 ya pedía diseñar el reemplazo una sola vez para reglas y moldes (`mold-source.md:118`): esta columna es ese reemplazo, visto desde la skill.

## 5. Las opciones

**A. Solo la plantilla.** `## Moldes` de `capa.md` pasa a ser la tabla, con la línea «Medido en». El bloque y lo de arriba no cambian.
- **Contexto:** cero el día 1; unos 3 KiB por corrida cuando se llena.
- **Mantenimiento:** a mano, y nadie avisa si envejece.
- **Esfuerzo:** bajo. La plantilla, una nota en `Doc/actualizar.md` (la skill no tiene huella: `plantillas/huellas.json` cubre `CLAUDE.md`, `CLAUDE.controles.md`, `ticket.md`, `pre-commit` y la prueba de las reglas) y una prueba de que el bloque no cambió.
- **Resuelve:** la mitad «patrón» de I79. No la mitad «archivo» ni la extracción.

**B. A más el ticket de mapa.** Una viñeta en «Lo que sigue» del bootstrap y una receta. Lo que entrega el ticket es la tabla escrita en la skill, que «se edita libremente» (`capa.md:10`): no hace falta un destino nuevo en `cerrar`, que tiene 1 byte libre en su núcleo (13 311 de 13 312, `memorias.tests.py:40`, `:777-779`). Lo que se vuelve regla pasa por `cerrar` como hoy.
- **Contexto:** como A, más una exploración por capa, una vez.
- **Mantenimiento:** rehacer el ticket cuando el mapa envejece.
- **Esfuerzo:** bajo. Texto, sin código.
- **Resuelve:** I78 para un repo sin docs, con el mismo mecanismo que I16.

**C. B más el canal del revisor de diseño.** Un script de solo lectura (como `desviaciones.py`) saca la tabla de cada capa tocada; el prompt de diseño la copia con la línea que matiza «gana el hermano», junto con la de `mold_source` (I21-B2).
- **Contexto:** unas líneas por corrida de diseño (tres en `completo`).
- **Mantenimiento:** el script y sus pruebas.
- **Esfuerzo:** medio. Script, pruebas, `references/prompt.md` y docs; nada en el núcleo de `revisar`.
- **Resuelve:** todo I79 y el cableado de I21 a la vez.

**D. Una skill `/odd-ws:mapa`.** Un inventario determinista (sufijos de nombre y carpetas por capa, desde `git ls-files`, y la fecha del último commit por variante), la exploración, la propuesta y el sí.
- **Contexto:** cero hasta invocarla.
- **Mantenimiento:** alto.
- **Esfuerzo:** alto.
- **Resuelve:** lo mismo que B, repetible y con menos lectura del modelo.

**E. En el bootstrap.** Descartada como paso, por lo de la sección 3.3; de ella queda la viñeta de B.

**F. La frescura en el doctor.** Un AVISO si una ruta de «Molde vigente» o un archivo de «No se imita» ya no existe en su repo. Es un complemento de A a C, con el patrón de `carga-entera` (`doctor.py:473-487`).
- **Esfuerzo:** bajo a medio.

| Opción | Esfuerzo | Contexto por corrida | Riesgo de mapa viejo | I78 | I79, patrón | I79, archivo | Depende de I21 |
|---|---|---|---|---|---|---|---|
| A | Bajo | ~3 KiB en writer y revisor de capa | Medio, sin aviso | No | Sí | No | No |
| B | Bajo | Igual que A | Medio, se rehace con un ticket | Sí | Sí | No | No |
| C | Medio | A más unas líneas en diseño | Medio | Sí | Sí | Sí | Sí: qué vale una celda vacía |
| D | Alto | Cero hasta invocarla | Bajo, si se repite | Sí | Sí | Solo con C | No |
| F | Bajo a medio | Cero | Lo baja en A a D | No | No | No | No |

## 6. La recomendación

**B como primera versión, medida; C después, junto con I21; F cuando el primer mapa real envejezca; D solo si rehacer el mapa resulta frecuente.**

La primera versión, en concreto:

1. **La plantilla.** `## Moldes` de `capa.md` pasa a ser la tabla de la sección 3.1, con la línea «Medido en». El bloque y todo lo de arriba quedan igual (`odd_ws/capas.py:115-121`), y una prueba lo fija.
2. **La viñeta del bootstrap.** En «Lo que sigue» del perfil completo: para cada repo con código, un ticket «el mapa de `<capa>`» antes del primer cambio real, o después de la siembra si el repo tiene reglas escritas. El formato de la viñeta ya lo fija `bootstrap.tests.py:2713`.
3. **La receta.** Un explorador de solo lectura por capa (la exploración se delega por volumen, `CLAUDE.md:37-38`), que parte del inventario de sufijos y carpetas de `git ls-files` (sección 2.4) y devuelve la tabla propuesta con la evidencia de cada celda a la bitácora. La persona confirma cada «vigente» y cada «no se imita». El ticket escribe la tabla y la commitea en la instancia, y los «no se imita» con consecuencia van a «Candidatos a graduar».
4. **Medir.** Los dos repos sintéticos del paso 1 del estudio de I21 (`mold-source.md:128`), más un tercero mixto: un helper viejo con muchos usos y uno nuevo en los archivos recientes. Un ticket antes de la tabla y otro después: cuántas veces el writer calca el helper viejo y cuántas lo atrapa el revisor de capa. En el proyecto de origen, contar los reportes con dos hermanos que discrepan antes y después del mapa.

**Por qué no C en la primera versión.** C es el cableado de I21, que sigue en estudio (`roadmap:72`): hacerlo antes fijaría sin el autor qué significa una celda vacía. A y B no dependen de I21, porque con `repo`, que es el valor por defecto, la tabla ya significa lo que dice D2.

**Lo que cuesta:** unos 3 KiB por corrida de writer o de revisor de capa, y nada en la sesión principal ni en el revisor de diseño. No hay código, salvo la plantilla y su prueba, y ninguna plantilla de agente cambia de versión.

## 7. Lo que decide el autor

1. **¿La tabla va en `## Moldes` o en una sección nueva, `## Mapa`?** Propuesta: en `## Moldes`, que el writer ya busca (`writer.md:45`). Una sección nueva no tiene a nadie que la nombre.
2. **¿Dónde vive la receta del ticket de mapa?** Propuesta: `plugin/skills/abrir/references/mapa.md`, con una línea en el núcleo de `abrir` (que no tiene un tope fijado por pruebas) y la viñeta del bootstrap que la nombra. La otra opción es una sección de `Doc/uso.md`, sin tocar la skill, pero un agente no la lee.
3. **¿El explorador propone el vigente con las fechas de los commits, o una persona lo nombra desde cero?** Propuesta: propone con señales y la persona confirma fila por fila. Ninguna fila entra sin su sí.
4. **¿C va junto con I21 o antes?** Propuesta: junto. Es el mismo canal (el prompt de diseño) y la misma pregunta (qué vale un hermano listado).
5. **¿Los conectores van como columna o en `references/mapa.md`?** Propuesta: como columna, «Lo nuevo se registra en». Es lo que más se olvida al agregar una pieza y tiene consumidor en cada corrida.
6. **¿Medimos antes de cambiar la plantilla?** Propuesta: sí, con el tercer repo sintético. No toca código y deja el caso para comparar después.
