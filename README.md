# ![odd-ws: que tu agente no vuelva a cometer el mismo error.](Doc/img/odd-ws-banner.png)

[![Pruebas](https://github.com/sebasgc0399/odd-ws/actions/workflows/pruebas.yml/badge.svg?branch=main)](https://github.com/sebasgc0399/odd-ws/actions/workflows/pruebas.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)

**Español** · [English](README.en.md)

**Que tu agente no vuelva a cometer el mismo error.** `odd-ws` es un plugin para Claude Code: le corriges algo al agente, lo guardas con un comando y queda como regla de tu proyecto. El agente la lee antes de escribir. Si además un programa puede comprobarla, revisa cada edición y, cuando el error se cuela, le pide al agente que lo corrija.

También funciona con Codex CLI y gentle-shell (Pi), en fase [experimental](#dónde-funciona). Con Cursor o Copilot, no.

**Versión actual:** `0.77.0` ([qué cambió](CHANGELOG.md))

[Inicio rápido](#inicio-rápido) · [Guía de uso](Doc/uso.md) · [Página del proyecto](https://sebasgc0399.github.io/odd-ws/)

## Cómo se ve

En tu proyecto, las llamadas a la API van con `cliente.pedir()`. El agente no lo sabe y escribe `fetch`. Se lo corriges una vez y guardas la corrección:

<img src="Doc/img/de-la-correccion-a-la-regla.png" width="560" alt="De la corrección a la regla, en cuatro pasos. Uno: el agente escribe fetch, y en tu proyecto eso va por cliente.pedir(). Dos: lo corriges en el chat. Tres: corres /odd-ws:graduar, ves la regla, dices que sí y queda en tu carpeta de reglas como TS-01. Cuatro: desde ahí el agente la lee antes de escribir; si aun así escribe fetch, un chequeo marca la edición y el agente la corrige.">

Antes de guardarla, `/odd-ws:graduar` te muestra la regla y en qué otros archivos ya está ese error. Sin tu sí no escribe nada.

Así empieza el mensaje del último cuadro, el que recibe el agente si se le escapa un `fetch`:

```text
odd-ws: 1 problema en src/servicios/bodegas.ts. El cambio quedó escrito y el agente
lo corrige ahora; si necesita algo de ti, te lo pregunta.
- línea 11, «const respuesta = await fetch(…)»: llama a la API con cliente.pedir(),
  no con fetch (TS-01)
```

Claude Code lo pinta de rojo, como si algo hubiera fallado. Es la regla haciendo su trabajo.

## ¿Te hace falta, o te basta una línea?

Prueba primero lo gratis: escribe la corrección en tu `CLAUDE.md`. Casi siempre basta. Lo medimos con ocho convenciones, en sesiones cortas y en archivos que todavía tenían el código viejo:

| La corrección quedó… | Sesiones que repitieron el error |
|---|---|
| Solo en un chat viejo, sin memoria automática | 16 de 16 |
| En una línea del `CLAUDE.md` | 0 de 24 |
| En una regla de `odd-ws` | 0 de 24 |

La línea y la regla dieron lo mismo, y con la regla cada tarea [tardó más](#qué-hace-y-qué-no). Lo que ayudó fue que el agente leyera la corrección antes de escribir. En esas sesiones el chequeo no tuvo nada que frenar.

Si la línea pide algo más junto al cambio, como anotarlo en el `CHANGELOG.md`, y el agente se la salta, agrégale «va en el mismo cambio, aunque no te lo pidan».

A veces ni la línea hace falta. Si la corrección ya se ve en el código de al lado, el agente puede copiarla. Y la memoria automática de Claude Code, que viene prendida, a veces la guarda: en una medición guardó 1 de 10 correcciones y en otra, 9 de 10. Todo está en [línea contra regla](odd/estudios/linea-contra-regla.md) y en [el uso real](odd/estudios/uso-real.md).

**`odd-ws` vale la pena cuando:**

- el agente vuelve a fallar con la línea ya escrita;
- el error no tiene vuelta atrás, como un push forzado o un `.env` en un commit;
- quieres que un programa lo compruebe en cada edición, y no solo que el agente lo lea.

**No esperes un chequeo por cada corrección.** En dos semanas en un proyecto real, de 20 correcciones solo 2 podían serlo, 11 cabían en una línea y 7 eran de gusto o de producto.

Cuando ningún programa puede comprobarla, `/odd-ws:graduar` te propone esa línea y, con tu sí, la escribe en el `CLAUDE.md` de tu repo de código, sin commit. Si la línea ya estaba y el agente se la saltó, la guarda como una regla, y él la recibe justo antes de su primera edición en esa parte del proyecto. También probamos ocho convenciones que piden trabajo extra, y la línea falló en una: ahí el agente cumplió en 1 de 3 sesiones con la línea y en 6 de 6 con la regla.

## Inicio rápido

Vas a tener dos carpetas: tu repo, que sigue como siempre, y una al lado para tus reglas.

<img src="Doc/img/donde-vive-cada-cosa.png" width="560" alt="Dónde vive cada cosa. Arriba, mi-repo: tu código, donde trabajas como siempre y odd-ws no commitea nada. Abajo, mi-repo-ws: tu carpeta de reglas, aparte y con su propio git. Con /odd-ws:graduar, la regla se guarda en mi-repo-ws y se usa cuando trabajas en mi-repo.">

Necesitas Python 3.10 o más, Git y Claude Code 2.1.284 o más ([detalle](#instalación)).

1. **Crea la carpeta de tus reglas, al lado de tu repo, e instala ahí el plugin.** Si tu repo se llama `mi-repo`, corre esto desde la carpeta que lo contiene:

   ```text
   mkdir mi-repo-ws
   cd mi-repo-ws
   claude plugin marketplace add sebasgc0399/odd-ws
   claude plugin install odd-ws@odd-ws --scope project
   ```

   Con `--scope project` se instala solo en esa carpeta, y el paso 3 lo enciende en tu repo. Sin eso, queda encendido en todos tus proyectos.

2. **Abre `claude` ahí.** Lo primero que te pregunta es si confías en la carpeta. Es tuya, así que elige que sí: la opción que viene marcada es «No».

3. **Escribe `/odd-ws:bootstrap`.** El agente te dice qué va a cuidar y en qué repos. Con tu sí, lo enciende también en ellos, en un archivo local que git ignora (`.claude/settings.local.json`). En tu código no se commitea nada.

4. **Vuelve a tu repo y trabaja como siempre.** Si ya tenías una sesión abierta ahí, escribe `/reload-plugins`. Cuando corrijas algo que no quieres ver de nuevo, escribe `/odd-ws:graduar`.

**¿Ya usas `odd-ws`?** No repitas estos pasos: para subir de versión, sigue [Actualizar](Doc/actualizar.md). Para otro proyecto, sigue [estos pasos](Doc/uso.md#usarlo-en-otro-proyecto).

**¿Solo lo estás probando?** Pregúntale al agente cómo quitar `odd-ws` y te lleva paso a paso ([Desinstalar](Doc/uso.md#desinstalar)). Tus reglas se quedan contigo.

## Qué hace y qué no

- **Tus reglas viven en su propia carpeta,** con su propio git. La documentación la llama *instancia*. Nadie la sube por ti: ponla en un remoto privado o se queda en un solo disco.
- **Cuida los comandos desde el primer día, sin ninguna regla.** Frena un push forzado, un `git reset --hard` y el borrado de una carpeta con trabajo tuyo. Te pregunta antes de meter un `.env` o una clave privada en un commit. No reconoce un token suelto ni una contraseña.
- **No es un sandbox.** Evita errores y atajos, pero no detiene a un agente que lo esquiva a propósito. Deja puestos los permisos de tu CLI.
- **No manda tu código a ningún lado,** y los chequeos no llaman a un modelo: son programas que corren en tu máquina. Gasta tokens lo que lee el agente: tus reglas, los avisos y los comandos de `odd-ws`.
- **Te hace esperar un poco.** Con la `0.74.0`, en Windows y con la máquina libre, son unos 0,2 segundos por comando y 0,6 por edición. En las sesiones de la tabla, con la `0.52.0` y la máquina ocupada, cada tarea entera tardó unos 7 segundos más.
- **No revisa tus propias ediciones,** salvo mientras el agente trabaja: al terminar su turno revisa todo lo que cambió, también lo tuyo.
- **No reemplaza a tu linter.** Si ya trae la regla, enciéndela ahí, porque él entiende la sintaxis. Un chequeo busca un texto en las líneas nuevas, y por eso sirve en cualquier lenguaje.

¿Trabajas con tickets, o quieres agentes que revisen antes del commit? Eso es el perfil `completo`: [Tickets](Doc/tickets.md). ¿Usas gentle-ai o engram? Mira [cómo se reparten el trabajo](Doc/uso.md#junto-a-gentle-ai-y-engram).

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

En Windows, `python3` lo crean el Python install manager de python.org y la Microsoft Store, no el instalador clásico. Si algo falta, `/odd-ws:doctor` te lo dice.

### Con Codex CLI

Los pasos están en [Usarlo desde Codex](Doc/uso.md#usarlo-desde-codex). Hay uno que no te puedes saltar: confiar los hooks en `/hooks`. Sin eso, no corren.

### Con gentle-shell (Pi)

Los pasos están en [Usarlo desde gentle-shell](Doc/uso.md#usarlo-desde-gentle-shell). La carpeta de reglas es la misma para los tres CLI.

## Dónde funciona

| CLI | Windows | Linux y macOS |
|---|---|---|
| Claude Code | El autor en sus proyectos, y el CI | El CI |
| Codex CLI | Probado a mano, y el CI | El CI |
| gentle-shell (Pi) | Probado a mano, y el CI | El CI |

El CI corre todas las pruebas en Windows, Linux y macOS con cada cambio. Además, cada lunes instala `odd-ws` en los tres programas de verdad, en Linux y macOS, donde todavía nadie lo usa a diario.

Codex, gentle-shell y los agentes que escriben código son **experimentales**: reciben arreglos, no funciones nuevas.

`odd-ws` lo hace una persona, que lo usa en sus proyectos. Todavía nadie de afuera lo ha usado una semana seguida. Si lo pruebas, [cuéntame cómo te fue](https://github.com/sebasgc0399/odd-ws/issues).

## Documentación

| | Si quieres… | Lee |
|---|---|---|
| **Empezar** | Usarlo cada día, o quitarlo | [Guía de uso](Doc/uso.md) |
| | Actualizarlo | [Actualizar](Doc/actualizar.md) |
| **Algo me frenó** | Entender un mensaje de `odd-ws` | [Mensajes y hooks](Doc/hooks.md) |
| | Saber por qué no pasó nada | [Si no corre nada](Doc/uso.md#si-no-corre-nada) |
| **A fondo** | Escribir o compartir reglas | [Capas y reglas](Doc/capas-y-reglas.md) · [En equipo](Doc/equipo.md) · [En el CI](Doc/ci.md) |
| | Trabajar con tickets | [Tickets](Doc/tickets.md) |
| | Mover tu carpeta de reglas | [Mudanza](Doc/mudanza.md) |
| | Saber qué puede salir de tu máquina | [Seguridad](SECURITY.md) |
| | Entender por qué es así, o cambiarlo | [El porqué](Doc/porque.md) · [Diseño](Doc/diseno.md) · [Contribuir](CONTRIBUTING.md) |

## Licencia

[MIT](LICENSE).
