# La línea primero (R60)

Objetivo: que lo que ningún código comprueba quede como una línea del `CLAUDE.md`, y que el README diga cuándo basta con eso. Rama `feat/v054`, versión prevista `0.55.0`.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`.

## Specs

- **S1:** el README dice cuándo basta una línea, qué hacer si no alcanza y cuándo no esperar a que falle. La frase principal no cambia.
- **S2:** en `/odd-ws:graduar`, una corrección que ningún código comprueba no se vuelve regla: el agente muestra una línea para el `CLAUDE.md` de ese repo (o su `AGENTS.md`) y, con el sí, la agrega sin commit.
- **S3:** si esa línea ya estaba escrita y el agente la incumplió, queda como una regla pasiva, que se le recuerda antes de escribir en la capa. Es lo que promete el README en S1.
- **S4:** lo que un código comprueba sigue igual: ensayo, un solo sí y chequeo. Las reglas que ya existen no se tocan, y no hay preguntas nuevas.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1 | la sección del README | en línea | hecha | 8e2ebe3 |
| T2 | S2 a S4 | la skill, sus guías y su prueba. Riesgo: ninguno; no cambia código, y quien quiera la regla pasiva la sigue teniendo | en línea | hecha | 3ef4947 |

## Log

- **L1** (2026-12-23) De dónde sale: los tres estudios de [linea-contra-regla](../estudios/linea-contra-regla.md). El autor pidió ver la propuesta, y sobre el primer borrador del README preguntó: «Pero que pasa si no basta una linea en el claude.md que pasa con esa linea y que hace después?». De ahí salió la escalera: la línea, y el chequeo o el recordatorio cuando vuelve a fallar.
- **L2** (2026-12-23) Por qué `graduar` no ofrece siempre la línea: a quien ya tiene odd-ws, un chequeo más casi no le cuesta, porque lo que cuesta son los hooks. Donde ningún código comprueba, en cambio, la regla pasiva y la línea son las dos un consejo, y en I52 empataron (0 de 24 cada una). La línea la ve todo el equipo y no necesita odd-ws. El autor lo aprobó: «Vale».
- **L3** (2026-12-23) Probado con sesiones reales de Claude Code (`claude-sonnet-5-5`), cuatro casos de una corrida cada uno, desde el pedido hasta el sí:
  - **Sin `CLAUDE.md`:** mostró la línea, y con el sí creó el archivo. Sin commit.
  - **Con uno:** la puso en la sección «Convenciones», junto a las demás.
  - **La línea ya estaba y la incumplió:** la dejó como regla pasiva, con un commit en la instancia, y no tocó el `CLAUDE.md`.
  - **Una que sí se comprueba** (`toFixed` en un monto): el chequeo de siempre, y bloquea.
  - Sin probar: Codex, gentle-shell y un repo con `AGENTS.md`.
- **L4** (2026-12-23) La `0.55.0` se publicó en `1714125`, con el ok del Auditor y el CI en verde en los 4 jobs. Quedan dos detalles suyos para la próxima versión: en la skill, «Las demás están bien ahí» puede leerse en contra del caso de la línea incumplida; y en el README, «evita casi todos los errores» es más exacto como «en quince de las dieciséis convenciones que probamos», que decide el autor.
