# Commits rápidos y una puerta para publicar (R63)

Objetivo: que un commit chico no espere 15 minutos, sin que se publique algo que nadie probó entero. Rama `feat/r63-commits`. Viaja con la próxima versión, porque corrige una prueba de `plugin/shim`.
Pruebas con `tools/suites.py`, con Python 3.12 y 3.10.

## Specs

- **S1**: el commit corre las suites rápidas (30 s o menos la última vez), las que no se midieron y la de cada archivo tocado, por su nombre: sin grafo de imports ni lista a mano.
- **S2**: en el mismo cambio, el pre-push a `main` o a una etiqueta exige una corrida completa en verde de ese mismo árbol. Las demás ramas se empujan libres, para que el CI corra.
- **S3**: si en un mes dos defectos reales llegan al CI y el pre-commit completo los habría frenado, se vuelve a como estaba.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1, S2 | `tools/suites.py`, `tools/entrega.py` y `CONTRIBUTING.md`. Riesgo: ítem 5 (entrega) | directa | hecha | `83274ed` |

## Log

- **L1** (2026-12-23) El autor: «También evalúa, ahora recuerda que tienes autonomía, como qué cosas podemos refactorizar o mejorar», y después, «cada decisión puedes utilizar un juez que revise todos los frentes y criterios y recomendaciones de decisión tomar».
- **L2** (2026-12-23) La evaluación: 26 de las 89 suites son el 91 % del tiempo. Elegir por imports casi no ahorra, porque `comun.py` y `config_loader.py` alcanzan a 71 de 89.
- **L3** (2026-12-23) El juez, sin mi preferencia, descartó correr solo las rápidas: 88 de 131 commits tocan un módulo con suite lenta y entrarían sin su propia prueba. Simuló esta regla en esos 131: de 14,5 minutos a una mediana de 2,8, con media de 5,1. También encontró que nada comprobaba el «CI verde antes de publicar»: era costumbre, y ya hubo un CI en rojo varios días sin que nadie lo viera. Lo que se escapa del commit tiene cota: en 28 de esos 131 cambió una suite lenta sin su módulo.
- **L4** (2026-12-24) El primer commit con la regla nueva se frenó solo: en 3 minutos encontró una prueba en rojo, un texto que fija `corredores.test.ts`. Corregido, tardó 2 min 50 s. Los de la R62: 8 min 52 s el que toca 15 módulos, 58 s y 3 min 8 s los otros dos.
- **L5** (2026-12-24) El Auditor sobre `83274ed`: la puerta de `main` está bien, y el commit rápido dejaba afuera dos cosas, probadas con commits de verdad. Un archivo sin extensión con su suite (`plugin/plantillas/pre-commit`), y un módulo sin suite propia (`odd_ws/disparos.py`), que se prueba en las de otros. Ahora la suite se busca por el nombre sin extensión, y un `.py` o `.ts` sin suite propia corre todas: habría pasado en 5 de los últimos 129 commits. La prueba nueva mata el mutante de la segunda mirada del árbol. También anotó que el hook que corre es el del worktree desde donde se empuja: queda en `CONTRIBUTING.md`.
- **L6** (2026-12-24) La primera suite en rojo que el commit rápido no vio: cambió una frase de la skill `graduar`, y la prueba que la fija vive en `graduar.tests.py`, que es lenta. La frenó la corrida completa que pide `main`, antes de publicar. No cuenta para S3, porque era una prueba atrasada y no un defecto, pero es la forma más probable de que vuelva a pasar: un `.md` de una skill no tiene suite con su nombre.
