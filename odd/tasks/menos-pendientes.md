# Menos pendientes, menos estorbos y docs que responden (R56)

Objetivo: que el proyecto deje de crecer solo, tres estorbos menos, y guías de uso que respondan preguntas. Rama `feat/r56-menos-pendientes`, versión `0.53.0`.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10 (el mínimo).

## Specs

- **S1**: las ideas 8 y 9 de [complejidad](../estudios/complejidad.md): «Un aviso que no bloquea no se vuelve idea, y un hueco del guard se cierra solo si alguien lo vivió» y «Cerrar sin hacer unas 40 de las 49 ideas abiertas, con el porqué de cada una».
- **S2** (I135): «El hook no bloquea una edición a un archivo que git ignora: ese código nunca llega al repo, y el triaje y el pre-commit ya no lo ven.»
- **S3** (I221): «Que `auditar_ramas` tampoco cuente `.atl/` como trabajo sin commitear.»
- **S4**: los tres avisos del Auditor sobre la `0.52.0` (L9 de [un-solo-si](un-solo-si.md)): repetir solo el ensayo después de una corrida cortada, `--destino criterios` o `reviewer-PR` en `controles`, y el mensaje de un Ctrl+C.
- **S5** (I208): `registro.tests.py` acepta «quizás».
- **S6**: la idea 7 de [complejidad](../estudios/complejidad.md): «Los docs de usuario por pregunta, de unas 52.400 a unas 13.000 palabras (A6)». Nada se pierde en silencio: lo que solo estaba en una guía pasa a `Doc/diseno.md`. El `CLAUDE.md` más corto del perfil completo, la otra mitad de la idea, queda fuera.

Para todas: lo que no piden no cambia.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1 | las ideas cerradas y el filtro de entrada para todas | inline | hecha | 7be1c8a |
| T2 | S2 a S5 | los estorbos y los mensajes. Riesgo: ítem 2 (S2 deja de frenar una edición), lo cubre el Auditor | inline | hecha | 98151f3 y f649c36 |
| T3 | S6 | los docs: `uso.md`, `tickets.md` (nuevo), `hooks.md`, `capas-y-reglas.md` y el README. Riesgo: ninguno en el código | delegada: tres escritores en paralelo, un documento cada uno; un verificador y un lector nuevos | hecha | 94daccd |
| T4 | todas | la versión `0.53.0`, el Auditor y la publicación | inline | hecha | 5de32d9, ffc1eaa y 31f2b05 |

## Log

- **L1** (2026-12-22) El autor, después de publicar la `0.52.0`: «Ando en vacaciones, solo quiero que el proyecto siga desarrollandose sin supervisor hasta que regreso yo te dejaré ser autonomo con mi proyecto automejorate y mejora el proyecto hasta que se acabe los tokens tienes total libertad». Lo leo así: puedo elegir el alcance de las rondas, cerrar ideas y publicar con la regla de siempre, el ok final del Auditor y el CI verde en los 4 jobs. Esperan por él borrar algo, los ajustes de GitHub o de la máquina, escribirle a gente, gastar, y el nombre o la promesa del proyecto.
- **L2** (2026-12-22) La base es `62b4042` (la `0.52.0` publicada más los docs de su cierre). De 49 ideas abiertas quedan 5, todas con su motivo:
  - 28 cerradas sin hacer, cada una con su porqué en la hoja de ruta. Son revisables: la fila sigue ahí, y basta un caso vivido para reabrirla.
  - 2 ya estaban hechas por otro camino (I175 e I190) y 1 ya estaba escrita (I220).
  - 5 esperan a que alguien las pida o las pruebe (I121, I122, I133, I222 e I223).
  - 3 se hacen en esta ronda (I135, I208 e I221).
  - Abiertas: I44, I52, I173, I174 e I216. Las tres últimas son del autor o de su máquina.
- **L3** (2026-12-22) El filtro de guards de la `0.43.0` buscaba una frase en la fila, y aceptaba «queda abierta: …», así que no frenó nada. `tools/filtro_de_ideas.py` mira el Estado de toda idea abierta y pide `pedida`, `vivida` o `irreversible`. Para los guards deja de alcanzar con que un hueco sea barato de cerrar.
- **L4** (2026-12-22) El Auditor preguntó qué hace I135 «si git falla, tarda o no está». Estaba mal: si `git check-ignore` se pasaba del plazo, la excepción subía y un bloqueo ya decidido salía como «no se pudo revisar». `f649c36` lo corrige con su prueba (RED visto), y lleva la misma pregunta a la compuerta del writer, que todavía frenaba un archivo ignorado que la edición dejaba pasar.
- **L5** (2026-12-22) Los docs se suman a esta versión, en vez de salir en otra: es la idea 10, menos versiones. Tres escritores partieron de un mismo brief (quién lee, qué se queda, qué anclas no pueden desaparecer):

  | Documento | Antes | Ahora |
  |---|---|---|
  | `uso.md` | 15.822 | 3.251, más `tickets.md` con 2.223 |
  | `hooks.md` | 14.047 | 3.626 |
  | `capas-y-reglas.md` | 9.123 | 3.180 |
  | `README.md` | 3.121 | 2.352 |

  Lo que solo estaba en las guías pasó a `Doc/diseno.md`, unas 2.500 palabras. Los escritores encontraron ahí y en las guías datos que ya no eran ciertos: qué pasa con las memorias en Codex y Pi, cuánto dura el legado de un archivo renombrado y qué cuenta como escape.
- **L6** (2026-12-22) Un verificador que no escribió nada probó unos 27 comandos, 35 mensajes y 120 formas de comando contra una instancia de juguete: 4 frases que bloqueaban, 5 por corregir y 3 menores, todas corregidas. Las peores decían de más sobre lo que se frena: «frena lo que destruye trabajo», cuando `git restore .` o `git stash drop` pasan. Varias venían de las guías viejas. Un lector nuevo (Sonnet), solo con los docs, respondió 16 preguntas: 15 claras y 1 a medias («no corre nada»), casi todas abriendo dos páginas. La que quedó a medias, la tabla repetida y los mensajes de `completo` mezclados se corrigieron.
- **L7** (2026-12-22) Queda dicho como límite, sin idea nueva: en `controles`, una regla que revienta al editar calla y se ve solo al calibrar (`capas-y-reglas.md`), y con la config rota, una sesión abierta en un repo de código no tiene ningún hook (`hooks.md`). Nadie los vivió; la calibración corre la regla sobre todo el corpus antes de que pueda bloquear.
- **L8** (2026-12-22) Dos arreglos más, de un estudio y de una prueba que corrieron a la vez que esta ronda, los dos con sesiones reales. En [una línea contra una regla](../estudios/linea-contra-regla.md), 2 de 11 sesiones que graduaban se quedaron esperando un permiso, porque escribían la regla con un heredoc; y en 14 de 24 el agente abrió la matriz, que el recordatorio nombraba. El resto de lo que encontró la [prueba del primer día](../estudios/primer-dia.md) va en la R58.
- **L9** (2026-12-23) El Auditor encontró que el arreglo del heredoc de `ffc1eaa` no arreglaba nada, aunque su asunto lo promete: en 2 sesiones reales, la herramienta de archivos también pidió permiso para escribir el temporal, que está fuera de las carpetas de la sesión. En el estudio no se vio porque el arnés sumaba esa carpeta con `--add-dir`. La skill vuelve a como estaba, el CHANGELOG deja de prometerlo, y la solución va en la R58: que `graduar.py` lea la regla de su entrada. También corrigió por qué se cerró I132, y el plazo del hook del fin del turno en `hooks.md`.
- **L10** (2026-12-23) Publicada la `0.53.0`: main `31f2b05`, etiqueta `odd-ws--v0.53.0`, página `e3693ba`. El ok final del Auditor cubre `62b4042..31f2b05`: 3.10 con 88 de 88, 3.12 con 87 de 88 y la que se cortó por la carga repetida sola, el CI en verde en los 4 jobs, un diferencial de 21 comandos y hooks contra la versión anterior sin cambios que nadie pidiera, y 11 de 12 mutantes muertos. El que vivió (la condición del perfil en `--destino criterios`) tiene su prueba en la R58.
