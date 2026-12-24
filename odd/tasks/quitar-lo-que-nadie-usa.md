# Quitar lo que nadie usa (R62)

Objetivo: menos código sin que el usuario note nada, salvo el diagnóstico de Pi, que pasa a decir «no sé» donde antes adivinaba. Rama `feat/r62-quitar`. Sale con la próxima versión que se note.
Pruebas con `tools/suites.py`, con Python 3.12 y 3.10.

## Specs

- **S1**: sale lo que nadie llama, comprobado con una búsqueda en todo el repo, y los bloques iguales de los comandos pasan a una función.
- **S2**: sale `MANIFIESTO` de los tres adaptadores, que solo leían las pruebas. Lo que decía queda escrito en `Doc/diseno.md`.
- **S3**: el doctor deja de simular cómo Pi resuelve sus paquetes. Comprueba lo directo, y lo que no entiende es AVISO con qué mirar. Nunca dice OK donde antes decía FALTA, salvo por un paquete ajeno.
- **S4**: los comandos salen igual que antes: ayuda, opción mala, error interno y códigos de salida.

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1, S4 | restos muertos y `comun.correr_cli`. Riesgo: ninguno | delegada: contexto | hecha | `2e7ce18` |
| T2 | S2 | `MANIFIESTO`. Riesgo: ninguno | delegada: contexto | hecha | `a87ac83` |
| T3 | S3 | `pi-plugin` sin simular a Pi. Riesgo: ninguno | delegada: contexto | hecha | `87044c9` |

## Log

- **L1** (2026-12-23) El autor: «También evalúa, ahora recuerda que tienes autonomía, como qué cosas podemos refactorizar o mejorar».
- **L2** (2026-12-23) De la evaluación del código ([menos-ruido](menos-ruido.md), L5). Lo que se dejó como está: los 14 `_git` repetidos (unirlos ahorra 25 líneas), `reglas.guardar` (valida en orden antes de escribir) y `EMITE` con `EXPRESABLES`, que sostienen pruebas entre los tres hosts.
- **L3** (2026-12-23) El escritor: 604 líneas menos de producción (141 entran y 745 salen) y 269 menos de pruebas. Comparó el doctor viejo y el nuevo en 20.898 configuraciones de Pi: ninguna pasa de OK a FALTA, y de FALTA a OK solo 156, todas por un paquete ajeno con un glob, que se le cargaba a odd-ws sin razón. Los 15 comandos dan lo mismo que antes en `--help`, opción mala, sin argumentos y error forzado.
  - **Sin probar:** un Pi o un gentle-shell de verdad.
- **L4** (2026-12-24) El Auditor sobre `87044c9`: pasa. Comparó los dos doctores con el `DefaultPackageManager` de Pi 1.5.2, sin red, en 4.000 configuraciones suyas. El viejo decía OK y Pi no cargaba nada en 12, y decía FALTA y Pi cargaba la copia buena en 356. El nuevo, en 1 y en 11. Quedó hecho lo que pidió:
  - `HTTPS://` en mayúsculas pasaba de FALTA a OK, y Pi no lo carga: era la única excepción a S3.
  - Un filtro que solo trae `skills` o `themes` no puede dejar afuera el shim: ya no es AVISO.
  - **Una excepción a S4 que faltaba decir:** `recibo.py` ya no avisa de una «carpeta vieja sin modo». Se llamaba y tenía pruebas, pero ninguna versión publicada creó esas carpetas.
  - Dos pruebas que fallaban por azar o se colgaban a mano: `solapes` buscaba `w1` en un texto con una ruta temporal, y la de `entrega` heredaba la entrada estándar.
