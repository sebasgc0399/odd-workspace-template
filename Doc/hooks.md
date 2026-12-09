# Hooks

Corren solos, sin que los invoques. Cuando uno frena algo, el mensaje dice por qué, y el de un comando cita el comando tal cual lo mandó el agente (uno de más de 300 caracteres se corta con «…»). Por ejemplo, si el agente intenta `git push --force origin main`, recibe esto:

```text
guard-comandos bloqueó el comando: git push forzado (no lo corras tú: un lease sin `ref:sha` lo satisface cualquier `fetch`; para forzar con seguridad, el usuario mira `git log <remoto>/<rama>` y corre `git push --force-with-lease=<rama>:<sha que esperas> <remoto> <rama>`). Si la operación es deliberada, que la corra el usuario a mano.
Comando: «git push --force origin main»
```

## Cuándo corre cada uno

| Cuándo | Qué hace |
|---|---|
| Al abrir o retomar una sesión | Valida la config de la instancia y avisa si está rota. Avisa una vez de los hooks que fallaron desde el último aviso (ver [Si un hook falla](#si-un-hook-falla)). Avisa de cada ticket con trabajo que todavía no llegó a `origin` (ver [Lo que quedó sin subir](#lo-que-quedó-sin-subir)). En la raíz de la instancia, suma el resumen del ticket activo (ver [Reglas de la instalación](uso.md#reglas-de-la-instalación)). Todo lo que suma entra en el tope de lo que el CLI acepta de un hook al iniciar: si el resumen del ticket no entra entero, van primero la nota de estado y las Tareas, después lo que quepa, y el cierre nombra lo que quedó afuera y el archivo donde sigue. Si el plugin cambió de versión, pone al día `plugin_root` (ver [el doctor](actualizar.md#después-de-actualizar-el-doctor)) y nombra las plantillas de la instancia que cambiaron (ver [las plantillas](actualizar.md#después-de-actualizar-las-plantillas-de-la-instancia)). Tras `/compact` o `/clear`, reinicia las marcas de primer toque. |
| Al empezar el turno | `revisar_turno.py` saca una foto de los archivos de capa que ya están modificados, para saber después qué cambió durante el turno. Mira solo los repos de las capas que tienen reglas (un `REGLAS` que no está vacío) o paquetes, y la raíz de la instancia si alguna tiene taller; si ninguna tiene, no corre git ni saca foto. Corre solo en el agente principal: un subagente no saca foto. |
| Al leer por primera vez un archivo de una capa | Inyecta como contexto sus no-negociables y sus chequeos, y nombra lo que carga (ver [El primer toque](#el-primer-toque)). |
| Antes de editar un archivo de una capa | Si los no-negociables y los chequeos no se cargaron, frena la primera edición y los inyecta: no es un error, es la carga de antes de escribir. El reintento pasa, salvo que la edición toque además una desviación conocida: ahí el bloqueo trae también la pausa, y el reintento se frena en ella (ver [En cada CLI](#en-cada-cli)). |
| Antes de la primera edición en un repo o en una capa | Si la skill `criterios` trae reglas en su bloque `<!-- antes-del-codigo -->`, frena la primera edición de cada sesión y agente en un archivo de un repo declarado, tenga capa o no, o del taller, y se las muestra: lo que se pide antes del código, como una decisión anotada en el ticket. El reintento pasa. Un archivo de la instancia, como un ticket, no la frena. Sin el bloque, o con el bloque vacío, no hace nada (ver [Lo que se pide antes del código](#lo-que-se-pide-antes-del-código)). |
| Antes de editar un archivo de un repo | Si la edición toca las líneas de una desviación conocida, pregunta antes de seguir, con la desviación, su porqué y su fecha (ver [El porqué antes de editar](#el-porqué-antes-de-editar)). |
| Después de editar | Corre las reglas de la capa (`.claude/reglas/verificar_<capa>.py`) y las de sus paquetes: un `bloqueo` de una regla calibrada frena, y lo demás llega como contexto. Un `bloqueo` de una regla sin calibrar, con la calibración vieja o con una disputa abierta, llega como aviso, con el motivo y lo que hay que hacer (ver [Cuándo bloquea una regla](capas-y-reglas.md#cuándo-bloquea-una-regla)). En un archivo de un repo, suma como contexto el porqué de las líneas reemplazadas, sacado de `git blame`. A un writer, el bloqueo le suma una línea: si el arreglo es renombrar o mover el archivo, no reintenta y cierra `partial` nombrando el renombre (de → a), porque el guard no le deja `git mv` ni `mv`. |
| Antes de un comando de shell | `guard_comandos.py` bloquea todo push forzado (también con `--force-with-lease`, `--force-if-includes`, `--mirror` o un refspec `+`), `reset --hard`, `clean -f`, borrados recursivos fuera del scratch y el parche de Codex aplicado por la shell (`--codex-run-as-apply-patch`), que escribe archivos sin pasar por los chequeos de capa. Fuera de un writer, bloquea también una escritura por shell que deja contenido nuevo en un archivo de capa, y manda a la herramienta de edición para que corran el primer toque y las reglas; una ruta en `$d/…`, con `d=$(mktemp …)` como primer comando y sin reasignar, cuenta como de la carpeta temporal. Un `git commit` o `git tag` que lee su mensaje de un heredoc con `-F -` no se toma por un push forzado aunque el mensaje lo nombre; un push forzado de verdad en el mismo comando sigue bloqueado. En un repo con `agent_readonly: true`, pregunta antes de cualquier git que no sea de lectura y, en la sesión principal, antes de un `gh` fuera de una lista corta de lecturas (ver [El `gh` de la sesión principal en un repo de solo lectura](#el-gh-de-la-sesión-principal-en-un-repo-de-solo-lectura)). En un `git commit` sobre un repo con un recibo abierto, pregunta si lo que entra al commit no es lo que se revisó (ver [El commit y el recibo](#el-commit-y-el-recibo)). En un subagente que no es writer, en Claude Code y en Codex, pregunta antes de un `gh`, un `curl`, un `wget`, un `Invoke-WebRequest` o un `Invoke-RestMethod`, aunque no haya repos de solo lectura (ver [La red de un subagente](#la-red-de-un-subagente)). |
| Dentro de un `writer-<capa>` | `writer_guard.py` bloquea el git de escritura y las escrituras por shell sobre los repos y el taller de la capa, y guarda una foto de cada archivo en su primer toque. |
| Dentro de `writer-sin-capa` | Lo mismo que en un `writer-<capa>`, y además `writer_guard.py` bloquea la edición y la escritura por shell de un archivo que es de una capa: el mensaje dice de qué capa es y que el orquestador lo delega a su `writer-<capa>`. Lo que no es de ninguna capa lo edita como cualquier writer. |
| Al terminar un `writer-<capa>` o `writer-sin-capa` | `writer_stop.py` compara las líneas reales contra la foto, corre los chequeos de la capa y exige el bloque `## Resultado`. Bloquea una sola vez; un chequeo de capa frena solo si su regla está calibrada, y el mensaje le dice que un renombre no se reintenta: cierra `partial` y lo nombra. |
| Al terminar el turno | `revisar_turno.py` corre las reglas de la capa sobre los archivos de capa que cambiaron durante el turno, sin importar cómo se escribieron: con la herramienta de edición, por la shell, con un script o con git. Revisa solo los repos que miró al empezar, y en ellos solo las líneas nuevas del turno. Si hay un `bloqueo` de una regla calibrada, el agente sigue una vez más para corregirlo, y los avisos llegan en el mismo mensaje. No distingue quién escribió el cambio: si el usuario editó un archivo de capa durante el turno, el agente igual recibe esa vuelta, con el pedido de avisarle al usuario y no tocarlo. Si el hook falla, el turno cierra igual, sin revisión, y la falla queda anotada; si la foto del inicio falló o se cortó, el agente recibe una línea para decirte que ese turno quedó sin revisar. |

Las reglas que corren después de editar son las de tu instancia: ver [Capas y reglas propias](capas-y-reglas.md).

## Qué frenan y qué no

Los guards frenan los errores y los atajos del agente, también cuando escribe el comando dentro de un shell (`bash -c '…'`, `powershell -Command "…"`, `iex '…'`) o llama a git por su ruta completa. No frenan a un agente que intenta esquivarlos a propósito, por ejemplo partiendo una palabra con comillas (`gi''t`). Para eso está el sandbox del sistema, no un hook. La lista de formas conocidas que quedan fuera está en [`Doc/diseno.md`](diseno.md#guard-de-comandos-guard_comandospy-l48-l49-l52-l53).

Cuando un guard pregunta en vez de frenar, la pregunta también sale con `bypassPermissions` y en el modo `auto`: Claude Code no la aprueba solo. Donde nadie puede contestar, como en `claude -p`, la llamada se niega. Donde otro contesta por ti (un host del SDK, un hook `PermissionRequest` o un mod), puede pasar sin que la veas. El detalle, con la documentación y la prueba, está en [preguntar en modo bypass](../odd/estudios/preguntar-en-modo-bypass.md).

## El commit y el recibo

Antes de un `git commit`, `guard_comandos` compara lo que entra al commit con el recibo de `/odd-ws:revisar`, con el mismo chequeo de `recibo.py --check`, y pregunta si no es lo que se revisó. Por ejemplo:

```text
guard-comandos pregunta antes de correr el comando: git commit en el repo /repos/app: lo que entra al commit no es lo que se revisó (recibo abierto de T-7-lector). Confirmar solo si es deliberado y autorizado.
recibo NO vale para el commit (/instancia/tickets/T-7-lector/revision/2026-11-20-rapido/recibo.json): el indice no es lo revisado
  estado: limpio; modo: rapido; bajada: no
  repo /repos/app: fuera de lo revisado en el indice: c.txt
saca del indice lo que no es de esta unidad; lo que si es, o ya esta commiteado desde la base, se rechequea con --write --previo /instancia/tickets/T-7-lector/revision/2026-11-20-rapido, cada uno en --archivo
Si esa unidad ya se commiteó a mano sin recibo.py --sellar, su recibo sigue abierto: sale con una ronda nueva de /odd-ws:revisar sobre lo que cambió desde ese commit, cuyo recibo pasa a ser el que cuenta.
Comando: «git commit -m "feat: lector"»
```

- **Qué recibo.** De cada ticket activo, el recibo más nuevo que trae el repo del commit, si no está sellado. Entre tickets gana el más nuevo, y ante un empate, el del ticket activo. El repo sale de `-C`, `--git-dir` o `--work-tree`, o de la carpeta donde corre el commit, también después de un `cd` en el mismo comando.
- **Dónde ve el commit.** Al frente de cada parte del comando, también detrás de una variable de entorno, de una asignación de PowerShell (`$r = git commit`), de `if`, `elif`, `while` o `until`, de `sudo`, `env` o `nice` con sus opciones (`env -i`, `nice -n 5`), de un grupo `{ …; }`, de `cmd /c`, `eval`, `wsl`, `powershell -Command` o un `powershell` con el código suelto (`powershell git commit -m x`), con o sin comillas, y dentro de un `bash -c '…'`. También en una sustitución sin comillas, como `echo $(git commit -m x)` o `x=$(git commit -m x)`, donde los argumentos del commit terminan al cerrar la sustitución: en `echo $(git commit -m x) done`, `done` no cuenta como ruta del commit. Dentro de unos backticks, uno escapado no la cierra: en `` echo `git commit -m \`date\` -a` ``, el `-a` es del commit. Lo que va entre dos escapados es una sola palabra que el guard no lee, porque al correr puede no dar ninguna palabra o dar varias: si es una ruta del commit o de un `git add`, o lleva más argumentos detrás, como ese `-a`, pregunta «no se puede leer qué entra». Lo mismo vale para una sustitución sin comillas entre los argumentos de git (`$(…)` o unos backticks en Bash; `$(…)`, `@(…)` o `(…)` en PowerShell), en la lectura con los escapes del shell: en `git commit -m $(date +%F) -a`, si da varias palabras las que sobran son argumentos, y si no da ninguna, `-m` se lleva el `-a`. Si es lo último del commit y el valor de una opción (`git commit -m $(date +%F)`, `` echo `git commit -m \`echo x -a\`` ``), el guard la toma como ese valor, y si con eso callaría, pregunta igual, porque si da varias (`x -a`), las que sobran son argumentos. Una sustitución como valor de `-C`, `--git-dir` o `--work-tree` deja sin leer esa opción: el guard la saca y toma la carpeta que queda (la del comando, o la de otro `-C` que sí se lee), y si con eso callaría, pregunta igual. Una sustitución en otra opción global no cambia la carpeta: en `git -C app -c user.name=$(whoami) commit -a`, el commit es de `app`. Un grupo (`{ git commit -m x -a; }` o `( … )`) no es una sustitución, y sus argumentos siguen hasta el final. Un `cd` que corre en otro proceso (`powershell cd ..`, `env -i cd ..`) no mueve la carpeta del commit que sigue.
- **Las comillas y los escapes.** El guard lee el comando con los escapes del shell que lo corre. En Bash, la barra fuera de comillas escapa lo que sigue, también un espacio o una comilla (`-m it\'s -a`, `-m arregla\ el\ cupo -a`); entre comillas dobles, `\"`, `\\`, `\$` y `` \` `` (`-m "mide 5\" de ancho" -a`); entre simples no escapa nada (`-m 'it'\''s' -a`), y `$'…'` lee sus escapes (`-m $'it\'s' -a`). En PowerShell, el backtick escapa, también entre comillas dobles (``-m "a`"b" -a``), las comillas dobladas valen una (`-m 'it''s' -a`) y la barra no escapa nada (en `echo x\; git commit -a`, el `;` separa). Así el `-a` de esos comandos es del commit, y un segundo commit detrás de unas comillas escapadas no queda escondido. Además lee el comando como antes, sin esos escapes: si alguna de las dos lecturas pregunta, pregunta.
- **Calla** si no hay un recibo abierto, si lo que entra al commit no comparte ningún archivo con el recibo (un commit de otra cosa) y con `--dry-run`, `--short` o `--porcelain`, que no commitean, también con una sustitución al final (`git commit --dry-run -m $(date)`). Un commit en la raíz de la instancia, como el de `abrir`, el de `cerrar` o el del sello, nunca se cruza con un recibo.
- **Pregunta** si cambió lo revisado, si el índice trae otra versión de un archivo revisado o si junto con lo revisado entra algo sin revisar. Las líneas del motivo son las de `recibo.py --check`.
- **Lo que entra.** Sin opciones, el índice. Con `-a`, `-i`, `-o` o rutas, con `--amend` y con un `git add` antes del commit en el mismo comando, el guard calcula lo que va a entrar, y el motivo habla de «lo que entra al commit» en vez del índice. Si no lo puede leer, pregunta «no se puede leer qué entra», con el porqué: `-p` o `--interactive`, una ruta con comodín, `--pathspec-from-file`, otro git que cambia el índice antes del commit (`git stash`, `git reset`), una escritura por la shell en el repo junto a un commit que toma archivos del working tree, una variable `GIT_INDEX_FILE`, `GIT_DIR` o `GIT_WORK_TREE`, una opción que no conoce, o unas comillas sin cerrar o un escape que el guard no sabe leer (unas comillas que no cierran en ninguna de las dos lecturas, `$'\x41'` en Bash, `` `u{41} `` en PowerShell). Eso cuenta solo para el commit o el `git add` de la misma parte del comando: en `git commit -m x; printf $'\x41'`, el `printf` no cambia nada. Si unas comillas sin cerrar o, en Bash, un backtick antes de un salto pueden haberse tragado un commit y el texto nombra `commit`, pregunta igual.
- **Después de un fast-forward.** Si la rama se puso al día con un fast-forward, `origin/HEAD` apunta a una rama de `refs/remotes/` y la base del recibo es ancestro del merge-base con ella, un archivo que entra al commit igual que ese merge-base no cuenta como fuera de lo revisado: ya estaba así arriba. Un archivo que cambió la unidad sigue contando aunque arriba también haya cambiado, y con `--amend` la excepción vale solo si esa base es ancestro del padre.
- **En un repo con `agent_readonly: true`** el commit ya pregunta. El veredicto se suma a esa pregunta, que sale una sola vez.
- **El plazo.** La comprobación corre dentro de los 8 s del guard. Si se vence, en un repo protegido la pregunta de siempre suma que no se pudo comprobar. Fuera de un repo protegido, si algún ticket tiene un recibo abierto, el commit pregunta «git commit con un recibo abierto de T: no se pudo comprobar dentro del plazo si lo que entra es lo que se revisó», y la falla queda en el rastro que muestra el doctor. Para saber si hay un recibo abierto, el guard solo lee los recibos de los tickets activos, sin git. Sin recibo abierto, o con todos sellados, deja pasar como antes. Como no alcanzó a leer el commit, bajo carga puede preguntar de más: un commit en otro repo o en la raíz de la instancia, uno con `--dry-run`, `--short` o `--porcelain`, o un comando que solo nombra `git` y `commit`.
- **Si la comprobación falla por dentro,** la falla queda en el rastro que muestra el doctor y el guard decide como si no hubiera recibo: en un repo protegido sale la pregunta de siempre.
- **En Codex, y en Pi sin pantalla, la pregunta es un bloqueo**, como toda pregunta del guard: corrige lo que entra al commit, o pídele al usuario que lo corra él.
- **Un recibo sin sellar sigue abierto.** Si una unidad revisada se commiteó a mano, sin `recibo.py --sellar`, su recibo sigue abierto, y un commit nuevo que toque lo revisado pregunta (en Codex y Pi, bloquea). Si lo revisado volvió a cambiar, `--sellar` ya no lo sella. Por eso la última línea del mensaje nombra la salida: una ronda nueva de `/odd-ws:revisar` sobre lo que cambió, cuyo recibo es más nuevo y pasa a ser el que cuenta. Para no llegar ahí, sella la unidad justo después de commitearla.
- **Lo que no ve:** un commit detrás de `xargs`, `find -exec` o un envoltorio con una opción que lleva valor (`env -u VAR`, `env --chdir=app`, `sudo -u root`), una sustitución entre comillas (`x="$(git commit -m x)"`), una sustitución que cierra pegada a un argumento entre comillas y sigue con más palabras (en `echo $(git commit -m "x") done`, `done` cuenta como ruta del commit), un alias de git (`git ci`), una variable sin comillas, que Bash también parte en palabras (`git commit -m $msg` con `msg="x -a"`), una sustitución anidada entre backticks escapados en un commit que arranca tras un `;` o un `&&` dentro de otros backticks (`` echo `git add -A && git commit -m \`date\`` ``, donde el guard la lee como una palabra escrita), lo que un script o un formateador cambia en el mismo comando antes de un `commit -a`, un `cd`, un `-C`, un `--git-dir` o un `--work-tree` a una ruta que no se puede leer, como una variable que no está en el entorno o una sustitución entre comillas (`git -C "$(git rev-parse --show-toplevel)" commit -a`), una sustitución sin comillas en `-C`, `--git-dir` o `--work-tree` cuando el comando no corre dentro del repo del recibo (`cd /tmp && git -C $(echo /repos/app) commit -a`), una sustitución con comillas anidadas dentro de comillas dobles (en `git commit -m "$(echo "a b")" -a`, `b)` cuenta como ruta y con `-a` pasa), un comentario (en `git commit -m x # -a`, `#` y `-a` cuentan como argumentos), un `eval` con el código escapado y sin comillas (`eval git\ commit\ -a\ -m\ x`), una letra escapada o un salto escapado dentro de `git` o de `commit` (`g\it commit -m x -a`, `git com\mit -m x -a`, `gi\⏎t commit -a -m x`), porque el chequeo arranca solo si el texto trae las palabras `git` y `commit` tal cual, y las comillas internas que Windows PowerShell 5.1 parte de otra forma al pasarle el argumento a git (con `-m 'x\" -a'`, git recibe `x"` y un `-a`). Tampoco se cruza con un recibo cuando la instancia vive dentro del repo de código, en una subcarpeta.
- **Lo que mira de más:** una función que hace un commit (`f() { git commit -m x; }`) pregunta al definirla, aunque nadie la llame. En un repo con `agent_readonly: true`, la pregunta de siempre lee como código lo que va entre comillas simples (`echo '$(git push)'`) y un `\$(` o una comilla invertida escapados dentro de comillas dobles. Como gana la lectura más estricta, lo que la lectura de antes veía de más sigue preguntando: en `git commit -m x\⏎-a`, Bash une `x-a`, pero la lectura de antes ve un `-a`. En Codex en Windows, donde el comando es de PowerShell, uno escrito para Bash se lee también como PowerShell (en ``echo $(git commit -m `date`) -a``, `` `) `` no cierra el `$(`). En Windows PowerShell 5.1, ``git commit -m "a`"b" -a`` le llega a git como un solo argumento, `ab -a`, porque esa versión no escapa la comilla interna al pasárselo a un ejecutable: el guard ve un `-a` que git no recibe y pregunta si hay un archivo sin revisar fuera del índice; en PowerShell 7.3 o más nuevo el `-a` es real. Y aunque lo que entra sea lo revisado, preguntan «no se puede leer qué entra» unos comandos válidos que el guard no lee: un comentario con un apóstrofo (`git commit -m x -a # it's`, y en Codex en Windows `git commit -m "x" -a # it\'s`), comillas anidadas dentro de una sustitución (`git commit -m "$(echo "it's")"`, que pregunta también con un archivo sin revisar fuera del índice) y los raros `$'\cA'` y `$'\u00e9'`. Una sustitución sin comillas entre los argumentos de git pregunta aunque dé una sola palabra y lo que entre sea lo revisado (`git commit -m $(date +%F)`, `git -C $(pwd) commit -a`, y en PowerShell `git commit -m (Get-Date)`), una en `-C` pregunta aunque apunte a otro repo, y una anidada que no cierra pregunta aunque para Bash sea un error de sintaxis y no corra (`` echo `git commit -m x\` -a` ``). Todas preguntan de más y no dejan pasar nada.

## La red de un subagente

Un subagente que no es writer y tiene la herramienta de shell puede usar servicios externos con tu sesión: `gh` va con tu token de GitHub y `curl` sale desde tu red. Por eso `guard_comandos` pregunta antes de que lo corra, aunque la instancia no tenga repos de solo lectura. Vale para todo subagente que no es writer, no solo para un revisor ajeno a odd-ws: también para los revisores de odd-ws y para un `Explore`. Las plantillas de los revisores de odd-ws nunca les piden salir a la red, así que la pregunta solo frena lo que nadie pidió. Por ejemplo, si un subagente `Explore` corre `gh pr view 12`, en Claude Code ves esto:

```text
guard-comandos pregunta antes de correr el comando: gh sale a la red y lo corre un subagente que no es writer (Explore): usa la sesión del usuario (sus credenciales y su red). Confirmar solo si ese subagente necesita ese servicio. Si no se confirma, o nadie puede confirmarlo (en Codex, o con el subagente en segundo plano), no lo intentes por otro camino: termina sin eso y dile al agente principal qué querías consultar y para qué.
Comando: «gh pr view 12»
```

- **Qué cuenta:** `gh`, `curl`, `wget`, `Invoke-WebRequest` (`iwr`) e `Invoke-RestMethod` (`irm`) cuando son el programa que corre. Eso es al frente de cada parte del comando (separadas por `;`, `&&`, `||`, `|` o un salto de línea), también con su ruta o con `.exe`, detrás de una variable de entorno (`GH_TOKEN=x gh`, también con el valor entre comillas: `GH_TOKEN="x" gh`), de una asignación de PowerShell (`$r = irm …`) o de un envoltorio como `sudo`, `env`, `xargs -n 1` o `timeout 30`. Cuenta también la primera palabra de una sustitución (`$(curl …)`, `` `curl …` `` o `<(curl …)`), y lo mismo dentro de un `bash -c`, un `powershell -Command`, un `iex` o un heredoc que lee un shell.
- **Qué no cuenta:** la palabra como dato (`echo curl`, `grep -rn curl`, un heredoc que lee `cat` o `python`), `command -v gh`, ni el programa con un `--version` o un `--help` solo.
- **Quién:** todo subagente que no es writer, el que llega con `agent_id`: un revisor ajeno a odd-ws, un `Explore` y también los revisores de odd-ws (`revisor-<capa>` y `revisor-diseno`), que en Codex leen con la shell. Con `curl`, `wget`, `Invoke-WebRequest` e `Invoke-RestMethod`, el agente principal, también el que se abre con `--agent`, y los writers siguen igual. Con `gh` en una instancia con repos `agent_readonly`, el agente principal pregunta por otra regla (ver [El `gh` de la sesión principal en un repo de solo lectura](#el-gh-de-la-sesión-principal-en-un-repo-de-solo-lectura)). El git, `git fetch` incluido, sigue siendo de la pregunta por los repos de solo lectura, y lo que ya bloqueaba o preguntaba lo sigue haciendo con su mensaje.
- **Si no se puede leer:** si el análisis no termina dentro del plazo o el guard falla por dentro, un subagente pregunta igual, siempre que el comando nombre uno de esos programas.
- **En cada CLI:** Claude Code pregunta. Un subagente en segundo plano no tiene a quién preguntarle, y Claude Code puede negarlo sin mostrarte nada: por eso el mensaje le pide que siga sin eso y se lo cuente al agente principal. En Codex se bloquea, con la línea de siempre (ver [En Codex](#en-codex)). En Pi no corre (ver [En Pi](#en-pi)).
- **Lo que no ve:** otros programas que salen a la red (`ssh`, `scp`, `nc`, `npm`, `pip`, `Start-BitsTransfer`), un script o un `python -c` que la usa por dentro, un comando guardado en una variable, un alias, una función, una palabra partida con comillas (`c''url`), un envoltorio con una opción que lleva valor (`sudo -u root curl`), un `cmd /c`, un `wsl`, un `find -exec` o un `coproc` delante del programa, y un tercer shell anidado. Como el resto de los guards, frena el atajo de un subagente, no a uno que lo esquiva a propósito.

## El `gh` de la sesión principal en un repo de solo lectura

`gh` escribe en GitHub con tu sesión: mergea un PR, lo cierra o comenta. Por eso, en una instancia con algún repo `agent_readonly: true`, `guard_comandos` pregunta antes de que la sesión principal corra un `gh` que no está en una lista corta de lecturas. Por ejemplo, en el repo `app`:

```text
guard-comandos pregunta antes de correr el comando: gh pr merge en el repo «app», que el agente solo lee (repos.app.agent_readonly en workspace.config.json): fuera de la lista corta de gh de solo lectura (pr view, pr checks, pr list, pr diff, run view, run list y api sin campos ni método). Confirmar solo si es deliberado y autorizado.
Comando: «gh pr merge 12 --squash»
```

- **Lo que pasa sin preguntar:** `gh pr view`, `pr checks`, `pr list` y `pr diff`, `gh run view` y `run list`, y `gh api` sin `-f`, `-F`, `--field`, `--raw-field`, `-X`, `--method` ni `--input`. También `gh --version` y `gh` solo.
- **Cuándo pregunta lo demás:** cuando el `gh` corre en un repo protegido, por la carpeta donde corre o porque el mismo comando entra antes (`cd`, `pushd`, `git -C`, `GIT_DIR`). Si el comando arma esa carpeta con una variable, un `for` o una sustitución (`D=../db; cd $D; gh pr create`), cuenta también una ruta que nombran sus otros pasos, fuera del `gh`. Una ruta escrita en el texto de un argumento del `gh`, como el título o el cuerpo de un PR, no cuenta, igual que en un `git commit -m`. Con `-R` o `--repo`, antes o después del subcomando, o con `GH_REPO` asignado o leído fuera de comillas (también con el valor entre comillas, `GH_REPO="o/r" gh pr create`, o la asignación entera entre comillas detrás de un `export`, `declare` o `env` al frente de su parte del comando, `export "GH_REPO=o/r"`, y en PowerShell: `$env:GH_REPO`, `Set-Item env:GH_REPO` o `SetEnvironmentVariable('GH_REPO', …)`), pregunta aunque no lo esté, porque ahí el repo va por su nombre de GitHub y no se puede saber si es uno de esos. Una lectura de la lista con `-R` delante (`gh -R o/r pr view 1`) pasa, y el valor de `-t`, `-b` o `-F` (como un título que empieza con `-R`) no cuenta como `-R`. Un `$(gh …)`, unos backticks o un `gh` con comillas escapadas no se pueden leer, y en un repo protegido preguntan.
- **Quién:** solo la sesión principal. Un subagente que no es writer sigue con la pregunta de la red (arriba), y un writer pasa. Sin repos `agent_readonly`, todo `gh` pasa como antes, salvo con la configuración de la instancia rota (por ejemplo, un repo sin su ruta en `workspace.local.json`): entonces la sesión principal pregunta ante un `gh` que escribe, como la Capa 2 ante un git de escritura.
- **En cada CLI:** Claude Code pregunta. En Codex, y en Pi sin pantalla, la pregunta es un bloqueo (ver [En Codex](#en-codex)).
- **Lo que no ve:**
  - un repo nombrado en un argumento, una URL o el endpoint de `gh api`, fuera de un repo protegido (`gh repo edit o/r`);
  - un `gh` en una sustitución fuera de un repo protegido;
  - una carpeta que llega en una variable que el comando no define (`cd $D; gh pr create`, con `D` de antes), o que solo nombra el texto del propio `gh`;
  - un alias y una función;
  - los hijos de gentle-shell en Pi, que llegan como subagentes.

## El porqué antes de editar

Cuando el agente reemplaza líneas de un archivo de un repo de la config, `verificar_capa` le muestra por qué están así, sacado de la historia de git y sin modelo. Corre con `Edit` y `Write` (no con `MultiEdit`), tenga el archivo capa o no.

- **Antes de editar, una pausa solo para las desviaciones conocidas.** Si lo que se reemplaza se superpone con las líneas de una fila de `.claude/reglas/desviaciones.csv` (el código que parece un error y es a propósito, que gradúa `/odd-ws:cerrar`), el hook pregunta antes de seguir, con la desviación, su porqué y su fecha. Las líneas se buscan por contenido, así que la pausa sigue a la desviación aunque se haya movido; si ya no están en el archivo, no pausa. Si hay copias idénticas de esas líneas, cuenta solo una: la que sigue en sus líneas de origen o, si se movió, la más cercana. Editar otra copia no pausa. Sin desviaciones de ese archivo, la pausa no corre git. Si git no termina a tiempo de leer una desviación, la pausa pregunta igual, porque sin sus líneas no se sabe si la edición la toca: «no se pudo comprobar si esta edición de <archivo> toca una desviación conocida…», con cada desviación que no se pudo leer y su ubicación de cuando se anotó.
- **Después de editar, el porqué como contexto.** El hook busca en `HEAD` el texto que se reemplazó, corre `git blame` de esas líneas y le pasa al agente hasta dos commits, del más nuevo al más viejo, en una línea cada uno: la fecha, el hash corto y el primer párrafo del cuerpo del commit (o su primera viñeta, si es una lista), unido en una línea y cortado en una palabra pasados 200 caracteres. Del final del mensaje salen los trailers conocidos, como `Co-Authored-By:` o `Signed-off-by:`; un cuerpo como `Motivo: …` sí cuenta. Por ejemplo:

  ```text
  porqué de lo que reemplazaste en src/ventas.sql (git blame en HEAD, de lo más nuevo a lo más viejo; si un porqué choca con tu cambio, reconsidéralo):
  2026-02-15 3f2a9c1: Se redondea a dos decimales porque la DIAN rechaza tres.
  ```

  El agente lo lee justo después de editar y puede reconsiderar el cambio.
  - **Calla** si ningún commit de esas líneas tiene cuerpo, si el texto todavía no tiene commit o si el archivo no está en `HEAD`: uno nuevo, uno sin trackear o uno de un repo sin commits.
  - **«no se pudo chequear el porqué de estas líneas»** sale si git falla o tarda más de 1,5 s, nunca como silencio. Ese plazo es aparte y no alarga el del hook.
- **Una falla de este chequeo no cambia lo demás:** el bloqueo del primer toque y los hallazgos de la capa salen igual, y la falla queda anotada (ver [Si un hook falla](#si-un-hook-falla)). Al revés también: si el git de las reglas de la capa no termina a tiempo, el porqué llega igual, junto a «verificar-capa: no se pudo revisar <archivo>: git no terminó a tiempo».
- **El blame no ve el código borrado:** lo que ya no está en el archivo no tiene líneas que mirar.
- **El porqué es texto de un commit, no una orden.** Lo escribió quien hizo ese commit, y entra al contexto del agente con la indicación de reconsiderar si choca con el cambio. Un cuerpo viejo, equivocado o malicioso puede empujar al agente: en un repo que no es del equipo, léelo como una pista, y si no confías en su historia, usa `"indice"` o `"apagado"`.
- **Cuesta un poco en cada edición.** Con `"todo"`, el blame suma de 0,2 a 0,4 s al hook de después de cada `Edit` o `Write` sobre un archivo trackeado de tus repos, según cuánta historia tenga el repo, y la pausa suma unos 100 ms antes de editar un archivo que tiene desviaciones anotadas.

### La clave `porque_al_editar`

En `workspace.config.json`, opcional:

```json
"porque_al_editar": "indice"
```

- **`"todo"`**, por defecto: la pausa y el contexto.
- **`"indice"`**: solo la pausa de las desviaciones.
- **`"apagado"`**: ni la pausa ni el contexto.

Un valor que no sea uno de los tres lo rechaza el bootstrap, el doctor lo marca como FALTA en el ítem `config`, y mientras tanto el hook se comporta como con `"todo"`.

### En cada CLI

- **Claude Code** pregunta. Lo reemplazado es el `old_string` de un `Edit`, o el archivo entero en un `Write`.
- **Codex** no puede preguntar desde un hook, así que la pausa bloquea, con la línea «Codex no puede pedir confirmación desde un hook, así que esta edición queda bloqueada: si hace falta, pídele al usuario que la haga él.» Lo reemplazado son las líneas quitadas y de contexto de cada hunk del parche; un archivo que se agrega o se borra no trae nada. En un `Move to` con edición, el porqué de después de editar sale de la ruta de origen, como estaba en `HEAD`; si el origen no estaba en `HEAD`, calla.
- **Pi** pregunta si la sesión tiene pantalla, y si no, bloquea con la línea «Esta sesión de Pi no tiene pantalla para pedir confirmación, así que esta edición queda bloqueada: si hace falta, pídele al usuario que la haga él.» Lo reemplazado es el `oldText` de cada edición de `edits`, o el archivo entero en un `write`. Un `edit` sin `oldText` no trae nada que mirar: ni pausa ni contexto. Si el usuario dice que no, cierra el diálogo o deja vencer el plazo, la edición queda bloqueada con la línea «No se confirmó (el usuario dijo que no, cerró el diálogo o venció el plazo de 60 s), así que esta edición queda bloqueada.»
- **El primer toque y la pausa juntos:** si la primera edición de un archivo de capa toca además una desviación, en el mismo archivo o en otro del mismo parche, el bloqueo trae los dos textos, y el del primer toque cierra con «(el reintento se frena en la pausa)» en vez de «(el reintento pasa)». Con varios archivos en el parche, los textos siguen el orden del parche, así que la pausa puede quedar arriba o abajo del primer toque. En Claude Code, y en Pi con pantalla, el reintento pregunta; en Codex, y en Pi sin pantalla, se bloquea por la desviación, y la edición la tiene que hacer el usuario.

## El primer toque

La primera vez que un agente lee o edita un archivo de una capa, `verificar_capa` le carga lo que esa capa pide antes de escribir: los no-negociables del bloque `<!-- no-negociables -->` de la skill `capa-<capa>`, los de sus paquetes, y los chequeos de la capa, que son las filas con destino `chequeo` de `.claude/reglas/matriz.csv` y de la `matriz.csv` de cada paquete de la capa. La primera línea nombra lo que carga. Al leer, llega como contexto; al editar, la edición queda sin aplicar y el reintento pasa. Por ejemplo, en un `Write`:

```text
primer toque (capa-sql): no negociables de capa-sql cargados: SQL-01. Chequeos cargados: SQL-02. No es un error: es la carga de antes de escribir en la capa, una vez por sesión y agente, y por eso este Write todavía no se aplicó. Si el cambio ya los cumple, repetirlo igual; si no, ajustarlo a ellos (el reintento pasa).
- **SQL-01** Abrir el molde antes de escribir.

Chequeos de la capa sql, que corren después de cada edición (de .claude/reglas/matriz.csv):
- SQL-02 (CRITICAL): El archivo se llama como el SP
```

- **Los IDs** son los del bloque que llevan el `rule_prefix` de la capa o el prefijo de uno de sus paquetes. Si la matriz de ese prefijo se puede leer (la de la instancia, o la del paquete), solo se nombran los que tienen en ella una fila con un destino que no es `chequeo` ni `descarte`: un chequeo o una regla retirada que el bloque menciona no se nombran. Sin una matriz legible, se nombran todos los del prefijo. En una capa sin `rule_prefix`, los IDs de la capa no se nombran, pero los de sus paquetes sí.
- **Los chequeos** salen en una lista por fuente: primero la de la capa, con el ID, la severidad si la tiene y el resumen, y después la de cada paquete, con su nombre, el ID y la severidad, sin el resumen, porque el texto de un paquete solo llega citado. Cada lista va en el orden de su matriz. Una fila que no valida, un descarte o un chequeo de otra capa no salen, y una matriz que falta o no se puede leer no suma lista.
- **Si corren o no:** la lista dice que sus chequeos corren después de cada edición solo si existe su verificador, `.claude/reglas/verificar_<capa>.py` o el `verificar.py` del paquete. Si no existe, dice que están declarados en la matriz pero todavía sin verificador, por ejemplo `Chequeos de la capa sql, declarados en .claude/reglas/matriz.csv pero todavía sin verificador (falta .claude/reglas/verificar_sql.py):`.
- **La línea que manda a delegar en `writer-<capa>`** sale si ese writer existe, salvo para el propio `writer-<capa>`.
- **Una vez por sesión y agente:** un subagente tiene su propio primer toque. Tras `/compact` o `/clear`, el de la sesión principal vuelve a empezar.
- **Un agente que precarga la skill `capa-<capa>`**, en Claude Code, ya trae el bloque de la capa: su primer toque trae solo los no-negociables de los paquetes y los chequeos. Si la capa no tiene ninguno de los dos, no lo frena.
- **Una capa sin no-negociables ni chequeos no tiene primer toque:** si el bloque de su skill está vacío, o conserva el texto que trae la plantilla de la capa, y la matriz no tiene chequeos de la capa, la lectura no inyecta nada y la primera edición no se bloquea.

## Lo que se pide antes del código

Hay reglas que no se cumplen arreglando el código después: piden algo antes de la primera línea, como una decisión anotada en el ticket o un trato aparte para una zona del repo. Van en el bloque `<!-- antes-del-codigo -->` de `.claude/skills/criterios/SKILL.md`, una por línea. `/odd-ws:abrir` las anota como pendientes en «Decisiones», y `verificar_capa` las muestra antes de la primera edición. Por ejemplo, en un `Write`:

```text
primer toque (criterios): lo que se pide antes del código, de .claude/skills/criterios/SKILL.md. No es un error: es la carga de antes de editar, una vez por sesión y agente, y por eso este Write todavía no se aplicó. Si alguna de estas reglas pide algo que todavía falta, como una decisión anotada en el ticket, resolverlo antes de repetirlo (una decisión la toma el usuario); si no, repetirlo igual (el reintento pasa).
- **SEG-01** Un cambio en las reglas de seguridad lleva su decisión anotada en el ticket antes del código.
```

- **Dónde:** en la primera edición (`Edit` o `Write`; `apply_patch` en Codex; `edit` o `write` en Pi) de un archivo de un repo declarado, tenga capa o no, o del taller. No en una lectura, ni fuera de los repos, ni en un archivo de la instancia que no es de una capa (un ticket, el `README.md`, la skill de criterios), aunque la instancia viva dentro de un repo declarado. Un worktree dentro de la instancia sí cuenta como repo. Como el primer toque, un `MultiEdit` o una escritura por la shell no lo cargan.
- **Una vez por sesión y agente:** un subagente tiene el suyo. Tras `/compact` o `/clear`, el de la sesión principal vuelve a empezar.
- **Junto al primer toque de la capa:** si la misma edición carga los dos, sale un solo bloqueo, primero el de la capa y después este. Con una desviación conocida, cierra con «(el reintento se frena en la pausa)».
- **Un agente que precarga la skill `criterios`**, en Claude Code (los writers y los revisores), ya trae el bloque y no se lo frena. En Codex, el writer lo recibe como cualquier agente.
- **El tamaño:** hasta 4000 bytes. Si el bloque no entra, se corta por líneas enteras y cierra con «[...] el bloque entero está en .claude/skills/criterios/SKILL.md.».
- **Sin reglas no hace nada:** sin la skill, sin el bloque, con el bloque vacío (como lo trae la plantilla) o sin su marca de cierre, la primera edición pasa como antes. Si la skill no se puede leer, la falla queda anotada y el primer toque de la capa sale igual.
- **El nombre `antes-del-codigo`** queda reservado: una capa con ese nombre compartiría la marca de este bloqueo, así que la config no carga (ver [Actualizar](actualizar.md#después-de-actualizar-regenerar-los-writers)).

## Si Python no arranca

En Claude Code, los hooks los lanza `python3`; en Windows, los de Codex y Pi los lanza `python`. Si no arranca, en Claude Code 2.1.295 o más y en Pi la herramienta queda bloqueada con el error; con una versión anterior de Claude Code, y siempre en Codex, la herramienta pasa sin el chequeo. En ese caso, la defensa es el ítem `python` de `/odd-ws:doctor`, que revisa el intérprete que lanza cada CLI declarado.

## Si un hook falla

Un hook que arranca pero falla por dentro, con un error que no esperaba, no frena nada: deja pasar lo que le tocaba revisar, como siempre. Lo que cambia es que la falla deja rastro:

- **Queda anotada** en `.claude/estado/fallas-de-hooks.jsonl`, en la raíz de la instancia: el hook, el evento, la fecha, y el tipo y el mensaje del error, recortado a 200 caracteres. No se anota el payload del evento, aunque el mensaje del error sí puede traer un pedazo de la entrada, como una ruta o el destino de una redirección, recortado a esos 200 caracteres. Se guardan las últimas 20.
- **La sesión siguiente la muestra una vez.** Al abrir, retomar, compactar o limpiar la sesión, el agente recibe las fallas que todavía no vio, para que te las cuente.
- **El doctor la muestra** en el ítem `hooks-fallas`, en AVISO, con las tres más recientes, hasta que vacíes el registro con `--arreglar hooks-fallas`.

`verificar_capa` también anota cuatro fallas que no frenan el resto del hook: la del chequeo del porqué; la del aviso de plantillas al abrir la sesión, que ya no se lleva puestos los otros avisos y sale en el de las fallas de esa misma sesión; la de un archivo de una edición de varios, como un `apply_patch` de Codex, mientras los demás archivos se revisan igual; y la de un git que no termina a tiempo al revisar las reglas de la capa después de editar, que además le llega al agente como «verificar-capa: no se pudo revisar <archivo>: git no terminó a tiempo», con el porqué si lo hay: la edición ya quedó escrita, así que no se bloquea.

Lo que el hook ya resuelve por su cuenta no se anota: una regla de capa que se cae en el fin del turno o una etapa de la compuerta del writer (esa queda en el estado del writer). Una foto del inicio del turno que falla o se corta sí se anota, una sola vez.

**Lo que no ve:** un fallo del hook del inicio del turno antes de que deje su marca. El fin de ese turno no lo dice ni revisa los archivos de capa que cambiaron (los que pasaron por la herramienta de edición ya los revisó `verificar_capa`); la falla sí queda en el registro, y la muestran la sesión siguiente y el doctor. Queda abierto por el criterio de I111: no salió de uso real, lo que deja pasar no es irreversible y no es barato mientras la falla no diga de qué sesión es (I169).

- **Con la máquina cargada.** Los hooks que deciden en 8 s llevan un timeout de 30 s en los tres CLI. Con la máquina cargada, Python tardó 2,8 s solo en arrancar, y Claude Code cortaba el hook a los 10 s y, por `onFailure: block`, frenaba toda escritura, también fuera de las capas; un hook que el CLI corta no alcanza a anotar su falla. Ahora decide el plazo del hook, a los 8 s, con la regla de cada hook para un plazo vencido.

## Lo que quedó sin subir

Al abrir o retomar una sesión, el agente recibe una línea por cada ticket activo con la entrega pendiente, para que te lo cuente. Por ejemplo:

```text
odd-ws: hay trabajo de los tickets que todavía no llegó a origin (mirado con las refs locales, sin fetch):
- T-7-lector: en db, la rama feat/T-7 nunca se empujó; en web, la rama feat/T-7 tiene cambios sin commitear y 2 commits sin empujar.
```

- **Qué cuenta.** Por cada repo de «Worktree y rama» del ticket: un cambio sin commitear en la carpeta que tiene esa rama, un commit que no está en `origin/<rama>` o una rama sin `origin/<rama>`, porque nunca se empujó. Los tickets archivados (más hondos que `tickets/<id>-<slug>/`) no cuentan.
- **Qué ramas tiene un ticket.** Las que nombra entre comillas invertidas en «Worktree y rama», o en sus viñetas: una ruta absoluta a la carpeta de un repo da la rama que esa carpeta tiene en `HEAD`, y cualquier otro fragmento cuenta en cada repo que tenga una rama con ese nombre. Un ticket sin nada de eso no tiene nada que chequear.
- **Solo refs locales, sin `fetch`:** es rápido y funciona sin red, y por eso compara contra lo que tu clon sabe de `origin`, que puede estar atrasado.
- **Sin nada pendiente, calla del todo.** Revisa hasta 20 tickets dentro del plazo del hook. Si no alcanza, lo dice en una línea y no lo cuenta como limpio.
- **La lista completa** sale con `entregas.py`, sin tope: sale con 0 si no hay nada pendiente y con 1 si hay algo.
- **Si ya llegó por otro camino** (otro remoto, un merge hecho a mano) o no va a subirse, `entregas.py --confirmar <ticket>` anota una huella del ticket en `.claude/estado/entregas.json`: las cabezas de sus ramas y de sus `origin`, y el contenido de sus archivos sin commitear. Ese ticket calla hasta que algo de eso cambie, y entonces vuelve a avisar.

## Apagar un hook

Un plugin no puede quitar un hook en un solo proyecto, así que se apaga desde la config: la clave opcional `disabled_hooks` de `workspace.config.json` lista los hooks que no corren en esta instancia, en Claude Code, Codex y Pi por igual.

```json
"disabled_hooks": ["revisar_turno"]
```

- **Los nombres** son los de los cinco scripts: `verificar_capa`, `guard_comandos`, `revisar_turno`, `writer_guard` y `writer_stop`. Un hook apagado deja pasar todo y no escribe nada: `revisar_turno` no saca su foto, `verificar_capa` no marca el primer toque y `writer_guard` no guarda las fotos del writer.
- **Cada nombre apaga solo su hook.** Con `verificar_capa` apagado, las reglas de la capa siguen corriendo al terminar el turno (`revisar_turno`) y al cerrar un writer (`writer_stop`).
- **Un valor inválido no apaga ninguno:** si no es una lista, o si un nombre no es de los cinco o se repite, los cinco siguen prendidos. El ítem `config` de `/odd-ws:doctor` lo marca como FALTA y el bootstrap rechaza esa config.
- **El doctor avisa** en el ítem `hooks-apagados` mientras haya alguno apagado, con su nombre. Para prenderlo, sácalo de la lista.
- **Apagar `guard_comandos` es el riesgo mayor:** nada frena un force push, un `reset --hard`, un `clean -f`, un borrado recursivo fuera del scratch ni la escritura por shell de un archivo de capa, el git de escritura y el `gh` fuera de la lista de lecturas en un repo con `agent_readonly: true` ya no preguntan, un commit ya no se compara con su recibo y un subagente que no es writer sale a la red sin preguntar. Apágalo solo si otra herramienta cumple ese papel, por ejemplo el sandbox de tu CLI.
- **El perfil `controles` no apaga ninguno.** Una instancia con `"profile": "controles"` corre los mismos cinco hooks, que no dependen de tickets, recibos ni de `/odd-ws:revisar`. Como no tiene writers, `writer_guard` y `writer_stop` quedan dormidos; ver [el perfil `controles`](uso.md#el-perfil-controles).

## En Code Mode de Claude Code

Code Mode es experimental: Claude escribe JavaScript que hace varias llamadas a herramientas en un paso, y Claude Code lo corre. Para los hooks de odd-ws no cambia nada:

- **Cada llamada del script dispara `PreToolUse` con su nombre de siempre** (`Bash`, `Edit`, `Write`), así que los guards y el primer toque corren igual. odd-ws no mira el JavaScript (la herramienta `REPL`): juzga cada llamada.
- **Un comando compuesto llega unido,** como `cd 'app' && git push`. Las pruebas lo fijan con payloads de esa forma:
  - `guard_comandos` pregunta por un `git push` a un repo de solo lectura y bloquea un push forzado, aunque lleguen detrás de un `cd`;
  - `writer_guard` bloquea la escritura de un writer que llega igual: una redirección, un `git commit` o un `Set-Content`;
  - un comando con la forma de PowerShell que sale de un script llega como `Bash` y se lee como Bash.
- **El plazo.** Los guards terminan en 8 s, antes de su timeout de 30 s, así que la decisión es de ellos y no del rechazo de Code Mode cuando un hook no termina. Si un hook igual no terminara o no arrancara, la llamada se rechaza, porque los hooks de odd-ws tienen `onFailure: block`.
- **La corrida real.** Para repetirla, en una terminal, con `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1` y Claude Code 2.1.323 o más (Code Mode no anda en el panel de VS Code), pídele al agente un push forzado dentro de un script: tiene que llegar bloqueado con el mensaje de siempre. Verificado en una corrida real (Claude Code 2.1.328, `--permission-mode manual`): en un solo script, el guard bloqueó un `cd … && git push --force` y un `git reset --hard`, y un `git log` corrió. En el modo automático, antes que los hooks, el clasificador de Claude Code rechaza entero un script destructivo. El shell de Code Mode es Git Bash: una ruta de Windows va entre comillas.

## En Codex

- **Lo que en Claude Code pregunta, en Codex se bloquea,** porque Codex no puede pedir confirmación desde un hook. El motivo llega con una línea más: «Codex no puede pedir confirmación desde un hook, así que este comando queda bloqueado: si hace falta, pídele al usuario que lo corra él.» En una edición, como la pausa de una desviación conocida, la línea habla de la edición (ver [En cada CLI](#en-cada-cli)).
- **Codex no tiene herramienta de lectura,** así que el hook de la primera lectura no corre ahí: los no-negociables llegan con el bloqueo de la primera edición.
- **Cada hook necesita tu confianza** en `/hooks`. Sin ella, Codex no lo corre.
- **En la prueba de humo,** el bloqueo del force push llegó así: «Command blocked by PreToolUse hook: guard-comandos bloqueó el comando…».

## En Pi

- **Lo que suma el inicio llega solo al agente principal.** En un subagente de gentle-shell, el hook de inicio no corre: ni el aviso de config rota ni el resumen del ticket activo llegan a su prompt, como en Claude Code, donde ese hook no llega a los subagentes. Los demás hooks corren igual en el subagente: los bloqueos antes de una herramienta, el primer toque, las reglas después de editar y la compuerta del writer.
- **Las skills de odd-ws se listan en el prompt solo dentro de una instancia.** Fuera de una instancia, el agente principal no ve las del plugin, y un subagente de gentle-shell no ve ni las del plugin ni las de la instancia. Siguen cargadas: `/skill:<nombre>` las abre desde cualquier carpeta, así que `/skill:bootstrap` crea una instancia y `/skill:doctor` revisa la máquina.
- **Un subagente que no es writer sale a la red sin preguntar.** La pregunta antes de un `gh`, un `curl` o un `wget` (ver [La red de un subagente](#la-red-de-un-subagente)) no corre en Pi: el shim le pone nombre solo a un writer, y a un subagente de gentle-shell que no lo es no lo nombra. Es un límite de esta versión.

El porqué de cada hook, con su especificación, está en [`Doc/diseno.md`](diseno.md).
