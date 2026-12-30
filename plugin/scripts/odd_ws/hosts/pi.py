import json
import math
import ntpath
import os
import posixpath
import re
from collections import namedtuple
from pathlib import Path

from odd_ws import capas
from odd_ws.capacidades import FIN_SUBAGENTE, FIN_TURNO, INICIO, INICIO_TURNO, NO_DISPONIBLE, POST, PRE
from odd_ws.comun import SILENCIO, archivos_de_la_bitacora, combinar, comandos_de_la_bitacora, plazo_de
from odd_ws.eventos import (POSIX, POWERSHELL, Bloquear, Contexto, FinSubagente, FinTurno, Herramienta, InicioSesion, InicioTurno,
                            Permitir, Preguntar, Seguir)
from odd_ws.hosts import Archivo, base, leer_hooks, manejadores

cargar = base.cargar
EXPRESABLES = {PRE: (Bloquear, Preguntar), POST: (Bloquear, Contexto), INICIO: (Contexto,), FIN_SUBAGENTE: (Seguir,),
               INICIO_TURNO: (Permitir,), FIN_TURNO: (Seguir,)}
DEGRADACIONES = {PRE: {Preguntar: Bloquear}}
BITACORA = True
PRECARGA_SKILLS = False
NOMBRES_AQUI = ("/skill:", "edit o write")
AL_FINAL_DEL_TURNO = "en el mensaje final de este turno"
SIN_REPETIR = "\n\nEste texto te llega en cada turno: lo que ya le dijiste al usuario en esta sesión, no se lo repitas."
TEXTOS = {
    "{{host:arranque-writer}}": (
        "Las skills `criterios` y `capa-{{capa}}` no vienen precargadas en tu contexto: antes de escribir, abre\n"
        "y lee entero el `SKILL.md` de cada una con `read` (`.claude/skills/<skill>/SKILL.md`, desde la raíz de la\n"
        "instancia: la carpeta que tiene `workspace.config.json`). Si alguno no está en el disco, no escribes\n"
        "código: cierras con `estado: blocked` y `regla: falta la skill <skill>`."),
    "{{host:arranque-writer-sin-capa}}": (
        "La skill `criterios` no viene precargada en tu contexto: antes de escribir, abre y lee entero\n"
        "`.claude/skills/criterios/SKILL.md` con `read`, desde la raíz de la instancia (la carpeta que tiene\n"
        "`workspace.config.json`). Si no está en el disco, no escribes código: cierras con `estado: blocked` y\n"
        "`regla: falta la skill criterios`."),
    "{{host:arranque-revisor}}": (
        "Las skills `criterios` y `capa-{{capa}}` no vienen precargadas en tu contexto: antes de revisar, abre\n"
        "y lee entero el `SKILL.md` de cada una con `read` (`.claude/skills/<skill>/SKILL.md`, desde la raíz de la\n"
        "instancia: la carpeta que tiene `workspace.config.json`). Si alguno no está en el disco, no revisas: lo\n"
        "dices en el reporte y no inventas criterios."),
    "{{host:arranque-revisor-diseno}}": (
        "La skill `criterios` no viene precargada en tu contexto: antes de revisar, abre y lee entero\n"
        "`.claude/skills/criterios/SKILL.md` con `read`, desde la raíz de la instancia (la carpeta que tiene\n"
        "`workspace.config.json`). Si no está en el disco, no revisas: lo dices en el reporte y no inventas\n"
        "criterios."),
    "{{host:en-contexto}}": "están en la skill que leíste al arrancar",
    "{{host:edicion}}": "`edit` o `write`",
    "{{host:shell}}": "`bash` (en Windows corre Git Bash)",
    "{{host:por-shell}}": "por `bash`",
    "{{host:origen-de-archivos}}": "de la bitácora que anota el guard",
    "{{host:scratch}}": ("en una carpeta nueva bajo `%TEMP%\\claude` (en macOS, `/tmp/claude-<uid>`; en Linux, `claude-<uid>` dentro "
                         "del temp del sistema), por ejemplo `%TEMP%\\claude\\writer-{{capa}}-<fecha y hora>`"),
    "{{host:solo-lees}}": ("Tus herramientas son `read`, `grep` y `find`: no editas, no escribes, no corres comandos y no\n"
                           "  cambias el árbol de git."),
    "{{host:leida-con}}": "leída con `read`, `grep` o `find`",
    "{{host:la-busqueda}}": "el `grep` o el `find`",
}
MEMORIAS = (NO_DISPONIBLE, "la memoria en archivos de Claude Code no aplica en Pi; Pi 1.5.2 no documenta una memoria en archivos que "
                           "memorias.py pueda leer, y si gentle-shell trae la suya no se miró: es un supuesto a verificar, y la "
                           "fuente que queda es engram, si está")
SIN_PANTALLA = ("Esta sesión de Pi no tiene pantalla para pedir confirmación, así que este comando queda bloqueado: si hace "
                "falta, pídele al usuario que lo corra él.")
SIN_PANTALLA_DE_EDICION = ("Esta sesión de Pi no tiene pantalla para pedir confirmación, así que esta edición queda bloqueada: si "
                           "hace falta, pídele al usuario que la haga él.")
VERSION_MINIMA = (1, 5, 0)
VERSION_DE_LA_COMPUERTA = (0, 87, 0)
SIN_AGENT_BEFORE_SETTLE = ("no existe agent_before_settle (CHANGELOG de Pi, 0.87.0: «Added actionable `turn_end` and "
                           "`agent_before_settle` extension boundaries»), así que ")
SIN_COMPUERTA = (SIN_AGENT_BEFORE_SETTLE + "la compuerta de cierre del writer no corre y el writer cierra sin ella, y la "
                 "revisión del fin del turno del agente principal tampoco corre")
SIN_COMPUERTA_EN_CONTROLES = SIN_AGENT_BEFORE_SETTLE + "la revisión del fin del turno del agente principal no corre"
USOS = ("odd-ws usa agent_before_settle (desde 0.87.0), appendSystemPrompt de systemPromptOptions en before_agent_start (desde "
        "0.68.0), resources_discover (desde 0.50.8) e isProjectTrusted (desde 0.79.1, y Pi respeta un «Do not trust» guardado recién "
        "desde 1.5.0)")
AYUDA_PI = ("Instala o actualiza Pi a 1.5.0 o superior (npm i -g @earendil-works/pi-coding-agent), o gentle-shell, que corre el suyo "
            "(npm i -g gentle-pi).")
SIN_GENTLE_SHELL = ("con Pi a secas no hay subagentes, así que un writer corre sin su compuerta de cierre y sin su identidad "
                    "(P5 y P6)")
AYUDA_GENTLE_SHELL = ("Instala gentle-shell (npm i -g gentle-pi) y abre la instancia con gentle-shell desde su raíz, que es donde lee "
                      ".pi/agents. Pi a secas también sirve, pero sin writers.")
AYUDA_SUBCARPETA = "Con gentle-shell, los writers solo existen si la instancia es la raíz de su repo git: haz de la instancia la raíz de uno."
SIN_GENTLE_SHELL_EN_CONTROLES = "el perfil controles no lo necesita: Pi a secas corre todos sus hooks"
AYUDA_GENTLE_SHELL_EN_CONTROLES = ("Si usas gentle-shell, reinstálalo o actualízalo (npm i -g gentle-pi). El perfil controles no lo "
                                   "necesita: Pi a secas corre todos sus hooks.")
AYUDA_PAQUETE = ("Instala el paquete de odd-ws en el home activo, con gentle-shell install <fuente> (o pi install <fuente> con Pi a "
                 "secas): la fuente es git:github.com/sebasgc0399/odd-ws@odd-ws--v<versión>, o la raíz de un clon "
                 "del repositorio, no su carpeta plugin/. odd-ws no está en npm. El doctor no escribe en los homes de Pi.")
AYUDA_SETTINGS = "Arréglalo a mano: tiene que ser un objeto JSON en UTF-8. El doctor no escribe en los homes de Pi."
AYUDA_CONFIANZA = ("Abre Pi (o gentle-shell) en la raíz de la instancia y confía en la carpeta con /trust, que guarda la decisión. El "
                   "doctor no escribe en los homes de Pi.")
AYUDA_HOOKS = ("hooks/hooks.pi.json es del plugin: reinstala o actualiza odd-ws en lugar de editarlo. Si el shim no lo puede leer, "
               "bloquea toda herramienta, y un grupo que no corre deja a su guard sin ver nada.")
AYUDA_AGENTES = ("El .md de .claude/agents es la fuente de su .md de .pi/agents: pasa tu cambio al de .claude/agents (a la "
                 "description o a un bloque <!-- instancia:... -->), saca el de .pi/agents y corre --arreglar pi-agentes. Si el .md "
                 "se editó fuera de sus bloques, arréglalo primero; el de un agente que ya no existe lo borras tú.")
SIN_SKILLS = "sin confianza, la extensión no publica las skills de la instancia (.claude/skills) por resources_discover"
DEL_GENTLE_SHELL = " (el que corre gentle-shell; pi no está en el PATH)"
RECHAZADO = "el shim no puede leer ese hooks.pi.json, así que bloquea toda herramienta"
SIN_WRITER = ("falta writer, la regex de los writers: el shim no reconoce a ningún writer y bloquea todo lanzamiento de "
              "subagentes")
OTRO_WRITER = ("writer es %r y no %s, la regex de los writers: el shim no los reconocería, y correrían sin su compuerta de "
               "cierre")
ID_GENTLE_SHELL = "gentle-shell"
ID_PLUGIN = "pi-plugin"
ID_CONFIANZA = "pi-confianza"
FORMA = "forma"
SCRIPT_DEL_SHIM = re.compile(r"[A-Za-z0-9_]+\.py")
REGEX_DE_WRITER = "^%s$" % capas.WRITER_RE.pattern
WRITER = "writer"
PRINCIPAL = "principal"
DESPACHADOR = "despachar.py"
COBERTURA = {
    "session_start": {None: ("verificar_capa.py",)},
    "session_compact": {None: ("verificar_capa.py",)},
    "before_agent_start": {PRINCIPAL: ("revisar_turno.py",)},
    "tool_call": {"edit": ("verificar_capa.py", "writer_guard.py"), "write": ("verificar_capa.py", "writer_guard.py"),
                  "bash": ("writer_guard.py", "guard_comandos.py"), "bash_background": ("writer_guard.py", "guard_comandos.py"),
                  "monitor": ("writer_guard.py", "guard_comandos.py"), "powershell": ("writer_guard.py", "guard_comandos.py")},
    "tool_result": {"edit": ("verificar_capa.py",), "write": ("verificar_capa.py",), "read": ("verificar_capa.py",)},
    "agent_before_settle": {WRITER: ("writer_stop.py",), PRINCIPAL: ("revisar_turno.py",)},
}
IGNORADOS = (".gitignore", ".ignore", ".fdignore")
DE_GIT = re.compile(r"(?:git:|(?:https?|ssh|git)://)")
GIT_SIMPLE = re.compile(r"(?i)^(?:(?:https?|ssh|git)://(?:[^@/]*@)?)?((?!www\.)[^/@:]+)/([^/@]+)/([^/@]+?)(?:\.git)?/?(?:@[^/]+)?$")
GIT_SCP = re.compile(r"^git@([^:/]+):([^/@]+)/([^/@]+?)(?:\.git)?(?:@[^/]+)?$")
DE_ODD_WS = re.compile(r"(?i)(?:^|[/\\:])(?:odd-ws|odd-workspace-template)(?:-main|-odd-ws--v[^/\\@]+)?(?:\.git)?"
                       r"(?:$|@|[/\\](?:$|(?:plugin|tree)(?:$|[/\\])))")
NPM_DE_ODD_WS = re.compile(r"(?i)npm:(?:@[^/]+/)?(?:odd-ws|odd-workspace-template)(?:@.*)?$")
DEL_PROYECTO = capas.PI + "/settings.json, que Pi lee solo con el proyecto en confianza"
SIN_MANIFIESTO = "el paquete no trae pi.extensions en su package.json, así que Pi no carga shim/pi.ts"
OTRO_MANIFIESTO = ("el pi.extensions de su package.json no nombra shim/pi.ts tal cual, o trae una exclusión, y el doctor no lo "
                   "interpreta: mira que cargue shim/pi.ts")
SIN_SHIM = "%s no trae shim/pi.ts de odd-ws"
SIN_RUTA = "Pi la toma como una ruta local, que no existe; una fuente git empieza con git: o con un esquema como https://"
FILTRO = ("lleva un filtro propio (%s), que el doctor no interpreta: mira que no deje afuera shim/pi.ts, o deja en la entrada solo su "
          "fuente")
EN_PLUGIN = ("esa es la carpeta plugin/, que no trae el manifiesto: el paquete de Pi es la raíz del repositorio, %s, con el "
             "package.json que carga shim/pi.ts")
POR_NPM = ("odd-ws no se publica en npm, y ese nombre puede ser de otro paquete, así que el doctor no cuenta una fuente npm: se "
           "instala por git, con la etiqueta de su versión, o por la ruta de un clon")
SIN_CLONAR = ("no está clonado en %s; Pi lo clona al arrancar o con gentle-shell install, y corre npm install en el clon, así que "
              "necesita npm en el PATH")
RECURSOS_CON_CONFIANZA = ("settings.json", "mcp.json", "extensions", "skills", "prompts", "themes", "SYSTEM.md", "APPEND_SYSTEM.md")
SETTINGS = "settings.json"
HOOKS_DE_UN_REPO = (capas.PI + "/extensions", capas.PI + "/" + SETTINGS)
CONFIANZA = "trust.json"
ENCABEZADO = "# Lo genera odd-ws desde %s, que es la fuente: los cambios van en ese .md, no acá."
CLAVE_VERSION = "# odd-ws-plantilla:"
CLAVE_HASH = "# odd-ws-hash:"
DELIMITADOR = "---"
NOMBRE_DE_AGENTE = re.compile(r"[a-z0-9][a-z0-9-]*")
HERRAMIENTAS = {"Read": "read", "Glob": "find", "Grep": "grep", "Edit": "edit", "Write": "write", "Bash": "bash",
                "PowerShell": "powershell"}
ESPACIOS_DE_JS = ("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f"
                  "\u205f\u3000\ufeff")
FIN_DE_LINEA_DE_JS = re.compile("[\r\n\u2028\u2029]")
SURROGATE = re.compile("[\ud800-\udfff]")
FASES = {"tool_call": "pre", "tool_result": "post"}
EVENTOS_DE_HERRAMIENTA = tuple(FASES)
INICIOS = ("session_start", "session_compact")
FIN = "agent_before_settle"
INICIO_DE_TURNO = "before_agent_start"
AGENTES_POR_EVENTO = {INICIO_DE_TURNO: (PRINCIPAL,), FIN: (WRITER, PRINCIPAL)}
CIERRE_SIN_ELLA = {WRITER: "el writer cierra sin compuerta", PRINCIPAL: "el turno cierra sin revisión"}
TIPOS = {"edit": "edicion", "write": "edicion", "read": "lectura", "bash": "shell", "bash_background": "shell", "monitor": "shell",
         "powershell": "shell"}
DIALECTOS = {"bash": POSIX, "bash_background": POSIX, "monitor": POSIX, "powershell": POWERSHELL}
ORIGENES = {"new": "clear", "reload": "resume"}
SISTEMA = os.name
ESPACIOS = re.compile("[\u00a0\u2000-\u200a\u202f\u205f\u3000]")
RUTA_DE_GIT_BASH = re.compile("/(?:mnt/|cygdrive/)?([a-z])(?:/([^\n\r\u2028\u2029]*))?", re.IGNORECASE | re.ASCII)
UNIDAD = re.compile(r"/?([a-z])[:|]", re.IGNORECASE | re.ASCII)
CONTROL_O_ESPACIO = "".join(map(chr, range(0x21)))
TAB_O_SALTO = re.compile("[\t\n\r]")
ID_VERSION = "pi"
ID_AGENTES = "pi-agentes"
SIN_OVERLAYS = ("el doctor no ve los overlays de herramientas de gentle-shell (#3223), que pueden cambiar las herramientas de "
                "un agente al cargarlo: a un writer, la extensión le bloquea toda herramienta que su .md no declara, y a los demás "
                "agentes no")
TAREAS_DE_GENTLE_AGENTS = Path("gentle-agents", "tasks")
ARCHIVO_DE_HOOKS = "hooks/hooks.pi.json"
PYTHON = "python3"
PYTHON_EN_WINDOWS = "python"
CLAVE_PYTHON = "python"
CLAVE_PYTHON_EN_WINDOWS = "pythonWindows"

GentleShell = namedtuple("GentleShell", "ruta codigo salida version pi modo home")


def _en_windows():
    return SISTEMA == "nt"


def _camino():
    return ntpath if _en_windows() else posixpath


def _de_git_bash(ruta):
    if not ruta.startswith("/") or ruta.startswith("//") or "\\" in ruta:
        return ruta
    encontrada = RUTA_DE_GIT_BASH.fullmatch(ruta)
    if encontrada is None:
        return ruta
    return "%s:\\%s" % (encontrada.group(1).upper(), (encontrada.group(2) or "").replace("/", "\\"))


def _de_url(ruta):
    from urllib.parse import unquote, urlsplit

    ruta = TAB_O_SALTO.sub("", ruta.strip(CONTROL_O_ESPACIO)).replace("\\", "/")
    partes = urlsplit(ruta)
    servidor, camino = partes.netloc.lower(), partes.path
    if UNIDAD.fullmatch(servidor):
        servidor, camino = "", "/" + servidor + camino
    servidor = "" if servidor == "localhost" else servidor
    camino = unquote(camino)
    if not _en_windows():
        return camino
    if servidor:
        return "\\\\" + servidor + camino.replace("/", "\\")
    unidad = UNIDAD.match(camino)
    if unidad:
        return unidad.group(1).upper() + ":" + camino[unidad.end():].replace("/", "\\")
    return camino.replace("/", "\\")


def _normal(ruta, de_la_herramienta):
    if de_la_herramienta:
        ruta = ESPACIOS.sub(" ", ruta)
        ruta = ruta[1:] if ruta.startswith("@") else ruta
    if _en_windows():
        ruta = _de_git_bash(ruta)
    if ruta == "~":
        return os.path.expanduser("~")
    if ruta.startswith("~/") or (_en_windows() and ruta.startswith("~\\")):
        return _camino().join(os.path.expanduser("~"), ruta[2:])
    if ruta.startswith("file://"):
        return _de_url(ruta)
    return ruta


def resolver(ruta, cwd):
    ruta = _normal(ruta, True)
    if not isinstance(cwd, str) or not cwd:
        return ruta
    resuelta = _camino().normpath(_camino().join(_normal(cwd, False), ruta))
    return resuelta if _en_windows() or not resuelta.startswith("//") else "/" + resuelta.lstrip("/")


def _objeto(valor):
    return valor if isinstance(valor, dict) else {}


def _herramienta(payload, fase):
    nombre = payload.get("toolName")
    nombre = nombre if isinstance(nombre, str) else None
    entrada, contexto, identidad = _objeto(payload.get("input")), _objeto(payload.get("ctx")), _objeto(payload.get("oddWs"))
    tipo = TIPOS.get(nombre, "otra")
    ruta, comando = entrada.get("path"), entrada.get("command")
    con_ruta = tipo in ("edicion", "lectura") and isinstance(ruta, str) and ruta
    rutas = (resolver(ruta, contexto.get("cwd")),) if con_ruta else ()
    return Herramienta(
        fase=fase, tipo=tipo, herramienta=nombre, rutas=rutas,
        comando=comando if tipo == "shell" and isinstance(comando, str) else None, dialecto=DIALECTOS.get(nombre),
        agente=identidad.get("agent"), id_agente=identidad.get("agentId"),
        sesion=contexto.get("sessionId"), cwd=contexto.get("cwd"), reemplazos=_reemplazos(nombre, entrada, rutas),
    )


def _reemplazos(nombre, entrada, rutas):
    if not rutas:
        return ()
    if nombre == "write":
        return ((rutas[0], None),)
    if nombre != "edit":
        return ()
    ediciones = entrada.get("edits")
    viejos = [edicion.get("oldText") for edicion in ediciones if isinstance(edicion, dict)] if isinstance(ediciones, list) else []
    viejos.append(entrada.get("oldText"))
    return tuple((rutas[0], viejo) for viejo in viejos if isinstance(viejo, str) and viejo)


def leer(payload, pre_por_defecto=False):
    if not isinstance(payload, dict):
        return None
    tipo = payload.get("type", "tool_call" if pre_por_defecto else None)
    if not isinstance(tipo, str):
        return None
    if tipo in FASES:
        return _herramienta(payload, FASES[tipo])
    contexto = _objeto(payload.get("ctx"))
    if tipo in INICIOS:
        razon = "compact" if tipo == "session_compact" else payload.get("reason")
        return InicioSesion(origen=ORIGENES.get(razon, razon) if isinstance(razon, str) else razon,
                            sesion=contexto.get("sessionId"), cwd=contexto.get("cwd"))
    if tipo == INICIO_DE_TURNO:
        identidad = _objeto(payload.get("oddWs"))
        return InicioTurno(sesion=contexto.get("sessionId"), cwd=contexto.get("cwd"), agente=identidad.get("agent"),
                           id_agente=identidad.get("agentId"))
    if tipo == FIN:
        identidad = _objeto(payload.get("oddWs"))
        if identidad.get("child") is False:
            return FinTurno(sesion=contexto.get("sessionId"), cwd=contexto.get("cwd"), continuado=identidad.get("continued") is True,
                            ultimo_mensaje=identidad.get("lastAssistantMessage"))
        return FinSubagente(
            agente=identidad.get("agent"), id_agente=identidad.get("agentId"), sesion=contexto.get("sessionId"),
            cwd=contexto.get("cwd"), ultimo_mensaje=identidad.get("lastAssistantMessage"),
            ya_reintentado=identidad.get("continued") is True,
        )
    return None


def con_pantalla(payload):
    contexto = payload.get("ctx") if isinstance(payload, dict) else None
    return isinstance(contexto, dict) and contexto.get("hasUI") is True


def _limpio(texto):
    return base.limpio(texto, NOMBRES_AQUI)


def _accion(accion, texto):
    return 0, json.dumps({"accion": accion, "texto": _limpio(texto)}), b""


def _sin_pantalla(evento, decision):
    if isinstance(evento, Herramienta) and isinstance(decision, Preguntar) and evento.fase == "pre":
        return Bloquear(decision.motivo + "\n" + (SIN_PANTALLA_DE_EDICION if evento.tipo == "edicion" else SIN_PANTALLA))
    return decision


def responder(evento, decision, pantalla=False):
    if isinstance(evento, Herramienta):
        if isinstance(decision, Preguntar) and evento.fase == "pre":
            if pantalla:
                return _accion("preguntar", decision.motivo)
            decision = _sin_pantalla(evento, decision)
        if isinstance(decision, Bloquear):
            return _accion("bloquear", decision.motivo)
        if isinstance(decision, Contexto) and evento.fase == "post":
            return _accion("contexto", decision.texto)
    elif isinstance(evento, InicioSesion) and isinstance(decision, Contexto):
        return _accion("contexto", decision.texto + (SIN_REPETIR if AL_FINAL_DEL_TURNO in decision.texto else ""))
    elif isinstance(evento, (FinSubagente, FinTurno)) and isinstance(decision, Seguir):
        return _accion("seguir", decision.motivo)
    return SILENCIO


def atender(crudo, decidir, pre_por_defecto=False):
    pantallas = []

    def leer_y_mirar_la_pantalla(payload, pre_por_defecto=False):
        pantallas.append(con_pantalla(payload))
        return leer(payload, pre_por_defecto)

    def responder_con_la_pantalla(evento, decision):
        return responder(evento, decision, pantallas[-1])

    return base.atender(leer_y_mirar_la_pantalla, responder_con_la_pantalla, crudo, decidir, pre_por_defecto)


def combinar_decisiones(payload, evento, decisiones):
    return combinar(decisiones if con_pantalla(payload) else [_sin_pantalla(evento, decision) for decision in decisiones])


def archivos_del_writer(evento, fotos):
    return archivos_de_la_bitacora(fotos)


def comandos_del_writer(evento, fotos):
    return comandos_de_la_bitacora(fotos)


def _con_texto(valor, clave):
    if not isinstance(valor, str) or not valor.strip(ESPACIOS_DE_JS):
        raise ValueError("el agente necesita %s para su .md de Pi" % clave)
    return SURROGATE.sub("\ufffd", valor)


def _herramientas(agente):
    propias = []
    for herramienta in agente.herramientas or ():
        de_pi = HERRAMIENTAS.get(herramienta)
        if de_pi is None:
            raise ValueError("la herramienta %r de %s no tiene equivalente en Pi" % (herramienta, capas.agente(agente.nombre)))
        if de_pi not in propias:
            propias.append(de_pi)
    return propias


def huella(texto):
    import hashlib

    lineas = texto.lstrip("\ufeff").replace("\r\n", "\n").split("\n")
    esqueleto, en_cabecera = [], lineas[0] == DELIMITADOR
    for indice, linea in enumerate(lineas):
        en_cabecera = en_cabecera and (indice == 0 or linea.startswith("#"))
        esqueleto.append(CLAVE_HASH if en_cabecera and linea.startswith(CLAVE_HASH) else linea)
    return hashlib.sha256("\n".join(esqueleto).encode("utf-8", "surrogatepass")).hexdigest()


def md(agente):
    nombre = agente.nombre
    if not isinstance(nombre, str) or not NOMBRE_DE_AGENTE.fullmatch(nombre):
        raise ValueError("el nombre de agente %r no sirve para %s" % (nombre, capas.PI_AGENTES))
    descripcion = FIN_DE_LINEA_DE_JS.sub(" ", _con_texto(agente.descripcion, "una description no vacía"))
    cuerpo = _con_texto(agente.instrucciones, "instrucciones no vacías")
    herramientas = _herramientas(agente)
    lineas = [
        DELIMITADOR,
        ENCABEZADO % capas.agente(nombre),
        CLAVE_VERSION if agente.version is None else "%s %s" % (CLAVE_VERSION, agente.version),
        CLAVE_HASH,
        "name: %s" % nombre,
        'description: "%s"' % descripcion,
        *(["tools: %s" % ", ".join(herramientas)] if herramientas else []),
        DELIMITADOR,
        cuerpo,
        "",
    ]
    texto = "\n".join(lineas)
    return texto.replace("\n%s\n" % CLAVE_HASH, "\n%s %s\n" % (CLAVE_HASH, huella(texto)), 1)


def archivos(agentes):
    return [Archivo(capas.agente_pi(agente.nombre), md(agente), capas.agente(agente.nombre), ID_AGENTES) for agente in agentes]


def _gentle_shell(ctx, nucleo):
    ruta = ctx.which("gentle-shell")
    codigo, salida = ctx.ejecutar([ruta or "gentle-shell", "--version"])
    lineas = [linea.strip() for linea in (salida or "").splitlines()]

    def tras(prefijo):
        return next((linea[len(prefijo):].strip() for linea in lineas if linea.startswith(prefijo)), None)

    hogar = (tras("home ") or "").split(" ", 1)
    modo, home = hogar if codigo == 0 and len(hogar) == 2 and hogar[1] else (None, None)
    return GentleShell(ruta, codigo, salida, nucleo.leer_version(tras("gentle-shell ")), tras("pi "), modo, home)


def _segun_la_version(numero, nucleo, cual="", controles=False):
    texto = nucleo.texto_version(numero) + cual
    if numero < VERSION_DE_LA_COMPUERTA:
        sin_compuerta = SIN_COMPUERTA_EN_CONTROLES if controles else SIN_COMPUERTA
        return nucleo.FALTA, f"{texto}, menor que {nucleo.texto_version(VERSION_DE_LA_COMPUERTA)}: {sin_compuerta}"
    if numero < VERSION_MINIMA:
        return nucleo.AVISO, f"{texto}, menor que {nucleo.texto_version(VERSION_MINIMA)}: {USOS}"
    return nucleo.OK, texto


def _item_de_version(numero, nucleo, cual="", controles=False):
    estado, detalle = _segun_la_version(numero, nucleo, cual, controles)
    return nucleo.resultado(ID_VERSION, estado, detalle, None, "" if estado == nucleo.OK else AYUDA_PI)


def _de_gentle_shell(ctx, nucleo, ausente, controles):
    gentle = _gentle_shell(ctx, nucleo)
    if gentle.codigo not in (None, 0):
        primera = nucleo.primera_linea(gentle.salida)[:80] or "(vacío)"
        return ausente._replace(detalle=f"pi no está en el PATH, y gentle-shell --version sale con {gentle.codigo}: {primera}"), False
    numero = nucleo.leer_version(gentle.pi) if gentle.codigo == 0 else None
    if numero is None:
        return ausente, False
    return _item_de_version(numero, nucleo, DEL_GENTLE_SHELL, controles), True


def _controles(raiz):
    import config_loader

    return config_loader.es_controles(raiz)


def version(ctx, nucleo):
    controles = _controles(nucleo.raiz_de_instancia(ctx))
    ruta = ctx.which("pi")
    resultado, instalado = nucleo.chequear_version(ctx, ID_VERSION, [ruta or "pi", "--version"], VERSION_MINIMA, AYUDA_PI)
    if not instalado and ruta:
        return resultado._replace(detalle=f"{ruta} no se pudo ejecutar"), False
    if not instalado:
        return _de_gentle_shell(ctx, nucleo, resultado, controles)
    if resultado.estado == nucleo.AVISO:
        return resultado, True
    return _item_de_version(nucleo.leer_version(resultado.detalle), nucleo, controles=controles), True


def chequeos(ctx, raiz, nucleo, cli):
    resultados = []
    controles = _controles(raiz)
    if cli == nucleo.CLI_INSTALADO:
        gentle = _gentle_shell(ctx, nucleo)
        item = _item_gentle_shell(gentle, nucleo, controles)
        resultados += [item if controles else _en_subcarpeta(ctx, raiz, nucleo, item), _paquete(ctx, raiz, nucleo, gentle)]
        if raiz is not None:
            resultados.append(_confianza(ctx, Path(raiz), nucleo, gentle))
    else:
        de_la_maquina = [ID_GENTLE_SHELL, ID_PLUGIN] + ([ID_CONFIANZA] if raiz is not None else [])
        resultados += [nucleo.resultado(id, nucleo.NO_APLICA, "pi no está instalado") for id in de_la_maquina]
    if raiz is not None:
        resultados.append(_agentes(Path(raiz), nucleo))
    return resultados


def _en_subcarpeta(ctx, raiz, nucleo, item):
    if raiz is None:
        return item
    codigo, salida = ctx.ejecutar(["git", "-C", str(raiz), "rev-parse", "--show-toplevel"])
    repo = nucleo.primera_linea(salida) if codigo == 0 else ""
    if not repo or _misma(repo, raiz):
        return item
    aviso = f"la instancia está en una subcarpeta del repo {repo}: ahí no hay writers en gentle-shell"
    estado = item.estado if item.estado != nucleo.OK else nucleo.AVISO
    return item._replace(estado=estado, detalle=f"{item.detalle}; {aviso}" if item.estado != nucleo.OK else aviso,
                         ayuda=(item.ayuda + " " if item.ayuda else "") + AYUDA_SUBCARPETA)


def _item_gentle_shell(gentle, nucleo, controles):
    id = ID_GENTLE_SHELL
    ayuda = AYUDA_GENTLE_SHELL_EN_CONTROLES if controles else AYUDA_GENTLE_SHELL
    if gentle.codigo is None:
        quien = f"{gentle.ruta} no se pudo ejecutar" if gentle.ruta else "gentle-shell no está instalado"
        if controles:
            return nucleo.resultado(id, nucleo.NO_APLICA, f"{quien}; {SIN_GENTLE_SHELL_EN_CONTROLES}")
        return nucleo.resultado(id, nucleo.AVISO, f"{quien}: {SIN_GENTLE_SHELL}", None, ayuda)
    primera = nucleo.primera_linea(gentle.salida)[:80] or "(vacío)"
    if gentle.codigo != 0:
        return nucleo.resultado(id, nucleo.AVISO, f"gentle-shell --version sale con {gentle.codigo}: {primera}", None, ayuda)
    if gentle.version is None or gentle.home is None:
        return nucleo.resultado(id, nucleo.AVISO, f"no se pudo leer la versión y el home de gentle-shell --version: {primera}", None,
                                ayuda)
    propia = nucleo.texto_version(gentle.version)
    numero = nucleo.leer_version(gentle.pi)
    if numero is None:
        return nucleo.resultado(id, nucleo.AVISO, f"gentle-shell {propia} no encuentra Pi (pi {gentle.pi or '(vacío)'})", None, AYUDA_PI)
    estado, detalle = _segun_la_version(numero, nucleo, controles=controles)
    if estado != nucleo.OK:
        return nucleo.resultado(id, estado, f"gentle-shell {propia} corre pi {detalle}", None, AYUDA_PI)
    return nucleo.resultado(id, nucleo.OK, f"{propia}, con pi {nucleo.texto_version(numero)} y el home {gentle.modo} {gentle.home}")


def _expandida(ctx, valor):
    if valor == "~":
        return Path(ctx.home)
    if valor.startswith("~/") or (ctx.windows and valor.startswith("~\\")):
        return Path(ctx.home) / valor[2:]
    return Path(valor)


def _home_de_pi(ctx):
    valor = ctx.entorno.get("PI_CODING_AGENT_DIR")
    return _expandida(ctx, valor) if valor else Path(ctx.home) / ".pi" / "agent"


def home_de_gentle_agents(ctx):
    valor = ctx.entorno.get("GENTLE_PI_AGENT_HOME")
    return _expandida(ctx, valor) if valor else _home_de_pi(ctx)


def _misma(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _homes(ctx, gentle):
    activo = Path(gentle.home) if gentle.home else _home_de_pi(ctx)
    etiqueta = f"el home activo de gentle-shell, {gentle.modo}" if gentle.home else "el home de Pi"
    otros = [Path(ctx.entorno.get("GENTLE_SHELL_HOME") or Path(ctx.home) / ".gentle-shell" / "agent"), _home_de_pi(ctx)]
    if ctx.entorno.get("GENTLE_PI_AGENT_HOME"):
        otros.append(_expandida(ctx, ctx.entorno["GENTLE_PI_AGENT_HOME"]))
    unicos = []
    for otro in otros:
        if not _misma(otro, activo) and not any(_misma(otro, visto) for visto in unicos):
            unicos.append(otro)
    return activo, etiqueta, unicos


def _objeto_json(ruta):
    if not ruta.is_file():
        return {}, None
    try:
        datos = json.loads(ruta.read_bytes().decode("utf-8-sig"), parse_constant=_sin_constantes)
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
        return None, str(error)
    return (datos, None) if isinstance(datos, dict) else (None, "no es un objeto JSON")


def _es_un_plugin(carpeta):
    return (carpeta / ARCHIVO_DE_HOOKS).is_file() and (carpeta / "shim" / "pi.ts").is_file()


def _es_shim(archivo):
    return archivo.name == "pi.ts" and archivo.parent.name == "shim" and _es_un_plugin(archivo.parent.parent)


def _de_odd_ws(carpeta):
    return _es_un_plugin(carpeta) or _es_un_plugin(carpeta / "plugin")


def _local(fuente, base, ctx):
    texto = fuente.strip()
    texto = _de_git_bash(texto) if ctx.windows else texto
    hogar = ctx.entorno.get("HOME") or str(ctx.home)
    if texto == "~":
        texto = hogar
    elif texto.startswith("~/") or (ctx.windows and texto.startswith("~\\")):
        texto = os.path.join(hogar, texto[2:])
    return Path(os.path.normpath(os.path.join(base, texto)))


def _extensiones_del_paquete(carpeta):
    try:
        texto = (carpeta / "package.json").read_bytes().decode("utf-8", "replace")
        datos = json.loads(texto[1:] if texto.startswith("\ufeff") else texto, parse_constant=_sin_constantes)
    except (OSError, ValueError, RecursionError):
        return []
    propio = datos.get("pi") if isinstance(datos, dict) else None
    entradas = propio.get("extensions") if isinstance(propio, dict) else None
    return entradas if isinstance(entradas, list) and all(isinstance(entrada, str) for entrada in entradas) else []


def _entradas_de_extension(carpeta):
    if (carpeta / "package.json").exists():
        existentes = [Path(os.path.normpath(os.path.join(carpeta, entrada))) for entrada in _extensiones_del_paquete(carpeta)
                      if os.path.exists(os.path.join(carpeta, entrada))]
        if existentes:
            return existentes
    return next(([carpeta / indice] for indice in ("index.ts", "index.js") if (carpeta / indice).exists()), None)


def _auto(carpeta):
    if not carpeta.exists():
        return []
    propias = _entradas_de_extension(carpeta)
    if propias:
        return propias
    if any((carpeta / nombre).exists() for nombre in IGNORADOS):
        return []
    try:
        entradas = list(os.scandir(carpeta))
    except OSError:
        return []
    hallados = []
    for entrada in entradas:
        ruta = Path(entrada.path)
        if entrada.name.startswith(".") or entrada.name == "node_modules":
            continue
        if ruta.is_file() and entrada.name.endswith((".ts", ".js")):
            hallados.append(ruta)
        elif ruta.is_dir():
            hallados += _entradas_de_extension(ruta) or []
    return hallados


def hooks_del_repo(carpeta):
    propia = Path(carpeta) / capas.PI
    datos, _ = _objeto_json(propia / SETTINGS)
    extensiones = (datos or {}).get("extensions")
    hallados = (bool(_auto(propia / "extensions")), isinstance(extensiones, list) and bool(extensiones))
    return [nombre for nombre, hay in zip(HOOKS_DE_UN_REPO, hallados) if hay]


def _clon(fuente):
    url = fuente[len("git:"):].strip() if fuente.startswith("git:") else fuente
    partes = (GIT_SCP if url.startswith("git@") else GIT_SIMPLE).match(url)
    return partes and (partes.group(1).lower(), partes.group(2), partes.group(3))


def _revisar_entrada(paquete, base, settings, ctx, nucleo):
    fuente = paquete.get("source") if isinstance(paquete, dict) else paquete
    if not isinstance(fuente, str):
        return nucleo.FALTA, f"{json.dumps(paquete)[:60]}, en los packages de {settings}: no tiene una fuente de texto, y Pi no la puede leer"
    texto, donde = fuente.strip(), f"{fuente}, en los packages de {settings}"
    nombrada, de_git = DE_ODD_WS.search(texto), DE_GIT.match(texto)
    if texto.startswith("npm:"):
        return (nucleo.FALTA, f"{donde}: {POR_NPM}") if NPM_DE_ODD_WS.match(texto) else None
    clon = _clon(texto) if de_git else None
    if de_git and clon is None:
        return (nucleo.AVISO, f"{donde}: el doctor no sabe dónde la clona Pi") if nombrada else None
    raiz = base.joinpath("git", *clon) if de_git else _local(fuente, base, ctx)
    suelto = _es_shim(raiz)
    copia = raiz.parent.parent if suelto else next((carpeta for carpeta in (raiz, raiz / "plugin") if _es_un_plugin(carpeta)), None)
    if copia is None:
        motivo = SIN_SHIM % raiz if raiz.exists() else SIN_CLONAR % raiz if de_git else SIN_RUTA
        return (nucleo.FALTA, f"{donde}: {motivo}") if nombrada else None
    shim, extensiones = copia / "shim" / "pi.ts", _extensiones_del_paquete(raiz)
    if not suelto and not extensiones:
        return nucleo.FALTA, f"{donde}: {EN_PLUGIN % raiz.parent if _extensiones_del_paquete(raiz.parent) else SIN_MANIFIESTO}"
    filtro = sorted({"extensions", "autoload"}.intersection(paquete)) if isinstance(paquete, dict) else []
    if filtro:
        return nucleo.AVISO, f"{donde}: {FILTRO % ', '.join(filtro)}"
    if not suelto and (any(entrada.startswith(("!", "+", "-")) for entrada in extensiones)
                       or shim not in [Path(os.path.normpath(raiz / entrada)) for entrada in extensiones]):
        return nucleo.AVISO, f"{donde}: {OTRO_MANIFIESTO}"
    if not _misma(copia, ctx.plugin):
        return nucleo.AVISO, (f"Pi carga otra copia de odd-ws, {copia} (Pi carga {shim} desde {donde}), y el doctor corre desde "
                              f"{ctx.plugin}: lo que revisa no es lo que corre")
    return nucleo.OK, f"Pi carga {shim} desde {donde}"


def _de_odd_ws_en(carpeta, settings, ctx, nucleo):
    datos = _objeto_json(carpeta / SETTINGS)[0] or {}
    paquetes, extensiones = datos.get("packages"), datos.get("extensions")
    if paquetes is not None and not isinstance(paquetes, list):
        return [(nucleo.FALTA, f"packages no es una lista en {settings}, y Pi no la puede recorrer")]
    hallazgos = [hallazgo for hallazgo in (_revisar_entrada(paquete, carpeta, settings, ctx, nucleo) for paquete in paquetes or []) if hallazgo]
    shim = _clave_real(Path(ctx.plugin) / "shim" / "pi.ts", ctx.windows) + os.sep
    rutas = [_local(entrada, carpeta, ctx) for entrada in (extensiones if isinstance(extensiones, list) else []) if isinstance(entrada, str)]
    arriba = [str(ruta) for ruta in rutas if _es_shim(ruta) or _de_odd_ws(ruta)
              or shim.startswith(_clave_real(ruta, ctx.windows).rstrip(os.sep) + os.sep)]
    if arriba:
        hallazgos.append((nucleo.AVISO, f"la clave extensions de nivel superior de {settings} apunta a {', '.join(arriba)}, y el doctor no "
                                        "decide cómo la combina Pi con el paquete"))
    return hallazgos


def _paquete(ctx, raiz, nucleo, gentle):
    activo, etiqueta, otros = _homes(ctx, gentle)
    _, error = _objeto_json(activo / SETTINGS)
    if error is not None:
        return nucleo.resultado(ID_PLUGIN, nucleo.FALTA, f"{activo / SETTINGS} no se puede leer como un objeto JSON ({error})", None,
                                AYUDA_SETTINGS)

    def presente(carpeta):
        return any(estado != nucleo.FALTA for estado, _ in _de_odd_ws_en(carpeta, "", ctx, nucleo))

    hallazgos, sin_confianza = _de_odd_ws_en(activo, activo / SETTINGS, ctx, nucleo), None
    if raiz is not None:
        proyecto = Path(raiz) / capas.PI
        confianza, motivo = _veredicto_de_confianza(ctx, Path(raiz), nucleo, activo)
        if confianza == nucleo.OK:
            hallazgos = _de_odd_ws_en(proyecto, DEL_PROYECTO, ctx, nucleo) + hallazgos
        elif presente(proyecto):
            sin_confianza = (f"{capas.PI}/{SETTINGS} declara odd-ws, pero Pi no carga la config del proyecto sin confianza ({motivo}): "
                             "instálalo en el home activo o dale confianza al proyecto")
    estados, detalles = {estado for estado, _ in hallazgos}, "; ".join(detalle for _, detalle in hallazgos)
    if estados == {nucleo.OK}:
        return nucleo.resultado(ID_PLUGIN, nucleo.OK, hallazgos[0][1])
    if estados - {nucleo.FALTA}:
        return nucleo.resultado(ID_PLUGIN, nucleo.AVISO, detalles, None, AYUDA_PAQUETE)
    detalle = (f"Pi no carga shim/pi.ts de odd-ws: {detalles}" if hallazgos else
               f"odd-ws no está en los packages de {activo / SETTINGS} ({etiqueta})"
               + (f" ni de {capas.PI}/{SETTINGS}" if raiz is not None else ""))
    en_otros = [str(otro / SETTINGS) for otro in otros if presente(otro)]
    if en_otros:
        detalle += f"; está en {', '.join(en_otros)}, que no es el home activo"
    if sin_confianza:
        return nucleo.resultado(ID_PLUGIN, nucleo.FALTA, f"{detalle}; {sin_confianza}", None, f"{AYUDA_PAQUETE} {AYUDA_CONFIANZA}")
    return nucleo.resultado(ID_PLUGIN, nucleo.FALTA, detalle, None, AYUDA_PAQUETE)


def _clave(ruta, windows):
    resuelta = os.path.normpath(os.path.abspath(ruta))
    return resuelta.lower() if windows else resuelta


def _clave_real(ruta, windows):
    return _clave(os.path.realpath(ruta), windows)


def _piden_confianza(ctx, raiz):
    actual = Path(os.path.realpath(raiz))
    propios = ["%s/%s" % (capas.PI, nombre) for nombre in RECURSOS_CON_CONFIANZA if (actual / capas.PI / nombre).exists()]
    personal = _clave(os.path.realpath(Path(ctx.entorno.get("HOME") or ctx.home) / ".agents" / "skills"), ctx.windows)
    while True:
        skills = actual / ".agents" / "skills"
        if _clave(skills, ctx.windows) != personal and skills.exists():
            propios.append(str(skills))
        if actual.parent == actual:
            return propios
        actual = actual.parent


def _decisiones(ruta):
    datos, error = _objeto_json(ruta)
    if error is None and any(not (valor is True or valor is False or valor is None) for valor in datos.values()):
        error = "cada valor tiene que ser true, false o null"
    return datos, error


def _mas_cercana(decisiones, raiz, windows):
    actual = os.path.realpath(raiz)
    while True:
        clave = _clave(actual, windows)
        for propia, decision in decisiones.items():
            if isinstance(decision, bool) and _clave(propia, windows) == clave:
                return propia, decision
        padre = os.path.dirname(actual)
        if padre == actual:
            return None
        actual = padre


def _veredicto_de_confianza(ctx, raiz, nucleo, activo):
    trust = activo / CONFIANZA
    decisiones, error = _decisiones(trust)
    if error is not None:
        return nucleo.AVISO, f"no se revisa: {trust} no se puede leer como el {CONFIANZA} de Pi ({error}), y Pi tampoco lo lee"
    cercana = _mas_cercana(decisiones, raiz, ctx.windows)
    if cercana is not None:
        return (nucleo.OK, f"{trust} confía en {cercana[0]}") if cercana[1] else \
            (nucleo.AVISO, f"{trust} guarda «Do not trust» para {cercana[0]}")
    piden = _piden_confianza(ctx, raiz)
    if not piden:
        return nucleo.OK, (f"Pi confía solo: la instancia no tiene recursos que pidan confianza y {trust} no guarda una decisión para "
                           "ella")
    datos, _ = _objeto_json(activo / SETTINGS)
    defecto = (datos or {}).get("defaultProjectTrust")
    defecto = defecto if defecto in ("always", "never") else "ask"
    if defecto == "always":
        return nucleo.OK, f"{trust} no guarda una decisión y defaultProjectTrust = always en {activo / SETTINGS}"
    motivo = ("Pi no confía" if defecto == "never" else
              "Pi pregunta al abrir y, sin pantalla (print, json o rpc, como los subagentes de gentle-shell), no confía")
    return nucleo.AVISO, (f"la instancia tiene recursos que piden confianza ({', '.join(piden)}), {trust} no guarda una decisión para "
                          f"ella, y con defaultProjectTrust = {defecto}, {motivo}")


def _confianza(ctx, raiz, nucleo, gentle):
    activo, _, _ = _homes(ctx, gentle)
    estado, detalle = _veredicto_de_confianza(ctx, raiz, nucleo, activo)
    if estado == nucleo.OK:
        return nucleo.resultado(ID_CONFIANZA, estado, detalle)
    return nucleo.resultado(ID_CONFIANZA, estado, detalle if detalle.startswith("no se revisa") else f"{detalle}: {SIN_SKILLS}", None,
                            AYUDA_CONFIANZA)


def _derivado_por_odd_ws(texto):
    return base.normal(texto).startswith(DELIMITADOR + "\n" + ENCABEZADO.split("%s", 1)[0])


def _revisar_agente(raiz, nombre, bootstrap_agentes, plantilla_writer):
    texto = base.leer_utf8(raiz / capas.agente(nombre))
    if texto is None:
        return base.RevisionDeAgente(nombre, "fuente", None, "no se puede leer como UTF-8")
    texto = plantilla_writer.normalizar(texto)
    if not base.md_intacto(texto, plantilla_writer):
        return base.RevisionDeAgente(nombre, "fuente", None, "se editó fuera de sus bloques o no lo generó la plantilla")
    try:
        esperado = md(plantilla_writer.agente(bootstrap_agentes.armar(nombre, texto, "pi")))
    except ValueError as error:
        return base.RevisionDeAgente(nombre, "fuente", None, str(error))
    ruta = raiz / capas.agente_pi(nombre)
    if not os.path.lexists(ruta):
        return base.RevisionDeAgente(nombre, "falta", esperado, None)
    actual = base.leer_utf8(ruta) if ruta.is_file() else None
    if actual is None:
        return base.RevisionDeAgente(nombre, "ilegible", None, None)
    lineas = base.normal(actual).split("\n")
    if "\n".join(lineas) == esperado:
        return base.RevisionDeAgente(nombre, "ok", esperado, None)
    if lineas[0] == DELIMITADOR and base.declarada(lineas[1:], CLAVE_HASH, True) == huella(actual):
        return base.RevisionDeAgente(nombre, "atrasado", esperado, None)
    return base.RevisionDeAgente(nombre, "editado", None, None)


def revisar_agentes(raiz, declaradas):
    import bootstrap_agentes
    import plantilla_writer

    raiz = Path(raiz)
    revisiones, con_md = [], set()
    for nombre in dict.fromkeys(bootstrap_agentes.nombres_de_agentes(declaradas)):
        if (raiz / capas.agente(nombre)).is_file():
            con_md.add(nombre)
            revisiones.append(_revisar_agente(raiz, nombre, bootstrap_agentes, plantilla_writer))
    carpeta = raiz / capas.PI_AGENTES
    for ruta in sorted(carpeta.glob("*.md")) if carpeta.is_dir() else ():
        texto = base.leer_utf8(ruta) if ruta.is_file() else None
        if ruta.stem not in con_md and texto is not None and _derivado_por_odd_ws(texto):
            revisiones.append(base.RevisionDeAgente(ruta.stem, "sobrante", None, None))
    return revisiones


def _problema(revision):
    nombre, codigo = revision.nombre, revision.codigo
    de_pi, fuente = capas.agente_pi(nombre), capas.agente(nombre)
    return {
        "falta": f"falta {de_pi}",
        "atrasado": f"{de_pi} quedó atrás de {fuente}",
        "editado": f"{de_pi} se editó a mano: no se pisa",
        "ilegible": f"{de_pi} no se puede leer como UTF-8: no se pisa",
        "fuente": f"{fuente} {revision.motivo}: su .md de Pi no se deriva",
        "sobrante": f"{de_pi} es de un agente que ya no existe (falta {fuente} o su capa salió de la config): no se borra",
    }[codigo]


def _escribir_agentes(raiz):
    import config_loader

    escritos = []
    for revision in revisar_agentes(raiz, config_loader.capas(raiz)):
        if revision.codigo not in ("falta", "atrasado"):
            continue
        ruta = raiz / capas.agente_pi(revision.nombre)
        if revision.codigo == "falta":
            escritos.append(base.crear(ruta, revision.esperado))
            continue
        try:
            ruta.write_bytes(revision.esperado.encode("utf-8"))
        except OSError as error:
            escritos.append(f"no se pudo escribir {ruta}: {error.strerror or error}")
            continue
        escritos.append(str(ruta))
    return ", ".join(escritos) or "nada que derivar"


def _agentes(raiz, nucleo):
    import config_loader

    id = ID_AGENTES
    try:
        declaradas = config_loader.capas(raiz)
    except config_loader.ConfigRota as error:
        return nucleo.resultado(id, nucleo.FALTA, f"no se pueden revisar los agentes de Pi: {error}", None, nucleo.AYUDA_CONFIG)
    revisiones = revisar_agentes(raiz, declaradas)
    if not revisiones:
        return nucleo.resultado(id, nucleo.NO_APLICA, f"no hay agentes de la plantilla en {capas.AGENTES} que derivar")
    problemas = [revision for revision in revisiones if revision.codigo != "ok"]
    if not problemas:
        return nucleo.resultado(id, nucleo.OK, f"{len(revisiones)} .md de {capas.PI_AGENTES} al día con su .md de {capas.AGENTES}; "
                                               f"{SIN_OVERLAYS}")
    a_mano = any(revision.codigo not in ("falta", "atrasado") for revision in problemas)
    detalle = "; ".join([*map(_problema, problemas), SIN_OVERLAYS])
    ayuda = AYUDA_AGENTES if a_mano else ""
    if any(revision.codigo in ("falta", "atrasado") for revision in problemas):
        return nucleo.resultado(id, nucleo.FALTA, detalle, None, ayuda, lambda: _escribir_agentes(raiz))
    return nucleo.resultado(id, nucleo.AVISO, detalle, None, ayuda)


def _sin_constantes(nombre):
    raise ValueError("%s no es JSON" % nombre)


def _leer_como_el_shim(ruta):
    try:
        texto = Path(ruta).read_bytes().decode("utf-8", "replace")
    except OSError as error:
        return None, "no se puede leer (%s)" % (error.strerror or error)
    try:
        return json.loads(texto, parse_constant=_sin_constantes), None
    except (ValueError, RecursionError) as error:
        return None, "no es JSON (%s)" % error


def _texto(valor):
    return isinstance(valor, str) and valor != ""


def _segundos(valor):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return False
    try:
        return math.isfinite(valor) and valor > 0
    except OverflowError:
        return False


def _problema_del_hook(hook):
    if not isinstance(hook, dict):
        return "no es un objeto con script, args y timeout"
    if not isinstance(hook.get("script"), str) or not SCRIPT_DEL_SHIM.fullmatch(hook["script"]):
        return "script tiene que ser el nombre de un .py de scripts/, sin ruta"
    if not isinstance(hook.get("args"), list) or not all(isinstance(argumento, str) for argumento in hook["args"]):
        return "args tiene que ser una lista de textos"
    if not _segundos(hook.get("timeout")):
        return "timeout tiene que ser un número de segundos mayor que 0"
    return None


def _forma(datos):
    if not isinstance(datos, dict):
        return ["no es un objeto JSON"]
    problemas = ["%s tiene que ser un texto no vacío" % clave for clave in (CLAVE_PYTHON, CLAVE_PYTHON_EN_WINDOWS) if not _texto(datos.get(clave))]
    if "writer" in datos and not _texto(datos["writer"]):
        problemas.append("writer tiene que ser un texto no vacío con la regex de los writers")
    eventos = datos.get("hooks")
    if not isinstance(eventos, dict):
        return problemas + ["hooks tiene que ser un objeto con la lista de grupos de cada evento"]
    for evento, grupos in eventos.items():
        if not isinstance(grupos, list):
            problemas.append("%s tiene que ser una lista de grupos" % evento)
            continue
        for indice, grupo in enumerate(grupos):
            lugar = "%s[%d]" % (evento, indice)
            if not isinstance(grupo, dict):
                problemas.append("%s no es un objeto con tools y hooks" % lugar)
                continue
            if "tools" in grupo and not (isinstance(grupo["tools"], list) and all(_texto(nombre) for nombre in grupo["tools"])):
                problemas.append("%s: tools tiene que ser una lista de nombres de herramienta" % lugar)
            if "agente" in grupo and not _texto(grupo["agente"]):
                problemas.append("%s: agente tiene que ser un texto no vacío, el agente en el que corre el grupo" % lugar)
            if not isinstance(grupo.get("hooks"), list):
                problemas.append("%s: hooks tiene que ser una lista" % lugar)
                continue
            problemas += ["%s[%d]: %s" % (lugar, orden, problema) for orden, problema in
                          ((orden, _problema_del_hook(hook)) for orden, hook in enumerate(grupo["hooks"])) if problema]
    return problemas


def _corre(grupo, herramienta, agente):
    con_la_herramienta = "tools" not in grupo or (herramienta is not None and herramienta in grupo["tools"])
    return con_la_herramienta and grupo.get("agente") == agente


def _chequeos(hook):
    if hook["script"] != DESPACHADOR:
        return [hook["script"]]
    import despachar
    return ["%s.py" % chequeo for chequeo in despachar.chequeos_de(hook["args"])]


def _scripts(eventos, evento, filtro):
    herramienta, agente = (filtro, None) if evento in EVENTOS_DE_HERRAMIENTA else (None, filtro)
    return [script for grupo in eventos.get(evento, []) if _corre(grupo, herramienta, agente) for hook in grupo["hooks"]
            for script in _chequeos(hook)]


def _muerto(evento, grupo, lugar):
    de_herramienta = evento in EVENTOS_DE_HERRAMIENTA
    agentes = AGENTES_POR_EVENTO.get(evento)
    if de_herramienta and grupo.get("tools") == []:
        return "%s tiene tools vacía: ese grupo no corre nunca" % lugar
    if not de_herramienta and "tools" in grupo:
        return "%s tiene tools, y %s no es de una herramienta: ese grupo no corre nunca" % (lugar, evento)
    if agentes is None and "agente" in grupo:
        return "%s tiene agente, y en %s el shim no elige por agente: ese grupo no corre nunca" % (lugar, evento)
    if agentes is not None and "agente" not in grupo:
        return "%s no tiene agente: en %s el shim corre solo los grupos de %s, así que ese grupo no corre nunca" % (
            lugar, evento, " y ".join(agentes))
    if agentes is not None and grupo["agente"] not in agentes:
        return "%s tiene agente %r: en %s el shim corre solo los grupos de %s, así que ese grupo no corre nunca" % (
            lugar, grupo["agente"], evento, " y ".join(agentes))
    return None


def _donde(evento, filtro):
    if filtro is None:
        return evento
    return "%s %s %s" % (evento, "de" if evento in EVENTOS_DE_HERRAMIENTA else "del", filtro)


def _estricto(datos):
    problemas = []
    if "writer" not in datos:
        problemas.append(("writer", SIN_WRITER))
    elif datos["writer"] != REGEX_DE_WRITER:
        problemas.append(("writer", OTRO_WRITER % (datos["writer"], REGEX_DE_WRITER)))
    for evento, grupos in datos["hooks"].items():
        for indice, grupo in enumerate(grupos):
            muerto = _muerto(evento, grupo, "%s[%d]" % (evento, indice))
            if muerto is not None:
                problemas.append(("muerto %s %d" % (evento, indice), muerto))
    for evento, por_filtro in COBERTURA.items():
        for filtro, scripts in por_filtro.items():
            corren = _scripts(datos["hooks"], evento, filtro)
            problemas += [("cobertura %s %s %s" % (evento, filtro or "-", script), "%s no corre %s" % (_donde(evento, filtro), script))
                          for script in scripts if script not in corren]
    return problemas


def revisar_lista(ruta):
    datos, error = _leer_como_el_shim(ruta)
    if error is not None:
        return [(FORMA, error)]
    forma = _forma(datos)
    return [(FORMA, problema) for problema in forma] if forma else _estricto(datos)


def _de_la_compuerta(datos, plugin):
    scripts, problemas = Path(plugin) / "scripts", []
    for evento, grupos in datos["hooks"].items():
        for grupo, entrada in enumerate(grupos):
            for orden, hook in enumerate(entrada["hooks"]):
                lugar = "%s[%d][%d]" % (evento, grupo, orden)
                chequeos = _chequeos(hook)
                for script in dict.fromkeys([hook["script"], *chequeos]):
                    if not (scripts / script).is_file():
                        problemas.append("%s: %s no existe en %s, así que el hook falla" % (lugar, script, scripts))
                plazo = plazo_de(hook["args"])
                if hook["timeout"] <= plazo * len(chequeos):
                    en_serie = " por sus %d chequeos en serie" % len(chequeos) if hook["script"] == DESPACHADOR else ""
                    problemas.append("%s: timeout %s no es mayor que su --plazo %s%s, así que el shim corta el hook antes de su plazo" % (
                        lugar, hook["timeout"], "%g" % plazo, en_serie))
    for agente, esperados in COBERTURA[FIN].items():
        cierre = _scripts(datos["hooks"], FIN, agente)
        if len(cierre) > 1 or set(cierre) - set(esperados):
            corre = cierre[0] if len(cierre) == 1 else "%d hooks (%s)" % (len(cierre), ", ".join(cierre))
            problemas.append("%s corre %s: ahí corre solo %s, porque cualquier falla le gana a seguir y %s" % (
                _donde(FIN, agente), corre, ", ".join(esperados), CIERRE_SIN_ELLA[agente]))
    return problemas


def problemas_de_hooks(ctx):
    ruta = Path(ctx.plugin) / ARCHIVO_DE_HOOKS
    if leer_hooks(ruta) is None:
        return []
    revision = revisar_lista(ruta)
    problemas = ["%s: %s" % (ARCHIVO_DE_HOOKS, texto) for _, texto in revision]
    if any(clave == FORMA for clave, _ in revision):
        return problemas + [RECHAZADO]
    return problemas + ["%s: %s" % (ARCHIVO_DE_HOOKS, texto) for texto in _de_la_compuerta(_leer_como_el_shim(ruta)[0], ctx.plugin)]


def _tokens(manejador, python, plugin):
    script = manejador.get("script") if isinstance(manejador, dict) else None
    argumentos = manejador.get("args") if isinstance(manejador, dict) else None
    if not isinstance(script, str) or not isinstance(argumentos, list) or not all(isinstance(argumento, str) for argumento in argumentos):
        return None
    return [python, str(Path(plugin) / "scripts" / script), *argumentos]


def hooks_registrados(ctx, raiz):
    datos = leer_hooks(Path(ctx.plugin) / ARCHIVO_DE_HOOKS)
    python = datos.get(CLAVE_PYTHON_EN_WINDOWS if ctx.windows else CLAVE_PYTHON) if datos is not None else None
    if not isinstance(python, str) or not python:
        yield ARCHIVO_DE_HOOKS, None, True
        return
    for evento, grupo, indice, manejador in manejadores(datos):
        yield "%s %s[%d][%d]" % (ARCHIVO_DE_HOOKS, evento, grupo, indice), _tokens(manejador, python, ctx.plugin), True
