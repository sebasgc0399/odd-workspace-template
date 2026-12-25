# Un equipo donde no todos tienen la misma versión (R72)

**Objetivo:** que nadie pierda una regla, ni deshaga el trabajo de otro, porque en el equipo hay versiones distintas de odd-ws o dos personas calibran a la vez. **Rama:** `feat/v064`, sobre la `0.63.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

La vara: una versión vieja ya publicada no se puede corregir. Lo que llega de ella lo tiene que decir la nueva, a quien lo recibe. Y se prefiere quitar a agregar.

## Specs

- **S1. El pre-commit de la instancia dice lo que el commit apaga o pierde, por cualquier camino.** Hoy solo mira si cambió el módulo: de seis formas de apagar una regla, avisa una.
  - **Avisa, sin frenar,** cada regla que bloqueaba en `HEAD` y ya no bloquea en el commit: por recalibrar con otro repo, por un error que entró al repo, por una disputa o por un cambio del módulo. Reemplaza al aviso de hoy, no se suma. Calla si la regla se retiró a propósito, y en un commit que no toca reglas ni registro.
  - **Frena** si el commit borra de la matriz una fila que estaba en `HEAD` (o en `MERGE_HEAD`), o si otra regla se quedó con su id. Una regla se retira con `descarte`, no se borra: una fila que desaparece es un choque mal resuelto. Dice cuál se perdió y cómo recuperarla.
- **S2. El primer toque no afirma que corre una regla que no corre.** Si la matriz de esa capa no cuadra, lo dice en una línea, con las reglas que son. Es lo único que alcanza al daño que llega de un compañero con una versión vieja.
- **S3. El doctor no va hacia atrás.** Si un writer o lo anotado en `plantillas` es de una versión más nueva que la del plugin, no ofrece arreglo y dice «actualiza tu odd-ws». Si todas las copias ya son las de esta versión, no hay nada que anotar.
- **S4. Recalibrar con otro repo no borra el código viejo aceptado.** Si la capa tiene código aceptado de otro repo, no guarda nada y dice con cuál se calibra.
- **S5. Un clon atrasado no borra la calibración buena de una regla.** Si el error de la regla es un incidente de git que ese clon no tiene y el módulo no cambió, la regla conserva su calibración, y se dice.
- **S6. Una clave que no se conoce en `calibracion.json` o `linea-base.json` puede ser de un odd-ws más nuevo:** el mensaje lo dice, y pide actualizar antes de tocar el archivo. `CONTRIBUTING.md` lleva la regla: no se suman claves a esos dos archivos, porque apagan los bloqueos de quien no actualizó.
- **S7. `Doc/equipo.md`:** si dos personas gradúan a la vez en capas distintas, se dejan las dos filas (hoy manda a rehacer la graduación sin necesidad). Actualicen todos el mismo día, y por qué. En `capas-y-reglas.md`, una frase sobre una capa con dos repos: la línea base es de uno solo.
- **S8. Cuatro pruebas de `triaje.py` que faltaban** (los mutantes del Auditor sobre la `0.63.0`): borrar un archivo de prueba vacío, una base que no se puede leer, una prueba que se nombra a sí misma y una que nombra solo un archivo del segundo repo.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1 a S8 | delegada a un escritor: los arreglos ya están ensayados, y el contexto de la sesión principal va lleno | en curso |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer pruebas, o simulaciones con proyectos, y podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo».
- **L2** (2026-12-25): la simulación puso a dos personas sobre la misma instancia, una con la `0.63.0` y otra con la `0.36.0`, la `0.58.0` o la `0.61.0`. **Los formatos aguantan:** lo que una gradúa, corrige o retira, la otra lo aplica igual. Falla la protección que la versión nueva sumó solo de su lado.
- **L3, lo que no tiene arreglo aquí.** Con menos de la `0.47.0` los guards del equipo no corren; con menos de la `0.52.0` no se puede graduar sobre filas nuevas; y con la `0.61.0` o menos, la primera recalibración después de renombrar una carpeta borra lo aceptado. Los tres se arreglan solo si esa persona actualiza.
- **L4, lo que no se toca.** Una línea base por repo resolvería las capas con dos repos, pero cambia el formato, y eso apaga los bloqueos de quien no actualizó (S6).
