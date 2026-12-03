# Medir antes de construir: la política de huecos, la regla que declara su ayudante, el contador de disparos, el porqué de lo que no es chequeo y el diagnóstico (R29)

Objetivo: medir si odd-ws cumple su promesa antes de construir la línea base: un criterio para cerrar huecos del guard, que una regla no calle sin su ayudante, contar qué hace cada regla después de graduarse, anotar por qué una fila no es chequeo y clasificar con números treinta filas `skill` de la instancia de la que nació odd-ws.
Rama: `feat/medir-antes-de-construir`, en `D:/Project/odd-ws-wt/medir-antes-de-construir`, desde `main` (`47420b2`). Entrega: un commit por unidad; I112 en su propio commit y con verificador. Sale en la `0.27.0`, que se publica sola con el ok final del auditor y el CI en verde (L1).
Pruebas: `python plugin/scripts/<script>.tests.py` y `python tools/<herramienta>.tests.py` (en Linux y macOS, `python3`), y `node --test plugin/shim/*.test.ts`. El pre-commit corre todas las suites.

## Specs

El origen es la revisión externa del 2026-12-01 ([linea-base-y-ancla](../estudios/linea-base-y-ancla.md)) y el plan que aprobó el autor el 2026-12-03 (L1). Cada spec cita su fila del roadmap. Lo marcado como **decisión de diseño** sale del mapa del código y queda en el Log.

- **S1** (I111). «Un hueco del guard se cierra si apareció en uso real, si cerrarlo es barato o si lo que deja pasar es irreversible, como un push forzado o un borrado.» Con la política se vuelven a mirar I109 e I110.
- **S2** (I112). «Una regla que usa ScriptDom calla sin el ayudante.» «Cada regla declara su ayudante en `REGLAS` (`requiere=("scriptdom",)`), la calibración lo guarda, y el doctor da NO APLICA si ninguna regla lo usa y FALTA si alguna lo usa y falta.»
- **S3** (I113). «Contar los disparos de cada regla después de graduarse: avisó, bloqueó, el agente lo corrigió en la edición siguiente o se abrió una disputa.» «La clave es la de los writers, `<sesión>/<agente>`, porque los subagentes comparten el `session_id`; va fuera de `.claude/estado/`, que se poda a los 7 días.»
- **S4** (I114). «Al graduar a algo que no es chequeo, anotar por qué: (a) no es determinista, (b) lo sería pero sin AST es caro, (c) lo sería pero el legado no la deja calibrar, (d) podría ser chequeo y queda pendiente, (e) es conocimiento para escribir, como un molde o un catálogo.» «Un prefijo del `motivo`, con la misma convención que `reemplazada por`, sin columna nueva. La instrucción va en `cerrar/references/matriz.md`, no en el núcleo.»
- **S5** (I115). «Treinta filas `skill` al azar de la instancia de la que nació odd-ws, donde 23 de 261 filas son `chequeo`, clasificadas con las categorías de I114.» «(c) se decide con un número: cuántos archivos del legado cumplen y cuántos no, y un «0 no cumplen» cuenta solo si el mismo comando encontró antes un caso conocido que no cumple. Sin número, la fila queda «sin medir»; si la mayoría queda así, es «no concluyente».» En el repo público va solo el agregado, sin nombres de la instancia; el detalle fila por fila se queda en la instancia.
- **S6** (la versión). El CHANGELOG de la `0.27.0`, la versión en los archivos que la llevan, el roadmap y `huellas.json`. Después, el verificador de I112 y la auditoría. Se publica con el ok final del auditor y el CI en verde en los tres sistemas.

## Tareas

| ID | Specs | Qué | Ruta | Estado | Commit |
|----|-------|-----|------|--------|--------|
| T0 | todas | Este documento, su espejo en engram y R29 a R32 en el roadmap | inline | hecha | `57ceb47` |
| T1 | S1 | La política de huecos del guard | inline | hecha (L2) | el commit de T1, T2 y T5 |
| T2 | S4 | El porqué de lo que no es chequeo | inline | hecha (L3) | el commit de T1, T2 y T5 |
| T3 | S2 | La regla que declara su ayudante | inline; verificador delegado (alto riesgo: la calibración) | pendiente | |
| T4 | S3 | El contador de disparos | inline | pendiente | |
| T5 | S5 | El diagnóstico de las filas `skill` | investigación delegada (lee el legado de la instancia, solo lectura) | hecha (L4) | el commit de T1, T2 y T5 |
| T6 | S6 | El CHANGELOG, la versión, el verificador y la auditoría | docs inline; verificador delegado | pendiente | |

## Log

- **L1** (2026-12-03) El autor aprobó el orden R29 a R32 y la publicación en loop: «Si me parece bien  que publique cada versión sola cuando el Auditor dé el ok y el CI esté verde / Tienes tambien mi ok para publicar / asi que yo me ire a mi casa asi que te dejare con libertad».
- **L2** (2026-12-03) T1: la política va como un punto debajo del modelo de amenaza del guard de comandos, en `Doc/diseno.md`, con las tres condiciones de la fila y el costo de cerrar (B4 y B5 de la `0.25.0`). R30 la aplica a I109 e I110. Ruta de los commits: el pre-commit tarda unos 40 minutos en Windows, así que T1, T2 y T5, que son chicas y no tocan nada de alto riesgo, van en un commit. I112 va solo, como pide la fila.
- **L3** (2026-12-03) T2, **decisión de diseño:** el prefijo `(a)` a `(e)` se lee como `reemplazada por`: solo al comienzo del `motivo`, sin distinguir mayúsculas, y seguido de un espacio, un signo o el final (`(d)escartada` no cuenta). `--destinos` da una `FALLA` si la marca está en una fila `chequeo`, que es una contradicción, igual que `reemplazada por` en una fila que no es `descarte`. No se exige en las otras filas: las matrices que ya existen no la tienen, y exigirla rompería todas las instancias. RED: `test_el_porque_de_lo_que_no_es_chequeo_en_una_fila_chequeo_falla` falló (salía 0); la prueba de lo que no cambia pasaba antes y pasa después. `matriz.tests.py` 74/74 y `memorias.tests.py` 43/43.
- **L4** (2026-12-03) T5: el diagnóstico lo hizo un trabajador delegado, de solo lectura sobre los tres repos de la instancia. El detalle queda en la instancia y el agregado en §9 de `linea-base-y-ancla.md`. Domina (a) más (e) (18 de 30), pero (c) son 8 de las 10 filas deterministas. Revisión del orquestador: los 30 casos del archivo privado suman 11, 2, 8, 2 y 7, y el control positivo de una fila (c) se repitió y encontró la misma línea. Lo que sigue (I116 e I117, I121 o I120) pasa a «Esperando» con la decisión del autor, y R30 sigue en la cola.
