# Una corrección se vuelve regla con un solo sí (R55)

Objetivo: que lo que promete el titular sea lo más fácil de hacer. Rama `feat/r55-un-solo-si`, versión `0.52.0`.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10 (el mínimo).

## Specs

Las citas de S1 a S5 son del alcance que propuso el Auditor y aprobó el autor (L1).

- **S1**: «`graduar` se explica sola, con un ejemplo de regla y sin lo que no usa.»
- **S2**: «Un comando que ensaya la regla, la escribe y commitea. `cerrar` lo usa en lugar del script copiado.»
- **S3**: «Vale el error corregido antes del commit.» Hoy, «en un archivo nuevo sale con 1 y sugiere `--commit`, que no aplica. En uno que ya existía sale con 0 y ofrece una línea vecina que no tiene el error».
- **S4**: «`controles` por defecto y `completo` a pedido; el inicio rápido termina en la primera regla.» Vale para instancias nuevas: una que ya existe no cambia de perfil.
- **S5**: «Los mensajes de H1 y H5.» H1 es el de S3. H5: «`TS-01 archivos=0 aciertos=0` se lee como un corpus vacío, y quiere decir que no hubo aciertos en 3 archivos».

### El diseño de S1 a S3 (del orquestador)

- **El comando** es `plugin/scripts/graduar.py`. Sin `--aplicar` ensaya y no escribe nada en la instancia; con `--aplicar` escribe y commitea; con `--aplicar --sin-commit` escribe y deja el commit a quien lo llama (`cerrar`, que junta varias filas en su commit de cierre).

  ```text
  graduar.py --capa <capa> --regla <archivo> --resumen <texto> --motivo <texto>
             [--destino chequeo|pasiva|guard|skill|reviewer-PR|criterios|evidencia|descarte]   (chequeo por defecto)
             [--severidad CRITICAL|WARNING|SUGGESTION] [--tipo CE] [--numeros "a;b"]
             [--incidente <repo>:<ruta>@<hash>:<ini>-<fin> | --origen <origen>] [--evidencia <texto>]
             [--repo <repo>] [--legado <grupo>[,<grupo>]] [--aplicar [--sin-commit]]
  ```
- **`--regla`** es un archivo con la palabra `ID` donde va el id, que pone el comando. Para `chequeo`, una clase con `id = ID`, que se agrega al final de `verificar_<capa>.py` con su `REGLAS += (…,)`; nada de lo que ya está en el módulo cambia. Para `pasiva`, el texto, que entra al final del bloque `no-negociables` de la skill de la capa. Para `guard`, un objeto JSON sin `id`, que entra al final de `guards.json`. Para los demás destinos el comando agrega la fila y la evidencia y dice el id: el texto lo ubica el agente.
- **El ensayo** arma en una carpeta temporal los archivos como van a quedar, corre los dos chequeos de `matriz.py` y la calibración, y dice en pocas líneas: el id, **el error tal cual** (el texto del sembrado), si la regla lo atrapa, si salta en el código que ya está y en cuántos archivos miró, qué archivos cambia y el commit. Eso es lo que ve la persona antes de su único sí.
- **Con `--aplicar`** repite el ensayo desde el estado de ese momento y copia el resultado. Si algo falla, el commit incluido, deja los archivos y el índice como estaban. No arranca si uno de esos archivos tiene cambios sin commitear que no son suyos.
- **El corpus** es el de la última calibración de la capa, si hay una, para no cambiarle la medición a las otras reglas; si no, el repo de `--repo`, o el único de la capa.
- **El incidente.** Si el error llegó a un commit, su ubicación de git sigue siendo la preferida (`--incidente`): es el sembrado y el origen. Si no llegó, el sembrado es el texto de la sesión y el origen es `sesion:<AAAA-MM-DD>`, una forma nueva de la columna `origen`. Lo que se cede: hoy git garantiza que el error no se inventó a la medida de la regla; con el texto de la sesión, lo garantiza la persona, que ve la línea exacta en el sí.

Para todas: lo que no piden no cambia. El motor (calibración, línea base, disputas, hooks) no cambia. Un archivo que se commitea cambia solo de forma aditiva y los de antes se leen igual.

Lo que el Auditor avisó que va a mirar: repetir sus dos pruebas con un agente nuevo, y que las instancias que ya existen no cambien de perfil.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | todas | el documento y la R55 en la hoja de ruta | inline | en curso | |
| T2 | S1, S2, S3, S5 | `graduar.py`, la skill, `matriz.md` y `cerrar`, los dos mensajes. Riesgo: ítem 3 (una forma nueva de `origen`, un mensaje que cambia) e ítem 1 (escribe y commitea en la instancia), con verificador independiente | writer A, en su worktree, en paralelo con T3 (dos unidades con superficies separadas, de varios archivos cada una) | pendiente | |
| T3 | S4 | `controles` por defecto, su plantilla y el inicio rápido. Riesgo: ítem 3 (lo que propone el bootstrap), con el mismo verificador | writer B, en su worktree | pendiente | |
| T4 | todas | la prueba con agentes nuevos: una corrección antes del commit y una después | orquestador | pendiente | |
| T5 | todas | la versión `0.52.0`, el Auditor y la publicación | inline | pendiente | |

## Log

- **L1** (2026-12-22) El alcance, del autor. Al Auditor: «Sigue con la auditoria para mejorarlo con el objetivo de simplificación y mejora de experiencia de usuario» y «Sí, pásale la propuesta a Roadmap para la 0.52.0». A mí, con el alcance a la vista: «Hazla y publícala (Recomendado)». Misma regla: el ok final del Auditor y el CI verde en los 4 jobs; antes de la `0.53.0` se vuelve a preguntar.
- **L2** (2026-12-22) La base es `5db11a1` (la `0.51.0` publicada más los docs de su cierre). El Auditor recorrió la `0.51.0` como una persona nueva y armó un prototipo: 5.020 palabras de instrucciones contra 414, 16 pasos contra 5 y 5 síes contra 1, con una corrida de cada uno. Se usa como idea y no como código: no cubre guards, reglas que no son chequeo, legado, otros CLI ni dos sesiones a la vez, y no deshace lo escrito si algo falla. Decisiones del orquestador:
  - **`REGLAS += (…,)` al final del módulo,** y no editar la tupla del principio: no hay que entender el módulo, sirve con una tupla o una lista, y el diff solo agrega.
  - **`sesion:<fecha>` como origen.** `memoria:<slug>` pasa la validación pero no dice la verdad. Un plugin anterior marca esa fila como mal formada en `matriz.py` y no la nombra al cargar la capa; el chequeo corre igual, porque lo lee del módulo.
  - **`mold_source`, la plantilla `capa.md` y la reescritura de los docs quedan fuera:** `capa.md` les pediría a todos fusionar una plantilla, y los docs son la idea 7 de [complejidad](../estudios/complejidad.md).
