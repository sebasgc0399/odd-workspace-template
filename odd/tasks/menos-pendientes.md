# Menos pendientes y menos estorbos (R56)

Objetivo: que el proyecto deje de crecer solo, y tres estorbos menos. Rama `feat/r56-menos-pendientes`, versión `0.53.0`.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10 (el mínimo).

## Specs

- **S1**: las ideas 8 y 9 de [complejidad](../estudios/complejidad.md): «Un aviso que no bloquea no se vuelve idea, y un hueco del guard se cierra solo si alguien lo vivió» y «Cerrar sin hacer unas 40 de las 49 ideas abiertas, con el porqué de cada una».
- **S2** (I135): «El hook no bloquea una edición a un archivo que git ignora: ese código nunca llega al repo, y el triaje y el pre-commit ya no lo ven.»
- **S3** (I221): «Que `auditar_ramas` tampoco cuente `.atl/` como trabajo sin commitear.»
- **S4**: los tres avisos del Auditor sobre la `0.52.0` (L9 de [un-solo-si](un-solo-si.md)): repetir solo el ensayo después de una corrida cortada, `--destino criterios` o `reviewer-PR` en `controles`, y el mensaje de un Ctrl+C.
- **S5** (I208): `registro.tests.py` acepta «quizás».

Para todas: lo que no piden no cambia.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1 | las ideas cerradas y el filtro de entrada para todas | inline | en curso | |
| T2 | S2 a S5 | los estorbos y los mensajes. Riesgo: ítem 2 (S2 deja de frenar una edición), lo cubre el Auditor | inline | en curso | |
| T3 | todas | la versión `0.53.0`, el Auditor y la publicación | inline | pendiente | |

## Log

- **L1** (2026-12-22) El autor, después de publicar la `0.52.0`: «Ando en vacaciones, solo quiero que el proyecto siga desarrollandose sin supervisor hasta que regreso yo te dejaré ser autonomo con mi proyecto automejorate y mejora el proyecto hasta que se acabe los tokens tienes total libertad». Lo leo así: puedo elegir el alcance de las rondas, cerrar ideas y publicar con la regla de siempre, el ok final del Auditor y el CI verde en los 4 jobs. Esperan por él borrar algo, los ajustes de GitHub o de la máquina, escribirle a gente, gastar, y el nombre o la promesa del proyecto.
- **L2** (2026-12-22) La base es `62b4042` (la `0.52.0` publicada más los docs de su cierre). De 49 ideas abiertas quedan 5, todas con su motivo:
  - 28 cerradas sin hacer, cada una con su porqué en la hoja de ruta. Son revisables: la fila sigue ahí, y basta un caso vivido para reabrirla.
  - 2 ya estaban hechas por otro camino (I175 e I190) y 1 ya estaba escrita (I220).
  - 5 esperan a que alguien las pida o las pruebe (I121, I122, I133, I222 e I223).
  - 3 se hacen en esta ronda (I135, I208 e I221).
  - Abiertas: I44, I52, I173, I174 e I216. Las tres últimas son del autor o de su máquina.
- **L3** (2026-12-22) El filtro de guards de la `0.43.0` buscaba una frase en la fila, y aceptaba «queda abierta: …», así que no frenó nada. `tools/filtro_de_ideas.py` mira el Estado de toda idea abierta y pide `pedida`, `vivida` o `irreversible`. Para los guards deja de alcanzar con que un hueco sea barato de cerrar.
