# La presentación (R35)

Objetivo: que quien llega al repo entienda en el README lo que odd-ws hace de distinto, la corrección que se vuelve chequeo y la calibración que la respalda, antes que los extras.
Rama: `feat/r35-presentacion`, en `D:/Project/odd-ws-wt/r35`, desde la `0.31.0` (`a51dc62`). Entrega: un commit por unidad; versión prevista `0.33.0`, después de la `0.32.0` (R34).
Pruebas: las suites que leen el README y los documentos (`python tools/entrega.tests.py` y las que el pre-commit corra); el chequeo de la entrega exige que el README y la página digan la versión y los mismos requisitos.

## Specs

- **S1** (I120, el README). «La presentación: el README con el núcleo («la corrección se vuelve chequeo») y la calibración arriba y los extras después». El porqué, de la misma fila: «La calibración (el sembrado como control positivo y el corpus como negativo) es lo más fuerte del proyecto y hoy no aparece en el README.»
- **S2** (I120, el documento del porqué). «un documento corto del porqué (los principios, D1 a D6 y el modelo de calibración) aparte de la especificación de `Doc/diseno.md`». El dato: «Los principios de `Doc/diseno.md` (su sección 2) ocupan 8 de sus 1767 líneas; la especificación (la sección 4), unas 1570.»
- **S3** (I120, el CHANGELOG). «y «Lo que cambia para ti» escrito para alguien que no conoce las tripas, revisado por el auditor antes de cada versión.» Desde esta versión, «Lo que cambia para ti» se escribe para ese lector, y el pedido de auditoría lo nombra como punto a revisar.

Restricciones: el README conserva la instalación, la tabla de requisitos y la «Versión actual» que el chequeo de la entrega exige (`tools/entrega.py`); los enlaces internos siguen resolviendo; no se agregan capacidades que odd-ws no tiene. La línea base de R34 se menciona solo cuando esté publicada.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1, S2 | El README reordenado y el documento del porqué | delegada (respaldo de contexto) | hecha (L2) | el commit `docs(readme): la correccion que se vuelve chequeo y la calibracion van primero` |
| T2 | S3 | La pauta de «Lo que cambia para ti» y la versión `0.33.0` | inline, después de publicar la `0.32.0` | pauta escrita; la versión espera a R36 (L3) | |

## Log

- **L1** (2026-12-05) El pedido del autor, textual: «Si deberia ser priero luego la presentacion dejalo anotado» (R35 después de R34) y «trabaja con worktress para que avancemos mas rapido». R35 se escribe en paralelo con R34 y se publica después de ella.
- **L2** (2026-12-05) T1, del writer. El README abre con «La corrección se vuelve chequeo» (el diagrama y el ciclo) y una sección nueva, «La calibración decide qué bloquea» (el sembrado como control positivo y el corpus como negativo); «Así se ve un bloqueo» baja a «Qué te da»; Instalación, Las skills, Junto a gentle-ai y engram y Dónde funciona quedan byte a byte iguales. `Doc/porque.md` (nuevo, 42 líneas) cuenta D1, D2, D3 y D6 y el modelo de calibración: D4 y D5 nunca existieron en `Doc/diseno.md` (eran specs de la tarea de paquetes). `Doc/diseno.md` dice arriba que es la especificación y enlaza el porqué; `CONTRIBUTING.md` lo nombra. Chequeos: entrega 45/45, barrido 37/37, registro (tuteo) 8/8, el chequeo de la entrega del pre-push contra la página sin problemas, 97 enlaces internos sin rotos. Pendiente al rebasar sobre la `0.32.0`: releer la regla de «0 aciertos en bloqueo» y la huella, que R34 cambia. Siguiente: T2 después de publicar la `0.32.0`.
- **L3** (2026-12-06) La `0.32.0` está publicada (`d41df38`), así que R35 se integra sobre ella en `feat/integra-0.33.0` (la unión con `feat/r35-presentacion` salió sin conflictos). Lo pendiente de L2: el README y `Doc/porque.md` decían que la regla tiene que dar 0 aciertos en bloqueo en el corpus; ahora dicen que los aciertos en código viejo se aceptan como legado (la línea base) y la regla bloquea solo lo nuevo. `Doc/porque.md` decía «la huella del código de la regla»: es la del módulo de la capa, y editar una regla descalibra todas las de su capa (la huella por regla quedó en I124). T2, la pauta de S3: `CONTRIBUTING.md` («Cómo se escriben las notas») dice para quién se escribe «Lo que cambia para ti», con qué palabras, qué baja al detalle técnico y que el auditor lo revisa con esa vara antes de publicar. La versión `0.33.0` espera a R36, que el roadmap pone antes de publicar R35 para que la presentación lo cuente, y R36 tiene una decisión abierta del autor: quién lleva el seguimiento, los tickets de la instancia o los documentos de `odd/tasks/`. Siguiente: integrar `fix/seguimientos-linea-base` cuando tenga su commit, y la decisión de R36.
