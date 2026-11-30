# Cerrar y medir: el rescate que no pisa, los solapes claros, las memorias clasificadas, el puente a un repo propio y el núcleo de `cerrar` con aire (R28)

Objetivo: cerrar los seguimientos chicos de la medición de `revisar` y de los writers, darle a `cerrar memorias` la regla de los hechos, las decisiones y los comportamientos, decir con claridad que un doc de un repo no es un destino de `cerrar`, y liberar bytes del núcleo de `cerrar` para la O1 de las reglas que cambian.
Rama: `feat/cerrar-y-medir`, en `D:/Project/odd-ws-wt/cerrar-y-medir`, desde `docs/roadmap-i108` (la `0.24.0` más la fila I108). Antes de cerrarla, la rama integra la `0.25.0` publicada. Entrega: un commit por unidad. Sale en la `0.26.0`, que se publica después de la `0.25.0` y antes del video del primer ticket; I71, el mapa de escenas, sale de esta versión porque se arma con ese video (L3).
Pruebas: `python plugin/scripts/<script>.tests.py` y `python tools/<herramienta>.tests.py` (en Linux y macOS, `python3`), y `node --test plugin/shim/*.test.ts`. El pre-commit corre todas las suites, con el `GIT_INDEX_FILE` del commit en el entorno.

## Specs

El origen es el plan que aprobó el autor (L1), salido del dimensionamiento del 2026-11-29 (engram `odd-ws/dimensionamiento-ideas-2026-11-29`). Cada spec cita su fila del roadmap o de su documento. Lo marcado como **decisión de diseño** sale del mapa del explorador (L2), y queda a ratificar por el autor.

- **S1** (F3, de `costo-de-revisar`). «Seguimiento: un rescate posterior desde otra sesión pisa con `null` un `orquestador` que estaba bien»
  - **Decisión de diseño:** `rescatar.py` recuerda el `orquestador` anterior de `costo.json` junto con las `corridas`; si la medición nueva da `null` y la anterior no, se queda la anterior y el aviso lo dice. Un valor nuevo que no es `null` gana, como hoy.
  - Fuera: la segunda mitad de F3, «además, `costo.json` no guarda el modo que propuso el triaje», sigue anotada.
- **S2** (I105). «Los milisegundos de `--desde` no se ven en la cabecera, dos writers con el mismo id en sesiones distintas salen iguales, una `--sesion` que no existe sale con 0 sin aviso, y el código de salida es 0 aunque haya «sin datos».»
  - **Decisión de diseño:**
    - `--desde` se corta al segundo, así que la cabecera y la ventana dicen lo mismo, y se cumple «`--desde` incluye el segundo exacto» de `Doc/diseno.md`.
    - La sesión aparece delante del id solo cuando el mismo id sale en más de una sesión.
    - Una `--sesion` sin carpeta da un aviso y no un error, porque una sesión sin writers tampoco tiene carpeta y no se distinguen.
    - «Sin datos» sale con 1, como un solape. Esto da vuelta la decisión escrita en `Doc/diseno.md` («0 sin solapes (aunque haya «sin datos»…)»), como pide la fila.
- **S3** (I6, solo texto). «La regla del capítulo, en la que los hechos van a la búsqueda, las decisiones a la memoria y los comportamientos a las skills, aplicada en `cerrar memorias` para elegir el destino de cada una.»
  - **Decisión de diseño:** el texto va en `plugin/skills/cerrar/references/memorias.md`, en la cabeza de M3 y en la fila del triaje: el comportamiento va a una fila de la matriz, el hecho queda «sin fila» para la búsqueda, y la decisión se queda en la memoria como `vista`. No cambia lo que marca `memorias.py`.
- **S4** (I38, el parche y un estudio corto). «`cerrar` solo gradúa a la instancia, y un writer recibió la premisa contraria; la tarea quedó bloqueada. Al cerrar, el agente igual graduó a un doc del repo en una rama sin mergear, y el ticket quedó `graduado` sin que nada lo verificara.»
  - **Decisión de diseño:** una sección en `references/entrega.md` dice que un doc de un repo no es un destino de `cerrar`, y una línea corta en la fila «Conocimiento de dominio» del paso 2 del núcleo la nombra, con los bytes que libera S5. El estudio va en `odd/estudios/graduar-a-un-repo-propio.md`.
- **S5** (liberar bytes del núcleo de `cerrar`). «O1 necesita antes liberar bytes del núcleo de `cerrar`, que está a 1 byte del tope.»
  - **Decisión de diseño:** los chequeos de `matriz.py` del paso 5 y sus códigos pasan a `references/matriz.md`, con una frase en el núcleo; libera unos 350 bytes. O1 no entra en esta versión.
- **S6** (la versión). El CHANGELOG de la `0.26.0`, la versión en los dos `plugin.json`, en `package.json`, el README y `Doc/`, el roadmap y `huellas.json`. Después, un verificador independiente y la auditoría. Se publica después de la `0.25.0`, con el ok del autor, el ok final del auditor y el CI en verde.

## Tareas

| ID | Specs | Qué | Ruta | Estado | Commit |
|----|-------|-----|------|--------|--------|
| T0 | todas | Este documento, su espejo en engram y R28 en el roadmap | inline | pendiente | |
| T1 | S1 | El rescate que no pisa | writer de la `0.26.0` (motivo: respaldo del contexto largo, el orquestador lleva la `0.25.0` en paralelo) | pendiente | |
| T2 | S2 | Los solapes claros | el mismo writer, después de T1 | pendiente | |
| T3 | S5, S4, S3 | El núcleo de `cerrar` con aire, el puente y las memorias, en ese orden | el mismo writer, después de T2 (un solo dueño de `plugin/skills/cerrar/**`) | pendiente | |
| T4 | S6 | El CHANGELOG, la versión, el verificador y la auditoría | docs inline; verificador delegado | pendiente | |

## Log

- **L1** (2026-11-29) El autor aprobó el plan del dimensionamiento: «Sí, va ese plan Aparte Gemini me hizo esta observacion "El peso acumulado del guard en git commit: En la 0.23.0 mediste ~0,2 s extra sin recibo y ~0,5 s con recibo abierto. Es totalmente aceptable hoy, pero vale la pena mantenerlo vigilado si en el futuro le sumas más chequeos al mismo hook."»
  - Y dejó la noche de trabajo: «como vamos con el commit, por cierto ya te voy a dejar trabajar toda la noche ya me ire a dormir».
- **L2** (2026-11-29) El mapa del explorador, sobre `222cf82`.
  - **F3 se reproduce:** `escribir_costo` conserva las `corridas` anteriores, pero mide de nuevo el `orquestador` y escribe `null` encima.
  - **El núcleo de `cerrar` no tiene un solo byte:** 13311 contra un `< 13312` estricto, y cada archivo de `references/` tiene que estar nombrado en el núcleo, así que una reference nueva cuesta bytes.
  - **Los choques:** `CHANGELOG.md`, `odd/roadmap.md`, `Doc/diseno.md` y `Doc/uso.md` los toca el orquestador al final; `plugin/skills/cerrar/**` tiene un solo dueño.
- **L3** (2026-11-30) El verificador, las advertencias y el orden de publicación.
  - **El verificador independiente**, sobre el árbol de trabajo contra `db45f06`: S1 a S5 pasan, sin bloqueantes, y las suites en verde.
  - **Dos advertencias, corregidas:** el ejemplo «cuánto mide» de un hecho en M3 contradecía al núcleo, donde una medición es una fila `evidencia`, y salió; y cinco textos decían que en Pi y Codex `orquestador` siempre queda en `null` (la ayuda de `--costo`, `Doc/diseno.md` y `revisar/references/hosts.md`), y ahora dicen que se conserva la medición anterior si la había.
  - **El autor, sobre el orden:** «Pero la idea es publicar la 0.25.0 y 0.26.0 y luego el video». La `0.26.0` se publica después de la `0.25.0`, e I71 sale de esta versión: queda para después del video, con el que se arma.
