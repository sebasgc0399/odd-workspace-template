import os
import re
from collections import namedtuple

MARCA_ABRE = "<!-- no-negociables -->"
MARCA_CIERRA = "<!-- /no-negociables -->"
ANTES_DEL_CODIGO = "antes-del-codigo"
MARCA_ANTES_ABRE = "<!-- %s -->" % ANTES_DEL_CODIGO
MARCA_ANTES_CIERRA = "<!-- /%s -->" % ANTES_DEL_CODIGO

REGLAS = ".claude/reglas"
MATRIZ = REGLAS + "/matriz.csv"
EVIDENCIA = REGLAS + "/evidencia.md"
SENALES = REGLAS + "/senales.py"
PAQUETES_LOCK = REGLAS + "/paquetes.json"
PAQUETES = REGLAS + "/paquetes"
GUARDS = REGLAS + "/guards.json"
VERSION_DE_LOS_GUARDS = 1
CLAVES_DE_LOS_GUARDS = ("version", "guards")
CLAVES_DE_UN_GUARD = ("id", "repos", "nombre", "contenido", "mensaje")
ID_DE_UN_GUARD = re.compile(r"[A-Z][A-Z0-9]*-[0-9]{2,}")
Guard = namedtuple("Guard", CLAVES_DE_UN_GUARD)
REGISTRO = ".claude/registro"
CALIBRACION = REGISTRO + "/calibracion.json"
CRITERIOS_SKILL = ".claude/skills/criterios/SKILL.md"
CRITERIOS_REFS = ".claude/skills/criterios/references/"
AGENTES = ".claude/agents"
REVISOR_DISENO = AGENTES + "/revisor-diseno.md"
CAPA_SIN_CAPA = "sin-capa"
WRITER_SIN_CAPA = AGENTES + "/writer-sin-capa.md"
CODEX = ".codex"
CODEX_AGENTES = CODEX + "/agents"
CODEX_CONFIG = CODEX + "/config.toml"
PI = ".pi"
PI_AGENTES = PI + "/agents"
PRIMER_TOQUE = ".claude/estado/primer-toque"
ESTADO_WRITERS = ".claude/estado/writers"
BITACORA = "bitacora.jsonl"
WRITER_RE = re.compile(r"writer-[a-z0-9][a-z0-9-]*")
CARPETA_VERDAD = "revision"
CARPETA_OCULTA = "oculto"
ESTADO = ".claude/estado"
TICKET_ACTIVO = ESTADO + "/ticket-activo"
ESTADO_SESIONES = ESTADO + "/sesiones"
FALLAS_DE_HOOKS = ESTADO + "/fallas-de-hooks.jsonl"
FALLAS_VISTAS = ESTADO + "/fallas-de-hooks.vista"
ENTREGAS = ESTADO + "/entregas.json"
VERSION_EN_CODEX = ESTADO + "/codex.version"
ULTIMOS_DISPAROS = ESTADO + "/disparos"
MEDICION = ".claude/medicion"
DISPAROS = MEDICION + "/disparos.jsonl"
DISPAROS_ANTERIORES = MEDICION + "/disparos.1.jsonl"
BLOQUEOS = MEDICION + "/bloqueos.jsonl"
BLOQUEOS_ANTERIORES = MEDICION + "/bloqueos.1.jsonl"
BLOQUEO = "bloqueo"
PREGUNTA = "pregunta"
GITIGNORE = ".gitignore"
CARPETA_ATL = ".atl/"
TICKETS = "tickets"
INDICE = "CLAUDE.md"
TOPE_DEL_TICKET = 32 * 1024
TICKET_PLANTILLA_DIR = TICKETS + "/_plantilla"
TICKET_PLANTILLA = TICKET_PLANTILLA_DIR + "/CLAUDE.md"
TICKET_SETTINGS = TICKET_PLANTILLA_DIR + "/.claude/settings.json"


def es_writer(nombre):
    return isinstance(nombre, str) and WRITER_RE.fullmatch(nombre) is not None


def chequeo(capa):
    return "%s/verificar_%s.py" % (REGLAS, capa)


def prueba(capa):
    return "%s/verificar_%s.tests.py" % (REGLAS, capa)


def paquete(nombre):
    return "%s/%s" % (PAQUETES, nombre)


def ticket_de_la_sesion(sesion):
    return "%s/%s/ticket" % (ESTADO_SESIONES, sesion)


def skill(capa):
    return skill_de("capa-%s" % capa)


def skill_de(nombre):
    return ".claude/skills/%s/SKILL.md" % nombre


def revisor(capa):
    return agente("revisor-%s" % capa)


def writer(capa):
    return agente("writer-%s" % capa)


def agente(nombre):
    return "%s/%s.md" % (AGENTES, nombre)


def agente_codex(nombre):
    return "%s/%s.toml" % (CODEX_AGENTES, nombre)


def agente_pi(nombre):
    return "%s/%s.md" % (PI_AGENTES, nombre)


def partir_bloque(lineas, abre=MARCA_ABRE, cierra=MARCA_CIERRA):
    dentro, fuera = [], []
    en_bloque, cerrados, buffer = False, 0, []
    for l in lineas:
        marca = l.strip()
        if not en_bloque and marca == abre:
            en_bloque, buffer = True, []
        elif en_bloque and marca == cierra:
            dentro += buffer + [""]
            fuera.append("")
            en_bloque, cerrados = False, cerrados + 1
        elif en_bloque:
            buffer.append(l)
        else:
            fuera.append(l)
    if en_bloque:
        return dentro, fuera, "abierto"
    return dentro, fuera, "ok" if cerrados else "ausente"


PLANTILLA_CAPA = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                              "plantillas", "capa.md")


def sin_espacios(texto):
    return " ".join(texto.split())


class GuardsRotos(Exception):
    pass


def leer_guards(raiz):
    ruta = os.path.join(str(raiz), *GUARDS.split("/"))
    if not os.path.lexists(ruta):
        return []
    import json

    try:
        with open(ruta, encoding="utf-8-sig") as f:
            datos = json.loads(f.read())
    except (OSError, ValueError) as error:
        raise GuardsRotos("no se puede leer como JSON: %s" % error)
    return guards_de(datos)


def _sin_desconocidas(datos, conocidas, donde):
    desconocidas = sorted(set(datos) - set(conocidas))
    if desconocidas:
        raise GuardsRotos("%s%s no es una clave conocida (%s)" % (donde, desconocidas[0], ", ".join(conocidas)))


def _patron(guard, clave, donde):
    patron = guard.get(clave)
    if patron is None:
        return None
    if not isinstance(patron, str) or not patron:
        raise GuardsRotos("%s.%s debe ser un patrón no vacío" % (donde, clave))
    try:
        return re.compile(patron)
    except re.error as error:
        raise GuardsRotos("%s.%s no es una expresión regular válida: %s" % (donde, clave, error))


def _guard(datos, donde):
    if not isinstance(datos, dict):
        raise GuardsRotos("%s debe ser un objeto" % donde)
    _sin_desconocidas(datos, CLAVES_DE_UN_GUARD, donde + ".")
    if not isinstance(datos.get("id"), str) or not ID_DE_UN_GUARD.fullmatch(datos["id"]):
        raise GuardsRotos("%s.id debe ser un ID de la matriz, como EJ-01" % donde)
    if not isinstance(datos.get("mensaje"), str) or not datos["mensaje"].strip():
        raise GuardsRotos("%s.mensaje debe ser un texto no vacío" % donde)
    if datos.get("nombre") is None and datos.get("contenido") is None:
        raise GuardsRotos("%s necesita nombre, contenido o los dos" % donde)
    repos = datos.get("repos")
    if repos is not None and (not isinstance(repos, list) or not repos or not all(isinstance(r, str) and r for r in repos)):
        raise GuardsRotos("%s.repos debe ser una lista no vacía de claves de repo" % donde)
    return Guard(datos["id"], None if repos is None else tuple(repos), _patron(datos, "nombre", donde),
                 _patron(datos, "contenido", donde), " ".join(datos["mensaje"].split()))


def guards_de(datos):
    if not isinstance(datos, dict):
        raise GuardsRotos("debe ser un objeto JSON")
    _sin_desconocidas(datos, CLAVES_DE_LOS_GUARDS, "")
    for clave in CLAVES_DE_LOS_GUARDS:
        if clave not in datos:
            raise GuardsRotos("falta %s" % clave)
    if isinstance(datos["version"], bool) or datos["version"] != VERSION_DE_LOS_GUARDS:
        raise GuardsRotos("version %r no es la que entiende este plugin (%d)" % (datos["version"], VERSION_DE_LOS_GUARDS))
    if not isinstance(datos["guards"], list):
        raise GuardsRotos("guards debe ser una lista")
    guards, vistos = [], {}
    for n, crudo in enumerate(datos["guards"]):
        guard = _guard(crudo, "guards[%d]" % n)
        if guard.id in vistos:
            raise GuardsRotos("el id %s se repite en guards[%d] y guards[%d]" % (guard.id, vistos[guard.id], n))
        vistos[guard.id] = n
        guards.append(guard)
    return guards


def relleno_de_la_plantilla(capa):
    try:
        with open(PLANTILLA_CAPA, encoding="utf-8-sig") as f:
            lineas = f.read().replace("{{capa}}", capa).splitlines()
    except OSError:
        return None
    dentro, _, estado = partir_bloque(lineas)
    return sin_espacios("\n".join(dentro)) if estado == "ok" else None
