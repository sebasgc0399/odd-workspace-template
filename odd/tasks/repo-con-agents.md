# Un repo que ya tiene `AGENTS.md` (R65)

Objetivo: que odd-ws no apague las instrucciones de un repo que usa `AGENTS.md` y no `CLAUDE.md`. Rama `feat/r62-quitar`. Versión `0.57.0`.
Pruebas con `tools/suites.py`, con Python 3.12 y 3.10.

## Specs

- **S1**: Claude Code lee `AGENTS.md` solo si el proyecto no tiene `CLAUDE.md` (sus notas de versión). Si odd-ws crea un `CLAUDE.md` en una carpeta con `AGENTS.md`, el `CLAUDE.md` lo importa.
- **S2**: `graduar` agrega la línea al archivo que el repo ya tiene, y no crea el otro.
- **S3**: si el `CLAUDE.md` apaga otro `AGENTS.md` (los repos están dentro de la carpeta de la instancia, o hay otros en subcarpetas), la propuesta y el cierre lo dicen, con el ajuste que lee los dos.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1 | `bootstrap.planificar` suma `@AGENTS.md`. Riesgo: ninguno | directa | hecha | `54e9571` |
| T2 | S2 | el texto de `graduar`. Riesgo: ninguno | directa | hecha | `54e9571` |
| T3 | S3 | la propuesta y el cierre del bootstrap. Riesgo: ninguno | directa | hecha | |

## Log

- **L1** (2026-12-24) De dónde sale: el segundo paso del plan de un juez independiente, después de medir que la línea basta también con un modelo pequeño ([el estudio](../estudios/linea-contra-regla.md)). El autor delegó esas decisiones («cada decisión puedes utilizar un juez…»).
- **L2** (2026-12-24) `graduar`, en tres sesiones reales con Sonnet 5.5 sobre un repo con solo `AGENTS.md`: las tres agregaron la línea ahí y ninguna creó un `CLAUDE.md`. Dos hablaron de «tu `CLAUDE.md`» antes de mirar, y una ofreció crearlo. El texto ahora dice «el que tenga ese repo».
- **L3** (2026-12-24) El bootstrap **dentro** de un repo con `AGENTS.md` sí lo apagaba. Con el `CLAUDE.md` que genera, una sesión real contesta que sus instrucciones no dicen lo que el `AGENTS.md` dice. Con `@AGENTS.md` al final, recibe los dos. El doctor ve la copia como editada, sin pedir nada.
- **Un error de montaje que conviene recordar:** en la carpeta temporal de Windows, una sesión de Claude Code no cargó ni `CLAUDE.md` ni `AGENTS.md`, y en `D:` sí. Las pruebas de instrucciones van fuera de la temporal.
- **L4** (2026-12-24) El Auditor frenó `da09f31`, con razón: con la instancia en una carpeta que tiene los repos adentro, el `AGENTS.md` de cada uno también se apaga, y las notas decían que no había que hacer nada. Una sesión real lo confirma: con `arriba/CLAUDE.md`, en `web/` no llega `web/AGENTS.md`. Importarlo desde arriba funciona, pero le cargaría a cada repo las reglas de los demás, así que se dice el ajuste en vez de importar.
- **L5** (2026-12-24) Publicado en la `0.57.0`: `c199938`, etiqueta `odd-ws--v0.57.0`, CI en verde en los 4 trabajos y ok final del Auditor.
- **L6** (2026-12-24) Tres cosas que dejó el Auditor, hechas después de publicar, en `feat/v058`. Salen con la próxima versión que haga falta.
  - **En `completo` nadie lo decía,** aunque las notas de la `0.57.0` dicen que el montaje avisa: el aviso salía solo en la propuesta en palabras. Ahora va también en los `avisos` del JSON, que ese perfil le pasa al usuario.
  - **Un `AGENTS.md` que ya estaba apagado** (hay un `CLAUDE.md` en su carpeta o más arriba) ya no sale entre las reglas que «el agente las lee».
  - **Las condiciones sin prueba** tienen la suya: 6 de 6 mutantes mueren. La resta de `creados` sobraba y se quitó.
