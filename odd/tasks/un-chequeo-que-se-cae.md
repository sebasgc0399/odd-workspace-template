# Un chequeo que se cae deja pasar (R79)

**Objetivo:** que una entrada rara no apague un chequeo sin que nadie lo sepa. **Rama:** `feat/v071`, sobre la `0.70.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

## Specs

- **S1. Una clave privada con sangría y una línea vacía se ve.** Es la forma de una clave cifrada dentro de un YAML. `secretos` se caía con `IndexError`: el guard no preguntaba en el `git add`, `tapar` devolvía el texto sin tapar y el pre-commit de la instancia frenaba con un error interno. El error es de la `0.3.1`, y el guard mira los repos de código desde la `0.43.0`: nunca vio esa forma.
- **S2. Si leer un archivo falla, el guard pregunta por ese** y revisa los demás, también en un `git commit`. Antes, una falla dejaba sin revisar todo lo que entraba, callada.
- **S3. Un archivo armado para demorar no cuelga el chequeo de claves.** 5 MB de encabezados sin su final tardaban minutos. Ahora el trabajo tiene un tope, y al pasarlo cuenta como si hubiera una clave: pregunta de más, nunca de menos.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1, S2, S3 | en línea: una función y un `except` | hecha: rojo antes, verde después, e igual que la versión anterior en 365.000 textos al azar |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer diferentes auditorias del proyecto».
- **L2, W14** (2026-12-27): auditoría de seguridad de la `0.70.0`, con ojos de atacante. Un repo que esta máquina no aceptó no corre nada, no apaga ningún guard y no se acepta solo. Encontró S3.
- **L3** (2026-12-27): S1 salió al comparar el arreglo de S3 contra la `0.70.0` con textos al azar: la que se caía era la `0.70.0`. Ninguna prueba tenía una clave con sangría y una línea vacía. De ahí sale la búsqueda de lo mismo en todo lo que lee texto ajeno (L5).
- **L4** (el Auditor, sobre el código): sale ya, sin esperar el resto, porque deja salir una clave. Encontró otra forma de colgarlo, una línea larguísima antes de la clave, y que en un `git commit` una lectura fallida dejaba sin revisar los demás archivos. Las dos quedaron arregladas, con su prueba.
- **L5, lo que sigue, para la `0.72.0`:** que `secretos.tapar` no devuelva callado un texto sin tapar; que el guard pregunte también si se cae al armar la lista de lo que entra; y lo que encuentre la búsqueda con entradas generadas.
