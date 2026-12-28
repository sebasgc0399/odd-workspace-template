# Quitar y congelar (R85)

**Objetivo:** la decisión 4 del debate: odd-ws queda más chico, sin que nadie pierda nada al actualizar. **Rama:** `feat/quitar-y-congelar`, sobre la `0.74.1`. **Entrega:** una sola versión. **Pruebas:** `python tools/suites.py <suite>` por archivo, todas al final, y el CI de Linux y macOS.

## Specs

- **S1. Sale `/odd-ws:eval-reviewers`.** Se van la skill, `puntuar.py`, `auditar_lecturas.py` y sus pruebas, y ningún texto vigente la nombra (README, `Doc/`, skills, plantillas). El `CHANGELOG`, `odd/` y el historial de las plantillas no se tocan.
  - **S1.1.** `/odd-ws:cerrar` ya no se detiene por un caso del modo sombra sin puntuar: su paso 3 deja de ser ese. Los demás pasos conservan su número.
  - **S1.2.** Una carpeta `<fecha>-sombra/` que ya exista en un ticket queda entera, como hoy: `podar_revision.py` no la toca y no cuenta como ronda.
  - **S1.3.** `/odd-ws:revisar`, `rescatar.py`, `tapar.py`, la poda, la fricción y el costo por revisor siguen igual.
- **S2. Sale el modo `"todo"` de `porque_al_editar`.** Quedan `"indice"` (por defecto) y `"apagado"`.
  - **S2.1.** Una instancia con `"porque_al_editar": "todo"` sigue funcionando: corre como `"indice"`, sin error ni FALTA en el doctor ni en `bootstrap`.
  - **S2.2.** La pregunta antes de tocar una desviación conocida se queda igual, en los tres programas.
  - **S2.3.** Después de editar ya no llega el porqué de las líneas reemplazadas, y ese hook ya no corre `git blame` para eso (el que descarta los hallazgos de líneas que ya venían de antes se queda). Las reglas de la capa siguen igual, con los mismos textos.
  - **S2.4.** Otro valor inválido se rechaza como hoy, y el mensaje nombra los dos que quedan.
- **S3. `enlaces` se congela, no se quita.** No se toca su código.
- **S4. Codex, Pi y los agentes que escriben se marcan como experimentales** en el README y en la página: reciben solo arreglos.
- **S5. Las tres instancias reales del autor se actualizan sin perder nada,** probado en copias: mismos archivos, el doctor sin FALTA nueva y la misma respuesta de los hooks a una edición y a un comando.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S2 | un writer, en paralelo con T2 | hecha (`75ed6f5`) |
| T2 | S1 | un writer, en paralelo con T1 | hecha (`75ed6f5`) |
| T3 | S4, README, `Doc/uso.md`, `Doc/actualizar.md`, página | en línea | hecha (`75ed6f5` y el commit de la versión) |
| T4 | S5 | tres verificadores, uno por instancia, y uno que ataca el conjunto | hecha (L4) |

## Log

- **L1** (el autor, 2026-12-28, verbatim): «Decisión 4: va antes de la 2. `enlaces` se congela, no se quita, hasta que responda quien lo pidió.» «Límite de preparación: las decisiones 4 y 1 salen en máximo dos versiones. Lo que no quepa, espera.» La decisión que aprobó dice: «Salen `eval-reviewers` y el modo `"todo"` del porqué al editar. La pregunta antes de tocar una desviación conocida se queda.» «Codex, Pi y los agentes que escriben reciben solo arreglos, y el README los marca como experimentales.» «Lista cuando: las tres instancias reales se actualizan sin perder nada.»
- **L2, por qué dos writers** (2026-12-28): T1 y T2 no comparten archivos y cada uno pasa de 500 líneas entre código y pruebas.
- **L3, lo que se queda** (2026-12-28): `rescatar.py` sigue guardando qué leyó cada revisor (`.lecturas.json`, `.prompt.txt`, `.comandos.json`) aunque ya nada lo puntúe. Sirve para mirar a mano por qué un revisor dijo algo, no entra a los commits y la poda lo saca al cerrar. Quitarlo es otra decisión.
- **L4, las tres instancias reales** (2026-12-28): cada una en una copia, actualizada desde la versión que tenía. Mismos archivos, ninguna FALTA nueva en el doctor y la misma respuesta de los hooks de la `0.74.0`, salvo un borrado por PowerShell que desde la `0.74.1` se frena. Los originales quedaron intactos. Lo que salió: un `CLAUDE.md` editado que no se fusiona sigue nombrando `/odd-ws:eval-reviewers`, y nada lo dice; quedó como una fila de `Doc/actualizar.md`. Se repitió en las tres con el árbol final, que ya lee las rutas largas de Windows, contra la `0.74.1`: 545 comparaciones y ninguna diferencia sin explicar. Ahí salió un resto del mismo hueco, la carpeta de trabajo escrita larga, y se cerró en `eventos.py` con su prueba.
