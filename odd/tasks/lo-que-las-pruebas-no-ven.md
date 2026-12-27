# Lo que las pruebas no ven, y lo que la persona no se entera (R76)

**Objetivo:** cubrir los errores que hoy pasarían sin que ninguna prueba avise, quitar lo que nadie usa, y saber si los avisos de odd-ws le llegan a la persona. **Rama:** `feat/v068`, sobre la `0.67.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

## Specs

- **S1. Las 14 pruebas que faltan.** De 540 errores puestos al azar, 11 le habrían llegado a alguien sin que nada avisara, y cinco protecciones de los dos guards no tenían ninguna prueba. Cada una queda verde hoy y roja con su error.
- **S2. Las pruebas que fallan solas.** Un plazo se compara con margen, porque `(x + 60) - x` puede dar más de 60. Los topes fijos de dos pruebas aguantan una máquina cargada. Una prueba del guard ya no supone que el temporal está en `C:`. La del `git` nativo de `procesos` se quita: con carga, lo que afirma no se cumple, y la de al lado cubre lo que sí se usa. El límite queda dicho en `Doc/diseno.md`.
- **S3. Se quita lo que nadie usa.** 52 valores por defecto que ninguna llamada aprovecha, `config_loader.extensiones_sin_capa`, `guard_comandos.OPERADOR`, el `logica` de `writer_guard._resolver` y un `except` de más. No cambia nada que alguien pueda ver.
- **S4. Los avisos que dicen que algo no protege le llegan a la persona.** Van como contexto para el agente, que tiene que contarlos. Primero se mide, con sesiones reales y el criterio escrito antes. Medido (L5): se pide decirlos «en el mensaje final de este turno», en los tres CLI, y una prueba exige la frase en cada uno. Un repo que falta se pide una vez, y otra si cambia el motivo o, más o menos, a la semana. No cambian las entregas pendientes ni las plantillas viejas, ni se usa `systemMessage`. En Pi, que manda ese texto en cada turno, se suma que no repita lo ya dicho.
- **S5. La configuración que se rompe en el turno.** Si el cambio entró por la terminal, hoy nadie lo dice hasta la sesión siguiente. El cierre lo dice una vez por sesión, también desde un repo aparte, y solo si el turno empezó con ella sana. Si el agente la arregla en esa vuelta, el cierre que sigue revisa el turno; el tercero deja cerrar. Si sigue rota, la foto se borra.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1, S2, S3 | en línea: las pruebas ya estaban ensayadas | hecha en `1c3656b` |
| T2 | S4, la medición | delegada | hecha: 85 sesiones |
| T3 | S4 y S5, el cambio | en línea: es una frase y un cierre | hecha en `d3dd86b`: rojo antes, verde después, 11 errores puestos a mano y los 11 cazados |

## Log

- **L1** (el autor, 2026-12-25, verbatim): «podemos mirar que otros frentes podemos hacerle una auditoria al proyecto».
- **L2** (2026-12-26): 540 errores al azar sobre todo el código, con la semilla escrita antes. De cada 100 que cambian algo, las pruebas cazan 93 (entre 90 y 96), 6 son detalles y 1 le llegaría a alguien. Donde más se escapan es en lo que pasa cuando algo sale mal: un archivo cortado, que falta o en otra unidad. El código de los 11 huecos está bien hoy.
- **L3, lo que no se hace.** Meter estos errores en el CI, ni perseguir los 55 detalles. Repetirlo a mano cada muchas versiones alcanza, y no sirve para comparar una versión con la siguiente: el intervalo es más ancho que cualquier mejora.
- **L4** (el Auditor, antes de medir S4): el criterio de «más de 1 de cada 10» juntaba avisos distintos y daba por bueno lo que no se puede probar con 10 sesiones: con 0 silencios en 10 todavía podría callarse 1 de cada 4 veces. Y el remedio pensado al principio puede no verse en la extensión de VS Code.
- **L5** (2026-12-26): 85 sesiones reales de Claude Code, con tres planes sellados antes de correr y dos jueces que no sabían qué texto miraban. Con el texto de la `0.67.0`, el aviso no llegó al mensaje final en 7 de 25. El de un repo que falta no pedía contarlo: 3 de 3 callados. Los otros, en un trabajo largo, a veces se decían antes de la primera herramienta y no al final. Con «en el mensaje final de este turno», 29 de 29; falla, a lo sumo, 1 de cada 10, con los cinco avisos juntos. `systemMessage` no lo recibe la extensión de VS Code al abrir la sesión.
- **L6, lo que falta medir.** Codex y Pi con un modelo, y los tres avisos de la misma forma que no entraron: la lista rota, el registro y la configuración rota abriendo en la instancia. Los dos últimos no pedían contarlo.
- **L7** (el Auditor, antes de T3): un repo que falta es normal en un equipo, y la frase lo volvía pesado en cada sesión; las entregas pendientes quedan como estaban; la prueba mira lo que sale por el hook, no solo los textos. No se hizo igual con la instancia sin aceptar: con el texto de antes ya se decía en 5 de 6, así que alternar los dos textos no la callaría. Que el aviso diga también cómo decir que no espera a que alguien lo viva.
- **L8** (2026-12-26, con el código de T3): seis sesiones reales. En cuatro, la configuración se rompió en el turno y el cambio entró por la terminal: las cuatro lo dijeron al cerrar, sin tocar el archivo, porque no lo habían cambiado ellas. En dos seguidas con un repo que falta, la primera lo contó y la segunda no. El costo del aviso al cerrar: pasa a ser el último mensaje, y el resumen del trabajo queda en el de antes.
- **L9** (el Auditor, sobre `a2e65bf`): el código, bien en todo lo que probó, también con dos sesiones a la vez y desde un repo aparte. Tres frases de las notas prometían de más y quedaron corregidas. Ya era así antes: si la configuración desaparece a mitad del turno, por cambiar a una rama sin odd-ws, el cierre calla y la foto queda.
