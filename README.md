# ![odd-ws: que tu agente no vuelva a cometer el mismo error. A la derecha, una línea de SQL marcada en rojo y el chequeo que la frena: verificar-capa, SQL-01 CRITICAL, no filtra WHERE activo.](Doc/img/odd-ws-banner.png)

[![Pruebas](https://github.com/sebasgc0399/odd-workspace-template/actions/workflows/pruebas.yml/badge.svg?branch=main)](https://github.com/sebasgc0399/odd-workspace-template/actions/workflows/pruebas.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)

**Que tu agente no vuelva a cometer el mismo error.** `odd-ws` es un plugin: le corriges algo al agente, lo guardas con un comando y queda como regla de tu proyecto. Si un programa puede comprobarla, revisa cada edición y frena el error. Si no, el agente la lee antes de escribir.

**Funciona con** Claude Code. Con Codex CLI y gentle-shell (Pi) es [experimental](#dónde-funciona). Con Cursor o Copilot, no.

**Versión actual:** `0.75.0` ([qué cambió en cada versión](CHANGELOG.md)).

[Inicio rápido](#inicio-rápido) · [Instalación](#instalación) · [Guía de uso](Doc/uso.md) · [Página del proyecto](https://sebasgc0399.github.io/odd-workspace-template/) · [La instalación en video](https://youtu.be/-92eWjnwjtw)

## ¿Te hace falta, o te basta una línea?

Si tu agente repite un error, prueba primero lo gratis: escribe la corrección en tu `CLAUDE.md`, o en tu `AGENTS.md` si es el que usas. Lo medimos con ocho convenciones, en sesiones cortas y repos pequeños:

| La corrección quedó… | Sesiones que repitieron el error |
|---|---|
| Solo en un chat viejo | 16 de 16 |
| En una línea del `CLAUDE.md` | 0 de 24 |
| En una regla de `odd-ws` | 0 de 24, y cada tarea tardó unos 7 segundos más |

Con el modelo más pequeño de Claude, la línea también bastó: 0 de 24. Ahí no medimos `odd-ws`. Con 24 sesiones, la línea podría fallar hasta un 14 % de las veces. En cuatro repos públicos de tamaño real pasó lo mismo: 0 de 15 con la línea, y 6 de 10 sin nada ([el uso real](odd/estudios/uso-real.md)).

**Si el agente vuelve a fallar con la línea escrita** y esa línea pide algo más junto al cambio, refuérzala primero: agrégale «va en el mismo cambio, aunque no te lo pidan». Nos pasó con una de las dieciséis convenciones que probamos, la de anotar en el `CHANGELOG.md` lo que ve el cliente: la línea normal falló 5 de 6 veces, y la reforzada, ninguna de 3.

**Si aun así falla,** corre `/odd-ws:graduar` y dile cuál incumplió:

- **Si un código la puede comprobar,** se vuelve un chequeo. Corre solo en cada edición, le dice al agente qué corregir y, ya calibrado, bloquea.
- **Si no,** queda como una regla que se le recuerda al agente cuando va a escribir en esa parte del proyecto. No frena nada. Con la del `CHANGELOG.md`, tres intentos dieron dos recordatorios y un aviso, y el agente la cumplió en 6 de 6 sesiones.

La línea se queda en tu `CLAUDE.md`: bastó en quince de las dieciséis.

**No esperes a que falle** si el error no tiene vuelta atrás, como un secreto en un commit, un borrado o un push forzado. El guard de comandos ya frena varios desde el primer día.

La tabla se midió con la memoria automática de Claude Code apagada; en otras sesiones, prendida, guardó una de diez correcciones, la que pedía quedar como regla. No medimos sesiones compactadas ni modelos de otras empresas. Está todo en [el estudio](odd/estudios/linea-contra-regla.md).

## La corrección se vuelve regla

Le corriges algo al agente y, en la sesión siguiente, lo repite, porque la corrección quedó en el chat. Con `/odd-ws:graduar`, esa corrección se vuelve una regla de tu repo.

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

Tres palabras que vas a ver en todo el proyecto:

| Palabra | Qué es |
|---|---|
| Instancia | Una carpeta aparte, al lado de tus repos y con su propio git, donde viven tus reglas. Apunta a tus repos por su ruta |
| Capa | Una tecnología de tu proyecto (SQL, C#, Android…) con sus reglas |
| Regla | Una corrección convertida en regla de tu repo: un chequeo si se puede comprobar con código, o una regla que el agente lee antes de escribir. Un chequeo avisa hasta que se calibra contra tu código; después bloquea |

## La calibración decide qué bloquea

Un chequeo que nunca dijo que sí no prueba nada cuando dice que no. Por eso una regla que pide bloquear empieza avisando, y bloquea recién cuando pasa dos pruebas contra tu código:

- **Atrapa el defecto que tiene que atrapar.** Mejor si son las líneas del incidente real, leídas de git.
- **No salta en tu código real.** Un bloqueo tiene que ser una falla, no ruido. Si salta en código viejo que no puedes tocar, aceptas esos casos viejos y bloquea solo lo nuevo.

`/odd-ws:graduar` corre las dos pruebas por ti y te dice si la regla ya bloquea. Si solo avisa, corrige el código que te lista, o acéptalo como viejo, y repite. Si deja de bloquear más adelante, corre `/odd-ws:doctor` y acepta que la pruebe otra vez.

Si un día bloquea algo correcto, la corriges con `/odd-ws:graduar` y sigue bloqueando; si no puedes ahora, una disputa la vuelve aviso. Las condiciones exactas están en [Cuándo bloquea una regla](Doc/capas-y-reglas.md#cuándo-bloquea-una-regla), y el porqué, en [Por qué odd-ws funciona así](Doc/porque.md).

## Inicio rápido

Con Claude Code, en tres pasos. Con [Codex](#con-codex-cli) o [gentle-shell](#con-gentle-shell-pi) son los mismos, con sus comandos. También está [en video](https://youtu.be/-92eWjnwjtw), en 5 minutos.

1. **Instala el plugin** desde una carpeta aparte, al lado de tus repos de código (puede estar vacía). Esa carpeta va a ser la instancia.

   ```text
   claude plugin marketplace add sebasgc0399/odd-workspace-template
   claude plugin install odd-ws@odd-workspace-template --scope project
   ```

   **`--scope project` es obligatorio:** sin él, sus chequeos (los hooks) correrían en todos tus proyectos.

2. **Abre `claude` en esa carpeta y corre `/odd-ws:bootstrap`.** Te dice qué va a vigilar y en qué repos, y te hace una sola pregunta. Con tu sí, crea la instancia y enciende odd-ws en cada repo (instala ahí el plugin con `--scope local`), para que también corra en las sesiones que abres en tu código.
3. **Crea tu primera regla.** Abre `claude` en tu repo de código, como siempre: para trabajar no hace falta volver a la carpeta de la instancia. Cuando le corrijas al agente algo que no quieres que repita, escribe `/odd-ws:graduar`: te muestra la regla y, con tu sí, la guarda. Las reglas que ya tienes escritas en un `CLAUDE.md` se quedan ahí, y está bien: al terminar el paso 2 te ofrece un chequeo solo para las que no tienen vuelta atrás o que el agente ya incumplió.

¿Solo lo estás probando? Pregúntale al agente cómo quitar odd-ws y te lleva paso a paso ([Desinstalar](Doc/uso.md#desinstalar)). Tus reglas se quedan contigo.

## Qué te da

Al instalarlo te propone el perfil `controles`, el básico: reglas y guards, sin tickets.

- **Tus correcciones se vuelven reglas** con `/odd-ws:graduar`, en un commit de la instancia. Ves un ensayo antes, y tu sí cubre también el commit.
- **Los hooks revisan cada edición y cada comando del agente.** Corren las reglas de la capa del archivo y frenan los comandos peligrosos. Si el agente escribe un archivo por la terminal, lo frenan antes o lo revisan al terminar el turno. Lo que editas o commiteas tú no lo miran. Fuera de una instancia, o de un repo de código que el bootstrap registró para ella, dejan pasar todo.
- **No son un sandbox.** Frenan errores y atajos, no a un agente que los esquiva a propósito. Deja puestos los permisos de tu CLI.
- **Los chequeos no llaman a ningún modelo.** Son programas que corren en tu máquina, y tu código no sale de ahí. Lo que gasta tokens es el texto que le llega al agente: las reglas de una capa, la primera vez que toca un archivo de ella, los avisos y unas líneas en cada sesión. Los agentes que revisan sí gastan: son del perfil `completo` y esperan tu sí.
- **Esperas unos 0,2 segundos por comando y 0,6 por edición,** medidos en Windows con la `0.74.0` y la máquina libre; ocupada, tarda más. Tener muchas reglas casi no lo cambia.
- **No reemplazan a tu linter.** Si ESLint, Ruff u otro ya trae la regla, enciéndela ahí, porque él entiende la sintaxis. Un chequeo busca un texto en las líneas nuevas, así que sirve en cualquier lenguaje.
- **El doctor** te dice qué falta en tu máquina y en la instancia, y cómo arreglarlo.
- **Puedes apagar un hook puntual** con `disabled_hooks` en la config, sin desinstalar el plugin ([Hooks](Doc/hooks.md)).

Si lo pides, el perfil `completo` suma:

- **Una carpeta por ticket,** con su objetivo, sus criterios de aceptación y su alcance. Lo aprendido en él sube a reglas y docs al cerrarlo.
- **Agentes que revisan antes del commit** y dejan anotado qué revisaron y cuánto costó.
- **Agentes que escriben los cambios grandes,** con tus reglas revisadas antes de que terminen. Son [experimentales](#dónde-funciona).

### Así se ve un bloqueo

Tu agente intenta `git push --force origin main`. El hook de comandos lo frena antes de que corra, y el agente recibe este mensaje:

> odd-ws frenó el comando y no se subió nada: un push forzado reemplaza lo que hay en el remoto.<br>
> Si de verdad quieres forzarlo, hazlo tú: mira `git log origin/main`, copia el último commit que esperas ver ahí y corre<br>
> `git push --force-with-lease=main:<ese commit> origin main`<br>
> Agente: esto lo corre la persona, no tú, tampoco con `--force-with-lease`.<br>
> Comando: «git push --force origin main»

Este guard frena desde el primer día, sin calibrarse. Qué más frena y qué no está en [Hooks](Doc/hooks.md#qué-frenan-y-qué-no).

**Qué esperar.** No toda corrección se vuelve un chequeo: muchas solo se pueden escribir como una regla que el agente lee, y ahí `/odd-ws:graduar` te propone la línea para tu `CLAUDE.md`. El primer día frena el guard de comandos. Lo demás llega a medida que conviertes correcciones en reglas. [`reglas.py --medir`](Doc/capas-y-reglas.md#medir-si-funciona) te da la proporción de tu instancia.

## Instalación

Con Claude Code, sigue el [inicio rápido](#inicio-rápido). Esto es lo que necesita tu máquina:

| Herramienta | Versión |
|---|---|
| Python, invocable como `python3` | 3.10 o más. El doctor pide 3.11 o más para leer la config de Codex |
| Git | En Windows, Git for Windows: su `sh` lanza los hooks de Claude Code |
| Claude Code | 2.1.284 o más; se recomienda 2.1.295 o más |
| Codex CLI, si lo usas | 0.144 o más; 0.167 o más para los writers. En Windows, sus hooks lanzan `python` |
| Pi, si lo usas | 1.5.0 o más. En Windows, sus hooks lanzan `python` |
| gentle-shell, para los writers en Pi | El de `npm i -g gentle-pi`. Sin él, Pi corre los guards, pero no los writers |

En Windows, `python3` lo crean el Python install manager de python.org y la Microsoft Store, no el instalador clásico. El doctor te dice si falta. El detalle está en [Requisitos de la máquina](Doc/uso.md#requisitos-de-la-máquina).

Si `marketplace add` falla con «its source doesn't match its extraKnownMarketplaces entry», el marketplace ya está registrado con otra fuente: sigue con `plugin install`.

### Con Codex CLI

Es [experimental](#dónde-funciona).

1. **Instala el plugin en Codex:**

   ```text
   codex plugin marketplace add sebasgc0399/odd-workspace-template --ref odd-ws--v0.75.0
   codex plugin add odd-ws@odd-workspace-template
   ```

2. **Abre `codex` en una carpeta nueva y confía los hooks.** Acepta confiar en la carpeta y en los hooks de `odd-ws` cuando Codex lo pida, o desde `/hooks`. Sin esa confianza no corren, y Codex la vuelve a pedir cada vez que actualizas. Sin el `--ref` del paso 1, Codex actualiza `odd-ws` solo al abrirse, y sus hooks dejan de correr sin que lo hayas decidido.
3. **Crea la instancia.** Corre `$odd-ws:bootstrap` y dile que usas Codex.

Las skills se invocan con `$` y su nombre completo, por ejemplo `$odd-ws:graduar`. Para sumar Codex a una instancia que ya existe, ve a [Usarlo desde Codex](Doc/uso.md#usarlo-desde-codex).

### Con gentle-shell (Pi)

gentle-shell es Pi con subagentes. Es [experimental](#dónde-funciona).

1. **Instala gentle-shell y el paquete de `odd-ws`,** desde git y con la etiqueta de la versión actual:

   ```text
   npm i -g gentle-pi
   gentle-shell install git:github.com/sebasgc0399/odd-workspace-template@odd-ws--v0.75.0
   ```

2. **Crea la instancia.** En una carpeta nueva, abre gentle-shell, corre `/skill:bootstrap` y dile que usas Pi.
3. **Corre `/skill:doctor`.** Si marca `pi-confianza`, corre `/trust`: sin esa confianza no llegan las skills de la instancia.

Las skills se invocan con `/skill:<nombre>`, por ejemplo `/skill:graduar`. Para sumar Pi a una instancia que ya existe, o antes de lanzar un writer, ve a [Usarlo desde gentle-shell](Doc/uso.md#usarlo-desde-gentle-shell). Para pasar a otra versión, a [Actualizar el plugin](Doc/actualizar.md#en-gentle-shell-pi).

Una instancia puede usarse con los tres CLI a la vez: las reglas son las mismas.

## Las skills

| Comando | Para qué |
|---|---|
| `/odd-ws:bootstrap` | Crear la instancia, o completar una que ya existe |
| `/odd-ws:doctor` | Revisar tu máquina y la instancia, y decir cómo arreglar lo que falta |
| `/odd-ws:abrir` | Empezar un ticket (perfil `completo`) |
| `/odd-ws:revisar` | Revisar un cambio antes del commit (perfil `completo`) |
| `/odd-ws:cerrar` | Cerrar un ticket y graduar lo aprendido; con `memorias`, las del proyecto |
| `/odd-ws:graduar` | Convertir en regla una corrección de la sesión |
| `/odd-ws:paquetes` | Traer, listar, cambiar de etiqueta o sacar las reglas de otro repo |
| `/odd-ws:enlaces` | Revisar, abrir y copiar los enlaces de un ticket o de cualquier `.md` |
| `/odd-ws:conocimiento` | Revisar la salud de los docs del proyecto (con la clave `knowledge` en la config) |

`abrir`, `revisar` y el cierre de un ticket son del perfil `completo`. Cuándo usar cada una y quién la dispara está en la [guía de uso](Doc/uso.md#skills).

## Junto a gentle-ai y engram

Si no usas [gentle-ai](https://github.com/Gentleman-Programming/gentle-ai) ni [engram](https://github.com/Gentleman-Programming/engram), sáltate esta sección. `odd-ws` no reemplaza a ninguno de los dos: cada uno cubre una parte distinta, y ninguno es obligatorio. Se pisan en una sola cosa, la revisión, y solo en una instancia con el perfil `completo`: ahí revisa `odd-ws`.

| Herramienta | De qué se encarga |
|---|---|
| gentle-ai | Cómo trabaja el agente: el flujo, la delegación y la revisión |
| engram | Qué recuerda el agente entre sesiones |
| odd-ws | Qué se exige en cada proyecto, con lo aprendido convertido en reglas y chequeos |

- **Con engram,** `/odd-ws:cerrar memorias` suma las memorias del proyecto a la propuesta y te muestra cuáles vale la pena convertir en reglas.
- **Con gentle-ai y el perfil `controles`,** la revisión sigue siendo la suya, y el doctor avisa si está apagada. Ver [El perfil `controles`](Doc/uso.md#el-perfil-controles).
- **Con gentle-ai y el perfil `completo`,** el doctor te propone apagar su revisión automática (`rdd`) solo en el clon de la instancia, que trae revisores propios. Lo aplica con tu sí (`--arreglar rdd`), nunca solo. En tus repos de código no la toca: lee el RDD de cada uno (`rdd-<repo>`) y te avisa si sigue encendido.

## Dónde funciona

| CLI | Windows | Linux | macOS |
|---|---|---|---|
| Claude Code | El autor en sus proyectos, y el CI | El CI, con el programa real | El CI, con el programa real |
| Codex CLI | Probado a mano con la 0.144 y la 0.177, y el CI | El CI, con el programa real | El CI, con el programa real |
| gentle-shell (Pi) | Probado a mano con gentle-shell 4.8.0 y Pi 1.5.2, y el CI | El CI, con el programa real | El CI, con el programa real |

El CI (`.github/workflows/pruebas.yml`) corre todas las suites en Ubuntu, Windows y macOS. Además, cada lunes instala los tres programas en Ubuntu y macOS y corre doce casos en cada uno con un modelo falso, desde instalar odd-ws hasta frenar un push forzado (`cli-de-verdad.yml`). En Linux y macOS nadie lo usa a diario todavía.

**Codex CLI, gentle-shell (Pi) y los agentes que escriben son experimentales.** El autor no los usa a diario, así que reciben arreglos y no funciones nuevas. Sus pruebas corren en cada cambio, como las demás.

<details>
<summary><strong>Limitaciones conocidas</strong></summary>

- **Codex en Windows:** los writers necesitan `[windows] sandbox` en la config de Codex. Con el sandbox `unelevated`, la medición de líneas del writer da 0/0. Afecta solo esa medición, no los bloqueos.
- **Si Python no arranca,** odd-ws no revisa nada. En Claude Code te lo avisa en cada mensaje, pregunta antes de lo que no tiene vuelta y, cuando Python vuelve, te dice [qué quedó sin revisar](Doc/hooks.md#al-volver-python). En Codex la herramienta pasa sin chequeo, y en Pi se bloquea.

</details>

## Documentación

| Si quieres… | Lee |
|---|---|
| Usarlo cada día, sumar Codex o Pi, o desinstalarlo | [Doc/uso.md](Doc/uso.md) |
| Trabajar con tickets, writers y revisores (perfil `completo`) | [Doc/tickets.md](Doc/tickets.md) |
| Entender en corto por qué odd-ws funciona así, con sus principios y la calibración | [Doc/porque.md](Doc/porque.md) |
| Entender un mensaje de odd-ws: qué frenó y qué te toca hacer | [Doc/hooks.md](Doc/hooks.md) |
| Saber por qué nada frenó un error que ya tiene regla | [Si no corre nada](Doc/uso.md#si-no-corre-nada) |
| Escribir reglas para tu stack, o traerlas de otro repo como paquete | [Doc/capas-y-reglas.md](Doc/capas-y-reglas.md) |
| Correr las reglas de un paquete en el CI de tu repo, sin el agente | [Doc/ci.md](Doc/ci.md) |
| Compartir una instancia con tu equipo, o usarla tú solo en un repo del equipo | [Doc/equipo.md](Doc/equipo.md) |
| Mover la instancia a otra carpeta o a otro computador | [Doc/mudanza.md](Doc/mudanza.md) |
| Actualizar el plugin | [Doc/actualizar.md](Doc/actualizar.md) |
| Saber qué puede salir de tu máquina | [SECURITY.md](SECURITY.md) |
| Saber qué cambió en cada versión | [CHANGELOG.md](CHANGELOG.md) |
| Modificar la plantilla misma | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Leer la especificación de cada pieza, con el porqué de cada decisión | [Doc/diseno.md](Doc/diseno.md) |

## Licencia

[MIT](LICENSE).
