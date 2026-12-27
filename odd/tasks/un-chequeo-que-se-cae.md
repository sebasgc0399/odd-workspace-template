# Un chequeo que se cae deja pasar, y tres puertas a código ajeno (R79)

**Objetivo:** que una entrada rara no apague un chequeo sin que nadie lo sepa, y que nada de una carpeta ajena corra sin el sí de la persona. **Rama:** `feat/v071`, sobre la `0.70.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

## Specs

- **S1. Una clave privada con sangría y una línea vacía se ve.** Es la forma de una clave cifrada dentro de un YAML. `secretos` se caía con `IndexError`: el guard no preguntaba en el `git add`, `tapar` devolvía el texto sin tapar y el pre-commit de la instancia frenaba con un error interno. El error es de la `0.3.1`, y el guard mira los repos de código desde la `0.43.0`: nunca vio esa forma.
- **S2. Si leer un archivo falla, el guard pregunta por ese** y revisa los demás, también en un `git commit`. Antes, una falla dejaba sin revisar todo lo que entraba, callada.
- **S3. Un archivo armado para demorar no cuelga el chequeo de claves.** 5 MB de encabezados sin su final tardaban minutos. Ahora el trabajo tiene un tope, y al pasarlo cuenta como si hubiera una clave: pregunta de más, nunca de menos.
- **S4. Una instancia hallada por el registro también tiene que estar aceptada.** Bastaba `instancias.json`. La lista se mira antes de leer su config, así que con la config rota tampoco apaga un guard. Sin aceptar, el inicio y el doctor lo dicen desde el repo.
- **S5. `bootstrap.py --spec` no completa una instancia que esta máquina no aceptó:** se niega antes de escribir. Le encendía sus hooks de git (`core.hooksPath`), la registraba y decía que sus reglas no corrían. La que crea queda aceptada apenas escribe su config.
- **S6. El git de odd-ws no usa un repo pelado metido en otro repo** (`safe.bareRepository=explicit`): su config puede nombrar un programa, y un `git status` ahí lo corre. Un worktree de un repo pelado de verdad anda igual. Hace falta git 2.38: `SECURITY.md` lo dice.
- **S7. `--proponer` no mira una carpeta de otra máquina** que nombre un `.code-workspace`, y lo dice: en Windows, tocarla le manda las credenciales de red.
- **S8. La propuesta dice qué código de esa carpeta va a correr,** si ya traía un `verificar_*.py` o un `pre-commit` y los hooks se van a encender. Antes solo decía que no los cambiaba.
- **S9. Los textos dicen el límite:** pasar a una rama ajena también puede apagar los guards, `--raiz` no mira la lista, y borrar la lista rota la arma de nuevo con todo el registro.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1, S2, S3 | en línea: una función y un `except` | hecha: rojo antes, verde después, e igual que la versión anterior en 365.000 textos al azar |
| T2 | S4 a S9 | en línea: cinco cambios chicos, cada uno con su prueba | hecha: rojo antes, verde después |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer diferentes auditorias del proyecto».
- **L2, W14** (2026-12-27): auditoría de seguridad de la `0.70.0`, con ojos de atacante. Un repo que esta máquina no aceptó no corre nada, no apaga ningún guard y no se acepta solo. Encontró S3, S4, S6 y S7. No salió ningún detalle del repo hasta tener el arreglo.
- **L3** (2026-12-27): S1 salió al comparar el arreglo de S3 contra la `0.70.0` con textos al azar: la que se caía era la `0.70.0`. Ninguna prueba tenía una clave con sangría y una línea vacía. De ahí sale la búsqueda de lo mismo en todo lo que lee texto ajeno (L5).
- **L4** (el Auditor, sobre el código): sale ya, sin esperar el resto, porque deja salir una clave. Encontró otra forma de colgarlo, una línea larguísima antes de la clave, y que en un `git commit` una lectura fallida dejaba sin revisar los demás archivos. Las dos quedaron arregladas, con su prueba.
- **L5, el Auditor, sobre S4 a S7** (2026-12-27): encontró S5, la puerta que faltaba, reproducida en la `0.70.0`: el `git commit` siguiente de la persona corría el `pre-commit` del clon. También que la lista se mirara antes de la config, y que borrar una lista rota vuelve a aceptar todo el registro. Repitió sus ataques sobre el arreglo y ninguno pasó; de ahí salió S8, el único momento en que la persona puede enterarse antes del sí.
- **L6, lo que sigue, para la `0.72.0`:** que `secretos.tapar` no devuelva callado un texto sin tapar; que el guard pregunte también si se cae al armar la lista de lo que entra; y lo que encuentre la búsqueda con entradas generadas.
