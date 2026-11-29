# Decisiones pendientes de los estudios

Actualizado: 2026-11-28, después de una evaluación rigurosa. Tres investigaciones independientes volvieron a comprobar cada estudio contra el código de hoy (la `0.22.0`) y contra fuentes externas, sin ver las propuestas anteriores. El orquestador comprobó un dato de cada una.

**Decidido el 2026-11-29.** El autor dijo «sí a todo» a las respuestas de cada pregunta, y tomó las cuatro decisiones que eran suyas:

1. Actualiza gentle-ai a la v5.1.0 después de la `0.23.0`, y después viene la sesión de medición del RDD.
2. Aprueba la fase 1 del eval de la lente (unos 22 USD); la fase 2, solo si la fase 1 detecta algo.
3. Los dos borradores con datos del proyecto de origen se commitean tapados (opción A), y [reglas-que-cambian](reglas-que-cambian.md) sigue el mismo criterio; las versiones completas quedan fuera del repo.
4. El lenguaje de O5 lo decide la medición del triaje sobre el historial de sus repos.

En cada pregunta va **la mejor solución** y, si no se puede todavía, **la temporal**, con el porqué en una línea. «Cambia» marca donde la evaluación corrigió la propuesta anterior. Para contestar, basta con «sí a todo», o con el número de lo que cambias.

## Lo que solo tú puedes decidir

1. **Actualizar gentle-ai a la v5.1.0** para medir el RDD. Ya está publicada (2026-11-27) y es el mismo commit que su `main` (`d64b1c1`, comprobado), así que se cumple tu condición de medir sobre una versión publicada. Aquí está la 4.2.0, y actualizar cambia una herramienta global tuya.
2. **El gasto del eval de la lente:** una primera fase de 8 corridas, unos 22 USD; si pasa, 16 corridas, unos 44 USD. El diseño original de 24 corridas costaría entre 70 y 100 USD reales.
3. **Commitear los dos borradores con datos del proyecto privado,** después de tapar las líneas que dice cada sección.
4. **(Puede esperar)** Qué lenguaje recibe primero una biblioteca de señales (O5). Es una decisión de producto.

## 1. Convivir con el RDD (I80 con I63)

**Veredicto:** ahora, D3 con los textos honestos (A) y el comando de instalación del doctor arreglado. Después, una sesión medida sobre la v5.1.0. Más adelante, C solo si el RDD encuentra lo que odd-ws no ve, a bajo costo. B, no.

1. ¿D3 sigue siendo lo de `completo` mientras se mide? **Sí,** con el texto de A: el apagado cubre solo el clon de la instancia, no los repos de código, y el RDD automático corre solo con riesgo `high`.
2. ¿Quién mide? **Tú, a mano, sobre la v5.1.0, en una sesión:** el interruptor global encendido, una instancia sintética con dos repos de prueba, el `review mode status` antes y después, y el interruptor global apagado al final. Sobre la 4.2.0 no, porque su hook de cierre avisaba ante cualquier candidato e inflaría la fricción. El dato de un usuario de la comunidad sirve de señal extra, pero no está pareado.
3. ¿Convivir es la conducta de `completo` o una tercera opción? **Cambia: la conducta de `completo`, sin clave nueva.** El interruptor de gentle-ai ya es la opción, y una clave paralela de odd-ws duplicaría un interruptor que odd-ws nunca debe tocar.
4. ¿Un hallazgo del RDD va en su propia sección, sin cambiar el recibo? **Sí.** La aprobación del RDD se quema al acusarla y nunca autoriza la entrega. Si su corrección edita archivos, el guard del commit de la `0.22.0` ya pregunta.
5. ¿El RDD recibe solo las Specs, o también las skills de capa y los criterios? **Solo las Specs, tal cual.** En la v5.1.0 las lentes usan el pedido solo como intención y no auditan contra él, y un pedido que pasa del presupuesto se rechaza antes de pedir el consentimiento. Esto también le quita casi todo su atractivo a B.
6. ¿El doctor lee el estado del RDD de cada repo de código, sin cambiarlo? **Sí,** con `gentle-ai review mode status --cwd <repo> --json`, que existe en la 4.2.0 y en la 5.1.0 y nunca cambia nada. Una línea por repo, sin arreglo para los repos del equipo, y `unavailable` como aviso.

**Arreglo chico que sale de acá:** el doctor dice `go install .../gentle-ai/v4/...@latest` (`doctor.py:48`, comprobado), que nunca llega a la 5.x.

## 2. Vigilar el PR (I100)

**Veredicto:** ahora, una v0 portable, a demanda y de solo lectura, solo GitHub, con los comentarios contados y ubicados. Para vigilar durante días en Claude Code, en macOS, Linux o WSL, se recomienda el `/steward` de Claude Code en vez de construir un vigilante, salvo en los repos con `agent_readonly`.

1. ¿Alcanza la v0 a demanda? **Sí.** `/steward` ya vigila durante días en Claude Code, pero no arranca en Windows nativo, sus commits saltan los hooks (`core.hooksPath=/dev/null`) y en modo automático pushea y contesta comentarios con tu nombre. Un vigilante propio solo si Codex y Pi ganan un bucle que odd-ws pueda usar y alguien lo pide.
2. ¿Solo GitHub en la v0? **Sí,** y en otro host lo dice claro. GitLab es barato después (`glab mr view`, `glab ci status`), cuando un usuario real lo necesite.
3. ¿Los comentarios se cuentan y se ubican, o se le muestran al agente? **Se cuentan y se ubican.** `gh pr view --json` no trae los hilos sin resolver; hace falta `gh api graphql` sobre `reviewThreads` con un filtro `--jq` que no deje pasar texto, así que la v0 son 2 o 3 llamadas, no una. Marcar un texto como no confiable no es una defensa por sí solo (OWASP LLM01, y casos reales de secuestro por comentarios de PR).
4. ¿El guard de las escrituras de `gh` va con I37 o aparte? **Aparte,** reusando el parser de I37: es otra regla (la sesión principal, comandos que escriben, en un repo `agent_readonly`). **Temporal:** en esos repos, preguntar ante todo `gh` fuera de una lista corta de lecturas. Unas 60 a 100 líneas y 120 de pruebas.

**Además:** una fila a mano en `SECURITY.md`, porque la prueba del inventario de red solo mira los `.py`.

## 3. La calidad de la revisión (I17 con I51)

**Veredicto:** ahora, el eval de la lente en una versión más barata y por fases. El eval de modelos va después, pero no necesita esperar a S8. El refutador de los `CRITICAL`, después.

1. ¿Los casos del proyecto de origen cuentan como evidencia? **Sí, para mostrar la falla y para descartar una variante; nunca para aceptar un default.** La ratificación la hizo un juez del mismo modelo, son pocos casos, de un solo líder y de un solo dominio, y nadie de afuera puede auditarlos. Para que cuenten, se vuelven a correr con las plantillas de odd-ws y una ratificación humana. Además, «la unión no sumó aciertos sobre la mejor corrida» favorece a una corrida sola: contra una corrida al azar, la unión suma.
2. ¿Qué lente va primero? **«Lo que cumple».** Es la única con un conjunto positivo conocido: piezas que las tres corridas elogiaron y el líder objetó, y la escala ya lo puntúa (`elogio`). La lente tiene que forzar el segundo hermano candidato, o hereda el mismo ancla.
3. ¿El refutador espera a un banco sembrado? **Sí, con tres arreglos:**
   - el segundo disparador del borrador no se puede observar, porque `destino` no tiene severidad;
   - el banco necesita unos 30 `CRITICAL` reales para acotar los falsos rechazos al 10%;
   - refutar «Lo que cumple» se puede medir ya y es el plan B si la lente falla.
4. ¿El modelo de los revisores entra a la config (I51)? **Cambia. Temporal: ninguna clave hasta que pase el eval de modelos;** la regla 5 ya permite pasarles un alias a todas las corridas. **La mejor, después:** una clave opcional con un alias, pasada en cada invocación con su `effort`, anotando los dos y comparando contra el modelo que registra `costo.json` (una variable de entorno o un mod lo pueden pisar en silencio). En Codex y Pi no es un límite del host: Codex acepta `model` en el TOML del agente y Pi lo resuelve en el `subagents.json` de gentle-shell; odd-ws los quita por diseño.
5. ¿La regla 5 se afloja después del eval? **Solo si el eval aprueba otro modelo para algún revisor,** y entonces «el mismo modelo entre las corridas de un revisor». No mezclar modelos dentro del trío de diseño: mezclar bajó la calidad en Self-MoA, aunque ReviewBench reporta una ganancia, así que la evidencia es mixta.
6. ¿O6 se decide con el brazo `v1x2`? **En parte:** da el valor de la tercera corrida idéntica, validado por un líder, que S8 no puede dar; hay que promediarlo sobre los tres pares de corridas. Llevarlo a las escaladas que solo causa el instrumento es un supuesto.
7. ¿Los hallazgos fuera de la verdad de referencia, a mano o con un campo? **Cambia: con un campo, ya y sin código.** `puntuar.py` solo valida `corridas` y conserva las demás claves (comprobado), así que un `fuera_de_verdad` sobrevive. Solo su ratificación queda a mano.
8. ¿Vale el gasto? **A 22 o 44 USD, sí.** El diseño barato reusa dos corridas de `v1` dentro de `v2`, y aísla la tercera corrida contra la lente. El poder estadístico es bajo (pocas observaciones), así que es un filtro: para ganar poder, más casos, no más corridas.

**Para commitearlo:** tapar las líneas 13, 61, 63 a 68, 72, 73, 75 y, si quieres, 210, y actualizar las referencias de línea, que se corrieron.

## 4. El costo de revisar (O6 y O5)

**Veredicto, cambia:** S8 deja de ser la compuerta. No tiene de dónde salir (ninguna instancia tiene revisiones `completo` medidas), y la línea de rendimiento no cruza el acuerdo con el destino, que es lo que O6 necesita.

- **Temporal:** se quedan las tres corridas hasta el resultado del eval, que son semanas, no un plazo abierto.
- **La mejor:**
  - O6 se decide con el brazo `v1x2` del eval;
  - el `consolidado.md` desglosa `destino` por acuerdo y severidad, y queda como alarma (es solo texto);
  - O5 se mide sin costo de modelo, reproduciendo `triaje.py` sobre el historial de un repo.

## 5. Moldes, reglas que cambian y el mapa, juntos (I21, I22, I78 con I79)

**Lo que corrige la evaluación:** I22 no depende de I21. Según D2, la perilla decide la forma, nunca lo que bloquea, y en código nuevo ya gana la regla. El acople real es el del mapa (su opción C) con I21. El orden sale del dolor medido: «dos hermanos que no coinciden» es lo único medido en el proyecto de origen, e I22 todavía no tuvo ningún retiro.

**El orden:**

0. **Ya, en minutos:** el bootstrap dice que con `propio` los revisores comparan contra los moldes de la instancia (`bootstrap/SKILL.md:76` y `:94`), y ningún código lo hace: `molde_de` solo lo usan las pruebas (comprobado). Se corrige el texto.
1. **Solo texto, sin subir la versión de ninguna plantilla de agente:**
   - `## Moldes` de la skill de capa pasa a ser una tabla (pieza, molde vigente, lo que no se imita, dónde se registra lo nuevo) con la línea «Medido en `<repo>@<hash>`»;
   - `criterios` suma una línea para «sin hermano» y otra de precedencia;
   - `Doc/actualizar.md` lo avisa, porque esas skills son contenido de la instancia y no se regeneran.
2. **La receta del mapa:** `abrir/references/mapa.md`, una línea en `abrir` y una viñeta en el bootstrap.
3. **I21 de verdad (la opción C):** un script de solo lectura, como `desviaciones.py`, copia la perilla y la tabla de cada capa tocada a `references/prompt.md`. Los revisores lo reciben sin subir plantillas; la mitad del writer va con la subida a v3 de `writer.md` que ya está pendiente.
4. **I22, en cualquier momento:**
   - la regla de las filas es texto;
   - O2 es código en `matriz.py`;
   - O1 necesita antes liberar bytes del núcleo de `cerrar`, que está a 1 byte del tope.

### I21, la perilla `mold_source`

1. ¿Por capa o global? **Ya son las dos:** un default global con la capa que lo pisa. Se queda así, porque un proyecto mixto es el caso real.
2. ¿Solo una persona promueve un molde, en `cerrar`? **Cambia: una persona, sí, pero no en `cerrar`.** Un molde es forma, no una regla con ID, y el núcleo de `cerrar` no tiene lugar. Lo decide el ticket: la persona lo confirma en `## Decisiones` y edita `## Moldes`. Reemplazar un molde es pasar el viejo a «No se imita» en la misma fila.
3. ¿El bootstrap propone `propio` y un primer ticket de molde en un repo casi vacío? **Cambia: `propio` solo después del paso 3,** porque hasta entonces no hace nada. Sin ticket de molde especulativo: un archivo de contexto sin requisitos propios no ayuda y cuesta más del 20% extra (Gloaguen et al.). Para las convenciones del primer día está `/odd-ws:paquetes`.
4. ¿Medir primero o elegir ya? **Cambia: elegir la dirección ya,** porque la evidencia previa es fuerte y los pasos 0 y 1 son texto reversible. La A/B (tabla escrita a mano contra nada) se corre hoy sin código, con un solo repo sintético mixto: un helper viejo con muchos usos, uno nuevo en archivos recientes y una pieza sin hermano. Al menos 3 corridas por brazo.

### I22, las reglas que cambian

1. ¿Solo el usuario retira una regla? **Sí.** Los scripts solo avisan, igual que las disputas.
2. ¿Una fila se edita en el lugar solo por una errata? **Sí,** con un matiz: retirar también es editar en el lugar (`destino` pasa a `descarte` y `motivo` lleva el enlace). El sentido de `resumen` nunca cambia en el lugar.
3. ¿El enlace vive en `motivo`, sin columna nueva? **Sí,** con el prefijo fijo `reemplazada por <ID>`, que valida O2. Una columna nueva rompería cada instancia y cada paquete. MADR hace lo mismo («superseded by ADR-0123» en el estado).
4. Ante una reversión, ¿ID nuevo y la evidencia vieja en «Retiradas»? **ID nuevo, sí; «Retiradas», al final.** **Temporal:** el `motivo` de la fila de descarte cita el commit que la retiró, y el porqué se recupera de git. Se pasa a «Retiradas» con la primera reversión real (necesita una excepción en `matriz.py`).
5. Si la regla y el hermano no coinciden, ¿cuál gana? **Cambia: la regla vigente gana en código nuevo, lo existente no se toca y el conflicto siempre se reporta,** con el ID de la regla y la ruta del hermano. El paper que lo cuestionaba (Xu y Wu) solo prueba archivos de instrucciones viejos, y adoptarlo revertiría migraciones. Su lección útil: los agentes siguen el archivo en silencio, así que el reporte del conflicto es obligatorio y le sirve a `cerrar` como señal de que la regla quedó vieja.
6. ¿El doctor avisa cuando una capa crece demasiado? **No hace falta:** el ítem `carga-entera` de I95 ya avisa cuando una skill de la instancia pasa de 17 KiB. Los bytes miden mejor que contar filas.

### El mapa de arquitectura (I78 con I79)

1. ¿La tabla va en `## Moldes` o en una sección nueva? **`## Moldes`,** porque el writer ya va ahí y una sección nueva no tiene lector.
2. ¿La receta, en `abrir/references/mapa.md` o en `Doc/uso.md`? **`abrir/references/mapa.md`,** porque los agentes no leen `Doc/uso.md`. El texto fijo del cierre del bootstrap no puede llevar `<`, `>` ni `?`, porque una prueba lo fija.
3. ¿El explorador propone el patrón vigente y la persona confirma? **Sí, fila por fila, con otra señal:** los archivos *agregados* por variante en los últimos meses (`git log --diff-filter=A`) y las marcas de obsoleto. La fecha del último commit engaña, porque los arreglos tocan los archivos viejos.
4. ¿C va con I21 o antes? **Con I21:** con la tabla hecha, I21 se reduce a una frase en el mismo párrafo del prompt.
5. ¿Los conectores, columna o `references/mapa.md`? **Cambia: columna, para los conectores dentro de la capa;** los que cruzan capas quedan en el paso 3 del revisor de diseño o en un documento de dominio.
6. ¿Un tercer repo sintético primero? **Sí, pero es el mismo repo mixto de I21,** a mano y sin código.

**Para commitearlo:** tapar las líneas 62 a 64 (métricas que identifican el código del proyecto) y 79 (una ruta de ejemplo del dominio), alinear las líneas 11, 13 y 15 con lo que ya dice el roadmap, y actualizar las líneas 3 y 150.

## 6. Mudar la instancia (I45)

**Veredicto:** ahora la guía; los chequeos B y C del doctor en una versión menor; E espera.

1. ¿Archivo propio o sección de `Doc/equipo.md`? **Archivo propio,** `Doc/mudanza.md`, enlazado desde el README y desde `Doc/equipo.md`.
2. ¿La guía nombra un host? **No:** «un remoto privado que tu organización permita para este contenido», y `git bundle` como alternativa.
3. ¿El doctor puede escribir fuera de la instancia? **Cambia: la pregunta parte de una regla que no existe.** El doctor ya corre `claude plugin marketplace add` con tu sí. La regla real es «solo con el comando de la herramienta dueña, de a un ítem, con consentimiento». Copiar la memoria no tiene ese comando, así que el doctor avisa y muestra el comando. Mejor todavía: la guía sugiere `autoMemoryDirectory` en `.claude/settings.local.json`, que odd-ws ya respeta, y la memoria deja de depender de la ruta.
4. ¿E entra ya? **Espera un caso real,** y entonces hay una versión más chica: aceptar los sellos cuyo commit es ancestro en este repo, unas 10 líneas y sus pruebas, sin cambiar el formato.

## Lo que ya no era cierto en los estudios

- «`main` de gentle-ai tiene arreglos sin publicar»: `main` es la v5.1.0.
- El costo de la opción C de `mold_source`: eran tres plantillas de agente subidas de versión; por el prompt, solo `writer.md`.
- «La perilla decide si gana la regla o el código»: contradice D2.
- I22: los hallazgos ya citan el ID de la regla, las disputas existen desde la `0.12.0` y la pregunta 6 ya salió con I95.
- Los núcleos de `revisar` y `cerrar` están a 3 bytes y a 1 byte de su tope: lo nuevo va a `references/`.
- Mudar la instancia: varias citas se corrieron, y «el doctor nunca escribe fuera de la instancia» es falso.

## Si dices «sí a todo»

- **La próxima versión, todo chico:**
  - la A del RDD, el comando de instalación del doctor y el estado del RDD por repo;
  - la v0 de vigilar el PR, su fila en `SECURITY.md` y el guard temporal de `gh` en los repos `agent_readonly`;
  - los pasos 0 a 2 de moldes y mapa;
  - la regla de las filas y O2 de I22;
  - la guía de mudanza;
  - el desglose de `destino` en el consolidado.
- **Mediciones, sin código:**
  - tu sesión con el RDD sobre la v5.1.0 (punto 1 de arriba);
  - la fase 1 del eval de la lente (punto 2);
  - la A/B de moldes con el repo mixto.
- **Después de medir:**
  - la C del RDD;
  - el paso 3 (I21) con la v3 de `writer.md`;
  - la clave de I51;
  - O1 de I22, liberando bytes de `cerrar`;
  - O4 y O5;
  - B y C de la mudanza.
- **Falta:** dimensionar las siete ideas sin estudiar (I3, I4, I6, I38, I52, I54 e I71) cuando salga la `0.23.0`.

Con tus respuestas te propongo la `0.24.0` y las siguientes.
