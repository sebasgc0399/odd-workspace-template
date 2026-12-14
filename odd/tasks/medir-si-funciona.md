# Medir si funciona (R51)

Objetivo: que odd-ws pueda decir con cifras si sus reglas funcionan: el denominador de las ediciones verificadas, los bloqueos y las preguntas del guard, los escapes desde la recalibración y la recaída en `cerrar` (I200); y que el README y la página digan la proporción de lo graduado que llega a chequeo y qué da el primer día (I201). Rama `feat/r51-medir-si-funciona`, versión `0.49.0`.
Entrega: un commit por unidad y el de la versión. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10 (el mínimo).

## Specs

- **S1** (I200, el denominador): «el denominador (las ediciones limpias)». Origen: «No hay denominador: las ediciones limpias no se anotan, y los bloqueos del guard tampoco. I113 prometió una cifra publicada que nunca salió.»
  - Decisión del orquestador (L2): `verificar_capa` anota una línea `edicion` por cada edición que verificó de verdad (la capa tiene chequeo y el chequeo corrió entero), con cuántas reglas dispararon (`n`, 0 si quedó limpia). Una edición que no se verificó (sin capa, sin módulo, sin diff) no se anota. Todas las líneas de `disparos.jsonl` suman el `host`.
  - `reglas.py --disparos` dice, por capa, cuántas ediciones se verificaron y cuántas quedaron limpias. Con un registro sin líneas `edicion` (anterior a la `0.49.0`) lo dice en vez de dar un cero.
- **S2** (I200, el guard): «el registro de los bloqueos del guard». Origen: el de S1, y de O8 de la segunda revisión externa: los guards no se miden.
  - Decisión del orquestador (L2): `bloqueos.jsonl` ya anota los bloqueos de `guard_comandos` (I184). Suma las preguntas, también las de los guards propios de `guards.json`, con un campo `accion` (`bloqueo` o `pregunta`, lo que el host hizo de verdad: en Codex, y en Pi sin pantalla, una pregunta es un bloqueo). Una línea sin `accion` (anterior) es un bloqueo.
  - La propuesta de `revisar_turno` («`guard_comandos` bloqueó lo mismo dos veces») sigue contando solo los bloqueos.
  - Un resumen por clave y por host, desde el primer `momento`, que lee `bloqueos.jsonl` y `bloqueos.1.jsonl`.
- **S3** (I200, los escapes): «La métrica de escapes (desde `linea-base.json` y la recalibración)».
  - Decisión del orquestador (L2): al recalibrar una capa que ya tenía calibración (`reglas.py --calibrar <capa> <carpeta> --guardar`), un escape es un acierto en bloqueo del corpus que no estaba en la línea base anterior, de una regla que ya estaba calibrada: el código entró al repo con la regla ya puesta. La recalibración los dice por regla, con la fecha de la calibración anterior, y los anota en `.claude/registro/escapes.jsonl`, que se commitea con la calibración. Ni `calibracion.json` ni `linea-base.json` cambian de forma.
- **S4** (I200, la recaída): «la recaída en `cerrar`».
  - Decisión del orquestador (L2): en `reglas.py --friccion <ticket>`, un hallazgo de la revisión del ticket que cita el ID de una regla viva de la matriz es una recaída: la regla ya existía y el problema volvió. `--friccion` las cuenta y las nombra por regla, y `cerrar` las muestra en la fricción y propone, por regla, evaluar un destino más fuerte, sin cambiar nada solo. El núcleo de `cerrar` no crece (le quedan 2 bytes): el texto va a su reference.
- **S5** (I201): «**El README y la página dicen la proporción.** Cuánto de lo graduado llega a chequeo y qué da odd-ws el primer día.» Origen: «En dos instancias reales, el 26 % y el 9 % de las filas vivas de la matriz son chequeo. El README se acotó en la `0.38.0` pero no da la proporción, y la página solo muestra el caso favorable.»
  - Decisión del orquestador (L2): un comando que cuenta las filas vivas de la matriz por destino, cuántas de `chequeo` pueden bloquear según su calibración, y cuántas salieron de la siembra y cuántas de una corrección. Con él se miden las instancias reales, y el README y la página dicen la proporción y lo que da el primer día. El texto lo aprueba el autor.
- **S6** (I200, la cifra): «Medir si funciona.» Origen: «I113 prometió una cifra publicada que nunca salió.»
  - Decisión del orquestador (L2): `reglas.py --medir` junta en una salida S1 a S3 y la proporción de S5. S4 sale en `--friccion`, porque es por ticket.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | todas | el documento de la feature y el cierre de la R50 | inline | hecha (L1, L2) | `aefbe7b`, este commit |
| T2 | S1 | el denominador en `verificar_capa` y `disparos`, y su línea en `--disparos` | writer A, en su worktree, en paralelo con T3 y T4 (tres unidades con superficies separadas, de varios archivos cada una) | hecha (L3); la ayuda de `--disparos` en `reglas.py` va con T7 | este commit |
| T3 | S2 | las preguntas del guard en `bloqueos.jsonl` y su resumen. Riesgo: ítem 2 (el guard), con verificador independiente | writer B, en su worktree | hecha (L6); verificador independiente junto con T2 | este commit |
| T4 | S3 | los escapes en la recalibración y `escapes.jsonl` | writer C, en su worktree | hecha (L4) | este commit |
| T5 | S4 | la recaída en `--friccion` y en la reference de `cerrar` | inline, después de T4, que tocaba `reglas.py` (unidad chica) | hecha (L5) | este commit |
| T6 | S5 | el comando de la proporción | inline (unidad chica) | pendiente | |
| T7 | S6 | `reglas.py --medir`, que junta T2 a T4 y T6 | inline, después de T2 a T6 | pendiente | |
| T8 | S5 | la proporción medida en las instancias reales, en el README y la página, con el texto que apruebe el autor | inline | pendiente | |
| T9 | todas | la versión `0.49.0`, el Auditor y la publicación | inline | pendiente | |

## Log

- **L1** (2026-12-14) El pedido del autor: «Sí, sigue con la R51 y publícala». La ronda es la de la hoja de ruta: «Medir si funciona: la métrica de escapes, el denominador, el registro de los bloqueos del guard y la recaída en `cerrar` (I200); después, el README y la página dicen la proporción y lo que da el primer día (I201)», aceptada el 2026-12-09 con «Si me parece bien».
- **L2** (2026-12-14) El mapa, de un explorador de solo lectura sobre `a170b4f`:
  - `verificar_capa._medir` (`verificar_capa.py:635-656`) anota en `.claude/medicion/disparos.jsonl` solo cuando una regla dispara o deja de disparar, sin `host`; una edición limpia vuelve en `:643` sin anotar nada. `disparos.EVENTOS` lo usa `friccion` para dar formato a tres cifras, así que un evento nuevo no puede ir ahí.
  - `guard_comandos._anotar_el_bloqueo` (`:1674-1689`) anota en `bloqueos.jsonl` solo los bloqueos, con `clave`, `host` y `sesion`; las preguntas (también las de `guards.json`) no dejan rastro, y fuera de `controles` nadie lo lee.
  - La recalibración ya calcula los aciertos en bloqueo sin confirmar (`reglas._veredicto`, `:238-257`), pero no los compara con la calibración anterior ni los guarda; «escape» no está definido en ningún lado.
  - `cerrar` no busca recaídas; `--friccion` ya muestra los hallazgos que citan una regla, sin nombrarlos. Su núcleo pesa 13 309 bytes, con el tope en 13 312.
  - Ningún comando cuenta las filas de la matriz por destino; las sembradas se reconocen solo por la línea «<ID>: sembrada de …» de `evidencia.md`.
  - Las decisiones de S1 a S6 son del orquestador, por ser técnicas; el texto del README y la página (S5) lo decide el autor.
- **L3** (2026-12-14) T2, del writer A. `disparos.lineas` lleva `host` en cada línea y, con una corrida completa, suma una línea `edicion` con `n` (cuántos IDs dispararon, 0 si quedó limpia). `edicion` no entra en `disparos.EVENTOS`, así que `leer`, `cuentas` y la fricción la saltan. `--disparos` suma por capa `verificadas=N limpias=N`, y un registro anterior lo dice en vez de dar un cero.
  - RED y luego GREEN en 6 pruebas nuevas; dos mutantes atrapados (anotar `edicion` con una corrida incompleta, contar hallazgos en vez de IDs).
  - Diferencial contra `0c04f79`: el hook da la misma salida en 10 eventos, y `--friccion` no cambia con el mismo registro. Con un registro de solo líneas `edicion`, `--friccion` muestra `disparos: bloqueos=0 avisos=0 corregidos=0` donde antes no había archivo: el cero ahora es cierto (el hook revisó y no saltó nada), y se deja así.
  - Sus suites en rojo (`writer_stop`, `writer_guard`, `guard_comandos`, `triaje`) corrieron con `TMP` bajo el scratch que los guards reconocen, o se cortaron por tiempo con la máquina cargada; el pre-commit completo, con el `TMP` por defecto, es la prueba.
  - La doc de usuario (`Doc/capas-y-reglas.md`) la escribió el orquestador, fuera de la superficie del writer.
  - Riesgo: ítem 1 (el formato de `disparos.jsonl` gana un campo y un tipo de línea); va al verificador independiente junto con T3.
  - El commit `dd75428` pasó el pre-commit completo: 85 suites en verde con el `TMP` por defecto, así que los rojos del writer eran del entorno.
- **L4** (2026-12-14) T4, del writer C. Nuevo `odd_ws/escapes.py`. Al recalibrar, `guardar` cuenta los escapes de cada regla del módulo ya calibrada y los anota en `.claude/registro/escapes.jsonl` (`fecha`, `capa`, `id`, `escapes`, `desde`, `repo`, `commit`) después de escribir `linea-base.json` y `calibracion.json`, que no cambian de forma. Sin `--guardar` los dice y no escribe nada.
  - Decisiones técnicas del writer, aceptadas por el orquestador: un escape es un acierto en bloqueo de hoy fuera de la línea base anterior (si estaba atada a la calibración anterior, por `linea_vigente`), menos los que esa calibración ya tenía sin confirmar, para no repetir en cada recalibración el legado de una regla que solo avisa; con otro corpus (repo o carpeta), con `ignora_mayusculas` cambiado, con una regla que falló al calibrar o de un paquete, no hay escapes; `--legado` no los baja.
  - RED y luego GREEN en 18 pruebas nuevas (6 de `escapes`, 1 de `linea_base`, 11 de punta a punta); seis mutantes atrapados. Diferencial contra `0c04f79` en 11 pasos: solo cambian las líneas de escapes y el archivo nuevo; stderr, el código de salida, `calibracion.json` y `linea-base.json` son idénticos.
  - Lo de fuera de su superficie lo escribió el orquestador: `escapes.jsonl` en las rutas que commitean `graduar` y `paquetes`, y los escapes en `Doc/capas-y-reglas.md`.
  - Riesgo: ítem 3 (`_corpus` y el anclaje se comparten con `guardar`, y la salida de `--calibrar` que leen las skills suma líneas); lo cubren las pruebas de regresión y el diferencial.
  - El commit `14788f5` pasó el pre-commit completo: 86 suites en verde (la nueva, `escapes`).
- **L5** (2026-12-14) T5, inline. `friccion.ids_de_la_matriz` devuelve además las reglas vivas (destino distinto de `descarte`, de la matriz y de la de cada paquete), y `--friccion` suma, tras las líneas de cada regla, `recaídas: N hallazgo(s) citan M regla(s) que no están en descarte: <ID> N, …` si algún hallazgo cita una. La redacción dice «que no están en descarte» y no «de la matriz», porque la regla de un paquete vive en la matriz del paquete.
  - RED: la prueba nueva falló justo por la línea que faltaba; la de una regla en `descarte` sin recaídas ya pasaba y sigue igual. GREEN: `friccion.tests.py` 18/18 y las 18 de la fricción en `reglas.tests.py`. Las salidas exactas de 16 pruebas existentes suman la línea pedida, y ninguna otra cambia.
  - `cerrar/references/poda.md` muestra la línea y propone, por regla, un destino más fuerte por el camino que ya existe (retirar con `reemplazada por <ID>`, o calibrar el chequeo para que bloquee), solo con el sí del usuario a ese ítem. El núcleo de `cerrar` no cambia (13 309 bytes).
  - Riesgo: ninguno (la salida de `--friccion` suma la línea que pide S4; `ids_de_la_matriz` tiene un solo llamador).
  - El commit `3d4a40c` pasó el pre-commit completo: 86 suites en verde.
- **L6** (2026-12-14) T3, del writer B. `guard_comandos` anota también sus preguntas en `bloqueos.jsonl`, con `accion` (`bloqueo` o `pregunta`, lo que hizo el host: en Codex, y en Pi sin pantalla según `ctx.hasUI`, una pregunta es un bloqueo) y una clave estable por motivo (`repo-de-solo-lectura`, `commit-fuera-del-recibo`, `recibo-sin-comprobar`, `gh-en-repo-de-solo-lectura`, `red-de-un-subagente`, `secreto-en-el-repo`, `secretos-sin-revisar`, `guards-rotos` y `guard-<ID>` para los de `guards.json`, sin el patrón ni el comando). Nuevo `odd_ws/bloqueos.py`, el único lector del registro, con `resumen(raiz)` por clave y host. `revisar_turno` cuenta solo los bloqueos.
  - RED y luego GREEN en todas las rutas de pregunta de los tres hosts, en la propuesta que cuenta solo bloqueos y en el módulo nuevo (0/4 a 4/4). Diferencial contra `0c04f79`: 40 de 40 corridas (4 comandos, 4 variantes de host, 2 entradas) con la misma salida, stderr y código; solo cambia `bloqueos.jsonl`.
  - Suites: 84 de 85 en 3.12 y en 3.10, con `guard_comandos` cortada por el plazo de 1800 s con la CPU al 100 %; con `--plazo 5400`, en verde en las dos (1755 s y 1291 s).
  - Decisiones del orquestador sobre las dos que el writer devolvió: una pregunta que el host convirtió en bloqueo (Codex, Pi sin pantalla) cuenta para la propuesta de `revisar_turno`, también la de un guard propio, porque el host bloqueó de verdad y la propuesta solo sugiere dejarlo como memoria; y cuando `writer_guard` bloquea un comando del que `guard_comandos` preguntó, la línea dice `pregunta`: queda como límite documentado en `Doc/diseno.md`, porque corregirlo pide tocar `despachar.py`.
  - El conflicto de `Doc/uso.md` (la misma línea que T2) lo resolvió el orquestador con las dos cosas.
  - Riesgo: ítems 2 y 3 (la decisión del guard se envuelve solo para anotar, y el formato de `bloqueos.jsonl` gana `accion` y claves nuevas); va al verificador independiente junto con T2.
