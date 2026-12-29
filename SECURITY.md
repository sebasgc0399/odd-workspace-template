# Seguridad

odd-ws corre en tu máquina: hooks que leen lo que el agente va a hacer, scripts que corres tú y skills que guían al agente. Acá está cómo reportar una falla de seguridad, qué protege odd-ws y qué no, y todo lo que puede salir de tu máquina.

## Reportar una vulnerabilidad

No abras un issue público ni un pull request con el detalle. Repórtala en privado con la función de GitHub: en la pestaña **Security** del repo, **Report a vulnerability** ([el formulario](https://github.com/sebasgc0399/odd-workspace-template/security/advisories/new)). Solo la ven los mantenedores, y la conversación y el arreglo siguen ahí hasta que se publican.

Incluye:

- la versión de odd-ws (la de `plugin/.claude-plugin/plugin.json`) y el CLI donde corre (Claude Code, Codex o Pi), con su versión;
- el sistema operativo;
- los pasos para reproducirla y qué esperabas que pasara.

No pegues secretos reales, rutas con tu usuario ni código de tu empresa: un ejemplo mínimo alcanza. Si el formulario no aparece, abre un issue que diga solo que tienes un reporte de seguridad, sin detalles, y el mantenedor te abre un canal privado.

Los arreglos salen en la versión siguiente: actualiza a la última etiqueta `odd-ws--v*`.

## Cómo te llega una versión

Cada versión es una etiqueta `odd-ws--v*` de este repo, que no se puede mover ni borrar. Antes de publicarla, ese mismo commit pasa las pruebas en Windows, macOS y Linux.

- **En Claude Code** se queda en la que instalaste hasta que la actualizas, salvo que prendas la actualización automática de su marketplace.
- **En Codex** se queda si la instalaste con `--ref`. Sin eso, Codex baja lo último de `main` cada vez que se abre, y no te lo dice ([cómo fijarla](Doc/actualizar.md#en-codex)).
- **En gentle-shell (Pi)** se queda en la etiqueta que instalaste.

## El modelo de amenaza

La fuente es [`Doc/diseno.md`](Doc/diseno.md#guard-de-comandos-guard_comandospy-l48-l49-l52-l53). En resumen:

- **Los guards frenan los errores y los atajos del agente, no a un agente que los esquiva a propósito.** Bloquean un push forzado, un `reset --hard`, un `clean -f`, un borrado recursivo fuera del scratch y la escritura por shell en un archivo de capa, y preguntan antes de un git de escritura en un repo de solo lectura, también dentro de un `bash -c` o con la ruta completa de git. Antes de que un subagente que no es writer corra `gh`, `curl`, `wget`, `Invoke-WebRequest` o `Invoke-RestMethod` con tu sesión, preguntan en Claude Code y en Pi con pantalla, y bloquean en Codex y en Pi sin pantalla (ver [La red de un subagente](Doc/hooks.md#la-red-de-un-subagente)). En el perfil `controles` esa regla no corre. En un repo de solo lectura, la sesión principal también pregunta antes de un `gh` fuera de una lista corta de lecturas (ver [El `gh` de la sesión principal](Doc/hooks.md#el-gh-de-la-sesión-principal-en-un-repo-de-solo-lectura)). Pero leen texto, y el shell es un lenguaje completo: una palabra partida con un escape (`gi\t`) pasa. Contra eso protege el sandbox de tu CLI, no un hook.
- **Un hook que falla por dentro deja pasar,** y la falla queda anotada (ver [Si un hook falla](Doc/hooks.md#si-un-hook-falla)). Si Python no arranca, nada se revisa: Claude Code te lo avisa en cada mensaje y pregunta antes de lo que no tiene vuelta; Codex deja pasar todo y Pi frena todo (ver [Si Python no arranca](Doc/hooks.md#si-python-no-arranca)).
- **Las reglas de una instancia son código que corre en tus hooks, con tus permisos.** Por eso una instancia no cuenta hasta que esta máquina la aceptó: la que creas con `/odd-ws:bootstrap` queda aceptada, y la que clonas de otra persona la aceptas tú con `/odd-ws:doctor`. Mientras tanto no corre ninguna de sus reglas, su config no apaga ningún guard y su texto no llega al agente; el guard de comandos sigue frenando lo que no tiene vuelta atrás. Aceptarla vale para la carpeta, con lo que traiga después: un `git pull`, u otra rama. **Si tu instancia está dentro del repo de código, pasar a la rama de un desconocido, como el PR de un fork, corre las reglas de esa rama, y su config puede apagar tus guards sin avisarte.** Mira antes qué cambia en `.claude/` y en `workspace.config.json`. Crear una instancia dentro de un repo ajeno también acepta lo que ese repo ya trae, con sus hooks de git: la propuesta te nombra ese código antes de tu sí. Y un comando al que le pasas la carpeta con `--raiz` no mira la lista: la carpeta la nombras tú. La lista está en `~/.odd-ws/aceptadas.json`. **Antes de la `0.59.0` no se pedía:** abrir un repo ajeno, o pasar a una rama ajena, preparados para eso, podía correr su código. En Codex y en gentle-shell, en cualquier carpeta; en Claude Code, en las que tienen odd-ws encendido. **Antes de la `0.60.0`,** en Windows con Codex, o con Python 3.10 o 3.11, un programa puesto en esa carpeta con el nombre de uno del sistema podía correr en su lugar. **Antes de la `0.71.0`,** completar con el bootstrap una instancia ajena sin aceptar le encendía sus hooks de git y sus reglas, y una carpeta de un repo ajeno con forma de repo de git podía correr un programa cuando odd-ws le preguntaba algo a git ahí. Eso último lo frena git desde su versión 2.38, con `safe.bareRepository`: con uno anterior, sigue.
- **Un paquete de reglas es código que corre en tus hooks, con tus permisos.** No hay contenedor: el lock fija el commit, la huella detecta una edición local y el código se lee en el diff antes del commit (ver [El modelo de seguridad](Doc/capas-y-reglas.md#el-modelo-de-seguridad)).
- **Los secretos.** odd-ws tapa las claves conocidas en el texto que guarda en la instancia. El pre-commit de la instancia frena un archivo de secretos (`.env`, una clave, un `credentials*.json`) y una clave privada pegada, también en un archivo de más de 5 MiB o binario y en UTF-16, y la `private_key` de una cuenta de servicio de Google aunque no traiga encabezado PEM. En los repos de código de `workspace.config.json`, `guard_comandos` pregunta antes de un `git add` o un `git commit` que mete un archivo de secretos o una clave privada, también cuando el repo llega por `GIT_DIR` y `GIT_WORK_TREE` delante del `git` (ver [Los secretos que entran a un repo de código](Doc/hooks.md#los-secretos-que-entran-a-un-repo-de-código)). Lee lo que está en tu máquina (el disco o el índice de git) y no manda nada afuera. `paquetes.py revisar` busca rutas personales, claves privadas y fuentes locales antes de que publiques un paquete.
- **El texto que llega al agente es un dato, no una orden.** El `no-negociables.md` de un paquete entra al contexto del agente: en un paquete que no es de confianza, léelo como una pista. El primer toque cita el de un paquete, línea por línea, con el paquete, su etiqueta y su fuente. `paquetes.py importar` y `actualizar` (también con `--ensayo`), `paquetes.py revisar` y el doctor avisan de cada frase de alta señal de inyección de prompt que trae, con su archivo y su línea, y no descartan nada (ver [El modelo de seguridad](Doc/capas-y-reglas.md#el-modelo-de-seguridad)). Una paráfrasis pasa: el aviso no reemplaza leerlo.
- **odd-ws no tiene telemetría.**

## Lo que sale de tu máquina

odd-ws no importa módulos de red de Python (`socket`, `http`, `requests`, `urllib.request`). Lo único que puede salir a la red son los programas que lanza, y a cada uno lo lanza un comando que corres tú. Los hooks no lanzan nada que salga a la red: el aviso de lo que quedó sin subir mira las refs locales, sin `fetch`, y una ruta de red (`\\servidor\c\x.ts`), en una edición o en un comando, se compara por su texto, sin buscar el servidor, salvo que ya trabajes en él. Hay una salvedad, que es de git y no de odd-ws: en un clon parcial (`git clone --filter=blob:none`), cuando un hook lee la historia de un archivo (el `git blame` del porqué, el diff de los chequeos de capa), git baja de `origin` los blobs que le faltan, como en cualquier comando que los lea (ver la última fila).

| Qué corre | Cuándo | Adónde va | Dónde está |
|---|---|---|---|
| `git ls-remote --tags` | `paquetes.py importar` y `actualizar` (`/odd-ws:paquetes`) | La fuente del paquete que le das: https, ssh, `git://` o una ruta local | `plugin/scripts/paquetes.py`, en `resolver_etiqueta` |
| `git clone --depth 1` de esa etiqueta | Lo mismo, después del `ls-remote` | La misma fuente | `plugin/scripts/paquetes.py`, en `clon` |
| `git fetch origin` de las ramas, sin etiquetas | `auditar_ramas.py`, antes de publicar (la entrega de `/odd-ws:cerrar`) | El `origin` de cada repo de tu config | `plugin/scripts/odd_ws/auditoria_de_ramas.py`, en `_fetch` |
| `gh pr view`, `gh pr checks` y `gh api graphql`, de solo lectura: el estado del PR, sus checks y dónde están sus hilos sin resolver, sin el texto de ningún comentario | `vigilar_pr.py`, solo cuando pides el estado del PR de una rama (la entrega de `/odd-ws:cerrar`) | GitHub, con la sesión de tu `gh`, al repo del PR; con un remoto que no es de GitHub no lanza nada | `plugin/scripts/vigilar_pr.py` |
| `claude plugin install odd-ws@odd-workspace-template --scope local`, en cada repo de código que no lo tenga | `bootstrap.py --proponer --spec … --aplicar` (`/odd-ws:bootstrap`), después de tu sí a la propuesta, que lo dice | Lo que haga Claude Code: instala desde el marketplace que ya registraste, y puede bajarlo de GitHub | `plugin/scripts/bootstrap.py`, en `_encender` |
| `claude plugin marketplace add` | `/odd-ws:doctor --arreglar marketplace`, solo si lo pides | GitHub, al repo de odd-ws | `plugin/scripts/odd_ws/hosts/claude_code.py` lo arma y `plugin/scripts/doctor.py` lo corre |
| `gentle-ai review mode disable --scope clone` | `/odd-ws:doctor --arreglar rdd`, solo si lo pides | Lo que haga gentle-ai | `plugin/scripts/doctor.py` |
| Consultas a otros CLI: `gentle-ai review mode status` (también con `--cwd <repo> --json`, una vez por repo de la config), `gentle-ai telemetry status`, `gentle-ai version`, `engram version`, `jq --version`, `claude --version`, `codex --version`, `pi --version` y `gentle-shell --version` | Cada `/odd-ws:doctor`, también el que corre `/odd-ws:bootstrap` al terminar | odd-ws no les pide red; si un CLI sale a la red por su cuenta, eso es de ese CLI | `plugin/scripts/doctor.py`, `plugin/scripts/odd_ws/hosts/claude_code.py`, `plugin/scripts/odd_ws/hosts/codex.py` y `plugin/scripts/odd_ws/hosts/pi.py` |
| `gh config get -h <host> user`, de solo lectura: el usuario de tu sesión de `gh` | `bootstrap.py --proponer`, solo si el remoto es de GitHub, una vez por host | Nada: lo lee de la config local de tu `gh`, sin salir a la red | `plugin/scripts/bootstrap.py` |
| `gh release create` | Solo en el CI de este repo, al empujar una etiqueta `odd-ws--v*` | GitHub | `.github/workflows/release.yml`, nunca en tu máquina |
| La bajada de los blobs que faltan, que git hace solo en un clon parcial | Cuando un hook o un script lee la historia de un archivo (`git blame`, `git diff`, `git show`, `git log`) en un repo clonado con `--filter` | El `origin` de ese repo | Git, en cualquier comando que lea un blob que falta; odd-ws no la pide. Con `GIT_NO_LAZY_FETCH=1` en el entorno, git no baja nada, y el chequeo que lo necesitaba dice «no se pudo chequear» |

- **Lo que corre el agente no es de esta lista.** Un `git push` que le pides, o un `git fetch` que sugiere una skill, lo corre el agente con la herramienta de shell de tu CLI: pasa por sus permisos y por los guards, y ningún script de odd-ws lo lanza por su cuenta. En el perfil `completo`, si un subagente que no es writer corre `gh`, `curl`, `wget`, `Invoke-WebRequest` o `Invoke-RestMethod`, el guard pregunta antes en Claude Code y en Pi con pantalla, y lo bloquea en Codex y en Pi sin pantalla. En `controles` no pregunta. En un repo `agent_readonly`, la sesión principal pregunta antes de un `gh` fuera de una lista corta de lecturas (en Codex, y en Pi sin pantalla, lo bloquea).
- **Cómo se mantiene al día.** `tools/inventario_de_red.tests.py`, que corre en el pre-commit de este repo, lee con el AST de Python el código de `plugin/` y de `tools/` (sin las pruebas). Junta los textos que son un verbo de red (`fetch`, `push`, `pull`, `ls-remote`, `clone`, `marketplace`, `curl`, `wget`, `gh`), los que traen `http://` o `https://` y los imports de red. Cada archivo con uno tiene que estar en esta tabla, o en las excepciones de la prueba con su porqué: los guards, que leen esos verbos para frenarlos y no los corren. Un archivo nuevo que sale a la red sin entrar acá la pone en rojo.
- **Lo que la prueba no ve:**
  - un verbo dentro de un texto más largo, como `"git fetch origin"` en un solo string, o armado por partes;
  - un verbo de red que no está en su lista, como `git remote update`, `git submodule update --remote`, `ssh` o `npm install`;
  - un módulo que se importa por su nombre en un texto (`importlib.import_module("socket")`), o `import urllib` seguido de `urllib.request`;
  - una llamada nueva dentro de un archivo que ya está en la tabla, porque mira archivo por archivo;
  - la bajada de blobs de un clon parcial, que hace git y no está en el código.

  odd-ws lanza sus programas con la lista de argumentos, sin `shell=True`.
