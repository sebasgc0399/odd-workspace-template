# Estudio: la calidad de `/odd-ws:revisar` (I17, con I51)

Borrador para que el autor decida. No cambia código. Primera versión: odd-ws 0.9.0, 2026-11-18. Esta versión: 2026-11-28, con las citas medidas contra odd-ws 0.22.0 (`c25e53e`). Va junto con el [estudio de costo](costo-de-revisar.md): calidad y costo son dos caras de la misma elección.

Cómo leer las citas: `revisar` es `plugin/skills/revisar/SKILL.md`, y `revisar/<archivo>` es uno de sus `references/` (por ejemplo, `revisar/prompt.md`); `eval` es `plugin/skills/eval-reviewers/SKILL.md`; las plantillas (`revisor-diseno.md`, `revisor.md`, `criterios.md`, `capa.md`) están en `plugin/plantillas/` y los scripts en `plugin/scripts/`; `diseno` es `Doc/diseno.md`; `roadmap` es `odd/roadmap.md`; `costo` es `odd/estudios/costo-de-revisar.md`; `R5` es `odd/tasks/costo-de-revisar.md` y `R23`, `odd/tasks/rechequeo-y-poda.md`. Lo de Claude Code sale de su [página de subagentes](https://code.claude.com/docs/en/sub-agents), consultada el 2026-11-18, y de lo verificado en la sesión del 2026-11-28; los precios, de la [tabla de precios de la API](https://platform.claude.com/docs/en/about-claude/pricing). Las fuentes externas están al final.

## Actualización del 2026-11-28

Qué cambió desde la primera versión, y qué cambia en el estudio:

- **odd-ws, de la 0.10.0 a la 0.21.0.** La revisión ya mide su costo y su rendimiento (I28, `costo.json` y la línea `Rendimiento:` con el destino), corre lo determinista antes de lanzar (I47, los chequeos del triaje), copia en el prompt las decisiones, las desviaciones conocidas y lo que los chequeos ya encontraron (I33, I92, I47), recibe el reporte en el último bloque y devuelve una línea de veredicto (I35), rescata en los tres hosts (I53) y, en el rechequeo, la corrida de diseño ve el diff de toda la unidad (I98). Ninguna de esas piezas cambió la forma de `completo`: siguen siendo tres corridas de diseño con el mismo prompt, que solo cambian el orden de lectura (sección 2).
- **El modelo de cada corrida ya queda registrado.** `costo.json` guarda `model` por corrida (`rescatar.py:180`, `diseno:858`), y el `.meta.json` de un subagente de Claude Code sí trae `model`, con el ID completo (verificado en tres subagentes el 2026-11-28). El effort no queda en ningún lado, y el recibo sigue guardando solo los nombres de los revisores (`recibo.py:438`).
- **Datos nuevos, del workspace de origen.** Cuatro casos puntuados con `puntuar.py` contra la revisión real de un líder, en el flujo a medida del que nació odd-ws (sección 3.2). Dicen dos cosas que el estudio no sabía: la unión de las corridas de diseño no sumó ni un acierto sobre la mejor corrida en ninguno de los cuatro, y la falla que más pesa es el `elogio` (dar por bueno lo que el líder objetó), repetido en las tres corridas a la vez. Después, ese workspace bajó a una sola corrida de diseño.
- **Investigación pública** sobre errores correlacionados, jurados de modelos distintos y revisores de código con varias pasadas o un validador (sección 3.3).
- **Lo que cambia en la recomendación** (sección 7): el refutador de `CRITICAL` baja de prioridad, porque ataca una falla que nadie midió y que `eval-reviewers` no sabe contar; la lente para la tercera corrida sube, y la primera candidata pasa a ser una que mire «Lo que cumple», porque ataca la falla medida con el instrumento que ya existe.

## 1. Qué es «calidad» acá

Un hallazgo vale si es **real** (el código le da la razón), **grave** (su consecuencia importa) y **accionable** (dice qué viola y cómo debe quedar). Lo demás es ruido: un falso positivo, una decisión ya tomada que vuelve, una nota de estilo que gasta la corrida de diseño. Y hay un error que no es ruido sino silencio: el `elogio`, dar por bueno lo que estaba mal.

| Dimensión | Cómo se mide hoy | Lo que falta |
|---|---|---|
| Real | en `eval`, un juez ciego verifica en el código y saca a `disputadas` la verdad de terreno que el código refuta (eval:63-68, `puntuar.py:88-96`). En el día a día, la línea `Rendimiento:` cuenta corregidos, derivados y descartados de cada revisión (revisar:129) | el destino es un total por revisión: no dice de qué severidad ni de qué corrida era cada descartado |
| Grave | `CRITICAL`, `WARNING`, `SUGGESTION` (revisor-diseno.md:164-166), separadas en la consolidación (revisar:115) | `puntuar.py` no pondera la severidad: puntaje = `ok` + 0,5 × `parcial` (`puntuar.py:52-59`) |
| Accionable | `ok` es el mismo problema y la misma dirección que el líder; `derivado` no tiene dirección (eval:55-59) | |
| Completa | media, unión, estables y k/N por brazo (eval:90-91) | solo hay verdad de terreno cuando hay un líder |
| Sin ruido | `reves` y `elogio` cuentan en contra (eval:57-58); la aceptación pide falsos positivos en 0 (eval:104). Los chequeos del triaje sacan de las corridas lo determinista (revisar/chequeos.md:16-18), y el prompt lleva lo ya decidido para que no vuelva (revisar/prompt.md:20-27) | la escala no tiene valor para un hallazgo fuera de la verdad de terreno, y es fija (`puntuar.py:11`, diseno:914): el falso positivo se cuenta a mano |
| Estable | frecuencia k/3 y conflictos sin votar (revisar:114) | |

Hay dos instrumentos. `eval-reviewers` mide aciertos y lo que va en contra frente a un líder, pero no la precisión: un hallazgo del revisor que el líder no mencionó no tiene casilla. La consolidación y el recibo ven todo, y desde la 0.10.0 guardan el modelo de cada corrida y el destino total de cada revisión, pero no el destino de cada hallazgo ni el effort.

## 2. Qué hace hoy `completo`, frente a «la misma mirada tres veces»

El recorrido de una revisión `completo`, en la 0.21.0:

1. **El triaje** propone el modo con seis señales que solo escalan; `completo` sale con cualquier señal positiva o inválida, o si el cambio va a un líder (revisar:39-49). Antes de lanzar, corre las reglas de cada capa tocada y busca marcadores de conflicto sobre el diff; lo que falla se propone corregir antes de gastar una corrida, y lanzar igual pide un sí aparte (revisar/chequeos.md:7-19, diseno:791-796).
2. **Las corridas:** `revisor-diseno` ×3 más `revisor-<capa>` ×1 por cada capa tocada (revisar:72). Las tres de diseño reciben el mismo prompt; lo único que cambia es el orden de lectura sugerido: el del triaje, el inverso y uno barajado. Con un solo archivo, las tres son idénticas (revisar/prompt.md:5).
3. **El prompt** de todas lleva las decisiones del ticket, las desviaciones conocidas, lo que ya encontraron los chequeos y el formato con el ID de la regla, y pide el reporte en el último bloque con una línea de veredicto (revisar/prompt.md:9-34).
4. **El rescate** guarda cada reporte entero. Una devolución cuenta como veredicto con `VEREDICTO:`, `Veredicto final:` o `Verdict:`, con cualquier marca delante, o con las tres cuentas en cualquier lugar; si el revisor devolvió solo el veredicto, sin reporte, el rescate falla en voz alta (`rescatar.py:45-49` y `:72-78`, revisar/rescate.md:9, diseno:889). Con `--costo` deja `costo.json`, con el modelo de cada corrida.
5. **La consolidación** une los hallazgos de diseño por ubicación y regla, cuenta su frecuencia k/3, marca los de 1/3 como «a confirmar» y muestra los conflictos sin votar (revisar:114). La primera línea es el rendimiento: hallazgos por acuerdo y por severidad, y el destino (revisar:106-112).
6. **El cierre:** una corrección y un rechequeo de `1 + <capas>` corridas, también en `completo`, sin orden barajado ni frecuencias (revisar:142, revisar/rechequeo.md:16). Desde la 0.21.0, la corrida de diseño del rechequeo lee además el diff de toda la unidad, como contexto, y reporta un defecto que la corrección volvió alcanzable en código que no tocó (revisar/rechequeo.md:18-19, diseno:1269).

**Frente a «la misma mirada tres veces».** Para el revisor de diseño, la frase es literal: el mismo agente, el mismo prompt y la misma entrada, con el orden como única perturbación. Es la técnica de las pasadas de Bugbot (ocho pasadas con el diff en orden aleatorio, sección 3.3), pero sin su filtro: odd-ws no descarta lo que vio una sola corrida, lo marca «a confirmar». Lo que sí son miradas distintas ya existe en otros lugares:

- **los revisores de capa** son una lente cada uno: otra skill precargada, `capa-<capa>` (revisor.md:5-7, :33);
- **los chequeos del triaje** son una lente determinista que corre antes que todos;
- **la corrida de diseño del rechequeo** tiene otra entrada, el diff de la unidad, aunque no otra lente.

Lo que ninguna mirada nombra: la seguridad aparece solo en la definición de `CRITICAL` (criterios.md:38, revisor-diseno.md:164), sin un paso que la busque; las pruebas son de cada capa, si la instancia las escribe en su skill (capa.md:25).

## 3. Lo que dice la evidencia

### 3.1 Lo medido en odd-ws

- **SM-1** (el único ticket medido entero, con la 0.7.0): en 7 consolidados `completo`, 61 hallazgos, 28 en 3/3, 17 en 2/3 y 16 en 1/3; ningún `CRITICAL` entre los contados. Si se toman dos corridas de tres, se pierde en promedio el 9% de los hallazgos y el 6% de los `WARNING`; con una, el 27% y el 19% (costo:70). Son hallazgos, no aciertos: nadie los comparó con un líder, y el destino de cada uno no quedó anotado.
- **Desde la 0.10.0**, cada revisión deja `costo.json` y la línea de rendimiento, que es lo que S8 espera para decidir O6: «10 revisiones `completo` con el mismo modelo, o el próximo ticket entero» (R5:29, revisar/rescate.md:19). En este repo no hay todavía ninguna de esas revisiones juntadas.
- **El repaso del 2026-11-26** de un workspace que usa el mismo método encontró un ticket con 10 revisiones `completo`, ninguna puntuada (roadmap:150, I99), y una corrección que volvió alcanzable un `CRITICAL` en código que no tocó; ahí, «los CRITICAL que importaban los encontró la corrida de diseño» (R23:16, revisar/rechequeo.md:19).

### 3.2 Lo medido en el workspace de origen

El flujo a medida del que nació odd-ws midió a sus revisores con el mismo protocolo y el mismo `puntuar.py` que hoy trae `eval-reviewers`. Los datos viven fuera de este repo, en ese workspace. Son cuatro casos con la verdad de terreno de un líder, puntuados por un juez independiente a ciegas y adjudicados por el orquestador; la ratificación la delegó el autor en el juez, así que **no es ratificación humana**. El acuerdo previo entre el orquestador y el juez fue parcial y subió de un caso al siguiente; en el último puntuaron dos jueces, que coincidieron en casi todas las celdas.

Son dos fixtures y dos casos sombra. En los cuatro, la unión de las corridas de diseño no tuvo más `ok` que la mejor corrida sola; en los fixtures sumó observaciones en contra o conflictos, y en los dos casos sombra ninguna corrida tuvo un `ok` y casi todo lo que fue en contra fue `elogio`, repetido en todas las corridas.

Lo que dicen, con su tamaño:

- **La unión no sumó aciertos sobre la mejor corrida** en ninguno de los cuatro casos. El análisis de ese workspace llegó a la misma conclusión: repetir la corrida sirve de seguro y para ver conflictos, pero no multiplica los aciertos. Lo que sí sumó: observaciones en contra en un fixture y conflictos en el otro.
- **La falla que más pesa es el `elogio`, y es correlacionada.** En los dos casos sombra, ninguna corrida de diseño tuvo un `ok`, y en uno de ellos todas las corridas elogiaron las mismas piezas que el líder objetó. Una tercera muestra idéntica no puede ver lo que las otras dos no ven por la misma razón. Esos casos corrieron con el revisor ya advertido de no elogiar una pieza sin contrastarla con su hermano, la misma idea que trae `revisor-diseno.md:143-144`: la regla sola no lo frenó.
- **El revisor de diseño sigue siendo el que más acierta:** en los dos fixtures, su puntaje fue más del doble que el de los revisores de capa. En uno de los casos sombra, el único `ok` lo trajo un revisor de capa, es decir, otra lente.
- **Ese workspace bajó a una corrida de diseño** en los dos modos, porque en un ticket con varios `CRITICAL`, todos aparecieron en cada corrida de diseño o en el revisor de capa, y repetir la corrida solo movió la severidad, no lo que se detectaba. Lo dice él mismo: es un solo ticket. Más corridas quedan para una pieza en disputa.

Los límites: cuatro casos, un mismo líder, un solo dominio, revisores que son los antecesores de las plantillas de odd-ws (no las mismas) y una ratificación delegada en un juez del mismo modelo, que puede preferir lo que escribe su propio modelo (sección 3.3). Sirve para descartar, no para aceptar.

### 3.3 La investigación pública

- **Los errores de los modelos se parecen.** Kim y otros (ICML 2025) midieron más de 350 modelos: cuando dos se equivocan, en un conjunto de datos coinciden en la respuesta equivocada el 60% de las veces, y los modelos más grandes y precisos tienen errores muy correlacionados aun entre arquitecturas y proveedores distintos. Para odd-ws: tres muestras del mismo modelo son menos independientes de lo que parece, y cambiar de modelo tampoco garantiza otra mirada.
- **Un jurado de modelos distintos rinde más que un juez grande.** Verga y otros (2024) lo midieron al evaluar respuestas, con menos sesgo propio y menos costo. Es evaluación de texto, no revisión de código, pero respalda variar la mirada en vez de repetirla (ya está en [lecturas](lecturas.md)).
- **Bugbot, de Cursor** (enero de 2026), corría ocho pasadas en paralelo con el diff en orden aleatorio, descartaba lo que veía una sola pasada (voto de mayoría) y pasaba el resto por un modelo validador contra los falsos positivos. A lo largo de 40 experimentos, la tasa de bugs resueltos subió del 52% a más del 70%, y la mayor mejora vino al pasar a un diseño agéntico que investiga con herramientas. Los revisores de odd-ws ya son agénticos (`Read`, `Glob`, `Grep`).
- **El plugin `code-review` de Claude Code** corre cinco revisores en paralelo, cada uno con su ángulo: el cumplimiento de `CLAUDE.md`, los bugs, la historia de git, los comentarios de PR anteriores y los comentarios del código. Cada hallazgo lleva una confianza de 0 a 100 y solo se publica desde 80. Son lentes más un filtro de precisión.
- **SWR-Bench** (FSE 2026): sobre 1.000 PR reales, la mejor herramienta llegó a un F1 cercano al 19%, sobre todo por los falsos positivos, y agregar varias revisiones en un solo reporte subió el F1 hasta un 43,67%. El resumen no dice cuánto aporta cada revisión ni si eran del mismo modelo.
- **Lu y otros** (ICML 2025) llevaron a producción una revisión industrial con roles distintos para encontrar los bugs clave y un filtro de falsas alarmas, y reportaron el doble que un LLM estándar.
- **Un modelo no se corrige solo sin evidencia de afuera.** Huang y otros (ICLR 2024): la autocorrección sin retroalimentación externa no mejora el razonamiento y a veces lo empeora. Un refutador sirve si verifica contra el código con un control positivo, no si vuelve a opinar.
- **Un evaluador prefiere lo que escribe su propio modelo** (Panickssery y otros, 2024). Vale para un refutador del mismo modelo y para el juez de `eval-reviewers`.
- **RDD, de gentle-ai**, revisa con hasta cuatro lentes (riesgo, resiliencia, legibilidad y confiabilidad), elige solo las pertinentes a lo que tocó el cambio, y pasa los hallazgos graves inferenciales por un refutador de solo lectura; los deterministas no lo necesitan. En una instancia, el doctor de odd-ws propone apagar el RDD nativo en el clon, porque su revisor corre sin herramientas: no abre el hermano ni cuenta consumidores (diseno:1535, D3).

### 3.4 Qué se puede concluir y qué no

| Afirmación | Evidencia | Firmeza |
|---|---|---|
| La tercera muestra idéntica suma poco | SM-1: 9% de hallazgos sin validar; origen: la unión no sumó ningún `ok` en ninguno de los casos; errores correlacionados en la literatura | media a alta |
| Las corridas repetidas sirven como seguro y para mostrar conflictos | origen: los dos fixtures; revisar:114 | media |
| La falla principal es el `elogio` correlacionado | origen: los dos casos sombra | media: dos casos, un líder |
| Una lente distinta trae aciertos que la muestra no trae | un solo `ok` de otra lente en un caso sombra; Bugbot, `code-review` y RDD lo hacen, sin cifras separadas | baja: plausible, sin medir en odd-ws |
| Hay `CRITICAL` falsos que un refutador ahorraría | ninguna: 0 `CRITICAL` en SM-1; en el origen, todas las corridas los vieron todos | sin datos |
| Un modelo más barato pierde aciertos | ninguna medición propia | sin datos |

## 4. Las opciones

Unidad común del costo: una corrida de diseño de SM-1 costó entre 115k y 256k tokens de contexto final, con un piso de 38k a 43k antes de leer nada (costo:9, costo:23), y las 35 corridas valieron unos 96 USD a precio de lista de Opus 5.5, unos 2,7 USD cada una (costo:35). Un `completo` con `c` capas son `3 + c` corridas. El precio sirve solo como unidad: el plan no publica cómo pesa cada parte en su límite.

### 4.1 Lentes distintas por corrida

**Qué sería.** Las corridas de diseño de `completo` dejan de ser muestras idénticas: alguna recibe un foco. Hay tres familias de lente, y no valen lo mismo acá:

- **Un paso del propio revisor como foco**: hacer los cuatro pasos y las cuatro tablas, pero ahondar en uno. Las candidatas son «Lo que cumple» con el paso 2 (cada pieza elogiada y cada «igual al hermano», buscando lo que un líder objetaría), o el paso 3 con el efecto hacia otro sistema (consumidores y efectos, el paso que más lee, costo:25-26). Mantiene el contrato de las cuatro tablas (revisor-diseno.md:46, :172), y el foco va en el prompt, como el ID de la regla y la línea del veredicto, porque un cambio de plantilla no llega a los revisores ya generados (diseno:1235).
- **Lo que el triaje declara que no ve** (revisar:50): es O6 del estudio de costo nombrado en el prompt (costo:116).
- **Una lente de dominio**, como seguridad, corrección o consistencia con las reglas de la instancia. La de reglas ya la cubren dos piezas: los chequeos deterministas del triaje y los revisores de capa, que precargan `capa-<capa>`; sumarla al revisor de diseño duplica. La de corrección es lo que ya hace el revisor de diseño. La de seguridad es un hueco real (sección 2), pero es otro revisor, con su plantilla, y no una variante de la corrida de diseño.

**Cómo se arma sin romper la frecuencia:** se canjea la tercera muestra por la lente. Quedan dos muestras para la frecuencia k/2 y los conflictos, que la consolidación ya sabe contar para una corrida cortada (revisar:99), y la lente va en su propia sección; si coincide con una muestra, la confirma. Reemplazar las tres por lentes perdería el seguro contra la corrida mala.

| Criterio | Qué se espera |
|---|---|
| Costo | el mismo si canjea; una corrida más si suma |
| Recall | es la apuesta: la muestra idéntica suma poco (sección 3.4) y una lente puede romper el error correlacionado. Sin medir |
| Precisión | una lente tiende a encontrar más en su foco: puede subir lo que va en contra o los falsos positivos |
| Complejidad | baja por el prompt: una línea más en `revisar/prompt.md` y una sección en la consolidación. Media si es una plantilla nueva, con su versión, su huella y su derivación por host (revisor-diseno.md:7-8, diseno:387-431) |
| Qué mide `eval-reviewers` | todo: `ok`, `parcial`, en contra y conflictos por brazo, con el mismo número de corridas (eval:84-92) |

### 4.2 Un refutador solo para los `CRITICAL`

**Qué sería.** Después de consolidar, una corrida de solo lectura recibe solo los `CRITICAL`, cada uno con su `ruta:línea`, e intenta refutarlos contra el código. Devuelve, por hallazgo, «sostiene», «refutado» (con la evidencia y su control positivo) o «no decidible». No borra nada: anota al lado, y el usuario decide (revisar:120). No vota, como no se vota un conflicto (revisar:114). Es la forma de RDD: solo para lo grave e inferencial, porque lo determinista ya lo resolvieron los chequeos.

| Criterio | Qué se espera |
|---|---|
| Costo | una corrida más, solo cuando hay un `CRITICAL`, con una entrada angosta; al menos el piso de 38k a 43k tokens (costo:23) |
| Recall | no suma nunca: solo puede quitar. El riesgo es refutar un `CRITICAL` verdadero, el error más caro |
| Precisión | mejora si hay `CRITICAL` falsos. No hay un solo dato de que los haya: 0 en SM-1 (costo:70), y en el origen todas las corridas los vieron todos |
| Complejidad | media: una plantilla nueva (el contrato de cuatro tablas de `revisor-diseno` no sirve para refutar), su derivación por host, una sección en la consolidación y su rescate |
| Qué mide `eval-reviewers` | casi nada hoy: la escala no tiene casilla para un hallazgo fuera de la verdad de terreno (`puntuar.py:11`), y un líder no marca como falsos los hallazgos del revisor. Hace falta adjudicar cada `CRITICAL` o un banco con defectos sembrados y controles limpios (roadmap:68, sección 5) |

**Una variante que sí ataca la falla medida: refutar lo que cumple.** La misma corrida, pero sobre «Lo que cumple» y los veredictos «igual» o «justificada» de los pasos 2 y 3: busca lo que esa pieza rompe. Ataca el `elogio`, que es lo que pesó en los casos sombra, y `eval-reviewers` ya lo cuenta, porque `elogio` está en la escala y cuenta en contra (`puntuar.py:12`, `:55`). Es la misma idea que la lente de «Lo que cumple» de 4.1, puesta después de consolidar en vez de como tercera corrida: ve lo que elogiaron las otras, pero suma una corrida.

### 4.3 Un modelo distinto por rol (I51)

**Lo que hay hoy.**

- Las plantillas no llevan `model` (revisor-diseno.md:1-9, revisor.md:1-10): cada revisor hereda el modelo de la sesión. La regla 5 pide el mismo modelo en todas las corridas: el mismo alias para todas, nunca un ID (revisar:20).
- En Claude Code, la herramienta `Agent` acepta por invocación un alias de modelo y un `effort`, y la descripción del `effort` pide fijarlo solo cuando lo piden el usuario o una skill (visto el 2026-11-28). También sirven el `model` del frontmatter, `CLAUDE_CODE_SUBAGENT_MODEL`, que cambia además a los writers, y `CLAUDE_CODE_SUBAGENT_MODEL_FORCE`. Un subagente en otro modelo no hereda el `effort` de la sesión.
- Codex no lleva `model` en el TOML de sus agentes (diseno:400) y Pi lo omite a propósito, porque un alias de Claude Code no es una referencia de Pi (diseno:415).
- El «perfil de modelos» (`rol → (alias, effort)`) sigue fuera del plugin (diseno:1580).
- `costo.json` registra el modelo de cada corrida, y hoy en los tres hosts (`rescatar.py:180`, `:328`, `:363-364`); el effort no.

**Las variantes:**

- **Los revisores de capa en un modelo más barato.** Aplican reglas escritas en su skill (revisor.md:30-36): son los candidatos naturales.
- **El revisor de diseño en un modelo más barato.** Es el trabajo de más juicio del flujo: elegir el hermano entre al menos dos candidatos y rastrear cada dato entre capas, con control positivo para cada negativo (revisor-diseno.md:62-65, :79-105). Lo esperable es que falten hallazgos, que es el error caro (revisar:39).
- **El mismo modelo con menos effort**, que conserva una sola mirada y baja el costo por corrida. Conviene medirlo antes que una cascada de modelos.
- **Modelos distintos entre las muestras** (por ejemplo, dos corridas de diseño en el modelo de la sesión y una en otro): es el jurado de Verga, y otra forma de lente. Rompe la regla 5, y Kim y otros advierten que entre modelos fuertes los errores siguen correlacionados.
- **El refutador en otro modelo**, si se hace: evita la preferencia por lo propio (Panickssery), pero no la correlación.

| Criterio | Qué se espera |
|---|---|
| Costo | Sonnet 5.5 cuesta la mitad que Opus 5.5 en cada columna: entrada 2 contra 4, lectura de caché 0,10 contra 0,20 y salida 10 contra 20 USD por millón. Las 35 corridas de SM-1 pasarían de unos 96 a unos 48 USD con los mismos tokens; un modelo que hace más turnos se come parte. Haiku 5.5 cuesta 0,10 y 0,50 hasta 100k tokens de prompt y 0,50 y 2,50 por encima, y el contexto de una corrida termina entre 115k y 256k (costo:9), así que buena parte de sus turnos iría al precio alto |
| Recall | sin datos; es justo lo que no se nota: una revisión con menos hallazgos se ve igual que un cambio más limpio |
| Precisión | sin datos |
| Complejidad | baja: una clave opcional de la config que la skill pasa como alias en cada invocación, solo en Claude Code, y el modelo en el recibo |
| Qué mide `eval-reviewers` | todo lo de recall y en contra, por brazo; el costo por brazo sale de `costo.json` |

### 4.4 Dejarlo como está

`3 + c` corridas, con la tercera muestra idéntica. Lo que compra: el seguro contra la corrida mala y los conflictos visibles (revisar:114), y el 9% de hallazgos que en SM-1 vio solo una corrida (costo:70). Lo que no compra, según el origen: aciertos sobre la mejor corrida, ni defensa contra el `elogio` correlacionado. Costo cero de cambio; queda pendiente O6 (S8), que puede bajarlo a dos.

### 4.5 Otras palancas, sin cambios de fondo

- **El prompt.** Ya llevaba las decisiones (I33); desde la 0.15.0 suma las desviaciones conocidas (I92) y lo que encontraron los chequeos (I47) (revisar/prompt.md:20-27). Sigue sin llevar los hallazgos anteriores en una revisión nueva (ancla: las corridas dejan de ser independientes, eval:14) ni el hermano del Paso 0 como dato, porque «un hermano mal elegido justifica cualquier cosa» (revisor-diseno.md:151). Un prompt no se ajusta mirando el caso sombra (eval:19).
- **El número de corridas.** Es O6 del estudio de costo, que espera a S8 (R5:29). El origen ya bajó a una; odd-ws decide con sus propias revisiones medidas.

### 4.6 Resumen

| Opción | Costo por revisión | Recall | Precisión | Complejidad | `eval-reviewers` lo mide |
|---|---|---|---|---|---|
| A. Lente en la tercera corrida | igual | puede subir; sin medir | puede bajar en su foco | baja (prompt) | sí, entero |
| B. Refutador de `CRITICAL` | +1 corrida, solo con `CRITICAL` | nunca sube; puede bajar | sube si hay falsos; sin datos | media | no, sin adjudicar o sin banco sembrado |
| B2. Refutar lo que cumple | +1 corrida | sube si convierte `elogio` en hallazgo | puede bajar | media | sí: el `elogio` está en la escala |
| C. Modelo por rol | la mitad con Sonnet | puede bajar; sin datos | sin datos | baja | sí, con el costo |
| D. Como está | `3 + c` | la base | la base | ninguna | es la base |

## 5. Cómo medir cada opción antes de adoptarla

El sistema no se reescribe a partir de sus propios resultados (diseno:1537). La verdad de terreno viene de afuera: la revisión de un líder o la ratificación del autor (eval:69-83), nunca un juez modelo solo.

**Lo común a todas** (eval:21-92):

1. **Los casos.** De 3 a 5 unidades pasadas con verdad de terreno de un líder, los repos en el commit base y la verdad de terreno fuera del disco (eval:14-15, :26). Para aceptar, las de un líder; una verdad adjudicada (la unión de los brazos, juzgada a ciegas y ratificada por el autor) sirve solo para descartar. Los cuatro casos del workspace de origen ya tienen verdad de terreno puntuada: son el banco más barato para empezar, si el autor acepta correr ahí las plantillas de odd-ws.
2. **Un cambio por comparación**, con el mismo número de corridas y la misma agregación en los dos brazos (eval:18). `v1` es lo de hoy; `v2`, la variante. El brazo de dos muestras sale gratis de las corridas de `v1`: `--brazo v1x2=<r1>,<r2>`.
3. **El pronóstico y el sí** (eval:17). Cada corrida cuesta entre 115k y 256k tokens en el número que se ve, que es un tercio del costo (costo:9, costo:35). 2 brazos × 3 corridas × 4 casos son 24 corridas, unos 65 USD a precio de lista. Se corre por fases.
4. **Correr, rescatar y auditar** (eval:28-50). El modelo de cada corrida ya sale en `costo.json` si se rescata con `--costo`; el effort se anota a mano.
5. **Puntuar con el juez ciego y ratificar** (eval:51-83), y comparar con `puntuar.py --brazo` (eval:84-92).
6. **Lo que `puntuar.py` no cuenta, a mano:** cada hallazgo fuera de la verdad de terreno, como real, falso o «reabre una decisión», y la severidad de cada `ok`. Si esto se repite en cada eval, conviene un campo aparte en `puntajes.json`, sin tocar la escala fija.

**Cuidado con la poda (I99).** Al cerrar un ticket, `podar_revision.py` borra los diffs de `entrada/` y el prompt, las lecturas y los comandos de cada corrida; quedan el consolidado, los reportes, el recibo, el triaje y `costo.json` (R23:25-27). Desde la 0.22.0, el sello de `revisar` commitea solo lo que conserva la poda (lo lista `podar_revision.py --quedan`, revisar/recibo.md:78-88), así que el material de medición ya no entra al historial. Una revisión que puede servir de caso se congela como `-sombra` antes de sellar (eval:96-99), o se rearma: el diff sale de git con la base y los archivos del recibo.

**Por opción:**

| Opción | Brazos | Se acepta si | Por qué ese umbral |
|---|---|---|---|
| A. Lente en la tercera corrida | `v1` = 3 muestras; `v2` = 2 muestras + lente, sobre los mismos casos; `v1x2` gratis | la unión de `v2` suma al menos un `ok` ratificado `CRITICAL` o `WARNING` en el total de los casos, no pierde ninguno y no sube lo que va en contra. Se mira aparte el `elogio` de la corrida con lente | a igual costo, la lente tiene que traer algo que la muestra no trae. Si `v2` no le gana a `v1x2`, sobra la tercera corrida, y es O6 |
| B. Refutador de `CRITICAL` | `v1` consolidado, con y sin las anotaciones del refutador | sobre un banco sembrado: refuta al menos 9 de cada 10 `CRITICAL` falsos de los controles limpios y ninguno de los sembrados verdaderos. Sobre los casos reales: no refuta ningún `CRITICAL` o `WARNING` ratificado | un refutador que se equivoca en lo grave es peor que no tenerlo. Sin `CRITICAL` en los casos, no se puede medir, y se dice |
| B2. Refutar lo que cumple | `v1` y `v1` con el refutador sobre «Lo que cumple» | lo que va en contra baja (sobre todo el `elogio`) sin perder ningún `ok` ratificado | ataca la falla medida en los casos sombra |
| C. Modelo por rol | Opus × 3, Opus × 2 (la submuestra), Sonnet × 3 y Opus × 3 con menos effort, con el effort fijado en cada brazo | (a) no pierde ningún `ok` ratificado `CRITICAL` o `WARNING` de la unión de `v1`; (b) su puntaje medio es al menos el 91% del de `v1`; (c) lo que va en contra y los falsos positivos no suben; (d) medido, cuesta menos que dos corridas de `v1` | `v1` con 2 corridas pierde el 9% (costo:70) y cuesta dos tercios. Si Sonnet × 3 no le gana a Opus × 2, conviene O6 |
| D. Como está | es `v1` en todas | | |

Con 3 a 5 casos, una diferencia de uno o dos `ok` es ruido. Por eso la regla mira un solo lado (no ser peor en lo grave) y el empate queda con lo de hoy, porque ante la duda se sube (revisar:39). Lo que se decide en una instancia es de esa instancia, y sube a los defaults del plugin cuando se repite en dos (diseno:1540).

**El banco sembrado** que pide la idea (roadmap:68) es lo único que mide la precisión sin un líder: diffs con defectos conocidos, uno por regla grave, y controles limpios donde cualquier hallazgo es una falsa alarma. Sembrar defectos por capa ya es una forma conocida de calibrar reglas; sumarle controles limpios y un fixture por caso es la extensión de `eval-reviewers` que la idea propone.

## 6. El vínculo con el costo

| Del estudio de costo | De este | Cómo se tocan |
|---|---|---|
| O1, medir con el rendimiento (costo:142-163) | el instrumento de calidad | hecho en la 0.10.0, con el modelo por corrida en `costo.json`. Falta el destino por hallazgo y el effort |
| «10 `completo` con el mismo modelo» (S8, R5:29) | cambiar el modelo | chocan en el tiempo: primero la base y después el eval de modelos; un cambio de modelo en medio la invalida |
| O6, 2 corridas cuando escala el instrumento (costo:114-120) | la lente como tercera corrida | se deciden juntas. El brazo `v1x2` del eval de A es justo O6 medido contra un líder. El origen fue más lejos, a una corrida |
| O7, bajar el piso con el resumen del ticket (costo:122-128) | el prompt | se juntan: el prompt ya lleva las decisiones, las desviaciones y los chequeos |
| no lista el modelo | el modelo | palanca nueva: la mitad del precio por corrida sin quitar corridas, que se mide igual que las demás |

Lo que no contradigo: el estudio de costo dice que las tres corridas protegen contra la varianza (costo:68). Canjear la tercera deja dos muestras, que alcanzan para la frecuencia y los conflictos. Bajar a una, como el origen, pierde los conflictos y el seguro, y no lo propongo sin las revisiones de S8.

## 7. Recomendación

1. **Mientras tanto, como está** (D). El empate es de lo de hoy, y ningún dato propio de odd-ws pide cambiarlo ya.
2. **Los casos primero.** De 3 a 5, con un líder. Los cuatro del workspace de origen alcanzan para descartar variantes ya.
3. **El primer eval, la lente en la tercera corrida (A), con el foco en «Lo que cumple».** Cuesta lo mismo que hoy, ataca la falla medida (el `elogio` correlacionado) y `eval-reviewers` lo mide entero. Trae gratis el brazo de dos muestras, que alimenta O6. Si no gana, la siguiente candidata es la de consumidores y efectos.
4. **El eval de modelos (C), después de S8**, porque cambiar el modelo invalida la base: Opus × 3, Opus × 2, Sonnet × 3 y Opus con menos effort, empezando por los revisores de capa. Mi hipótesis, para probar y no para aplicar: el revisor de diseño se queda con el modelo de la sesión. Si pasa solo en capa, la regla 5 se afloja a «el mismo modelo entre las corridas de un mismo revisor».
5. **El refutador de `CRITICAL` (B), postergado** hasta que haya un banco sembrado con controles limpios, o hasta que la línea de rendimiento muestre `CRITICAL` descartados seguido. Hoy no hay un solo dato de que sobren, y no se puede medir.
6. **El prompt:** ni los hallazgos anteriores en una revisión nueva, ni el hermano como dato.

La respuesta corta a I17: hoy `completo` es, para el revisor de diseño, la misma mirada tres veces con el orden cambiado, y la evidencia dice que la tercera repite los mismos errores. Vale probar una lente antes que un refutador, porque la lente ataca la falla medida y se mide con lo que ya existe. A I51: viable de mecánica en Claude Code, sin datos de calidad, y lo que menos se nota cuando falla.

## 8. Decisiones para el autor

1. **¿Los cuatro casos del workspace de origen cuentan como evidencia, y como banco inicial?** Propuesta: sí para descartar variantes; para aceptar una, casos con la ratificación de una persona.
2. **¿Qué lente prueba primero la tercera corrida?** Propuesta: «Lo que cumple» (el `elogio`); la de consumidores y efectos, si esa no gana.
3. **¿El refutador de `CRITICAL` se posterga hasta tener un banco sembrado con controles limpios?** Propuesta: sí, y con él la variante que refuta lo que cumple, si la lente de A no alcanza.
4. **¿El modelo de los revisores entra a la config (I51)?** Propuesta: no en las plantillas; si el eval lo aprueba, una clave opcional que la skill pasa como alias en cada invocación, solo en Claude Code, con el modelo y el effort en el recibo.
5. **¿La regla 5 pasa a «el mismo modelo entre las corridas de un mismo revisor»?** Propuesta: sí, después del eval, porque la frecuencia solo se cuenta entre las corridas de diseño.
6. **¿O6 se decide con este eval?** Propuesta: sí; el brazo `v1x2` es O6 medido contra un líder, y lo que diga se cruza con las revisiones de S8 y con la bajada del origen a una corrida.
7. **¿`eval-reviewers` suma el conteo de lo que queda fuera de la verdad de terreno?** Propuesta: a mano en el primer eval; si se repite, un campo aparte en `puntajes.json`, sin tocar la escala.

## Fuentes externas

- Kim, Garg, Peng y Garg, [Correlated Errors in Large Language Models](https://arxiv.org/abs/2506.07962), ICML 2025.
- Verga y otros, [Replacing Judges with Juries](https://arxiv.org/abs/2404.18796), abril de 2024.
- Cursor, [Building a better Bugbot](https://cursor.com/blog/building-bugbot), 15 de enero de 2026.
- Anthropic, [plugin Code Review de Claude Code](https://claude.com/plugins/code-review), consultado el 2026-11-28.
- [SWR-Bench: Assessing LLM Performance in Real-World Code Review Comment Generation](https://arxiv.org/abs/2509.01494), FSE 2026.
- Lu y otros, [Towards Practical Defect-Focused Automated Code Review](https://arxiv.org/abs/2505.17928), ICML 2025.
- Huang y otros, [Large Language Models Cannot Self-Correct Reasoning Yet](https://arxiv.org/abs/2310.01798), ICLR 2024.
- Panickssery, Bowman y Feng, [LLM Evaluators Recognize and Favor Their Own Generations](https://arxiv.org/abs/2404.13076), 2024.
- Hamel Husain, [Using LLM-as-a-Judge For Evaluation](https://hamel.dev/blog/posts/llm-judge/), actualizada en 2026.
- El [video de RDD](https://www.youtube.com/watch?v=t_HEm1om2Ek) que cita la idea I17 (roadmap:68).
