# ![odd-ws: que tu agente no vuelva a cometer el mismo error. A la derecha, una línea de SQL marcada en rojo y el chequeo que la frena: verificar-capa, SQL-01 CRITICAL, no filtra WHERE activo.](Doc/img/odd-ws-banner.png)

[![Pruebas](https://github.com/sebasgc0399/odd-workspace-template/actions/workflows/pruebas.yml/badge.svg?branch=main)](https://github.com/sebasgc0399/odd-workspace-template/actions/workflows/pruebas.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)

**Que tu agente no vuelva a cometer el mismo error.** `odd-ws` es un plugin que convierte lo que le corriges al agente en un proyecto en reglas de tu repo, en vez de notas que tiene que recordar: un chequeo que corre solo cuando algo del repo la hace comprobable (una carpeta, un nombre, un patrón); si no, una regla que el agente lee antes de escribir.

**Funciona con** Claude Code · Codex CLI · gentle-shell (Pi)

**Versión actual:** `0.51.0` ([qué cambió en cada versión](CHANGELOG.md)).

[Inicio rápido](#inicio-rápido) · [Instalación](#instalación) · [Guía de uso](Doc/uso.md) · [Página del proyecto](https://sebasgc0399.github.io/odd-workspace-template/) · [La instalación en video](https://youtu.be/-92eWjnwjtw)

## La corrección se vuelve regla

Le corriges algo al agente y, en la sesión siguiente, lo repite, porque la corrección quedó en el chat. `odd-ws` sigue el principio *Mecanismo > Memoria*. Con `/odd-ws:graduar`, esa corrección se vuelve una regla de tu repo. Si algo del repo la hace comprobable, como una carpeta (`vistas/`), un nombre o un patrón, la regla es, con tu sí, un chequeo que corre solo desde ahí. Si no, es una regla que el agente lee antes de escribir.

```mermaid
flowchart LR
    A["El agente comete<br/>un error"] --> B["Lo corriges"]
    B --> C["/odd-ws:graduar<br/>lo vuelve regla"]
    C --> D["Un chequeo<br/>o una skill"]
    D --> E["Corre solo<br/>la próxima vez"]
```

![Ejemplo del ciclo de odd-ws. El agente escribe una vista sin el filtro WHERE activo = 1, el usuario lo corrige en el ticket, /odd-ws:cerrar lo vuelve la regla SQL-01 y en el próximo ticket el chequeo la marca solo como SQL-01 CRITICAL. En el chat es un consejo; en tu repo, es un chequeo.](Doc/img/odd-ws-portada.gif)

*Un ejemplo del ciclo, armado con un ticket de prueba (perfil `completo`). No es una grabación.*

Una instancia nueva arranca sin reglas. Se suman cuando conviertes en regla una corrección con `/odd-ws:graduar`, cuando cierras tickets o cuando las traes de otro repo con `/odd-ws:paquetes`.

Cuatro palabras que vas a ver en todo el proyecto:

| Palabra | Qué es |
|---|---|
| Instancia | Una carpeta aparte, al lado de tus repos, con su propio git: tus reglas y, en el perfil `completo`, tickets y agentes. Apunta a tus repos por su ruta |
| Ticket | La carpeta de una tarea, con su objetivo, sus criterios de aceptación y su alcance |
| Capa | Una tecnología de tu proyecto (SQL, C#, Android…) con sus reglas |
| Regla | Una corrección convertida en regla de tu repo: un chequeo cuando algo del repo la hace comprobable, o una regla que el agente lee antes de escribir. Un chequeo avisa hasta que se calibra contra tu código; después bloquea |

## La calibración decide qué bloquea

Un chequeo que nunca dijo que sí no prueba nada cuando dice que no. Por eso una regla que pide bloquear empieza avisando, y bloquea recién cuando pasa dos pruebas contra tu código.

- **El sembrado es el control positivo.** La regla declara el defecto que tiene que atrapar, mejor si son las líneas del incidente real, leídas de git. Si no lo atrapa, solo avisa.
- **El corpus es el control negativo.** La regla pasa sobre una carpeta de tu código real y tiene que dar 0 aciertos en bloqueo, para que un bloqueo no sea ruido. Si salta ahí, solo avisa. Si salta en código viejo que no puedes tocar, aceptas esos aciertos como legado (la línea base), y la regla bloquea solo lo nuevo.

`/odd-ws:cerrar` y `/odd-ws:graduar` corren la calibración después de escribir la regla y te muestran si ya puede bloquear o por qué solo avisa. El resultado queda en `.claude/registro/calibracion.json`, que se commitea con la instancia.

Una regla calibrada vuelve a avisar en tres casos. Si cambia su módulo, hasta que la recalibres. Si un bloqueo fue un falso positivo, una disputa la vuelve aviso hasta que se arregle su chequeo. Y si pasó gracias a su legado aceptado y la línea base deja de valer, hasta que la recalibres o vuelvas a confirmar su legado; si `linea-base.json` se rompió, primero arréglalo, o bórralo y vuelve a confirmar el legado.

Las condiciones exactas están en [Cuándo bloquea una regla](Doc/capas-y-reglas.md#cuándo-bloquea-una-regla), y el porqué, en corto, en [Por qué odd-ws funciona así](Doc/porque.md).

## Inicio rápido

Con Claude Code, en tres pasos:

1. **Instala el plugin** desde una carpeta aparte, al lado de tus repos de código (puede estar vacía). Esa carpeta va a ser la instancia.

   ```text
   claude plugin marketplace add sebasgc0399/odd-workspace-template
   claude plugin install odd-ws@odd-workspace-template --scope project
   ```

2. **Abre `claude` en esa carpeta y corre `/odd-ws:bootstrap`.** Te muestra la propuesta completa, solo escribe después de tu sí y termina con el doctor, que avisa qué falta. Registra tus repos de git en `~/.odd-ws/instancias.json`, para que los hooks también corran en una sesión abierta en el repo, y te deja un solo paso por repo: instalar el plugin ahí con `--scope local` (lo corre el agente, con tu sí) y `/reload-plugins` (lo corres tú).
3. **Crea tu primera regla.** Trabaja como siempre y, cuando le corrijas al agente algo que no quieres que repita, escribe `/odd-ws:graduar`: te muestra la regla y, con tu sí, la guarda.

Para sumar tickets, y agentes que escriben y revisan, pasa al [perfil `completo`](Doc/uso.md#el-perfil-controles) y abre tu primer ticket con `/odd-ws:abrir`.

¿Usas Codex o gentle-shell? Sigue la guía de [Codex CLI](#con-codex-cli) o la de [gentle-shell (Pi)](#con-gentle-shell-pi).

¿Solo lo estás probando? [Desinstalarlo](Doc/uso.md#desinstalar) son tres pasos, y tus reglas y tus tickets se quedan contigo.

## Qué te da

El bootstrap propone el perfil `controles`:

- **Tus correcciones se vuelven reglas** con `/odd-ws:graduar`, en un commit de la instancia. Con `ask_before_commit` en la config, te pregunta antes.
- **Los hooks revisan cada edición y cada comando.** Corren las reglas de la capa del archivo y frenan los comandos peligrosos, también cuando el agente escribe por la shell. Frenan errores y atajos, no a un agente que los esquiva a propósito (para eso está el sandbox de tu sistema). Fuera de una instancia, o de un repo de código que el bootstrap registró para ella, dejan pasar todo.
- **El doctor** te dice qué falta en tu máquina y en la instancia, y cómo arreglarlo.
- **Puedes apagar un hook puntual** con `disabled_hooks` en la config, sin desinstalar el plugin ([Hooks](Doc/hooks.md)).

Si lo pides, el perfil `completo` suma:

- **Una carpeta por ticket,** con su objetivo, sus criterios de aceptación y su alcance. Lo aprendido en él sube a reglas y docs al cerrarlo.
- **Agentes con compuerta** para los cambios grandes, y revisores que dejan un recibo atado al diff, con su costo.

### Así se ve un bloqueo

Tu agente intenta `git push --force origin main`. El hook de comandos lo frena antes de que corra, y el agente recibe este mensaje:

> guard-comandos bloqueó el comando: git push forzado (no lo corras tú: un lease sin `ref:sha` lo satisface cualquier `fetch`; para forzar con seguridad, el usuario mira `git log <remoto>/<rama>` y corre `git push --force-with-lease=<rama>:<sha que esperas> <remoto> <rama>`). Si la operación es deliberada, que la corra el usuario a mano.<br>
> Comando: «git push --force origin main»

Este guard viene con el plugin y frena desde el primer día, sin calibrarse. En tu stack pasa algo parecido. Si el agente no cargó los no-negociables de una capa, su primera edición ahí se bloquea y los recibe, y después de cada edición corren las reglas de la capa. El detalle está en [Hooks](Doc/hooks.md).

**Qué esperar.** No toda corrección se vuelve un chequeo: muchas solo se pueden escribir como una regla que el agente lee. En dos proyectos reales, el 26 % y el 9 % de las reglas vivas son chequeos. El primer día frenan el guard de comandos y la carga de los no-negociables de cada capa; los chequeos llegan a medida que conviertes correcciones en reglas. [`reglas.py --medir`](Doc/capas-y-reglas.md#medir-si-funciona) te da la proporción de tu instancia.

## Por dónde empezar

| Si ya usas… | Haz esto |
|---|---|
| Solo Claude Code | Instala el plugin y corre `/odd-ws:bootstrap` ([Inicio rápido](#inicio-rápido)) |
| gentle-ai | Lo mismo: el perfil `controles` conserva su revisión. Con el `completo`, el doctor te propone apagarla solo en el clon de la instancia ([más abajo](#junto-a-gentle-ai-y-engram)) |
| Codex o gentle-shell (Pi) | Crea la instancia con su bootstrap (`$bootstrap` o `/skill:bootstrap`) y sigue su guía ([Codex](#con-codex-cli) o [gentle-shell](#con-gentle-shell-pi)) |

Para tener tickets y revisores desde el primer día, pídele al bootstrap el perfil `completo`.

## Instalación

Este repo es un marketplace con un solo plugin, `odd-ws`. Revisa los requisitos y sigue la guía de tu CLI.

En video: [la instalación con Claude Code, paso a paso](https://youtu.be/-92eWjnwjtw), en 5 minutos y en español.

| Herramienta | Versión |
|---|---|
| Python, invocable como `python3` | 3.10 o más. El doctor pide 3.11 o más para leer la config de Codex |
| Git | En Windows, Git for Windows: su `sh` lanza los hooks de Claude Code |
| Claude Code | 2.1.284 o más; se recomienda 2.1.295 o más |
| Codex CLI, si lo usas | 0.144 o más; 0.167 o más para los writers. En Windows, sus hooks lanzan `python` |
| Pi, si lo usas | 1.5.0 o más. En Windows, sus hooks lanzan `python` |
| gentle-shell, para los writers en Pi | El de `npm i -g gentle-pi`. Sin él, Pi corre los guards, pero no los writers |

En Windows, `python3` lo crean el Python install manager de python.org y la Microsoft Store, no el instalador clásico. Los hooks no lanzan el alias de WindowsApps que no es un Python (el que abre la Store o el del install manager): buscan el siguiente en el PATH y, si no hay, el del install manager. El alias de un Python instalado desde la Store sí lo usan. El detalle y las herramientas opcionales están en [Requisitos de la máquina](Doc/uso.md#requisitos-de-la-máquina).

### Con Claude Code

1. **Instala el plugin** desde la carpeta de la instancia: una carpeta aparte, no la de tu repo de código (puede estar vacía).

   ```text
   claude plugin marketplace add sebasgc0399/odd-workspace-template
   claude plugin install odd-ws@odd-workspace-template --scope project
   ```

   **`--scope project` es obligatorio:** sin él, los hooks correrían en todos tus proyectos. Si `marketplace add` falla con «its source doesn't match its extraKnownMarketplaces entry», el marketplace ya está registrado con otra fuente (por ejemplo, la URL git completa). No hace falta registrarlo de nuevo: sigue con `plugin install`.

2. **Abre `claude` en esa carpeta y corre `/odd-ws:bootstrap`.** Toma tus repos del `.code-workspace` o te pregunta cuáles son, te muestra la propuesta completa (proyecto, repos y capas) junto con el plan y solo escribe después de tu sí, con el primer commit incluido. También registra tus repos de git, y por cada uno te da el paso de instalar el plugin ahí con `--scope local` ([Desde un repo de código](Doc/hooks.md#desde-un-repo-de-código)).
3. **Arregla lo que el doctor marque FALTA** y crea tu primera regla con `/odd-ws:graduar`. Vuelve a correrlo (`/odd-ws:doctor`) hasta que no quede ninguna.

En el perfil `completo`, antes de tu primer ticket lee las [reglas de la instalación](Doc/uso.md#reglas-de-la-instalación): cada ticket lleva su `.claude/settings.json` y su sesión se abre con `--add-dir`.

### Con Codex CLI

Codex trabaja sobre la misma instancia: `.claude/` sigue siendo la fuente, y Codex recibe sus propios archivos generados. Una instancia puede usarse con los dos CLI a la vez.

1. **Instala el plugin en Codex:**

   ```text
   codex plugin marketplace add sebasgc0399/odd-workspace-template
   codex plugin add odd-ws@odd-workspace-template
   ```

2. **Crea o completa la instancia.** En una carpeta nueva, abre `codex`, corre `$bootstrap` y dile que usas Codex: así declara `"hosts": ["codex"]`, o `["claude-code", "codex"]` si usas los dos. Sin eso, la instancia queda solo de Claude Code. En una instancia que ya existe, declara Codex en `workspace.config.json` con esa misma clave y corre el doctor con `--arreglar codex-config` y `--arreglar codex-agentes`.
3. **Abre `codex` en la raíz de la instancia,** acepta confiar en la carpeta y confía los hooks de `odd-ws` cuando Codex lo pida, o desde `/hooks`. Las skills se invocan con `$`, por ejemplo `$doctor`.

Para sumar Codex a una instancia que ya existe, o configurar los writers en Windows, ve a [Usarlo desde Codex](Doc/uso.md#usarlo-desde-codex).

### Con gentle-shell (Pi)

gentle-shell es Pi con subagentes, y trabaja sobre la misma instancia: `.claude/` sigue siendo la fuente, y, en el perfil `completo`, Pi recibe sus agentes generados en `.pi/agents`.

1. **Instala gentle-shell y el paquete de `odd-ws`.** El paquete no está en npm: se instala desde git, con la etiqueta de la versión actual.

   ```text
   npm i -g gentle-pi
   gentle-shell install git:github.com/sebasgc0399/odd-workspace-template@odd-ws--v0.51.0
   ```

   Desde un clon: `gentle-shell install <ruta del clon>`. La ruta es la raíz del clon, no `plugin/`, porque Pi instala un repo git entero. Con la fuente git, Pi corre `npm install`, así que necesita `npm` en el `PATH`. Si abres gentle-shell con `--link`, instala con `gentle-shell --link install <fuente>`.
2. **Crea o completa la instancia.** En una carpeta nueva, abre gentle-shell, corre `/skill:bootstrap` y dile que usas Pi: así declara `"hosts": ["pi"]`, o `["claude-code", "pi"]` si usas los dos. Sin eso, la instancia queda solo de Claude Code. En una instancia que ya existe, declara Pi en `workspace.config.json` con esa misma clave; los agentes de `.pi/agents` los genera el doctor en el paso 4.
3. **Abre gentle-shell en la raíz de la instancia** y dale confianza al proyecto con `/trust`. gentle-shell solo lee los agentes de `<cwd>/.pi/agents`, y sin confianza no llegan las skills de la instancia.
4. **Arregla lo que el doctor marque FALTA.** El bootstrap termina con el doctor; vuelve a correrlo con `/skill:doctor` si quedó una FALTA. En Pi, las skills del plugin se invocan con `/skill:<nombre>`. El doctor revisa la versión de Pi, gentle-shell, el paquete del home activo, la confianza del proyecto y los agentes de `.pi/agents`; en una instancia que ya existía, córrelo y aplica `--arreglar pi-agentes`.

Antes de lanzar un writer, lee [Usarlo desde gentle-shell](Doc/uso.md#usarlo-desde-gentle-shell): ahí está dónde corre el writer, qué herramientas cubren los guards y qué hacer si el doctor no arranca. Para pasar a otra versión, ve a [Actualizar el plugin](Doc/actualizar.md#en-gentle-shell-pi).

## Las skills

| Comando | Para qué |
|---|---|
| `/odd-ws:bootstrap` | Crear la instancia, o completar una que ya existe |
| `/odd-ws:doctor` | Revisar tu máquina y la instancia, y decir cómo arreglar lo que falta |
| `/odd-ws:abrir` | Empezar un ticket |
| `/odd-ws:revisar` | Revisar un cambio antes del commit |
| `/odd-ws:cerrar` | Cerrar un ticket y graduar lo aprendido; con `memorias`, las del proyecto |
| `/odd-ws:graduar` | Convertir en regla una corrección de la sesión, sin ticket |
| `/odd-ws:paquetes` | Traer, listar, cambiar de etiqueta o sacar las reglas de otro repo |
| `/odd-ws:enlaces` | Revisar, abrir y copiar los enlaces de un ticket o de cualquier `.md` |
| `/odd-ws:conocimiento` | Revisar la salud de los docs del proyecto (con la clave `knowledge` en la config) |
| `/odd-ws:eval-reviewers` | Medir un revisor contra la revisión real de un líder |

`abrir`, `revisar`, `eval-reviewers` y el cierre de un ticket son del perfil `completo`. Cuándo usar cada una y quién la dispara está en la [guía de uso](Doc/uso.md#skills).

## Junto a gentle-ai y engram

`odd-ws` no reemplaza a ninguno de los dos: cada uno cubre una parte distinta, y ninguno es obligatorio. Se pisan en una sola cosa, la revisión, y solo en una instancia con el perfil `completo`: ahí revisa `odd-ws`.

| Herramienta | De qué se encarga |
|---|---|
| gentle-ai | Cómo trabaja el agente: el flujo, la delegación y la revisión |
| engram | Qué recuerda el agente entre sesiones |
| odd-ws | Qué se exige en cada proyecto, con lo aprendido convertido en reglas y chequeos |

- **Con engram,** `/odd-ws:cerrar memorias` suma las memorias del proyecto a la propuesta y te muestra cuáles vale la pena convertir en reglas.
- **Con gentle-ai y el perfil `controles`,** la revisión sigue siendo la suya, y el doctor avisa si está apagada. Ver [El perfil `controles`](Doc/uso.md#el-perfil-controles).
- **Con gentle-ai y el perfil `completo`,** el doctor te propone apagar su revisión nativa (`rdd`) solo en el clon de la instancia, que trae revisores propios. Lo aplica con tu sí (`--arreglar rdd`), nunca solo. En tus repos de código no la toca: lee el RDD de cada uno (`rdd-<repo>`) y te avisa si sigue encendido.

## Dónde funciona

| CLI | Windows | Linux | macOS |
|---|---|---|---|
| Claude Code | Uso diario del autor, y el CI | Solo el CI | Solo el CI |
| Codex CLI | Prueba de humo a mano con la 0.144 y la 0.167, y el CI | Solo el CI | Solo el CI |
| gentle-shell (Pi) | Prueba de humo a mano con gentle-shell 4.8.0 y Pi 1.5.2, y el CI | Solo el CI | Solo el CI |

El CI (`.github/workflows/pruebas.yml`) corre todas las suites en Ubuntu, Windows y macOS. No instala ningún CLI. En Linux y macOS nadie lo probó a mano todavía.

<details>
<summary><strong>Limitaciones conocidas</strong></summary>

- **Codex en Windows:** los writers necesitan `[windows] sandbox` en la config de Codex. Con el sandbox `unelevated`, la medición de líneas del writer da 0/0. Afecta solo esa medición, no los bloqueos.
- **Si Python no arranca:** con Claude Code 2.1.295 o más, y en Pi, la herramienta se bloquea con el error. Con una versión anterior de Claude Code, y siempre en Codex, la herramienta pasa sin el chequeo.

</details>

## Documentación

| Si quieres… | Lee |
|---|---|
| Conocer los conceptos, el ciclo de un ticket y cada skill | [Doc/uso.md](Doc/uso.md) |
| Entender en corto por qué odd-ws funciona así, con sus principios y la calibración | [Doc/porque.md](Doc/porque.md) |
| Entender por qué el agente frenó una edición o un comando | [Doc/hooks.md](Doc/hooks.md) |
| Escribir reglas para tu stack, o traerlas de otro repo como paquete | [Doc/capas-y-reglas.md](Doc/capas-y-reglas.md) |
| Correr las reglas de un paquete en el CI de tu repo, sin el agente | [Doc/ci.md](Doc/ci.md) |
| Compartir una instancia con tu equipo | [Doc/equipo.md](Doc/equipo.md) |
| Mudar la instancia a otro computador | [Doc/mudanza.md](Doc/mudanza.md) |
| Actualizar el plugin | [Doc/actualizar.md](Doc/actualizar.md) |
| Saber qué puede salir de tu máquina | [SECURITY.md](SECURITY.md) |
| Saber qué cambió en cada versión | [CHANGELOG.md](CHANGELOG.md) |
| Modificar la plantilla misma | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Leer la especificación de cada pieza, con el porqué de cada decisión | [Doc/diseno.md](Doc/diseno.md) |

## Licencia

[MIT](LICENSE).
