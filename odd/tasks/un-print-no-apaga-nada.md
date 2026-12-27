# Un print no apaga nada (R81)

**Objetivo:** que lo que está al lado de un chequeo (una regla que imprime, un recibo roto, un submódulo escondido) no lo deje callado. **Rama:** `feat/v073`, sobre la `0.72.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

## Specs

- **S1. Lo que imprime una regla no ensucia la respuesta del hook.** Un `print` en `verificar_ts.py`, o un programa que la regla lanza sin capturar, quedaba delante del JSON, y el CLI no lo podía leer (una regla que ajusta su salida, con `sys.stdout.reconfigure`, tiene que seguir corriendo): el cierre del turno callaba en los tres, y en Codex también el chequeo de después de editar. No quedaba anotado en ninguna parte.
- **S2. `recibo.py --check`, la compuerta del commit y el triaje ven un submódulo que cambió de commit,** también si todavía no está agregado, y aunque `.gitmodules` o la config de la persona digan `ignore = all`.
- **S3. Un archivo cuyo borrado se revisó, si vuelve, cuenta como otra versión.**
- **S4. Un recibo que no se puede leer no deja callada la compuerta:** pregunta y lo nombra, con la forma de recuperarlo. Hoy calla, y si había una ronda anterior usa esa. Solo cuenta para un repo que ese ticket nombra en otro recibo sin sellar o, si el ticket es el activo, para un repo de la config: un ticket cerrado y olvidado no frena commits, y queda anotado una vez.
- **S5. Un `.jsonl` se parte solo por su fin de línea.** U+2028, U+2029 y U+0085 partían en dos una línea del transcript: la compuerta del writer no veía ese archivo, y `rescatar` podía guardar otro reporte y decir «ok».
- **S6. Una escritura que falla no deja un archivo de la persona a medias:** `workspace.config.json`, `CLAUDE.md`, `.gitattributes`, `ticket-activo`, el reporte y `costo.json` se escriben con `archivos.reemplazar`. Medio emoji en un transcript no vacía el archivo que se iba a reemplazar.
- **S7. `rescatar` dice si reemplaza un reporte distinto,** rechaza un nombre de corrida que saldría de su carpeta, y una corrida con sus datos rotos no se lleva a las demás.
- **S8. El puente de Pi no se cae** si el proceso no llega a nacer (en Windows, con una carpeta de sesión de 260 letras o más), y si la carpeta de la sesión ya no existe lo dice, en vez de culpar a Python.
- **S9. Un repo dentro de una carpeta con `#`** se puede triar y revisar.
- **S10. Los mensajes dicen qué archivo está mal:** un recibo con un tipo cruzado, un JSON con demasiados niveles, y un `senales.py` que imprime o que sale solo.
- **S11. Un texto no vacía una variable.** El `for repo` de un mensaje de commit hacía que la revisión de secretos no viera `cd "$repo"` (la encontró el Auditor en la `0.72.0`). Se mira por orden, y no por texto.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S11, y las pruebas de los mutantes que sobrevivieron en la `0.72.0` | en línea | hecha: rojo antes, verde después |
| T2 | S1, S5 | en línea | hecha: rojo antes, verde después |
| T3 | S2, S3, S4, S9 | en línea | hecha: rojo antes, verde después |
| T4 | S6, S7, S10 | en línea | hecha: rojo antes, verde después |
| T5 | S8 | en línea | hecha: rojo antes, verde después |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo».
- **L2, W16** (2026-12-27): búsqueda con entradas generadas en lo que W15 no miró: el shim de Pi, los recibos, el triaje, los tickets, las memorias y el bootstrap. El shim cumple: en 760 eventos nunca dejó pasar algo que Python frena. Las fallas están al lado. Todas estaban en la `0.71.0`.
- **L3, lo que no entra:** un nieto del hook con la salida abierta (espera los 30 s y frena; no hay un caso real); una edición a mano de un reporte que se vuelve a rescatar se reemplaza, porque una corrida que siguió trae otro texto: S7 lo dice; y los enlaces de un ticket escritos en HTML o por referencia.
- **L4, el Auditor, sobre esta spec** (2026-12-27): S1 tiene que tapar también el descriptor 1 y lo que quede en el buffer de `sys.__stdout__`, y la guía tiene que decir cómo ver esos `print`. Pidió acotar S4, porque un ticket olvidado con un recibo roto habría preguntado en cada commit de cualquier repo.
- **L5, el Auditor, sobre el código** (2026-12-27): la nota de un recibo roto salía en cada commit y no una sola vez, porque se guarda cortada y se comparaba entera. Con un ticket de nombre largo, habría tapado las fallas de verdad.
- **L6, W16 otra vez, sobre el arreglo** (2026-12-27): unos 45.000 casos. El arreglo de S1 apagaba la capa entera a quien ajusta la salida en su regla (`sys.stdout.reconfigure`), algo común en Windows: la salida tapada ahora es un archivo de verdad. En Windows, una escritura fallaba si otro proceso leía el archivo; un enlace duro se cortaba; un nombre con la tilde aparte daba error; y un submódulo sin agregar seguía sin verse. Todo, con su prueba.
- **L7, W16, la última pasada** (2026-12-27): una regla que reemplaza su salida (`sys.stdout.detach()`) hacía callar el hook al editar, y `graduar` no podía ensayarla. De sus 55 formas de imprimir, 45 bloquean al editar y al cerrar el turno (antes, 31), y ninguna de las otras 10 quedó peor que en la 0.72.0. Un permiso propio del archivo (`icacls`) se pierde al reemplazarlo: queda así. Un submódulo no entra en un recibo, así que la compuerta pregunta cada vez que cambia: ya era así.
- **L8, el CI de Linux y macOS** (2026-12-27): 90 de 90 en Windows, y en rojo allá. Ahí un reemplazo pasa por encima de un archivo de solo lectura, porque solo mira el permiso de la carpeta. `escribir` lo trata como a un enlace duro: escribe en el lugar, y falla como antes.
