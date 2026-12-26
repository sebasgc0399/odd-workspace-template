# Lo que las pruebas no ven, y lo que la persona no se entera (R76)

**Objetivo:** cubrir los errores que hoy pasarían sin que ninguna prueba avise, quitar lo que nadie usa, y saber si los avisos de odd-ws le llegan a la persona. **Rama:** `feat/v068`, sobre la `0.67.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

## Specs

- **S1. Las 14 pruebas que faltan.** De 540 errores puestos al azar, 11 le habrían llegado a alguien sin que nada avisara, y cinco protecciones de los dos guards no tenían ninguna prueba. Cada una queda verde hoy y roja con su error.
- **S2. Las pruebas que fallan solas.** Un plazo se compara con margen, porque `(x + 60) - x` puede dar más de 60. Los topes fijos de dos pruebas aguantan una máquina cargada. Una prueba del guard ya no supone que el temporal está en `C:`. La del `git` nativo de `procesos` se quita: con carga, lo que afirma no se cumple, y la de al lado cubre lo que sí se usa. El límite queda dicho en `Doc/diseno.md`.
- **S3. Se quita lo que nadie usa.** 52 valores por defecto que ninguna llamada aprovecha, `config_loader.extensiones_sin_capa`, `guard_comandos.OPERADOR`, el `logica` de `writer_guard._resolver` y un `except` de más. No cambia nada que alguien pueda ver.
- **S4. Los avisos al abrir la sesión, ¿le llegan a la persona?** Van como contexto para el agente, que tiene que contarlos: una instancia sin aceptar, la configuración rota, un repo que falta, un hook que falló, una plantilla vieja. Primero se mide, con sesiones reales y el criterio escrito antes. Se mira aviso por aviso, y en los que dicen que algo no protege un solo silencio ya es motivo para actuar. El remedio que se prefiere es cambiar la frase («empieza tu respuesta con esta línea»), que sirve en los tres CLI. `systemMessage`, el canal directo de Claude Code, va solo si la frase no alcanza y si de verdad se ve, también en la extensión de VS Code. Un aviso que la persona ya vio y decidió dejar no se le repite en cada sesión.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1, S2, S3 | en línea: las pruebas ya estaban ensayadas | hecha |
| T2 | S4, la medición | delegada | en curso |
| T3 | S4, el cambio | según T2 | pendiente |

## Log

- **L1** (el autor, 2026-12-25, verbatim): «podemos mirar que otros frentes podemos hacerle una auditoria al proyecto».
- **L2** (2026-12-26): 540 errores al azar sobre todo el código, con la semilla escrita antes. De cada 100 que cambian algo, las pruebas cazan 93 (entre 90 y 96), 6 son detalles y 1 le llegaría a alguien. Donde más se escapan es en lo que pasa cuando algo sale mal: un archivo cortado, que falta o en otra unidad. El código de los 11 huecos está bien hoy.
- **L3, lo que no se hace.** Meter estos errores en el CI, ni perseguir los 55 detalles. Repetirlo a mano cada muchas versiones alcanza, y no sirve para comparar una versión con la siguiente: el intervalo es más ancho que cualquier mejora.
- **L4** (el Auditor, antes de medir S4): el criterio de «más de 1 de cada 10» juntaba avisos distintos y daba por bueno lo que no se puede probar con 10 sesiones: con 0 silencios en 10 todavía podría callarse 1 de cada 4 veces. Y el remedio pensado al principio puede no verse en la extensión de VS Code.
