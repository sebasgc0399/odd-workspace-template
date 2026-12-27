# Lo normal que no se veía (R80)

**Objetivo:** que un texto normal, escrito de otra forma, no deje a odd-ws callado. **Rama:** `feat/v072`, sobre la `0.71.0`. **Pruebas:** `python tools/suites.py <suite>`, y todas al final.

## Specs

- **S1. Una config con un tipo cruzado es una config rota, y se dice.** `{"repos": {"app": "D:/ruta"}}` en `workspace.local.json`, en vez de `{"app": {"path": "D:/ruta"}}`, apagaba todas las reglas: el inicio y la edición callaban, y `/odd-ws:doctor` terminaba en una traza. El mensaje dice la forma correcta.
- **S2. La ruta que llega por una variable del mismo comando se ve,** en la revisión de lo que entra a git y en el guard de los writers: `R=/d/app; cd "$R" && git add -A`, `git -C "$R"`, `Set-Location $r`. De 1.331 comandos reales con `git add` o `git commit`, el 22 % corre en una carpeta que hoy no se resuelve. Lo que no se puede leer (un `for`, `$(pwd)`, la ruta que da otro cmdlet) sigue como hoy, y `Doc/diseno.md` lo dice.
- **S3. Un secreto escrito de otra forma se ve:** un token detrás de un `\n` escapado, y una clave en una sola línea con sus encabezados.
- **S4. Si revisar un texto falla, no se guarda sin tapar, y se dice.** `secretos.tapar` devolvía el texto igual, callado: ahora va una marca. El reporte de una revisión que no se pudo revisar no se escribe, no pisa el que ya estaba, y `rescatar` sale con 1 y dice dónde sigue.
- **S5. Si se cae al ver qué entra a un repo de código, el guard pregunta.** Hoy calla. Si es que no alcanza el tiempo, pasa como hoy y queda en `hooks-fallas`: donde el `git status` nunca alcanza, preguntar en cada commit sería bloquearlo en Codex y en Pi. Un `git add` cuyas rutas llegan por `xargs` o `find` mira todo el repo.
- **S6. Un comando sin vuelta atrás frena también en estas formas:** la opción o la tabla en una variable de PowerShell, un script que el mismo comando escribe con un cmdlet y corre, y lo que git corre en cada submódulo o en cada paso de un rebase. `trap` queda en «No ve»: leerlo frena la limpieza normal de una carpeta temporal.
- **S7. La skill de una capa guardada en otra codificación llega igual,** y con un cambio de finales de línea se marca la línea nueva y no su vecina.
- **S8. Frena menos de más:** un formato de PowerShell (`'{0}' -f 2`), el valor de una opción de un cmdlet tomado por una ruta, `((i++))` al lado de un texto con `>`, y muchos `gh` en un comando, que tardaba.
- **S9. Ningún comando real de los que hoy pasan empieza a frenar,** medido con los comandos distintos de las sesiones: solo cambian los que S2, S5 y S6 nombran. Son casi todos de Bash: de PowerShell hay menos de 2.000, y ahí está casi todo S6.
- **S10. El corredor de pruebas dice por qué una suite salió en rojo.** Mandaba a correrla a mano, y a mano corre con la carpeta de usuario de verdad: así una prueba escribió en la lista de instancias aceptadas del autor (L4).

## Tasks

| | Specs | Ruta | Estado |
|---|---|---|---|
| T1 | S1 | en línea | hecha: rojo antes, verde después |
| T2 | S3, S4 | en línea | hecha: rojo antes, verde después |
| T3 | S2, S5, S6, S8 | en línea, con la propuesta de W15 revisada línea por línea | hecha: rojo antes, verde después |
| T4 | S7 | en línea | hecha: rojo antes, verde después |
| T5 | S9, y el arnés de W15 otra vez sobre el resultado | en línea y W15 | hecha: de 82.619 comandos, ninguno empieza a frenarse y dos dejan de hacerlo; las carpetas sin resolver bajan de 545 a 225 de 2.783 |
| T6 | S10 | en línea | hecha |

## Log

- **L1** (el autor, 2026-12-24, verbatim): «podemos hacer diferentes auditorias del proyecto y simulaciones debemos poder ir solucionando o mejorando y puliendo».
- **L2, W15** (2026-12-27): 1,86 millones de entradas generadas sobre todo lo que lee texto ajeno, en la `0.70.0`: 20 fallas de raíz, 9 calladas. Ninguna excepción en 640.000 comandos: lo que falla no es el texto raro. Trajo un arreglo de seis archivos, sin pruebas nuevas.
- **L3, lo que no entra:** `trap` (S6); un `if` con dos asignaciones de la misma variable, que toma la última; una carpeta que se llame `$x` entre comillas simples; un JSON con 100.000 corchetes; y la ruta de red en una edición, que necesita su propio diseño porque la misma ruta puede ser del usuario.
- **L4** (2026-12-27): en la `0.71.0`, correr una suite a mano agregó 12 carpetas temporales a `~/.odd-ws/aceptadas.json` del autor. Se restauró byte a byte. El corredor sí lo frenaba al commitear.
- **L5, el Auditor, sobre esta spec** (2026-12-27): midió 41 comandos por el hook real: los 27 inofensivos siguen pasando y los 12 peligrosos que pasaban frenan o preguntan. Pidió separar «se cae» de «no alcanza el tiempo» en S5, y que se note que se perdió el reporte en S4.
- **L6, W15 otra vez, sobre el arreglo** (2026-12-27): 506.000 casos con semilla nueva. Encontró que un writer de PowerShell con una opción abreviada (`Out-File -App`) o con la ruta calculada había dejado de frenar, que `a=$a$a` repetido llenaba la memoria, que un arreglo en varias líneas (`git @a`) seguía pasando, y que lo hallado en un repo se perdía si el segundo no alcanzaba el tiempo. Los cinco, con su prueba. La lección: quitar un freno de más destapó un hueco, porque el freno acertaba por casualidad.
- **L7, el Auditor** (2026-12-27): una skill en cp850 no llegaba por una sola letra; ahora llega con esa letra dañada.
- **L8, W15, última pasada** (2026-12-27): 66.000 casos dirigidos a lo que cambió, y 82.753 comandos reales como si los corriera un writer: 60 dejan de frenar y ninguno escribe en su repo. Quedaban cinco formas de PowerShell que frenaban y habían dejado de hacerlo (`$_`, una tubería a `Remove-Item`, una tabla sin ruta, un valor viejo que quedaba pegado y `$(…)` dentro de comillas): arregladas, con su prueba.
