# Lo que Windows no muestra (R82)

**Objetivo:** que odd-ws cuide en Linux y macOS lo mismo que en Windows, y que un hook no salga a la red antes de tu permiso. **Rama:** `feat/v074`, sobre la `0.73.0`. **Pruebas:** `python tools/suites.py <suite>`, todas al final, y el CI de Linux y macOS.

## Specs

- **S1. Ninguna ruta de red se busca antes de que la persona dé permiso,** ni en una edición ni en un comando (`rm -rf //servidor/c/dist`, `cp`, `git add`, `git -C`). El hook corre antes del permiso, y en Windows tocar un servidor ajeno puede mandarle la credencial de la persona. La ruta se compara por su texto, en cualquiera de sus formas (`\\?\UNC\…`, `\\.\GLOBALROOT\…`). Un servidor donde ya se trabaja, porque ahí está la sesión, la instancia o un repo de la config, no es ajeno: ahí todo se revisa igual.
- **S2. Si `disabled_hooks` apaga `guard_comandos`, el inicio de la sesión lo dice una vez,** por si no fue decisión de la persona. Si se vuelve a prender y se vuelve a apagar, lo dice otra vez. Hoy solo lo dice el doctor.
- **S3. Fuera de Windows, `/u/…` y `/c/…` son carpetas.** El guard las leía como la unidad `u:`: con los repos en `/u/ana/app`, un push en un repo de solo lectura no preguntaba, y una escritura por la terminal en un archivo de capa no se frenaba. Sin aviso.
- **S4. El doctor dice si git no va a correr el pre-commit** porque le falta el permiso de ejecución. En Linux y macOS es FALTA, con `chmod +x`. En Windows, donde sí corre, es AVISO si está commiteado sin ese permiso y es el que git llama (con husky, git llama al de husky). Hoy da OK, y en el clon de un compañero entraría una clave.
- **S5. Un archivo cuyo nombre no es UTF-8 no deja el turno sin revisar.** En Linux, un `informe_año.sql` de un zip de Windows cortaba la foto del turno, y no se revisaba ningún archivo.
- **S6. `sed -i '' 's/viejo.sql/nuevo.sql/' README.md`, el `sed` de macOS, pasa,** también con `-i .bak`. El guard tomaba su script por un archivo de la capa.
- **S7. `--raiz "~/reglas"` va a la casa.** Entre comillas, la shell no lo expande, y el bootstrap creaba una carpeta llamada `~`. Igual con `--repo` y `--spec`.
- **S8. `rm -rf dist/` se frena si `dist` es un enlace a otra carpeta:** con la barra al final, se borra lo que hay en esa. Medido en Git Bash con una junction. Sin la barra solo se va el enlace, también con `Remove-Item -Recurse` en PowerShell 5.1.
- **S9. Registrar un repo no reemplaza el enlace** si `~/.odd-ws/instancias.json` lo puso un gestor de dotfiles: escribe a través de él.

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1, S2, S9 | en línea | hecha: rojo antes, verde después |
| T2 | S3, S5, S6, S8 | en línea | hecha: rojo antes, verde después |
| T3 | S4, S7 | en línea | hecha: rojo antes, verde después |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo».
- **L2, por qué Linux y macOS** (2026-12-27): el CI de la `0.73.0` encontró ahí una falla que 90 suites en Windows no vieron. W17 leyó el código con esos sistemas en la cabeza y encontró S3 a S9. Un arnés suyo corrió después en un Linux y un macOS de GitHub: confirmó S5, S6, S7 y S9. S3, S4 y S8 las cubre el CI con sus pruebas.
- **L3, lo que no entra:** `su -c`, `flock -c`, `script -c` y `watch` con un borrado adentro (el guard frena errores del agente, no a quien lo esquiva); `HOME=/`; y un submódulo sin su carpeta, que `git commit -a` borra: nadie lo ha visto.
- **L4, el Auditor, sobre esta spec** (2026-12-27): S1 decía «en cualquiera de sus formas» y dos se escapaban; y `guard_comandos`, que también corre antes del permiso, salía a la red con cuatro comandos. S4 avisaba de más con husky. Pidió además una prueba que pase por `despachar.py`, que la marca de S2 no quede para siempre, y que la prueba de S5 ponga el error en el archivo de nombre raro.
