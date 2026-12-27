# Donde nada corre y nadie avisa (R78)

**Objetivo:** cerrar los lugares que quedaron donde odd-ws no corre y nadie lo dice. **Rama:** `feat/v070`, sobre la `0.69.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

## Specs

- **S1. El doctor mira lo instalado, no solo los ajustes.** Un repo con odd-ws encendido en un `settings.json` que commiteó otro puede no tenerlo instalado en esta máquina: ahí corren 0 hooks, y `registro-repos` salía en orden. `Doc/equipo.md` manda a mirar justo ese ítem. Un repo apagado a propósito sigue sin contar.
- **S2. Un repo que se movió lo dice.** Si el repo no está en el registro, y el registro tiene uno con el mismo nombre de carpeta que ya no existe, el inicio lo dice, con el comando que lo arregla. Antes no salía nada y no corría ninguna regla.
- **S3. Cuatro pruebas que faltaban,** una por cada mutante que sobrevivió en la `0.69.0`.
- **S4. `/odd-ws:cerrar` no se corta en cada ensayo.** Desde la `0.69.0`, la última línea de cada ensayo pide contar la regla y terminar el turno, y `cerrar` ensaya varias para una sola tabla. Primero se mide.
- **S5. Al cerrar un ticket, la persona sabe qué aprueba.** De cada chequeo se le dice si bloquea, y con su sí no se aplica una versión que no se ensayó (L6).

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1, S2, S3 | en línea: tres condiciones y un texto | hecha: rojo antes, verde después, y los cuatro mutantes caen |
| T2 | S4, la medición | delegada | hecha: no se corta |
| T3 | S5 | en línea: siete textos ya medidos y un argumento | hecha |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «debemos poder ir solucionando o mejorando y puliendo».
- **L2** (el Auditor, 2026-12-27, al revisar la `0.69.0`): S1 y S3. Lo comprobó con Claude Code real, y ya era así en la `0.68.0`.
- **L3** (el Auditor y W12, 2026-12-26): S2. Quedó dicho en la `0.69.0` como lo que faltaba. Puede avisar de más: un repo con el mismo nombre que otro que se borró. El aviso dice cómo callarlo, borrando esa entrada. En Claude Code sale recién cuando el plugin queda instalado en la carpeta nueva, que puede ser en la segunda sesión.
- **L4** (el Auditor, sobre el código de T1): un disco desconectado no es un repo que ya no existe, y borrar su entrada lo dejaría sin reglas al volver; por eso no cuenta. Si las reglas no se movieron, el aviso no pregunta dónde están y da el comando con la ruta. El sí va antes de corregir las rutas, no después. Se mira el `.git`, porque una mudanza en Windows puede dejar la carpeta vieja vacía. No se piden más señales para evitar el aviso de más: la carpeta de arriba cambia justo en una mudanza, y el origen no se puede leer de una carpeta que ya no está.
- **L5, lo que queda afuera.** Un repo que además cambió de nombre: se podría detectar con lo que viaja en su `.claude/settings.local.json`, y nadie lo vivió. En Claude Code, si no hay nada instalado en la carpeta nueva, no corre ni este aviso: lo dice la guía de mudanza.
- **L6, W13** (2026-12-27, 36 sesiones reales de `/odd-ws:cerrar`): la línea «termina el turno» no lo corta, 0 de 9, y basta una respuesta de la persona, así que se queda como está. Pero en 10 de 19 chequeos, también con la `0.68.0`, la persona aprobaba sin que le dijeran que bloquean, y una vez le dijeron que solo avisaba: el agente lee `WARNING` como un aviso, y en odd-ws bloquea. Desde una memoria, 3 de 6 reglas quedaban sin bloquear, porque usaba como error una línea que sigue en el código. Siete cambios de texto en `cerrar`: los 16 chequeos de después lo dicen, y desaparece una pregunta que sobraba en 8 de 10 tickets. Además, `--incidente` y `--origen` ya van juntos: la receta pedía los dos y el comando no los dejaba.
