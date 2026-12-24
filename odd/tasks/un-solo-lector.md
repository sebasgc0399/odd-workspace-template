# Un solo lector de shell (R59)

Objetivo: que `guard_comandos` y `writer_guard` lean un comando con el mismo código, y que el proyecto tenga menos líneas. Rama `feat/r59-un-lector`.
Entrega: primero un prototipo con números, y solo si convence, el cambio. Pruebas con `tools/suites.py`, con Python 3.12 y 3.10.

## Specs

- **S1**: la idea 11 de [complejidad](../estudios/complejidad.md): «Un solo lector de shell para los dos guards, unas 1.000 líneas menos. Un prototipo de 168 líneas acierta 365 de los 370 casos de la tabla del guard (A4)».
- **S2**: ninguna decisión se afloja. Un comando que hoy se frena o pregunta se sigue frenando o preguntando. Si el lector nuevo frena algo que hoy pasa, se lista y se decide caso por caso.
- **S3**: el resultado quita al menos 800 líneas de producción. Con menos, no se hace: cambiar lo que protege a alguien tiene que valer la pena.
- **S4**: no cambia ningún mensaje, clave de `bloqueos.jsonl`, código de salida ni tiempo (un comando no puede tardar más que hoy).

## Tasks

| ID | Specs | Qué | Ruta | Estado | Commit |
|---|---|---|---|---|---|
| T1 | S1 a S4 | el prototipo y su comparación, sin tocar los guards. Riesgo: ninguno, no se publica | delegada | hecha | |
| T2 | S1 a S4 | el cambio, si T1 convence. Riesgo: ítem 2 (los guards) | delegada | hecha | `af96cdb`, `6be2dfa` |
| T3 | S2 | el writer mira también las escrituras en lo que nadie leyó (L8). Riesgo: ítem 2 (los guards) | directa | hecha | `4c756c3` y este |

## Log

- **L1** (2026-12-23) El autor, de vacaciones: «mejora el proyecto hasta que se acabe los tokens tienes total libertad», y el 2026-12-22 por la noche, «Sigue con la autonomía». La `0.54.0` sumó unas 1.200 líneas de producción. Esta ronda es para quitar.
- **L2** (2026-12-23) De dónde sale: `guard_comandos.py` tiene 3.142 líneas y `writer_guard.py`, 1.577. Cada uno trae su propio lector de comandos de Bash y de PowerShell. Son el código que más huecos y más falsos positivos dio en la historia del proyecto, así que el cambio se mide contra todo lo que ya se aprendió, y no contra una lista nueva.
- **L3** (2026-12-23, el escritor de T1) El prototipo y su comparación. Vive fuera del repo, en el scratch `r59-escritor`: `lector.py` y las dos copias adoptadas, `adoptado/guard_comandos.py` y `adoptado/writer_guard.py`. No está conectado a nada, y las suites no se corrieron.
  - **Líneas (S3):** 4.719 hoy (3.142 y 1.577) contra 3.199 (1.796, 888 y 515 del lector): 1.520 menos, contadas en archivos que corren. Hoy unas 1.600 líneas leen y unas 1.440 deciden.
  - **De punta a punta,** por `decidir` y con el mensaje entero: 156 casos (los de `hooks.md`, los del auditor, secretos, capas, solo lectura y config rota), 155 iguales. El otro, `gi''t reset --hard`, hoy pasa y se frenaría.
  - **Las tablas:** 367 de los 370 casos en cada dialecto; los otros 3 bloquean con otra clave (`rm-rf` por `borrado-recursivo`). El corpus de borrados del auditor: 1.526 juicios, 4 más flojos (uno solo, un `if` con paréntesis delante de un `dist` ignorado) y 32 más estrictos, todos huecos que hoy están anotados o son un `-WorkingDirectory`.
  - **Lo que se afloja** (2.568 formas, por 2 dialectos y 3 agentes): 107 comandos. Ninguno corre algo que el guard quiera frenar: son textos, lecturas o sintaxis del otro shell. Aparte, en las tablas del writer: `set -P`, y un `cd` de Bash con `\` junto a un punto hacia una carpeta que no existe, que sí son más flojos.
  - **Lo que aprieta:** 95 comandos. 33 corren de verdad y hoy pasan, 55 usan la sintaxis del otro shell y fallan ahí, 5 no están completos y 2 son falsos positivos nuevos.
  - **El corpus no alcanza:** daba cero huecos y aun así `ssh host rm -rf`, `docker exec app rm -rf` e `Invoke-Command -ComputerName srv { … }` pasaban, porque hoy los frena una regex amplia. Aparecieron con sondas propias y con el corpus del auditor, y se cerraron. Puede haber más de esa clase.
  - **Sin probar:** el recibo de punta a punta, POSIX, macOS y Python 3.10.
  - **Tiempo (S4):** la mediana queda igual (unos 4 ms) y los 60 comandos más largos bajan de 74 a 10 ms. En casos armados algunos suben: una comilla sin cerrar de 20 KB, de 85 a 343 ms. El guard de hoy no respeta su plazo con `cat <<a <<a …` por 5.000: tardó 77 s con un plazo de 2 s.
- **L4** (2026-12-23, el escritor de T2, unidad 1: el lector) `plugin/scripts/odd_ws/lector.py` (726 líneas) y sus 28 pruebas. Se escribió sin conectar y se corrigió con lo que encontró la unidad 2.
  - **Lo que hoy frenan las regex sin entenderlo**, sacado de cada una y no del corpus. Se quitaron de a una sobre 2.600 comandos (1.297 que hoy se frenan o preguntan) y se miró cuáles dejaban de frenarse sin ella. Entre paréntesis, cuántos dependen de cada una:
    - Las palabras de git en cualquier lugar del texto sin comillas, lo corra quien lo corra: `GIT` (241), `PUSH` (6), `FORCE_CORTO` (2), `PUSHES` (164), `RESET` y `HARD` (84), `CLEAN` y `CLEAN_F` (151), `GIT_TOKEN` (85), `PARCHE_DE_CODEX` (3).
    - Las de un borrado, también detrás de un programa que no conocen: `RM` (36), `REMOVE_ITEM` (24), `BORRA_PALABRA` y `BORRA_BANDERA` (241), `RECURSIVA` (173), `SWITCH_S` (68), `ENVOLTORIO` (62), `ABRIDORES` (14), `PEGADO` (10), `ABRE` (1).
    - El texto que llega a un shell: `SHELL` (256), `NOMBRA_SHELL` (240), `ALIMENTA_SHELL` (27), `CONTINUACION` (2).
    - Quitadas todas, el lector pierde 3 comandos: `git push origin main && wget --mirror …` y dos `echo` con prosa.
  - **Comandos generados**, hoy contra el lector: 26 cargas (push forzado en sus 6 formas, reset, clean, 6 borrados, 5 escrituras de capa, 4 git de escritura, `gh` y `curl`) dentro de 201 lanzadores y formas de citar. Las cinco últimas filas se agregaron cuando algo que las primeras daban por bueno resultó un hueco (ver L5).

    | Qué | Comandos | Más flojos | Más estrictos | Otra clave |
    |---|---|---|---|---|
    | Un nivel, en su dialecto | 7.254 | 0 | 1.027 | 0 |
    | Un nivel, leído como el otro dialecto | 7.254 | 0 | 1.040 | 6 |
    | Otra grafía (ruta, comillas, `.exe`, continuación, variable) | 3.094 | 31 | 810 | 2 |
    | Dos niveles | 43.265 | 57 | 7.619 | 0 |
    | Las mismas palabras como texto | 2.912 | 547 | 0 | 0 |
    | Trozos al azar alrededor (comillas sin cerrar, bytes raros) | 24.690 | 1.028 | 8.335 | 10 |
    | Un borrado que hoy se permite (regenerable o scratch), en los tres primeros | 14.229 | 786 | 552 | 8 |
    | Cada palabra cambiada por algo que el shell calcula (`$(x)`, `$X`), o ese algo metido en cada hueco | 37.414 | 363 | 6.015 | 2 |
    | Las palabras peligrosas en orden, con cualquier cosa entre ellas | 35.291 | 2.123 | 2.818 | 0 |
    | Escrito y después corrido: 20 formas de escribir, 10 nombres y 37 formas de correrlo, 39 de dar un cuerpo y las funciones con parámetros de los dos dialectos | 14.369 | 181 | 10.046 | 0 |
    | Las palabras repartidas entre órdenes, variables, alias y sustituciones, a mano | 212 | 27 | | 0 |

    Cada comando se juzga por el guard y por el writer. Una excepción del lector, en ninguno.
  - **Lo que se afloja, por clase.** Ninguna corre algo que el guard cuida, salvo la primera, que borra lo que ya se deja borrar:

    | Clase | Ejemplo |
    |---|---|
    | Un borrado que ya se permite, dentro de `( )`, `{ }` o `$( )` de Bash o con un paréntesis en otra parte. Hoy el paréntesis queda pegado a la ruta, o apaga la excepción entera porque el guard no sabía seguir un `cd` en un subshell. Dentro de un bloque de PowerShell se sigue frenando | `(cd web && rm -rf dist)` |
    | La opción es de otra orden | `git push origin main && rm -f x` |
    | Texto: un comentario, un `echo` sin comillas, el argumento de un script, el cuerpo de un heredoc que nadie corre en ese comando | `cat > nota.md <<'E'` y adentro `git add .` |
    | La `\` de una continuación leída como la raíz del disco | `git \⏎ commit -m x` en una carpeta sin proteger |
    | Un escape: un blanco con `\` en Bash, un acento grave en PowerShell | `git push \ -f` |
    | Sintaxis que el shell rechaza | `sudo { git clean -fd; }` |
    | Las palabras son de otra cosa: el valor de una opción global, el nombre de un script, otra orden | `git -C push --force`, `bash git clean -f`, `git & push -f` |
  - **Lo que aprieta**, contado aparte: corre de verdad y hoy pasa. En un nivel: detrás de `coproc`, `wsl`, `call`, `start`, `parallel`, `stdbuf`, `doas` y parecidos (441, casi todo en el writer); con `$x = …`, `if ($x){…}`, `try`, `catch` y funciones (212); `bash -o pipefail -c`, `-euo`, `ksh` y `cmd //c` (130); `gh` o `curl` de un subagente en un bloque o un shell (106); una sustitución entre comillas dobles (45) y otras (93). Además:
    - unas comillas sin cerrar: el lector lee de nuevo sin ellas, y ante la duda frena;
    - un script que se escribe con `cat <<'E' > a.sh` o con `echo … > a.sh` y se corre en el mismo comando. Hoy solo se frena si el nombre va antes del `<<`.
  - **El plazo.** El lector lo consulta en cada palabra. Un `git push` forzado al final de 300 KB se frena en 0,1 s con las regex de hoy y en hasta 2 s con el lector; un texto armado para eso (`((a ((a …`) llega al plazo.
- **L5** (2026-12-23, el escritor de T2, unidad 2: `guard_comandos`) 1.850 líneas contra 3.142. Con el lector, 566 líneas menos de producción.
  - **De punta a punta,** con `decidir` y el mensaje entero: 155 de 156 casos iguales; el otro, `gi''t reset --hard`, hoy pasa. La tabla de 370, igual en los dos dialectos, con sus claves. Los borrados del auditor: 0 más flojos y 40 más estrictos (los 4 de L3 ya no están). Comandos reales de estas sesiones: 7.207 leídos sin excepciones.
  - **Cuatro huecos que las comparaciones no vieron.** Cada uno se cerró, tiene su prueba y dejó un generador:
    - **Su propia suite** trajo lo que ni el corpus ni las combinaciones tenían: un alias guardado en el mismo comando (`git config alias.p push && git p -f`), `… | xargs git`, un `EOF` partido por una continuación, el mensaje de un commit que un shell vuelve a leer, `(( … <<E ))`.
    - **`git -C $(git rev-parse --show-toplevel) push --force`** pasaba, porque el lector sacaba la sustitución y `-C` se comía el `push`. No lo veían el corpus, 63.000 combinaciones ni la suite. Con él se cerraron `git $OPCIONES push -f`, `env $X git push -f`, `git <alias> push -f` y `rm = -r x`.
    - **Un script escrito y corrido en el mismo comando** pasaba si se escribía con `tee`, se renombraba, se leía con `bash < a.sh` o se corría desde otra carpeta. Lo encontró el coordinador con 980 comandos suyos. El lector seguía cada archivo por su ruta, y cada forma nueva de nombrarlo era otro hueco. Ahora un cuerpo escrito en un archivo con nombre de script es código si otra orden corre un shell, `source`, `.` o un programa dado por su ruta, sea ese archivo o no; con otro nombre, solo si esa orden lo nombra. Sin la segunda parte, una nota en un `.md` seguida de `bash tools/x.sh` se frenaba, y hoy pasa.
    - De la misma lista: `source <(echo …)`, las funciones de PowerShell con parámetros declarados y un refspec armado (`("+" + $b)`).
  - **Lo que se afloja en el guard,** además de la tabla de L4:
    - Un heredoc que una línea casi cierra (`EOFX`), que tiene algo detrás del delimitador (`<<E && ls`) o que lee `python`, y un `rm -rf` nombrado en el mensaje de `git commit -F -`: son texto.
    - Una lectura de `gh` en una sustitución dentro de un repo de solo lectura: `R=$(gh pr view 1)`.
    - En Codex en Windows, el recibo ya no lee además como Bash un comando que corre PowerShell (``git commit -m `date` -a``: ahí el `-a` es parte del mensaje). Y en Bash, `x\⏎-a` es una sola palabra.
  - **Lo que aprieta:** un `git stash` o un `git commit` en una sustitución entre comillas dobles, junto a un commit con un recibo abierto (``git commit -m "usa `git stash`"`` corre el stash de verdad).
  - **El plazo o una falla.** Hoy el guard calla si no hay repos de solo lectura, y pregunta si los hay. Ahora mira antes, solo en ese momento, las palabras de la Capa 1 en el texto (`_sin_leer`), y si están bloquea.
  - **Mensajes.** Cambia el motivo en tres casos, y siempre pregunta como antes: un `gh` en una sustitución nombra su verbo en vez de «(en una sustitución)»; una sustitución anidada dice «una sustitución sin comillas»; y un `git add $(git diff --name-only)` dice «una ruta que no se puede leer» en vez de nombrar una opción que no era suya. En 489 juicios de 15.400 la decisión es la misma y el motivo nombra otro git, casi siempre el que de verdad corre: `git -C a\ b commit` decía `git b`, y `git config alias.ci commit`, `git config`.
  - **Claves que hoy están mal y se conservan:** `/usr/bin/rm -rf`, `$(rm -rf …)` y `(rm -rf …)` se anotan como `borrado-recursivo` y son `rm-rf`; `powershell -NoProfile -Command rm -r x`, como `rm-rf` por la «f» de `-NoProfile`.
  - **Pruebas:** de 248 quedan 252. 20 cambian por dentro, 11 además de nombre, 6 son nuevas y 2 se quitan: la comparación de `PUSHES` con la regex anterior y la falla de la segunda lectura fijaban algo que ya no existe. Dos cambian el punto donde siembran una falla (`Segmentos` por `lector.leer`). Las demás cambian lo que esperan, por las clases de arriba.
- **L6** (2026-12-23, el escritor de T2, unidad 3: `writer_guard`) 893 líneas contra 1.577. Los números finales, con las correcciones, están en L7.
  - **Queda** lo que decide: las zonas, el scratch, los destinos, el CLR y Python. Sale todo su segmentador, sus tres pasadas y su regex del pipe a un shell.
  - **Lo que se afloja:** un `cd .\.\.\.` con más de 6 `\` pegadas a un punto se lee exacto en vez de fallar cerrado; `git -C C:\x\ commit` (Bash une `C:\x commit` y git no recibe ningún commit); un `cd` dentro de `1 | % { … }` o `Invoke-Command { … }` mueve la carpeta de lo que sigue, como en PowerShell; un `$(git commit)` escapado en un heredoc, y `cat <<E || bash`, que son texto. Y el cuerpo de un heredoc, que las primeras pasadas leían siempre como comandos, también en una nota.
  - **Lo que aprieta:** huecos que estaban anotados y ahora se ven: `echo 'git commit' | bash`, `@'…'@ | iex`, `%{git push}`, `Start-Job -Name x { git push }`, `bash<<<'git commit'`, `g=git; $g commit`, `$(echo "git commit")`, `while read l; do $l; done <<E`. Y uno que molesta: unas comillas que no cierran en ese shell, como las de un comando escrito para el otro, ahora bloquean si adentro hay un git de escritura. El shell no corre nada en los dos casos.
  - **`_canonica`:** `os.path.realpath` lanza `OSError` con una ruta como `\\;`, y en este guard una excepción deja pasar el comando entero. Ahora esa ruta no cuenta y las demás se miran.
  - **Pruebas:** de 136 quedan 134. Tres que contaban llamadas a `_segmentar` pasan a una, que cuenta las consultas del plazo; dos que fijaban que lo escrito para el otro shell pasa por el hook se quitan, porque las tablas ya lo dicen; las demás que cambian esperan otra cosa por las clases de arriba, y dos son nuevas.
- **L7** (2026-12-23, el escritor de T2): los huecos que encontró el Auditor en `af96cdb`, el CI en rojo y la comparación del writer con comandos reales. Producción: 3.555 líneas contra 4.719, 1.164 menos (`guard_comandos` 1.858, `writer_guard` 898, `lector` 799).
  - **La regla:** un guard solo afloja lo que el lector entendió completo. Una orden queda `incierta` si no se sabe qué programa corre, qué subcomando de git, qué código recibe un shell o qué hace un programa desconocido con un texto. Entonces `releer` da lo que nadie leyó como una orden, y lo miran todas las capas y el writer. El detalle está en `Doc/diseno.md`, «El lector de comandos».
  - **Lo que cerró,** cada clase con su prueba: un valor por defecto (`${GIT:-git} push`), un arreglo, una sustitución que da el comando, `bash -c '$(…)'`, `bash "-c"`, `iex ('…')`, `& ('git')`, un texto a `ssh` por un heredoc o un tubo, `exec 3<<E`, `coproc x { … }`, una función o un `read` que arman el git, el `#` de `cmd /c` y el `<#` pegado a una palabra, y un heredoc sin cerrar con una sustitución.
  - **Lo que quitó,** porque la regla ya lo cubre: seguir a `read` y `mapfile`, poner los argumentos en el cuerpo de una función, y los mensajes de commit que un shell vuelve a leer.
  - **El tope:** un alias se expande una vez por cadena, y el texto generado no pasa de 5 veces el comando más 20.000 caracteres. `git config alias.log '!git log --oneline && git log -1'` gastaba los 8 segundos y apagaba los secretos.
  - **Tres huecos de `af96cdb` que mostraron los comandos reales** al comparar el writer: `W="/d/x y"; git -C "$W" push` perdía el git cuando la ruta tenía un blanco; `env -u GIT_CONFIG_GLOBAL git …` lanzaba una excepción, y con ella el writer dejaba pasar todo; y `Start-Process powershell -ArgumentList 'cd …; …'` no movía la carpeta.
  - **El CI:** en Windows era un hueco del lector. Una ruta con prefijo `\\.\` sin comillas perdía una barra, y solo se notaba con un temporal de nombre corto (`RUNNER~1`). En Linux y macOS eran las pruebas: las carpetas de una letra (`/x/y`) se leen como una unidad de Git Bash, igual que en la `0.54.0`, y el `realpath` de mentira no resolvía los `..`. El de verdad sí los resuelve.
  - **Contra los 45.030 comandos reales,** la sesión principal fuera de un repo: la Capa 1 frena 18 que hoy pasan o preguntan, y deja de frenar 25. De esos 18, 14 vienen de la regla: 2 corren `git $x` con un push forzado entre sus valores, y los otros 12 nombran esas palabras en otra parte del comando, casi siempre en un texto que prueba guards. En un repo de solo lectura hay 2.080 preguntas menos y 99 más. En el writer, con cuatro lecturas de cada uno (163.203 juicios), 868 se aflojan y 537 aprietan.
  - **Contra comandos armados,** 35.222 juicios en las cinco lecturas (Capa 1, solo lectura, red de un subagente, writer, recibo y secretos), con las listas del Auditor: 119 más flojos y 6.858 más estrictos. Y 2.881 juicios de 290 formas nuevas: 1 más flojo, un push normal que hoy bloquea por la `-f` de `export -f`.
  - **Lo que queda más flojo:** una sustitución escapada o entre comillas simples que nadie corre (`echo \; git push -f`), un `(((…)))` que Bash rechaza, el código de `perl -e` o `ruby -e`, un texto entre comillas para `ssh`, `PS1` y `PS4`, y un `Makefile` que se escribe y se corre en el mismo comando.
- **L8** (2026-12-23, la sesión principal): la última corrección. El Auditor dijo que no a `6be2dfa`: `guard_comandos` pasaba, pero el writer releía lo que nadie leyó solo para buscar git, y un `sed -i` en un script que se escribe en `$F` y se corre en el mismo comando pasaba (147 de sus 168 casos). El autor autorizó corregirlo («Si autorizo»). El tope sigue: si aparece otro hueco del mismo tamaño, la R59 se descarta.
  - **El writer** mira lo que da `releer` con las mismas reglas que lo demás, y `destinos` y `escrituras` también lo ven.
  - **El lector,** tres huecos que encontraron las formas nuevas y que valen para los dos guards: un programa de afuera que recibe una variable del comando (`$SHELL -c "$c"`), uno que recibe un archivo que el comando escribió, y una orden con las mismas palabras que otra ya leída, pero con otra salida.
  - **Contra lo publicado,** con 29.117 comandos armados que cruzan formas de escribir, de correr y de editar: `6be2dfa` afloja 3.524 y esta, 100, de tres formas correctas: un script que corre con `cd /tmp`, y un texto que leen `node x.js` y `python x.py`.
  - **Contra los 45.030 comandos reales,** el writer dentro de un repo: 61 bloqueos más que `6be2dfa`. Contra lo publicado son 377 menos y 142 más. En la Capa 1 del guard de comandos se frenan 188, contra 192 de lo publicado: 24 menos y 20 más. De esos 20, 18 los trae esta corrección, casi todos de scripts que prueban guards.
  - **Producción:** 3.583 líneas contra 4.719, 1.136 menos.
- **L9** (2026-12-23) El recheck del Auditor sobre `4c756c3`: pasa. No queda otra clase entera.
  - **Lo que midió:** sus 168 casos se frenan todos; 12.288 formas suyas que no salen de mi lista, ninguna más floja; `guard_comandos` contra `6be2dfa`, 0 aflojados en unos 555.000 comandos; y el writer con 66.262 comandos reales, 479 frenos menos y 344 más.
  - **Dos casos sueltos** que hoy se frenan y pasaban. Un paréntesis triple en PowerShell (`if (((git push -f) -and $x))`), que el lector tomaba por una cuenta de Bash: arreglado con su cambio de una línea y su prueba. L7 decía que «Bash lo rechaza», y en PowerShell es válido. Y un script que corre dos veces, la primera desde otra carpeta: queda en «No ve», porque la `0.55.0` deja pasar formas más comunes de lo mismo, y la R59 las frena.
  - **Los mutantes vivos,** con su prueba: quitar `SUELTA`, y poner `lote` siempre en `None`, que deja pasar un `find <repo> -exec rm {} +` corrido desde otra carpeta.
- **L10** (2026-12-23) La decisión de publicar. El autor: «cada decisión puedes utilizar un juez que revise todos los frentes y criterios». Un juez que no participó, con los hechos y sin mi preferencia: sale en la `0.56.0`, junto con la R61. Protege mejor donde importa, y lo que se pierde ya dependía de dónde fuera el `>`. Comprobó las cifras, y corrió 62 comandos suyos contra las dos versiones: 6 frenos nuevos, todos justificados, y 3 sueltos, dos de ellos falsos positivos.
  - **Dos specs no se cumplen al pie de la letra,** y quedan así a sabiendas. S2 pedía no aflojar nada: se afloja lo que lista L7, sobre todo el script que nadie corre. S4 pedía no tardar más: son unos 2 ms por comando.
  - **El tope sigue:** si la auditoría de la versión encuentra otro hueco del mismo tamaño, el lector se descarta y la R61 sale sola.
- **El autor debe saberlo antes de publicar.** Un script que un agente escribe y nada corre en ese mismo comando (`cat > a.sh <<'E' … E`) pasa, aunque adentro lleve un push forzado y aunque el agente lo corra en el comando siguiente. Hoy se frena si el nombre va antes del `<<`, y pasa si va después (`cat <<'E' > a.sh`). Vale también para un commit en el script de un writer. El coordinador y el Auditor lo aceptaron el 2026-12-23.
- **L11** (2026-12-24) Publicado en la `0.56.0`: `936ca98`, etiqueta `odd-ws--v0.56.0`, CI en verde en los 4 trabajos. El Auditor dio el ok final después de frenar una vez la versión, por el cierre del turno y no por el lector.
