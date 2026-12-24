# Menos ruido (R61)

Objetivo: que lo que se ve de odd-ws diga solo lo que hace falta, en el repo y en la sesión. Rama `feat/v056`. Una versión, la `0.56.0`.
Pruebas con `tools/suites.py`, con Python 3.12 y 3.10.

## Specs

- **S1**: del issue #3 del autor: «Ordenar el roadmap público: dejar visibles pocas ideas claras y mover el resto a un archivo interno». Ninguna fila se pierde.
- **S2**: el `CLAUDE.md` y la regla no se contradicen en `graduar`: lo que se incumplió no «está bien ahí».
- **S3**: el README dice lo que se midió, sin redondear: una línea bastó en quince de las dieciséis convenciones.
- **S4**: lo que quedó del [primer día](../estudios/primer-dia.md): «`--medir` no muestra lo que se evitó» y «algo de ruido al cerrar el turno». La tercera, la lista de palabras, se cerró en la `0.55.0`.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1 | el roadmap con lo vivo y `odd/historial.md` con lo cerrado. Riesgo: ninguno | directa | hecha | |
| T2 | S2, S3 | los dos textos. Riesgo: ninguno | directa | en curso | |
| T3 | S4 | primero ver qué sale hoy en una sesión real, y después decidir | directa | pendiente | |

## Log

- **L1** (2026-12-23) El autor, de vacaciones: «Recuerda que te dejaré totalmente autonomía sin límites de tokens para automejorarlo en varios factores».
- **L2** (2026-12-23) T1: el roadmap pasa de 196 KB a 18 KB. De 241 ideas quedan 21, las que esperan algo o tienen un paso pendiente, y de 53 ítems de la cola, la R59 y esta. Un script movió las filas tal cual y comprobó que ninguna se perdió. Los estudios viejos citan líneas del roadmap de su commit, y esas citas no cambian.
