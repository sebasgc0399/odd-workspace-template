import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import config_loader
import vigilar_pr
from odd_ws import capas as convencion
from odd_ws import hosts as registro_de_hosts
from odd_ws import plantillas_instancia
from odd_ws.comun import COMANDO_RUTAS_DE_HOOKS, decidir_hooks, entorno_git

VERSION_DE_SPEC = 1
USO = ("uso: bootstrap.py --spec <ruta.json> [--raiz <carpeta>] [--ensayo] [--commitear] [--confirmar-repo]\n"
       "     bootstrap.py --proponer [--raiz <carpeta>]\n"
       "     bootstrap.py --proponer --spec <ruta.json> [--raiz <carpeta>] [--repo <carpeta>]... [--confirmar-repo] [--aplicar]\n"
       "     bootstrap.py --registrar [--raiz <carpeta>]")
REPO_DE_CODIGO = ("la raíz {} es la raíz de un repo de código (tiene archivos versionados y no tiene workspace.config.json): "
                  "la instancia quedaría en su git, con el hook y el primer commit. Conviene una carpeta aparte, al lado del repo; "
                  "si igual la quieres aquí, confírmalo con --confirmar-repo")
SIN_EXTENSION = "(sin extensión)"
TOPE_DE_EXTENSIONES = 20
Lenguaje = namedtuple("Lenguaje", "nombre capa extensiones")
DE_TYPESCRIPT, DE_JAVASCRIPT = (".ts", ".tsx", ".mts", ".cts"), (".js", ".jsx", ".mjs", ".cjs")
DE_COMPONENTES = {".vue": "Vue", ".svelte": "Svelte"}
TYPESCRIPT, JAVASCRIPT = (Lenguaje(nombre, capa, (*DE_TYPESCRIPT, *DE_JAVASCRIPT, *DE_COMPONENTES))
                          for nombre, capa in (("TypeScript", "ts"), ("JavaScript", "js")))
LENGUAJES = (TYPESCRIPT, Lenguaje("Kotlin", "kt", (".kt", ".kts")), Lenguaje("Groovy", "groovy", (".groovy", ".gradle")),
             Lenguaje("Python", "py", (".py", ".pyi")), Lenguaje("SQL", "sql", (".sql",)), Lenguaje("C#", "cs", (".cs",)),
             Lenguaje("Java", "java", (".java",)), Lenguaje("Go", "go", (".go",)), Lenguaje("Rust", "rs", (".rs",)),
             Lenguaje("PHP", "php", (".php",)), Lenguaje("Ruby", "rb", (".rb",)), Lenguaje("Swift", "swift", (".swift",)),
             Lenguaje("Dart", "dart", (".dart",)), Lenguaje("Scala", "scala", (".scala",)), Lenguaje("Lua", "lua", (".lua",)),
             Lenguaje("C y C++", "cpp", (".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh")), Lenguaje("Visual Basic", "vb", (".vb",)),
             Lenguaje("CSS", "css", (".css", ".scss", ".sass", ".less")), Lenguaje("HTML", "html", (".html", ".htm")), Lenguaje("Shell", "sh", (".sh", ".bash")),
             Lenguaje("PowerShell", "ps", (".ps1", ".psm1", ".psd1")), Lenguaje("Terraform", "tf", (".tf",)))
Repo = namedtuple("Repo", "nombre ruta versionados")
PARTE_REAL = 0.1
TOPE_DE_VECINOS = 4
DOCKERFILE = "Dockerfile"
SOLO_SE_NOMBRAN = frozenset((".yml", ".yaml", DOCKERFILE))
NO_SON_CODIGO = frozenset(config_loader.EXTENSIONES_DE_DOCS + config_loader.ESPERADOS_SIN_CAPA) - SOLO_SE_NOMBRAN
CREAR, YA_EXISTE = "crear", "ya_existe"
CREADO, YA_EXISTIA = "creado", "ya_existia"
LO_DERIVA_EL_DOCTOR = "lo_deriva_el_doctor"
LO_DERIVADO = "{verbo} {ruta}: {fuente} ya {existe}, así que lo deriva de ahí el doctor ({comando})"
COMANDO_DEL_DOCTOR = "doctor --arreglar"
ARREGLO_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
CLAVES_BASE = ("spec_version", "raiz")
BANDERAS = ("--ensayo", "--commitear", "--proponer", "--confirmar-repo", "--registrar", "--aplicar")
LINEAS_DE_GITIGNORE = (config_loader.NOMBRE_LOCAL, convencion.ESTADO + "/")
LINEAS_SOLO_AL_CREAR_GITIGNORE = (convencion.CARPETA_ATL,)
CARACTERES_INVALIDOS = frozenset('<>:"|?*')
SUFIJOS_DE_PUERTO = "123456789¹²³"
RESERVADOS = frozenset(
    {"con", "prn", "aux", "nul", "conin$", "conout$"}
    | {"com" + n for n in SUFIJOS_DE_PUERTO}
    | {"lpt" + n for n in SUFIJOS_DE_PUERTO}
)
INTENTOS_DE_TEMPORAL = 5
PLAZO_DE_GIT = 60
PLAZO_DEL_COMMIT = 600
SEPARADORES = re.compile(r"[\\/]+")

GIT_INIT, GIT_HOOKS, GIT_COMMIT = "init", "hooks_path", "commit"
MENSAJE_DEL_COMMIT = "chore: crea la instancia con odd-ws"
HOOK_DE_LA_INSTANCIA = ".githooks/pre-commit"
POR_EL_DOCTOR = "/odd-ws:doctor da la línea que llama al pre-commit de odd-ws desde tus hooks"
YA_LO_LLAMAN = "no se tocó: tus hooks ya llaman al pre-commit de odd-ws"
CON_EL_HOOK = " (el pre-commit, marcado como ejecutable)"
SETTINGS = ".claude/settings.json"
WORKSPACES = "*.code-workspace"
RUTA_DE_LA_MAQUINA = re.compile(r"[A-Za-z]:|[\\/]")
CON_LOS_PREVIOS = ("; entraron también los que ya existían: {}", "; entrarían también los que ya existían: {}")
SIN_LOS_PREVIOS = ("no entró al commit {}: {}", "no entraría al commit {}: {}")
SETTINGS_IGUAL = ", igual al que escribe el bootstrap"
SETTINGS_DISTINTO = "ya existía con otro contenido que el que escribe el bootstrap; si es tuyo, commitéalo tú"
CON_RUTA_ABSOLUTA = ("lista carpetas con ruta absoluta, que solo valen en esta máquina; queda sin trackear",
                     "lista carpetas con ruta absoluta, que solo valen en esta máquina; quedaría sin trackear")
WORKSPACE_ILEGIBLE = "no se pudo leer sus carpetas ({}), así que no se sabe si usan rutas relativas; si las usa, commitéalo tú"
EN_WINDOWS = os.name == "nt"
RAIZ_DEL_PLUGIN = Path(__file__).resolve().parents[1]
GH = ("gh",)
PLAZO_DE_GH = 10
CLAUDE = "claude"
PLAZO_DE_CLAUDE = 45
PLAZO_DEL_DOCTOR = 20
REMOTO_PRINCIPAL = "origin"
COMMITS_DEL_AUTOR = 50
NOREPLY_DE_GITHUB = re.compile(r"(?:\d+\+)?([^@]+)@users\.noreply\.github\.com", re.IGNORECASE)
NOMBRES_DE_REGLAS = frozenset({"claude.md", "agents.md"})
CARPETAS_DE_REGLAS = (".claude/agents/", ".claude/skills/", ".claude/commands/")
CARPETAS_DE_GOTCHAS = frozenset({"gotchas", "pitfalls", "lecciones"})
TOPE_DE_REGLAS_ESCRITAS = 10
REGISTRADO = ("registrado {repo} en {registro}: desde {ruta}, los hooks encuentran esta instancia",
              "registraría {repo} en {registro}: desde {ruta}, los hooks encontrarían esta instancia")
ANTES_APUNTABA = "; antes apuntaba a {otra}"
PREFIJO_SIN_REGISTRAR = "no se registró "
SIN_REGISTRAR = (PREFIJO_SIN_REGISTRAR + "{repo}: {motivo}", "no se registraría {repo}: {motivo}")
CON_OTRA_INSTANCIA = "desde {ruta}, los hooks ya encuentran otra instancia al subir, {otra}"
FALTA_IGNORAR = "falta en " + convencion.GITIGNORE + ": "
SOBRANTE = "no se pudo borrar {}: bórralo a mano (es una copia de {})"
YA_ES_INSTANCIA = "la raíz {} ya es una instancia: para completarla, sigue references/completar.md de la skill"
NO_ES_CONTROLES = "--proponer --spec arma el perfil controles: con otro, corre --spec y --ensayo, como dice references/completo.md de la skill"
NO_ES_INSTANCIA = "la raíz {} no es una instancia: no tiene " + config_loader.NOMBRE
NADA_QUE_REGISTRAR = ("registro: ningún repo de la instancia necesita entrada; los hooks la encuentran al subir desde ellos, o no son "
                      "repos de git")

Accion = namedtuple("Accion", "ruta contenido modo permisos fuente arreglo", defaults=(None, None, None))
AccionDeGit = namedtuple("AccionDeGit", "tipo valor")
AccionDerivada = namedtuple("AccionDerivada", "ruta contenido fuente arreglo", defaults=(None,))
PasoDeGit = namedtuple("PasoDeGit", "tipo valor modo motivo")
Resultado = namedtuple("Resultado", "ruta estado")
Generador = namedtuple("Generador", "nombre funcion claves validar")
DE_LA_CASA = re.compile(r"~(?:[/\\]|\Z)")
Opciones = namedtuple("Opciones", "spec raiz ensayo commitear proponer confirmar_repo registrar repos", defaults=(False, None))

GENERADORES = []
AGENTS = "AGENTS.md"
INDICES_DE_CLAUDE = (convencion.INDICE, ".claude/" + convencion.INDICE)


class Plan(list):
    raiz_real = None
    acciones_git = ()
    pasos_git = ()
    registro = ()


class Resultados(list):
    def __init__(self, *argumentos):
        super().__init__(*argumentos)
        self.sobrantes = []
        self.git = []
        self.registro = []
        self.sin_aceptar = None


class SpecInvalida(Exception):
    pass


class ErrorDePlan(Exception):
    pass


class ErrorDeAplicacion(Exception):
    def __init__(self, mensaje, resultados):
        super().__init__(mensaje)
        self.resultados = resultados


def registrar_generador(nombre, funcion, claves=(), validar=None):
    if any(g.nombre == nombre for g in GENERADORES):
        raise ValueError(f"el generador {nombre!r} ya está registrado")
    for clave in claves:
        if clave in claves_conocidas():
            raise ValueError(f"la clave {clave!r} de la spec ya la registra otro generador")
    GENERADORES.append(Generador(nombre, funcion, tuple(claves), validar))


def claves_conocidas():
    conocidas = list(CLAVES_BASE)
    for generador in GENERADORES:
        conocidas.extend(generador.claves)
    return tuple(conocidas)


def serializar(objeto):
    try:
        return (json.dumps(objeto, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    except ValueError as error:
        raise SpecInvalida(f"la spec trae un valor que no se puede escribir como JSON válido en UTF-8: {error}")


def leer_spec(ruta):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError) as error:
        raise SpecInvalida(f"no se puede leer la spec {ruta} como JSON: {error}")


def _cargar_en_temporal(contenidos, prefijo):
    with tempfile.TemporaryDirectory(prefix="bootstrap-") as carpeta:
        copia = Path(carpeta)
        for nombre, datos in contenidos.items():
            (copia / nombre).write_bytes(datos)
        try:
            config_loader.cargar(copia)
            config_loader.conocimiento(copia)
            config_loader.hosts(copia)
            config_loader.prefijo_de_tickets(copia)
            config_loader.pide_aprobar_commits(copia)
            config_loader.repos_propios(copia)
            config_loader.hooks_apagados(copia)
            config_loader.perfil(copia)
            config_loader.sin_capa(copia)
            config_loader.plantillas(copia)
            config_loader.porque_al_editar(copia)
            config_loader.archivos_locales(copia)
        except config_loader.ConfigRota as error:
            raise SpecInvalida(f"{prefijo}: {error}")


def _validar_config(spec, raiz):
    contenidos = {
        config_loader.NOMBRE: serializar(spec["config"]),
        config_loader.NOMBRE_LOCAL: serializar(spec.get("local", {})),
    }
    _cargar_en_temporal(contenidos, "la config no es válida")
    if raiz is None:
        return
    previos = {}
    for nombre in contenidos:
        destino = Path(raiz) / nombre
        if os.path.lexists(destino):
            try:
                previos[nombre] = destino.read_bytes()
            except OSError as error:
                raise SpecInvalida(f"la config no es válida: {nombre} ya existe en la instancia y no se puede leer: {error.strerror or error}")
    if previos:
        _cargar_en_temporal({**contenidos, **previos}, "la config no es válida (combinada con lo que ya existe en la instancia)")


def _validar_local(local):
    repos = local.get("repos")
    if repos is None:
        return
    if not isinstance(repos, dict):
        raise SpecInvalida("local.repos debe ser un objeto con un repo por clave")
    for clave, valores in repos.items():
        if not isinstance(valores, dict):
            raise SpecInvalida(f"local.repos.{clave} debe ser un objeto con path")
        if "path" not in valores:
            continue
        ruta = valores["path"]
        if not isinstance(ruta, str):
            raise SpecInvalida(f"local.repos.{clave}.path debe ser un texto con una ruta absoluta, no {ruta!r}")
        if not os.path.isabs(ruta):
            raise SpecInvalida(f"local.repos.{clave}.path debe ser una ruta absoluta, no {ruta!r}")


def _canonico(valor):
    return json.dumps(valor, sort_keys=True, ensure_ascii=False)


def _objeto_existente(ruta):
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return None
    return datos if isinstance(datos, dict) else None


def _sin_plantillas(config):
    return {clave: valor for clave, valor in config.items() if clave != config_loader.CLAVE_PLANTILLAS}


def _coincidir_con_lo_existente(spec, raiz):
    if raiz is None:
        return
    config = _objeto_existente(Path(raiz) / config_loader.NOMBRE)
    if config is not None and _canonico(_sin_plantillas(config)) != _canonico(_sin_plantillas(spec["config"])):
        raise SpecInvalida(
            f"la config de la spec no es la de {raiz}/{config_loader.NOMBRE}, que ya existe: el bootstrap no la reescribe, "
            "así que la spec tiene que traerla tal cual (o cámbiala a mano antes)")
    local = _objeto_existente(Path(raiz) / config_loader.NOMBRE_LOCAL)
    if local is not None and _canonico({k: v for k, v in local.items() if k != "plugin_root"}) != _canonico(spec.get("local", {})):
        raise SpecInvalida(
            f"el local de la spec no es el de {raiz}/{config_loader.NOMBRE_LOCAL} (sin plugin_root), que ya existe: "
            "el bootstrap no lo reescribe, así que la spec tiene que traerlo tal cual")


def _validar_plantillas(config, raiz):
    if config_loader.CLAVE_PLANTILLAS not in config or (raiz is not None and os.path.lexists(Path(raiz) / config_loader.NOMBRE)):
        return
    version, _ = plantillas_instancia.version_del_plugin(RAIZ_DEL_PLUGIN)
    valor = config[config_loader.CLAVE_PLANTILLAS]
    if valor != version:
        raise SpecInvalida(f"config.{config_loader.CLAVE_PLANTILLAS} {valor!r} no va en la spec: al crear la instancia, el bootstrap anota "
                           f"la versión del plugin ({version})")


def validar_spec(spec, raiz=None):
    if not isinstance(spec, dict):
        raise SpecInvalida("la spec debe ser un objeto JSON")
    version = spec.get("spec_version")
    if type(version) is not int or version != VERSION_DE_SPEC:
        raise SpecInvalida(f"spec_version {version!r} no es la que entiende este script ({VERSION_DE_SPEC})")
    conocidas = claves_conocidas()
    desconocidas = sorted(set(spec) - set(conocidas))
    if desconocidas:
        raise SpecInvalida(f"{desconocidas[0]} no es una clave conocida de la spec ({', '.join(conocidas)})")
    if not isinstance(spec.get("config"), dict):
        raise SpecInvalida(f"config debe ser un objeto: el contenido de {config_loader.NOMBRE}")
    local = spec.get("local", {})
    if not isinstance(local, dict):
        raise SpecInvalida(f"local debe ser un objeto: el contenido de {config_loader.NOMBRE_LOCAL} sin plugin_root")
    if "plugin_root" in local:
        raise SpecInvalida("local.plugin_root no va en la spec: lo anota el doctor")
    _validar_local(local)
    _coincidir_con_lo_existente(spec, raiz)
    for generador in GENERADORES:
        if generador.validar is not None:
            generador.validar(spec)
    _validar_config(spec, raiz)
    _validar_plantillas(spec["config"], raiz)


def _config_con_plantillas(config):
    version, _ = plantillas_instancia.version_del_plugin(RAIZ_DEL_PLUGIN)
    if version is None:
        return config
    return {**config, config_loader.CLAVE_PLANTILLAS: version}


def _generar_config(spec):
    return [
        (config_loader.NOMBRE, serializar(_config_con_plantillas(spec["config"]))),
        (config_loader.NOMBRE_LOCAL, serializar({**spec.get("local", {}), "plugin_root": str(RAIZ_DEL_PLUGIN)})),
        (convencion.GITIGNORE, "".join(linea + "\n" for linea in LINEAS_DE_GITIGNORE + LINEAS_SOLO_AL_CREAR_GITIGNORE)),
    ]


def _ruta_relativa(ruta):
    if not isinstance(ruta, str) or "\\" in ruta:
        raise ErrorDePlan(f"la ruta {ruta!r} debe ser un texto relativo a la raíz, con /")
    for segmento in ruta.split("/"):
        if segmento in ("", ".", "..") or segmento != segmento.rstrip(" ."):
            raise ErrorDePlan(f"la ruta {ruta!r} debe ser relativa a la raíz, sin '.', '..', segmentos vacíos ni segmentos que terminen en punto o espacio")
        if any(c in CARACTERES_INVALIDOS or ord(c) < 32 for c in segmento):
            raise ErrorDePlan(f"la ruta {ruta!r} trae caracteres que Windows no admite en un nombre (<>:\"|?* o de control)")
        if segmento.split(".", 1)[0].rstrip(" ").casefold() in RESERVADOS:
            raise ErrorDePlan(f"la ruta {ruta!r} usa un nombre reservado de Windows ({segmento})")
    return ruta


def _permisos(valor, ruta):
    if valor is None:
        return None
    if type(valor) is not int or not 0 <= valor <= 0o777:
        raise ErrorDePlan(f"los permisos de {ruta} deben ser un entero entre 0 y 0o777, no {valor!r}")
    if not valor & 0o200:
        raise ErrorDePlan(f"los permisos de {ruta} deben incluir la escritura del dueño (0o200), no {oct(valor)}")
    return valor


def _paso_de_git(valor, generador):
    if valor.tipo not in (GIT_INIT, GIT_HOOKS):
        raise ErrorDePlan(f"el generador {generador} pidió una acción de git desconocida: {valor.tipo!r}")
    if valor.tipo == GIT_INIT and valor.valor is not None:
        raise ErrorDePlan("la acción git init no lleva valor")
    if valor.tipo == GIT_HOOKS:
        _ruta_relativa(valor.valor)
        if valor.valor.startswith("-"):
            raise ErrorDePlan(f"el valor de core.hooksPath {valor.valor!r} no puede empezar con -")
    return valor


def _accion(valor, generador):
    if not isinstance(valor, (tuple, list)) or len(valor) not in (2, 3):
        raise ErrorDePlan(f"el generador {generador} devolvió una acción que no es (ruta, contenido[, permisos]): {valor!r}")
    ruta, contenido, *resto = valor
    ruta = _ruta_relativa(ruta)
    permisos = _permisos(resto[0] if resto else None, ruta)
    if isinstance(contenido, str):
        try:
            contenido = contenido.encode("utf-8")
        except UnicodeEncodeError as error:
            raise ErrorDePlan(f"el contenido de {ruta} no se puede escribir en UTF-8: {error}")
    if not isinstance(contenido, bytes):
        raise ErrorDePlan(f"el contenido de {ruta} debe ser un texto o bytes")
    return ruta, contenido, permisos


def _dentro(ruta, carpeta):
    ruta, carpeta = os.path.normcase(ruta), os.path.normcase(carpeta)
    try:
        return os.path.commonpath([ruta, carpeta]) == carpeta
    except ValueError:
        return False


def _revisar_destino(raiz, ruta, real=None):
    real = real or os.path.realpath(raiz)
    actual = raiz
    previas = []
    for segmento in ruta.split("/")[:-1]:
        actual = actual / segmento
        previas.append(segmento)
        if not os.path.lexists(actual):
            return
        nombre = "/".join(previas)
        if not os.path.isdir(actual):
            raise ErrorDePlan(f"{nombre} existe y no es una carpeta: no se puede crear {ruta}")
        if not _dentro(os.path.realpath(actual), real):
            raise ErrorDePlan(f"{nombre} sale de la raíz de la instancia: no se puede crear {ruta}")


def _revisar_choques(rutas):
    for clave, (ruta, generador) in rutas.items():
        partes = clave.split("/")
        for largo in range(1, len(partes)):
            padre = "/".join(partes[:largo])
            if padre in rutas:
                raise ErrorDePlan(f"{rutas[padre][0]} es un archivo y {ruta} lo usa como carpeta (generadores {rutas[padre][1]} y {generador})")


def _revisar_raiz(raiz):
    raiz = Path(raiz)
    if os.path.lexists(raiz) and not os.path.isdir(raiz):
        raise ErrorDePlan(f"la raíz {raiz} existe y no es una carpeta")
    return raiz


def _arreglo(valor, ruta):
    if valor is None:
        return None
    if not isinstance(valor, str) or not ARREGLO_RE.fullmatch(valor):
        raise ErrorDePlan(f"el arreglo de {ruta} debe ser el id de un ítem del doctor, no {valor!r}")
    return valor


def _sumar_accion(raiz, valor, generador, vistas, acciones, fuente=None, arreglo=None):
    ruta, contenido, permisos = _accion(valor, generador)
    clave = ruta.casefold()
    if clave in vistas:
        raise ErrorDePlan(f"la ruta {ruta} está repetida (generadores {vistas[clave][1]} y {generador})")
    vistas[clave] = (ruta, generador)
    _revisar_destino(raiz, ruta)
    acciones.append((ruta, contenido, permisos, fuente, _arreglo(arreglo, ruta)))


def _modo(raiz, ruta, fuente):
    if os.path.lexists(raiz / ruta):
        return YA_EXISTE
    if fuente is not None and os.path.lexists(raiz / fuente):
        return LO_DERIVA_EL_DOCTOR
    return CREAR


def _armar_plan(raiz, acciones, vistas):
    _revisar_choques(vistas)
    plan = Plan(Accion(ruta, contenido, _modo(raiz, ruta, fuente), permisos, fuente, arreglo)
                for ruta, contenido, permisos, fuente, arreglo in acciones)
    plan.raiz_real = os.path.realpath(raiz)
    return plan


def _sin_apagar_el_agents(raiz, valor):
    if valor[0] != convencion.INDICE or not (Path(raiz) / AGENTS).is_file():
        return valor
    return (valor[0], f"{valor[1]}\n@{AGENTS}\n", *valor[2:])


def planificar(spec, raiz):
    raiz = _revisar_raiz(raiz)
    vistas = {}
    acciones = []
    acciones_git = []
    for generador in GENERADORES:
        for valor in generador.funcion(spec):
            if isinstance(valor, AccionDeGit):
                if any(a.tipo == valor.tipo for a in acciones_git):
                    raise ErrorDePlan(f"la acción de git {valor.tipo} está repetida")
                acciones_git.append(_paso_de_git(valor, generador.nombre))
                continue
            if isinstance(valor, AccionDerivada):
                fuente = _ruta_relativa(valor.fuente)
                _sumar_accion(raiz, (valor.ruta, valor.contenido), generador.nombre, vistas, acciones, fuente, valor.arreglo)
                continue
            _sumar_accion(raiz, _sin_apagar_el_agents(raiz, valor), generador.nombre, vistas, acciones)
    plan = _armar_plan(raiz, acciones, vistas)
    plan.acciones_git = acciones_git
    plan.pasos_git = _planificar_git(raiz, acciones_git)
    return plan


def planificar_archivos(raiz, archivos, generador="archivos"):
    raiz = _revisar_raiz(raiz)
    vistas = {}
    acciones = []
    for valor in archivos:
        _sumar_accion(raiz, valor, generador, vistas, acciones)
    return _armar_plan(raiz, acciones, vistas)


EstadoGit = namedtuple("EstadoGit", "disponible toplevel ilegible detalle")


def _git(argumentos, plazo=None, entrada=None):
    plazo = PLAZO_DE_GIT if plazo is None else plazo
    flujo = {"stdin": subprocess.DEVNULL} if entrada is None else {"input": entrada}
    try:
        resultado = subprocess.run(["git", *argumentos], capture_output=True, env=entorno_git(), timeout=plazo, **flujo)
    except (FileNotFoundError, PermissionError):
        return None
    except subprocess.TimeoutExpired:
        return 124, "", f"git no respondió en {plazo} segundos"
    return resultado.returncode, resultado.stdout.decode("utf-8", "replace").strip(), resultado.stderr.decode("utf-8", "replace").strip()


def _carpeta_existente(raiz):
    actual = Path(os.path.abspath(raiz))
    while not os.path.isdir(actual) and actual.parent != actual:
        actual = actual.parent
    return actual


def _hay_git_arriba(carpeta):
    return any(os.path.lexists(p / ".git") for p in (carpeta, *carpeta.parents))


def _consultar_repo(raiz):
    carpeta = _carpeta_existente(raiz)
    respuesta = _git(["-C", str(carpeta), "rev-parse", "--show-toplevel"])
    if respuesta is None:
        return EstadoGit(False, None, False, "")
    codigo, salida, error = respuesta
    if codigo == 0 and salida:
        return EstadoGit(True, Path(salida), False, "")
    if _hay_git_arriba(carpeta):
        return EstadoGit(True, None, True, error or salida)
    return EstadoGit(True, None, False, "")


def _es_la_raiz(toplevel, raiz):
    return config_loader.canonica(toplevel) == config_loader.canonica(raiz)


def es_repo_de_codigo(raiz):
    raiz = Path(raiz)
    if not os.path.isdir(raiz) or os.path.lexists(raiz / config_loader.NOMBRE):
        return False
    estado = _consultar_repo(raiz)
    if estado.toplevel is None or not _es_la_raiz(estado.toplevel, raiz):
        return False
    respuesta = _git(["-C", str(raiz), "ls-tree", "--name-only", "HEAD"])
    return respuesta is not None and respuesta[0] == 0 and respuesta[1] != ""


def _decidir_init(raiz, estado):
    if not estado.disponible:
        return PasoDeGit(GIT_INIT, None, "no_disponible", "git init: no se hizo; git no está instalado")
    if estado.ilegible:
        detalle = f" ({estado.detalle})" if estado.detalle else ""
        return PasoDeGit(GIT_INIT, None, "omitir", f"git init: no se hizo; hay un repo git arriba de la raíz que git no pudo leer{detalle}")
    if estado.toplevel is None:
        return PasoDeGit(GIT_INIT, None, "hacer", "git init: se haría (la raíz no está en ningún repo)")
    if _es_la_raiz(estado.toplevel, raiz):
        return PasoDeGit(GIT_INIT, None, "omitir", "git init: no hace falta, la raíz ya es un repo git")
    return PasoDeGit(GIT_INIT, None, "omitir", f"git init: no se hizo; la raíz está dentro del repo {estado.toplevel}")


def _valor_de_hooks(raiz):
    respuesta = _git(["-C", str(raiz), "config", "--local", "--includes", "--get", "core.hooksPath"])
    if respuesta is None:
        return "error", "git no está instalado"
    codigo, salida, error = respuesta
    if codigo == 0:
        return "valor", salida
    if codigo == 1:
        return "sin_valor", ""
    return "error", error or salida


def _decision_de_hooks(raiz):
    respuesta = _git(["-C", str(raiz), *COMANDO_RUTAS_DE_HOOKS])
    return decidir_hooks(raiz, respuesta[1] if respuesta is not None and respuesta[0] == 0 else "")


def _decidir_hooks(raiz, valor, estado, init_pendiente):
    from doctor import AJENO, desde_donde_corre, pre_commit_ajeno

    ajeno = f"; {AJENO}, y {POR_EL_DOCTOR}" if pre_commit_ajeno(raiz) else ""

    def omitir(motivo, modo="omitir"):
        return PasoDeGit(GIT_HOOKS, valor, modo, f"core.hooksPath: no se tocó; {motivo}")

    if not estado.disponible:
        return omitir("git no está instalado", "no_disponible")
    if init_pendiente:
        return PasoDeGit(GIT_HOOKS, valor, "hacer", f"core.hooksPath = {valor}: se configuraría (--local){ajeno}")
    if estado.ilegible:
        return omitir("hay un repo git arriba de la raíz que git no pudo leer")
    if estado.toplevel is None:
        return omitir("la raíz no está en un repo git")
    if not _es_la_raiz(estado.toplevel, raiz):
        return omitir(f"la raíz está dentro del repo {estado.toplevel}, que no es la instancia")
    lectura, actual = _valor_de_hooks(raiz)
    if lectura == "error":
        return omitir(f"no se pudo leer su valor ({actual})")
    if lectura == "valor" and actual == valor:
        return PasoDeGit(GIT_HOOKS, valor, "omitir", f"core.hooksPath = {valor}: ya estaba{ajeno}")
    decision = _decision_de_hooks(raiz)
    corre = decision.carpeta is not None and desde_donde_corre(raiz, Path(decision.carpeta) / "pre-commit") is not None
    if lectura == "valor":
        motivo = YA_LO_LLAMAN if corre else f"no se tocó; es de otros hooks, y {POR_EL_DOCTOR}"
        return PasoDeGit(GIT_HOOKS, valor, "omitir", f"core.hooksPath = {actual or '(vacío)'}: {motivo}")
    if corre:
        return PasoDeGit(GIT_HOOKS, valor, "omitir", f"core.hooksPath: {YA_LO_LLAMAN}")
    if not decision.puede:
        return omitir(f"{decision.motivo}; {POR_EL_DOCTOR}")
    return PasoDeGit(GIT_HOOKS, valor, "hacer", f"core.hooksPath = {valor}: se configuraría (--local){ajeno}")


def _decidir(accion, raiz, estado, init_pendiente):
    if accion.tipo == GIT_INIT:
        return _decidir_init(raiz, estado)
    return _decidir_hooks(raiz, accion.valor, estado, init_pendiente)


def _planificar_git(raiz, acciones):
    if not acciones:
        return []
    estado = _consultar_repo(raiz)
    pasos = []
    init_pendiente = False
    for accion in acciones:
        paso = _decidir(accion, raiz, estado, init_pendiente)
        init_pendiente = init_pendiente or (accion.tipo == GIT_INIT and paso.modo == "hacer")
        pasos.append(paso)
    return pasos


def _ejecutar_paso(paso, raiz):
    if paso.tipo == GIT_INIT:
        etiqueta, argumentos, exito = "git init", ["-C", str(raiz), "init", "-q"], "git init: repo creado"
    else:
        etiqueta = f"core.hooksPath = {paso.valor}"
        argumentos = ["-C", str(raiz), "config", "--local", "core.hooksPath", paso.valor]
        exito = f"core.hooksPath = {paso.valor}: configurado (--local)"
    respuesta = _git(argumentos)
    if respuesta is None:
        return f"{etiqueta}: no se hizo; git no está instalado"
    codigo, salida, error = respuesta
    if codigo != 0:
        return f"{etiqueta}: falló: {error or salida or 'código ' + str(codigo)}"
    return exito


def _aplicar_git(plan, raiz, referencia, resultados):
    for accion in getattr(plan, "acciones_git", ()):
        if os.path.normcase(os.path.realpath(raiz)) != os.path.normcase(referencia):
            raise ErrorDeAplicacion(f"la raíz {raiz} apunta a otro lado que cuando se armó el plan", resultados)
        paso = _decidir(accion, raiz, _consultar_repo(raiz), False)
        resultados.git.append(_ejecutar_paso(paso, raiz) if paso.modo == "hacer" else paso.motivo)


def _sin_commit(motivo):
    return f"commit: no se hizo; {motivo}"


def _decidir_commit(spec, plan, raiz):
    if config_loader.aprobacion_de_commits(spec.get("config") or {}):
        return "omitir", _sin_commit("la config pide aprobar cada commit (ask_before_commit): commitea el usuario, y al commitear "
                                     f"marca el hook como ejecutable (git add --chmod=+x {HOOK_DE_LA_INSTANCIA})")
    estado = _consultar_repo(raiz)
    if not estado.disponible:
        return "omitir", _sin_commit("git no está instalado")
    if estado.ilegible:
        return "omitir", _sin_commit("hay un repo git arriba de la raíz que git no pudo leer")
    if estado.toplevel is None:
        if any(paso.tipo == GIT_INIT and paso.modo == "hacer" for paso in getattr(plan, "pasos_git", ())):
            return "hacer", None
        return "omitir", _sin_commit("la raíz no está en un repo git")
    if not _es_la_raiz(estado.toplevel, raiz):
        return "omitir", _sin_commit(f"la raíz está dentro del repo {estado.toplevel}, que no es la instancia")
    respuesta = _git(["-C", str(raiz), "diff", "--cached", "--quiet"])
    if respuesta is None:
        return "omitir", _sin_commit("git no está instalado")
    if respuesta[0] == 1 and not _quedo_a_medias(plan, raiz):
        return "omitir", _sin_commit("hay cambios stageados que no son del bootstrap, y no se mezclan: commitea tú los archivos nuevos, "
                                     f"con el hook ejecutable (git add --chmod=+x {HOOK_DE_LA_INSTANCIA})")
    if respuesta[0] not in (0, 1):
        return "omitir", _sin_commit(f"no se pudo leer el índice ({respuesta[2] or respuesta[1]})")
    return "hacer", None


def _sin_ningun_commit(raiz):
    respuesta = _git(["-C", str(raiz), "rev-parse", "--verify", "--quiet", "HEAD"])
    return respuesta is not None and respuesta[0] == 1


def _iguales_al_plan(plan, raiz):
    return [a.ruta for a in plan if a.modo == YA_EXISTE and (raiz / a.ruta).is_file() and (raiz / a.ruta).read_bytes() == a.contenido]


def _quedo_a_medias(plan, raiz):
    stageados, cambiados = (_git(["-C", str(raiz), "diff", "--no-ext-diff", "--name-only", "-z", *cual]) for cual in (["--cached"], []))
    if not _sin_ningun_commit(raiz) or any(respuesta is None or respuesta[0] != 0 for respuesta in (stageados, cambiados)):
        return False
    previos, _ = _previos_del_commit(plan, raiz, {a.ruta for a in plan if a.modo == YA_EXISTE}, False)
    suyos = {*_iguales_al_plan(plan, raiz), *previos} - set(cambiados[1].split("\0"))
    return set(filter(None, stageados[1].split("\0"))) <= suyos


def _ignorados(raiz, rutas):
    entrada = "".join(ruta + "\0" for ruta in rutas).encode("utf-8")
    respuesta = _git(["-C", str(raiz), "check-ignore", "-z", "--stdin"], entrada=entrada)
    return set(filter(None, respuesta[1].split("\0"))) if respuesta is not None and respuesta[0] == 0 else set()


def _la_linea_que_ignora_las_reglas(raiz):
    respuesta = _git(["-C", str(raiz), "check-ignore", "-v", "--", convencion.MATRIZ])
    hallada = re.match(r"(.+?):\d+:([^!].*)\t", respuesta[1]) if respuesta is not None and respuesta[0] == 0 else None
    return (hallada.group(2), hallada.group(1)) if hallada else None


def _sin_trackear_ni_ignorar(raiz, rutas):
    if not rutas:
        return []
    respuesta = _git(["-C", str(raiz), "--literal-pathspecs", "ls-files", "-z", "--", *rutas])
    if respuesta is None or respuesta[0] != 0:
        return []
    trackeadas = set(filter(None, respuesta[1].split("\0")))
    libres = [ruta for ruta in rutas if ruta not in trackeadas]
    ignorados = _ignorados(raiz, libres) if libres else set()
    return [ruta for ruta in libres if ruta not in ignorados]


def _de_la_maquina(carpeta):
    ruta = carpeta.get("path")
    return "uri" in carpeta or (isinstance(ruta, str) and RUTA_DE_LA_MAQUINA.match(ruta) is not None)


def _settings_igual(contenido, raiz):
    try:
        esperado = json.loads(contenido.decode("utf-8"))
    except ValueError:
        return False
    actual = _objeto_existente(Path(raiz) / SETTINGS)
    return actual is not None and _canonico(actual) == _canonico(esperado)


def _por_que_queda_afuera(plan, raiz, ruta, ensayo):
    if ruta == SETTINGS:
        return None if _settings_igual(next(a.contenido for a in plan if a.ruta == SETTINGS), raiz) else SETTINGS_DISTINTO
    try:
        carpetas = _carpetas(Path(raiz) / ruta)
    except (OSError, ValueError) as error:
        return WORKSPACE_ILEGIBLE.format(error)
    return CON_RUTA_ABSOLUTA[ensayo] if any(_de_la_maquina(c) for c in carpetas) else None


def _previos_del_commit(plan, raiz, existentes, con_git, ensayo=False):
    planeadas = {a.ruta for a in plan}
    candidatos = [SETTINGS] if SETTINGS in existentes and SETTINGS in planeadas else []
    candidatos += [archivo.name for archivo in _workspaces(raiz) if archivo.name not in planeadas and archivo.is_file()]
    if con_git:
        candidatos = _sin_trackear_ni_ignorar(raiz, candidatos)
    entran, quedan = [], []
    for ruta in candidatos:
        motivo = _por_que_queda_afuera(plan, raiz, ruta, ensayo)
        if motivo is None:
            entran.append(ruta)
        else:
            quedan.append(SIN_LOS_PREVIOS[ensayo].format(ruta, motivo))
    return entran, quedan


def _con_los_previos(previos, ensayo):
    return CON_LOS_PREVIOS[ensayo].format(", ".join(previos)) if previos else ""


def pasos_de_commit(spec, plan, raiz):
    modo, motivo = _decidir_commit(spec, plan, raiz)
    if modo != "hacer":
        return [PasoDeGit(GIT_COMMIT, None, modo, motivo)]
    con_hook = any(a.ruta == HOOK_DE_LA_INSTANCIA and a.modo == CREAR for a in plan)
    existentes = {a.ruta for a in plan if a.modo == YA_EXISTE}
    previos, quedan = _previos_del_commit(plan, raiz, existentes, _consultar_repo(raiz).toplevel is not None, ensayo=True)
    motivo = "commit: se haría con los archivos nuevos" + (CON_EL_HOOK if con_hook else "") + _con_los_previos(previos, True)
    return [PasoDeGit(GIT_COMMIT, None, modo, motivo), *(PasoDeGit(GIT_COMMIT, None, "omitir", linea) for linea in quedan)]


def commitear(spec, plan, resultados, raiz):
    modo, motivo = _decidir_commit(spec, plan, raiz)
    if modo != "hacer":
        return [motivo], False
    nuevos = [r.ruta for r in resultados if r.estado == CREADO]
    if not nuevos:
        return ["commit: no hace falta; no se creó ningún archivo"], False
    literal = ["-C", str(raiz), "--literal-pathspecs"]
    ignorados = _ignorados(raiz, nuevos)
    rutas = [ruta for ruta in nuevos if ruta not in ignorados]
    if not rutas:
        return ["commit: no hace falta; lo que se creó lo ignora git"], False
    rutas = [ruta for ruta in rutas if ruta != config_loader.NOMBRE_LOCAL]
    if not rutas:
        return [f"commit: no hace falta; lo que se creó lo ignora git o es {config_loader.NOMBRE_LOCAL}, que nunca entra a un commit"], False
    previos, quedan = _previos_del_commit(plan, raiz, {r.ruta for r in resultados if r.estado == YA_EXISTIA}, True)
    con_hook = HOOK_DE_LA_INSTANCIA in rutas
    pasos = [["add", "--", *rutas, *previos]]
    if con_hook:
        pasos.append(["add", "--chmod=+x", "--", HOOK_DE_LA_INSTANCIA])
    pasos.append(["commit", "-q", "-m", MENSAJE_DEL_COMMIT])
    for argumentos in pasos:
        respuesta = _git([*literal, *argumentos], plazo=PLAZO_DEL_COMMIT)
        if respuesta is None:
            return [_sin_commit("git no está instalado"), *quedan], False
        codigo, salida, error = respuesta
        if codigo != 0:
            dijo = (error or salida or f"código {codigo}").splitlines()
            detalle = next((linea for linea in dijo if linea.startswith("fatal: ")), dijo[-1])
            pendiente = f", con el hook ejecutable (git add --chmod=+x {HOOK_DE_LA_INSTANCIA})" if con_hook else ""
            return [f"commit: falló ({detalle}); los archivos nuevos quedaron en el índice: commitéalos tú{pendiente}", *quedan], False
    respuesta = _git(["-C", str(raiz), "rev-parse", "--short", "HEAD"])
    corto = respuesta[1] if respuesta is not None and respuesta[0] == 0 else "?"
    total = len(rutas) + len(previos)
    return [f"commit: {corto} con {total} archivos" + (CON_EL_HOOK if con_hook else "") + _con_los_previos(previos, False), *quedan], True


def _nombre_corto(carpeta):
    return re.sub(r"[^a-z0-9]+", "-", carpeta.name.lower()).strip("-") or "repo"


def _por_uso(cuenta):
    return [extension for extension, _ in sorted(cuenta.items(), key=lambda par: (-par[1], par[0]))]


def _versionados(repo):
    respuesta = _git(["-C", str(repo), "ls-files", "-z"])
    if respuesta is None or respuesta[0] != 0:
        return []
    return list(filter(None, respuesta[1].split("\0")))


def _extensiones(versionados):
    cuenta = {}
    for nombre in versionados:
        extension = Path(nombre).suffix.lower() or (DOCKERFILE if Path(nombre).name == DOCKERFILE else SIN_EXTENSION)
        cuenta[extension] = cuenta.get(extension, 0) + 1
    return cuenta


def _reglas_escritas(versionados):
    halladas = set()
    for ruta in versionados:
        partes = ruta.split("/")
        nombre = partes[-1].casefold()
        if nombre in NOMBRES_DE_REGLAS or nombre.startswith("contributing"):
            halladas.add(ruta)
        halladas.update(carpeta for carpeta in CARPETAS_DE_REGLAS if ruta.startswith(carpeta))
        for numero, parte in enumerate(partes[:-1]):
            if parte.casefold() in CARPETAS_DE_GOTCHAS:
                halladas.add("/".join(partes[:numero + 1]) + "/")
    return sorted(halladas)[:TOPE_DE_REGLAS_ESCRITAS]


def _url_del_remoto(repo):
    respuesta = _git(["-C", str(repo), "remote"])
    if respuesta is None or respuesta[0] != 0:
        return None
    nombres = respuesta[1].split()
    nombre = REMOTO_PRINCIPAL if REMOTO_PRINCIPAL in nombres else (nombres[0] if len(nombres) == 1 else None)
    if nombre is None:
        return None
    respuesta = _git(["-C", str(repo), "remote", "get-url", nombre])
    return respuesta[1] if respuesta is not None and respuesta[0] == 0 and respuesta[1] else None


def dueno_del_remoto(url):
    dominio = vigilar_pr.dominio_de(url)
    if dominio is None:
        return None, None
    if "://" in url:
        try:
            camino = urlsplit(url).path
        except ValueError:
            return None, None
    else:
        camino = url[vigilar_pr.SCP.match(url).end():]
    segmentos = [segmento for segmento in camino.split("/") if segmento]
    return (dominio, segmentos[0]) if len(segmentos) >= 2 else (None, None)


def _usuario_de_gh(dominio):
    try:
        resultado = subprocess.run([*GH, "config", "get", "-h", dominio, "user"], capture_output=True, stdin=subprocess.DEVNULL,
                                   timeout=PLAZO_DE_GH, env=vigilar_pr._entorno_de_gh())
    except (OSError, subprocess.TimeoutExpired):
        return None
    usuario = resultado.stdout.decode("utf-8", "replace").strip()
    return usuario if resultado.returncode == 0 and usuario else None


def _identidades(nombre, correo):
    noreply = NOREPLY_DE_GITHUB.fullmatch(correo)
    return {valor.casefold() for valor in (nombre, correo.split("@", 1)[0], noreply and noreply.group(1)) if valor}


def _commits_del_dueno(repo, dueno):
    respuesta = _git(["-C", str(repo), "log", f"-{COMMITS_DEL_AUTOR}", "--format=%aN%x00%aE"])
    if respuesta is None or respuesta[0] != 0 or not respuesta[1]:
        return False
    autores = [linea.split("\0", 1) for linea in respuesta[1].splitlines()]
    return all(len(autor) == 2 and dueno.casefold() in _identidades(*autor) for autor in autores)


def _propiedad(repo, usuarios_de_gh):
    url = _url_del_remoto(repo)
    dominio, dueno = dueno_del_remoto(url) if url else (None, None)
    if dueno is None:
        return {"dueno_del_remoto": None, "own": None, "own_por": None}
    usuario = None
    if vigilar_pr.es_de_github(dominio, os.environ):
        if dominio not in usuarios_de_gh:
            usuarios_de_gh[dominio] = _usuario_de_gh(dominio)
        usuario = usuarios_de_gh[dominio]
    if usuario is not None and usuario.casefold() == dueno.casefold():
        own, por = True, "gh"
    elif _commits_del_dueno(repo, dueno):
        own, por = (True, "commits") if usuario is None else (None, None)
    elif usuario is not None:
        own, por = False, "gh"
    else:
        own, por = None, None
    return {"dueno_del_remoto": dueno, "own": own, "own_por": por}


def _mismo_lenguaje(cuentas):
    total = {}
    for cuenta in cuentas:
        for extension, n in cuenta.items():
            total[extension] = total.get(extension, 0) + n
    ordenadas = _por_uso(total)
    grupos = [[extension for extension in ordenadas if extension in lenguaje.extensiones] for lenguaje in LENGUAJES]
    return [grupo for grupo in grupos if len(grupo) > 1]


def _workspaces(raiz):
    return sorted(Path(raiz).glob(WORKSPACES))


def _carpetas(archivo):
    datos = json.loads(archivo.read_text(encoding="utf-8-sig"))
    carpetas = datos.get("folders") if isinstance(datos, dict) else None
    if not isinstance(carpetas, list):
        raise ValueError("no tiene una lista folders")
    return [c for c in carpetas if isinstance(c, dict)]


def _carpetas_del_workspace(archivo):
    return [c["path"] for c in _carpetas(archivo) if isinstance(c.get("path"), str) and c["path"]]


def _de_otra_maquina(raiz, ruta):
    servidor = os.path.splitdrive(ruta)[0]
    return len(servidor) > 2 and servidor.lower() != os.path.splitdrive(raiz)[0].lower()


def _de_los_workspaces(raiz):
    pedidas, avisos = [], []
    for archivo in _workspaces(raiz):
        try:
            for ruta in _carpetas_del_workspace(archivo):
                if _de_otra_maquina(raiz, raiz / ruta):
                    avisos.append(f"{archivo.name}: {ruta} está en otra máquina, y no la miro: si es tuya, pásala con --repo")
                else:
                    pedidas.append((f"{archivo.name}: {ruta}", raiz / ruta))
        except (OSError, ValueError) as error:
            avisos.append(f"{archivo.name}: no se pudo leer como JSON ({error}); VS Code admite comentarios, este script no")
    return pedidas, avisos


def _de_otra_instancia(repo, raiz):
    entorno = {clave: valor for clave, valor in os.environ.items() if clave != "CLAUDE_PROJECT_DIR"}
    busqueda = config_loader.buscar_instancia(entorno, str(repo), anotar=False)
    otra = busqueda.raiz or busqueda.sin_aceptar
    return otra is not None and config_loader.canonica(otra) != config_loader.canonica(raiz)


def _repos_en(carpeta, raiz):
    try:
        hijas = sorted(hija for hija in carpeta.iterdir() if os.path.lexists(hija / ".git") and hija != raiz)
    except OSError:
        return []
    return [hija for hija in hijas if _es_la_raiz(config_loader.raiz_principal(hija) or raiz, hija) and not _de_otra_instancia(hija, raiz)]


def _vecinos(raiz):
    vecinos = _repos_en(raiz, raiz) or _repos_en(raiz.parent, raiz)
    familia = re.sub(r"(?<=.)[-_. ][^-_. ]*$", "", raiz.name).casefold()
    iguales = [v for v in vecinos if v.name.casefold() == familia]
    return iguales or [v for v in vecinos if re.match(re.escape(familia) + r"[-_. ]", v.name.casefold())] or vecinos


def _sin_repetir(nombre, usados):
    libre = nombre if nombre not in usados else next(f"{nombre}-{n}" for n in range(2, len(usados) + 3) if f"{nombre}-{n}" not in usados)
    usados.add(libre)
    return libre


def _leer_repos(pedidas):
    avisos, repos, vistos, usados = [], [], set(), set()
    for pedida, carpeta in pedidas:
        carpeta = carpeta.resolve()
        clave = os.path.normcase(str(carpeta))
        if clave in vistos:
            continue
        vistos.add(clave)
        if not carpeta.is_dir():
            avisos.append(f"{pedida} no existe")
            continue
        estado = _consultar_repo(carpeta)
        if not estado.disponible:
            avisos.append(f"{pedida} no se pudo revisar; git no está instalado")
            continue
        if estado.toplevel is None or not _es_la_raiz(estado.toplevel, carpeta):
            avisos.append(f"{pedida} no es la raíz de un repo git")
            continue
        repos.append(Repo(_sin_repetir(_nombre_corto(carpeta), usados), carpeta, _versionados(carpeta)))
    return repos, avisos


def _detectar(raiz):
    real = raiz.resolve()
    pedidas, avisos = _de_los_workspaces(raiz)
    pedidas = [(pedida, carpeta) for pedida, carpeta in pedidas if carpeta.resolve() != real]
    vecinos = [] if pedidas or (raiz / config_loader.NOMBRE).is_file() or es_repo_de_codigo(raiz) else _vecinos(real)
    if len(vecinos) <= TOPE_DE_VECINOS:
        pedidas, vecinos = pedidas or [(str(vecino), vecino) for vecino in vecinos], []
    repos, de_los_repos = _leer_repos(pedidas)
    return repos, avisos + de_los_repos, [vecino.name for vecino in vecinos]


def _con_un_claude_arriba(carpeta, nuevo):
    arriba = [padre / convencion.INDICE for padre in (carpeta, *carpeta.parents)]
    return any(ruta.is_file() and ruta != nuevo for ruta in (*arriba, carpeta / ".claude" / convencion.INDICE))


def _agents_sin_leer(raiz, rutas, crea):
    raiz, se_apagan, ya_estaban = Path(raiz).resolve(), [], []
    for ruta in rutas:
        real, versionados = Path(ruta).resolve(), set(_versionados(ruta))
        arriba = _con_un_claude_arriba(real, raiz / convencion.INDICE if crea else None)
        for archivo in sorted(v for v in versionados if v.rsplit("/", 1)[-1] == AGENTS):
            partes = archivo.split("/")[:-1]
            if arriba or any("/".join([*partes[:n + 1], nombre]) in versionados for n in range(len(partes)) for nombre in INDICES_DE_CLAUDE):
                ya_estaban.append((ruta, archivo))
            elif crea and (raiz in real.parents or real == raiz and partes):
                se_apagan.append((ruta, archivo))
    return se_apagan, ya_estaban


def _de_la_spec_sin_leer(spec, raiz, crea):
    if "claude-code" not in config_loader.hosts_de(spec["config"]):
        return [], []
    return _agents_sin_leer(raiz, [ruta for _, ruta in repos_de_la_spec(spec)], crea)


def proponer(raiz):
    raiz, usuarios_de_gh, listados = Path(raiz), {}, []
    repos, avisos, vecinos = _detectar(raiz)
    if vecinos:
        avisos.append(f"al lado hay {len(vecinos)} repos, y no se sabe en cuáles se trabaja: {', '.join(vecinos)}")
    se_apagan, _ = _agents_sin_leer(raiz, [repo.ruta for repo in repos], not (raiz / convencion.INDICE).exists())
    if se_apagan:
        import bootstrap_textos as textos
        avisos.append(textos.se_deja_de_leer(_nombrados(raiz, se_apagan)))
    cuentas = [_extensiones(repo.versionados) for repo in repos]
    for repo, cuenta in zip(repos, cuentas):
        extensiones = {extension: cuenta[extension] for extension in _por_uso(cuenta)[:TOPE_DE_EXTENSIONES]}
        listados.append({"nombre": repo.nombre, "ruta": str(repo.ruta), "extensiones": extensiones, **_propiedad(repo.ruta, usuarios_de_gh),
                         "reglas_escritas": _reglas_escritas(repo.versionados)})
    return {"raiz": str(raiz.resolve()), "proyecto": raiz.resolve().name, "instancia_existente": (raiz / config_loader.NOMBRE).is_file(),
            "repo_de_codigo": es_repo_de_codigo(raiz), "workspaces": [archivo.name for archivo in _workspaces(raiz)], "repos": listados,
            "mismo_lenguaje": _mismo_lenguaje(cuentas), "avisos": avisos}


def _cuantos(cuenta, extensiones):
    return sum(cuenta.get(extension, 0) for extension in extensiones)


def _capas_propuestas(cuentas):
    conocidas = {extension for lenguaje in LENGUAJES for extension in lenguaje.extensiones}
    de_codigo = {repo: _cuantos(cuenta, conocidas) for repo, cuenta in cuentas.items()}
    capas = {}
    for lenguaje in LENGUAJES:
        archivos = {repo: n for repo, cuenta in cuentas.items() for n in [_cuantos(cuenta, lenguaje.extensiones)] if n}
        if not any(n >= PARTE_REAL * de_codigo[repo] for repo, n in archivos.items()):
            continue
        if lenguaje is TYPESCRIPT and sum(_cuantos(c, DE_JAVASCRIPT) - _cuantos(c, DE_TYPESCRIPT) for c in cuentas.values()) > 0:
            lenguaje = JAVASCRIPT
        capas[lenguaje.capa] = {"extensions": list(lenguaje.extensiones), "repos": list(archivos), "rule_prefix": lenguaje.capa.upper()}
    return capas


def _sin_vigilar(cuentas, capas):
    quedan = {}
    for repo, cuenta in cuentas.items():
        cubiertas = {extension for capa in capas.values() if repo in (capa.get("repos") or []) for extension in capa["extensions"]}
        for extension, n in cuenta.items():
            if len(extension) > 1 and extension not in cubiertas and extension not in NO_SON_CODIGO:
                quedan[extension] = quedan.get(extension, 0) + n
    return quedan


def _spec_propuesta(raiz, repos):
    cuentas = {repo.nombre: _extensiones(repo.versionados) for repo in repos}
    capas = _capas_propuestas(cuentas)
    sin_capa = sorted(set(_sin_vigilar(cuentas, capas)) - SOLO_SE_NOMBRAN - set(config_loader.SENSIBLES_A_LA_SEGURIDAD)) if capas else []
    return {"spec_version": VERSION_DE_SPEC, "raiz": str(raiz.resolve()), "proyecto": {"nombre": raiz.resolve().name},
            "config": {"schema_version": 1, config_loader.CLAVE_DE_PERFIL: config_loader.CONTROLES, "repos": {nombre: {} for nombre in cuentas},
                       "layers": capas, **({config_loader.CLAVE_SIN_CAPA: sin_capa} if sin_capa else {})},
            "local": {"repos": {repo.nombre: {"path": str(repo.ruta)} for repo in repos}}}


def _los_repos_de_la_spec_son(spec, pedidos):
    return {config_loader.canonica(ruta) for _, ruta in repos_de_la_spec(spec) if ruta} == {config_loader.canonica(ruta) for ruta in pedidos}


def _es_de(raiz, spec):
    return isinstance(spec.get("raiz"), str) and config_loader.canonica(spec["raiz"]) == config_loader.canonica(raiz)


def _es_la_de_la_spec(raiz, spec):
    if spec is None or not _es_de(raiz, spec) or not isinstance(spec.get("config"), dict):
        return False
    try:
        _coincidir_con_lo_existente(spec, raiz)
    except SpecInvalida:
        return False
    return True


def _retomar(plan, resultados, raiz):
    iguales = _iguales_al_plan(plan, raiz)
    sueltos = set(iguales if _sin_ningun_commit(raiz) else _sin_trackear_ni_ignorar(raiz, iguales))
    resultados[:] = [r._replace(estado=CREADO) if r.ruta in sueltos else r for r in resultados]


def _preparar(opciones, raiz):
    import bootstrap_textos as textos

    if (raiz / config_loader.NOMBRE).is_file():
        if opciones.ensayo or not _es_la_de_la_spec(raiz, _objeto_existente(opciones.spec)):
            raise ErrorDePlan(YA_ES_INSTANCIA.format(raiz))
        return None, []
    if not opciones.confirmar_repo and es_repo_de_codigo(raiz):
        cuenta = _extensiones(_versionados(raiz))
        return textos.ubicacion(raiz, [_nombre_de(capa, datos["extensions"], cuenta) for capa, datos in _capas_propuestas({"": cuenta}).items()]), []
    archivo, pedidos, avisos = Path(opciones.spec), opciones.repos or ([raiz] if opciones.confirmar_repo else []), []
    if _dentro(os.path.realpath(archivo), os.path.realpath(raiz)):
        raise ErrorDePlan(f"la spec {archivo} va fuera de la raíz, para que no termine en un commit")
    if archivo.exists():
        previa = _objeto_existente(archivo) or {}
        if not _es_de(raiz, previa):
            raise SpecInvalida(f"{archivo} ya existe y es de {previa.get('raiz') or 'otra corrida'}, no de {raiz.resolve()}: pasa un archivo nuevo en --spec")
        if opciones.repos and not _los_repos_de_la_spec_son(leer_spec(archivo), opciones.repos):
            raise SpecInvalida(f"{archivo} ya existe con otros repos: edítalo, o pasa un archivo nuevo en --spec")
    elif not opciones.ensayo:
        raise SpecInvalida(f"no existe {archivo}: corre antes el mismo comando sin --aplicar, y muéstrale la propuesta al usuario")
    else:
        repos, avisos, vecinos = (*_leer_repos([(str(ruta), Path(ruta)) for ruta in pedidos]), []) if pedidos else _detectar(raiz)
        if pedidos and avisos:
            raise ErrorDePlan("; ".join(avisos))
        if not repos:
            return textos.que_repos(raiz, vecinos, avisos), []
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_bytes(serializar(_spec_propuesta(raiz, repos)))
    spec = leer_spec(archivo)
    if isinstance(spec, dict) and isinstance(spec.get("config"), dict) and spec["config"].get("layers") == {}:
        return textos.que_codigo([(_a_la_vista(raiz, ruta), config_loader._ordenadas(_sin_vigilar({"": _extensiones(_versionados(ruta))}, {})))
                                  for _, ruta in repos_de_la_spec(spec)]), []
    return None, avisos


def _nombre_de(capa, extensiones, cuenta):
    conocido = next((l for l in (*LENGUAJES, JAVASCRIPT) if l.capa == capa and set(extensiones) <= set(l.extensiones)), None)
    if conocido is None:
        return ", ".join(f"`{extension}`" for extension in extensiones)
    return " con ".join([conocido.nombre, *(nombre for extension, nombre in DE_COMPONENTES.items() if extension in extensiones and extension in cuenta)])


def _a_la_vista(raiz, ruta):
    ruta, real = Path(ruta), raiz.resolve()
    return ruta.name if ruta == real or ruta.parent in (real, real.parent) else str(ruta)


def _escritas(spec, raiz, creados=(), sin_leer=()):
    por_repo = [(_a_la_vista(raiz, ruta), [archivo for archivo in _reglas_escritas([v for v in _versionados(ruta) if v not in creados or not _es_la_raiz(raiz, ruta)])
                                           if (ruta, archivo) not in sin_leer]) for _, ruta in repos_de_la_spec(spec)]
    return [(repo, archivos) for repo, archivos in por_repo if archivos]


def _nombrados(raiz, apagados):
    return sorted(f"{_a_la_vista(raiz, ruta)}/{archivo}" for ruta, archivo in apagados)


def _propuesta_en_palabras(spec, plan, raiz, avisos):
    import bootstrap_textos as textos

    declarados, capas = repos_de_la_spec(spec), spec["config"]["layers"]
    cuentas = {repo: _extensiones(_versionados(ruta)) for repo, ruta in declarados}
    repos = [(_a_la_vista(raiz, ruta), [(_nombre_de(capa, datos["extensions"], cuentas[repo]), _cuantos(cuentas[repo], datos["extensions"]))
                                        for capa, datos in capas.items() if repo in (datos.get("repos") or [])]) for repo, ruta in declarados]
    cambios, sin_hacer = _lo_que_cambia(spec, plan, raiz)
    hosts = config_loader.hosts_de(spec["config"])
    dentro = any(_es_la_raiz(raiz, ruta) for _, ruta in declarados)
    apagados = [_a_la_vista(raiz, ruta) for _, ruta in declarados if "claude-code" in hosts and not dentro and _plugin_en(ruta) is False]
    encendidos = [_a_la_vista(raiz, ruta) for _, ruta in declarados if "claude-code" in hosts and not dentro and _corre_en(ruta)]
    se_apagan, ya_estaban = _de_la_spec_sin_leer(spec, raiz, any(accion.ruta == convencion.INDICE and accion.modo == CREAR for accion in plan))
    return textos.propuesta(raiz, repos, dentro, sin_hacer, hosts, apagados, encendidos, [*avisos, *cambios],
                            config_loader._ordenadas(_sin_vigilar(cuentas, capas)), _escritas(spec, raiz, sin_leer=se_apagan + ya_estaban),
                            _nombrados(raiz, se_apagan))


def _lo_que_cambia(spec, plan, raiz):
    import bootstrap_textos as textos

    cambios = []
    existentes = sorted(a.ruta for a in plan if a.modo == YA_EXISTE and not (a.ruta == SETTINGS and _settings_igual(a.contenido, raiz)))
    if existentes:
        cambios.append(textos.YA_ESTAN.format(textos.entre_comillas(existentes)))
    enciende_hooks = any(paso.tipo == GIT_HOOKS and paso.modo == "hacer" for paso in plan.pasos_git)
    corren = [ruta for ruta in existentes if ruta.endswith(".py") or ruta == HOOK_DE_LA_INSTANCIA and enciende_hooks]
    if corren:
        cambios.append(textos.YA_TRAE_CODIGO.format(textos.entre_comillas(corren)))
    faltan = [linea[len(FALTA_IGNORAR):] for linea in informe(plan, None, raiz, True) if linea.startswith(FALTA_IGNORAR)]
    if faltan:
        cambios.append(textos.SIN_IGNORAR.format(textos.entre_comillas(faltan)))
    pendientes = {paso.tipo: paso.motivo.split("; ", 1)[1] for paso in plan.pasos_git
                  if (paso.modo != "hacer" or paso.tipo == GIT_HOOKS) and "; " in paso.motivo}
    tipos = (GIT_INIT,) if GIT_INIT in pendientes else (GIT_HOOKS, GIT_COMMIT)
    cambios += [textos.SIN_GIT[tipo].format(pendientes[tipo]) for tipo in tipos if tipo in pendientes]
    ignoradas = _la_linea_que_ignora_las_reglas(raiz)
    if ignoradas:
        cambios.append(textos.GIT_LAS_IGNORA.format(raiz, *ignoradas) + textos.MEJOR_APARTE)
    for repo, ruta in repos_de_la_spec(spec):
        linea, _ = _registrar_uno(repo, ruta, raiz, True)
        _, de_otra, otra = (linea or "").partition(ANTES_APUNTABA.format(otra=""))
        if de_otra:
            cambios.append(textos.DE_OTRA.format(_a_la_vista(raiz, ruta), otra))
        elif linea and linea.startswith("no "):
            cambios.append(textos.SIN_REGISTRAR.format(_a_la_vista(raiz, ruta), linea.split(": ", 1)[1]))
        if _instalado_sin_commitear(raiz, ruta):
            cambios.append(textos.INSTALADO.format(_a_la_vista(raiz, ruta)))
    return cambios, set(pendientes) | ({SETTINGS} if ignoradas or SETTINGS in existentes else set())


def _instalado_sin_commitear(raiz, ruta):
    from doctor import CLAVE_PLUGIN

    habilitados = (_objeto_existente(Path(ruta) / SETTINGS) or {}).get("enabledPlugins")
    return (not _es_la_raiz(raiz, ruta) and isinstance(habilitados, dict) and habilitados.get(CLAVE_PLUGIN) is True
            and bool(_sin_trackear_ni_ignorar(ruta, [SETTINGS])))


def _plugin_en(ruta):
    from doctor import CLAVE_PLUGIN
    from odd_ws.hosts import claude_code

    def del_archivo(datos):
        habilitados = datos.get("enabledPlugins")
        return habilitados.get(CLAVE_PLUGIN) if isinstance(habilitados, dict) else None

    valor, donde = claude_code._el_que_decide(os.environ, config_loader.home_de(os.environ), ruta, del_archivo)
    return None if valor is False and not _dentro(str(donde), str(ruta)) else valor


def _corre_en(ruta):
    import doctor
    from odd_ws.hosts import claude_code

    return claude_code.instalada_habilitada(doctor.Contexto(ruta), Path(ruta), doctor.NUCLEO) is not None


def _encender(ruta, limite):
    from doctor import CLAVE_PLUGIN, donde, entorno_de_subprocesos, orden, primera_linea
    from odd_ws import procesos

    queda = limite - time.monotonic()
    if _plugin_en(ruta) is False:
        return False
    if _corre_en(ruta):
        return True
    if donde(CLAUDE) is None:
        return "no encontré el comando `claude`"
    if queda <= 0:
        return "no alcanzó el tiempo"
    try:
        codigo, salida, error = procesos.lanzar(orden([CLAUDE, "plugin", "install", CLAVE_PLUGIN, "--scope", "local"]), ruta,
                                                entorno_de_subprocesos(), queda)
    except subprocess.TimeoutExpired:
        return "`claude` no respondió a tiempo"
    except OSError as error:
        return str(error)
    return True if codigo == 0 else primera_linea((error + b"\n" + salida).decode("utf-8", "replace")) or f"salió con {codigo}"


def _revisar(raiz):
    import doctor

    contexto = doctor.Contexto(raiz)
    contexto.plazo = PLAZO_DEL_DOCTOR
    contexto.entorno = {clave: valor for clave, valor in os.environ.items() if clave != "CLAUDE_PROJECT_DIR"}
    return [fila for fila in doctor.diagnosticar(contexto) if fila.estado in (doctor.FALTA, doctor.AVISO) and "(opcional:" not in fila.detalle]


def _cierre_en_palabras(spec, resultados, raiz, commiteado):
    import bootstrap_textos as textos

    hosts = config_loader.hosts_de(spec["config"])
    limite = time.monotonic() + PLAZO_DE_CLAUDE
    repos = [(_a_la_vista(raiz, ruta), _encender(ruta, limite) if "claude-code" in hosts and not _es_la_raiz(raiz, ruta) else True) for _, ruta in repos_de_la_spec(spec)]
    pendientes = [linea for linea in resultados.git if linea.startswith("commit: ") and not commiteado and "no hace falta" not in linea]
    pendientes += [SOBRANTE.format(*sobrante) for sobrante in resultados.sobrantes]
    completo = not pendientes and not any(isinstance(estado, str) for _, estado in repos)
    ignoradas = _la_linea_que_ignora_las_reglas(raiz)
    pendientes += [resultados.sin_aceptar] if resultados.sin_aceptar else []
    pendientes += [textos.GIT_LAS_IGNORA.format(raiz, *ignoradas)] if ignoradas else []
    creados = {r.ruta for r in resultados if r.estado == CREADO}
    se_apagan, ya_estaban = _de_la_spec_sin_leer(spec, raiz, convencion.INDICE in creados)
    escritas = _escritas(spec, raiz, creados, se_apagan + ya_estaban)
    return textos.cierre(raiz, repos, hosts, pendientes, _revisar(raiz), escritas, _nombrados(raiz, se_apagan)), completo


def _quitar_la_del_montaje(raiz, archivo):
    if _es_de(raiz, _objeto_existente(archivo) or {}):
        try:
            os.unlink(archivo)
        except OSError:
            pass


def _confirmar(raiz, ruta, referencia):
    if os.path.normcase(os.path.realpath(raiz)) != os.path.normcase(referencia):
        raise ErrorDePlan(f"la raíz {raiz} apunta a otro lado que cuando se armó el plan")
    _revisar_destino(raiz, ruta, referencia)


def _temporal_libre(destino):
    for _ in range(INTENTOS_DE_TEMPORAL):
        candidato = destino.parent / f".{destino.name}.{uuid.uuid4().hex}.tmp"
        if not os.path.lexists(candidato):
            return candidato
    raise OSError(f"no se encontró un nombre libre para el temporal de {destino.name}")


def _publicar(raiz, accion, raiz_real, sobrantes):
    referencia = raiz_real or os.path.realpath(raiz)
    destino = raiz / accion.ruta
    _confirmar(raiz, accion.ruta, referencia)
    os.makedirs(destino.parent, exist_ok=True)
    _confirmar(raiz, accion.ruta, referencia)
    temporal = _temporal_libre(destino)
    archivo = open(temporal, "xb")
    try:
        with archivo:
            archivo.write(accion.contenido)
        if accion.permisos is not None:
            os.chmod(temporal, accion.permisos)
        _confirmar(raiz, accion.ruta, referencia)
        try:
            os.link(temporal, destino)
        except FileExistsError:
            return YA_EXISTIA
        return CREADO
    finally:
        try:
            os.unlink(temporal)
        except FileNotFoundError:
            pass
        except OSError:
            if sobrantes is not None:
                sobrantes.append((temporal.relative_to(raiz).as_posix(), accion.ruta))


def _aceptar_la_que_cree(raiz, resultados):
    try:
        config_loader.aceptar(os.environ, raiz)
    except OSError as error:
        resultados.sin_aceptar = SIN_ANOTAR.format(error=error)


def aplicar(plan, raiz, al_crear_la_config=None):
    raiz = Path(raiz)
    resultados = Resultados()
    declarada = getattr(plan, "raiz_real", None)
    actual = os.path.realpath(raiz)
    if declarada is not None and os.path.normcase(actual) != os.path.normcase(declarada):
        raise ErrorDeAplicacion(f"la raíz {raiz} apunta a otro lado que cuando se armó el plan", resultados)
    referencia = declarada or actual
    try:
        os.makedirs(raiz, exist_ok=True)
    except OSError as error:
        raise ErrorDeAplicacion(f"no se pudo crear la raíz {raiz}: {error}", resultados)
    for accion in plan:
        if accion.modo == LO_DERIVA_EL_DOCTOR:
            resultados.append(Resultado(accion.ruta, LO_DERIVA_EL_DOCTOR))
            continue
        if accion.modo != CREAR:
            resultados.append(Resultado(accion.ruta, YA_EXISTIA))
            continue
        try:
            estado = _publicar(raiz, accion, referencia, resultados.sobrantes)
        except ErrorDePlan as error:
            raise ErrorDeAplicacion(str(error), resultados)
        except OSError as error:
            raise ErrorDeAplicacion(f"no se pudo escribir {accion.ruta}: {error}", resultados)
        resultados.append(Resultado(accion.ruta, estado))
        if al_crear_la_config is not None and accion.ruta == config_loader.NOMBRE and estado == CREADO:
            al_crear_la_config(raiz, resultados)
    _aplicar_git(plan, raiz, referencia, resultados)
    return resultados


def _normal(linea):
    return linea.rstrip().strip("/")


def _pedidas(contenido):
    return [l for l in contenido.decode("utf-8").splitlines() if l.strip()]


def _cubre(existentes, pedida):
    nombre = _normal(pedida)
    es_carpeta = pedida.rstrip().endswith("/")
    for linea in existentes:
        patron = _normal(linea)
        if not patron:
            continue
        solo_carpeta = linea.rstrip().endswith("/")
        if nombre.startswith(patron + "/") or (nombre == patron and (es_carpeta or not solo_carpeta)):
            return True
    return False


def _lineas_que_faltan(pedidas, destino):
    existentes = destino.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    return [l for l in pedidas if not _cubre(existentes, l)]


def _motivo(error, destino):
    return "es una carpeta" if destino.is_dir() else (error.strerror or str(error))


def informe(plan, resultados, raiz, ensayo, con_resumen=True, aviso_de_permisos=True):
    contenidos = {a.ruta: a.contenido for a in plan}
    fuentes = {a.ruta: a.fuente for a in plan}
    arreglos = {a.ruta: a.arreglo for a in plan}
    if ensayo:
        hechos = [(a.ruta, a.modo == YA_EXISTE, a.modo == LO_DERIVA_EL_DOCTOR) for a in plan]
        fraseo = ("crearía", "ya existe")
    else:
        hechos = [(r.ruta, r.estado == YA_EXISTIA, r.estado == LO_DERIVA_EL_DOCTOR) for r in resultados]
        fraseo = (CREADO, "ya existía")
    ejecutables = {a.ruta for a in plan if a.permisos and a.permisos & 0o111}
    lineas = []
    for ruta, existe, derivado in hechos:
        if derivado:
            comando = " ".join(filter(None, (COMANDO_DEL_DOCTOR, arreglos.get(ruta))))
            lineas.append(LO_DERIVADO.format(verbo="no se crearía" if ensayo else "no se creó", ruta=ruta, fuente=fuentes.get(ruta),
                                             existe="existe" if ensayo else "existía", comando=comando))
            continue
        igual = ensayo and existe and ruta == SETTINGS and _settings_igual(contenidos.get(ruta, b""), raiz)
        lineas.append(f"{fraseo[1] if existe else fraseo[0]} {ruta}" + (SETTINGS_IGUAL if igual else ""))
        if aviso_de_permisos and EN_WINDOWS and not existe and ruta in ejecutables:
            lineas.append(f"al commitear, márcalo ejecutable: git add --chmod=+x {ruta}")
        if existe and ruta == convencion.GITIGNORE:
            destino = Path(raiz) / ruta
            pedidas = [linea for linea in _pedidas(contenidos[ruta]) if linea not in LINEAS_SOLO_AL_CREAR_GITIGNORE]
            try:
                faltan = _lineas_que_faltan(pedidas, destino)
            except OSError as error:
                lineas.append(f"no se pudo leer {convencion.GITIGNORE}: {_motivo(error, destino)}; revisa a mano que ignore: {', '.join(pedidas)}")
                continue
            for linea in faltan:
                lineas.append(FALTA_IGNORAR + linea)
    for temporal, destino in getattr(resultados, "sobrantes", ()):
        lineas.append(SOBRANTE.format(temporal, destino))
    if ensayo:
        lineas.extend(paso.motivo for paso in getattr(plan, "pasos_git", ()))
        lineas.extend(getattr(plan, "registro", ()))
    else:
        lineas.extend(getattr(resultados, "git", ()))
        lineas.extend(getattr(resultados, "registro", ()))
    if con_resumen:
        derivados = sum(1 for _, _, derivado in hechos if derivado)
        nuevos = sum(1 for _, existe, derivado in hechos if not existe and not derivado)
        previos = len(hechos) - nuevos - derivados
        if ensayo:
            extra = f", {derivados} los derivaría el doctor" if derivados else ""
            lineas.append(f"ensayo: {nuevos} se crearían, {previos} ya existen{extra}, no se escribió nada")
        else:
            extra = f", {derivados} los deriva el doctor" if derivados else ""
            lineas.append(f"resumen: {nuevos} creados, {previos} ya existían{extra}")
    return lineas


def _argumentos(argv):
    valores, banderas, repos = {}, set(), []
    i = 0
    while i < len(argv):
        argumento, valor = argv[i], argv[i + 1] if i + 1 < len(argv) else ""
        if argumento in BANDERAS and argumento not in banderas:
            banderas.add(argumento)
            i += 1
        elif argumento in ("--spec", "--raiz", "--repo") and argumento not in valores and valor and not valor.startswith("--"):
            valor = os.path.expanduser(valor[0]) + valor[1:] if DE_LA_CASA.match(valor) else valor
            if argumento == "--repo":
                repos.append(valor)
            else:
                valores[argumento] = valor
            i += 2
        else:
            return None
    spec, raiz = valores.get("--spec"), valores.get("--raiz")
    ensayo, commitear, proponer, confirmar, registrar, aplicar = (bandera in banderas for bandera in BANDERAS)
    if registrar:
        return None if spec or repos or len(banderas) > 1 else Opciones(None, raiz, False, False, False, False, True)
    if proponer:
        if ensayo or commitear or (spec is None and (confirmar or aplicar or repos)):
            return None
        return Opciones(spec, raiz, not aplicar, spec is not None, True, confirmar, False, repos)
    if spec is None or aplicar or repos:
        return None
    return Opciones(spec, raiz, ensayo, commitear, False, confirmar)


def resolver_raiz(texto, cwd):
    if texto is None:
        return Path(config_loader.encontrar_raiz(cwd) or cwd)
    for componente in SEPARADORES.split(texto):
        if componente not in ("", ".", "..") and componente != componente.rstrip(" ."):
            raise ErrorDePlan(f"la raíz {texto!r} tiene un componente que termina en punto o espacio, que Windows recorta")
    raiz = Path(texto)
    instancia = config_loader.encontrar_raiz(raiz)
    if instancia is not None and config_loader.canonica(instancia) != config_loader.canonica(raiz):
        raise ErrorDePlan(f"la raíz {raiz} está dentro de la instancia {instancia}: usa esa carpeta como raíz o una fuera de ella")
    return raiz


def _error(mensaje):
    print("error: " + mensaje, file=sys.stderr)
    return 2


def repos_de_la_spec(spec):
    rutas = (spec.get("local") or {}).get("repos") or {}
    return [(clave, (rutas.get(clave) or {}).get("path")) for clave in spec["config"].get("repos") or {}]


YA_ESTABA_SIN_ACEPTAR = ("{} ya es una instancia y esta máquina no la ha aceptado: no se escribió nada. Mira qué trae y, si confías en ella, acéptala con "
                         "/odd-ws:doctor desde esa carpeta y repite el comando")
ACEPTADA_AL_REGISTRAR = "aceptada: las reglas de {} corren desde ahora en esta máquina"
PASO_EN_LA_CARPETA = ("paso de claude-code: claude plugin install odd-ws@odd-workspace-template --scope project, corrido en {}: sin eso, las sesiones "
                      "que abras en ella no tienen odd-ws")
SIN_ANOTAR = "la instancia no quedó anotada como aceptada ({error}): sus reglas no corren hasta que lo hagas con /odd-ws:doctor"


def _registrar_uno(clave, ruta, raiz, ensayo):
    arriba, _ = config_loader.encontrar_aceptada(os.environ, ruta, anotar=not ensayo)
    if arriba is not None:
        if config_loader.canonica(arriba) == config_loader.canonica(raiz):
            return None, False
        return SIN_REGISTRAR[ensayo].format(repo=clave, motivo=CON_OTRA_INSTANCIA.format(ruta=ruta, otra=arriba)), False
    if config_loader.raiz_principal(ruta) is None:
        return None, False
    registro = config_loader.leer_registro(os.environ)
    roto = registro.roto if ensayo else None
    previa = _apuntaba_a_otra(registro, ruta, raiz)
    try:
        if roto is not None:
            raise config_loader.RegistroRoto(roto)
        if not ensayo:
            config_loader.registrar_instancia(os.environ, ruta, raiz)
    except config_loader.RegistroRoto as error:
        return SIN_REGISTRAR[ensayo].format(repo=clave, motivo=error), False
    linea = REGISTRADO[ensayo].format(repo=clave, registro=config_loader.REGISTRO_A_LA_VISTA, ruta=ruta)
    return linea + (ANTES_APUNTABA.format(otra=previa) if previa else ""), True


def _apuntaba_a_otra(registro, ruta, raiz):
    if registro.roto is not None or not registro.repos:
        return None
    principal = config_loader.raiz_principal(ruta)
    entrada = config_loader.entrada_del_registro(registro.repos, principal) if principal else None
    if entrada is None or config_loader.canonica(entrada[1]) == config_loader.canonica(raiz):
        return None
    return entrada[1]


def registrar_repos(repos, raiz, hosts, ensayo=False):
    import bootstrap_instalacion

    lineas, registrados = [], []
    for clave, ruta in repos:
        linea, registrado = _registrar_uno(clave, ruta, raiz, ensayo) if ruta else (None, False)
        lineas += [linea] if linea else []
        registrados += [ruta] if registrado else []
    if registrados and not ensayo:
        lineas += bootstrap_instalacion.pasos_desde_los_repos(hosts, registrados, [ruta for ruta in registrados if not _corre_en(ruta)])
    return lineas


def registrar(texto, cwd):
    raiz = resolver_raiz(texto, cwd)
    if not (raiz / config_loader.NOMBRE).is_file():
        raise ErrorDePlan(NO_ES_INSTANCIA.format(raiz))
    try:
        config = config_loader.cargar(raiz)
        hosts = config_loader.hosts(raiz)
    except config_loader.ConfigRota as error:
        raise ErrorDePlan(f"la config de la instancia está rota ({error}): arréglala y vuelve a correr --registrar")
    nueva = not config_loader.aceptada(os.environ, raiz)
    try:
        config_loader.aceptar(os.environ, raiz)
    except OSError as error:
        raise ErrorDePlan(SIN_ANOTAR.format(error=error))
    de_la_carpeta = [ACEPTADA_AL_REGISTRAR.format(raiz)] + ([PASO_EN_LA_CARPETA.format(raiz)] if "claude-code" in hosts else []) if nueva else []
    return de_la_carpeta + registrar_repos([(clave, repo["path"]) for clave, repo in config["repos"].items()], raiz, hosts)


def principal(argv):
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    opciones = _argumentos(argv)
    if opciones is None:
        print(USO, file=sys.stderr)
        return 2
    plan = []
    raiz = None
    if opciones.proponer and opciones.spec is None:
        try:
            print(json.dumps(proponer(resolver_raiz(opciones.raiz, Path(os.getcwd()))), ensure_ascii=False, indent=2))
        except ErrorDePlan as error:
            return _error(f"el plan no es válido: {error}")
        except Exception as error:
            return _error(f"error interno: {type(error).__name__}: {error}")
        return 0
    if opciones.registrar:
        try:
            lineas = registrar(opciones.raiz, Path(os.getcwd()))
        except ErrorDePlan as error:
            return _error(f"el plan no es válido: {error}")
        except Exception as error:
            return _error(f"error interno: {type(error).__name__}: {error}")
        print("\n".join(lineas) if lineas else NADA_QUE_REGISTRAR)
        return 1 if any(linea.startswith(PREFIJO_SIN_REGISTRAR) for linea in lineas) else 0
    try:
        raiz = resolver_raiz(opciones.raiz, Path(os.getcwd()))
        if (raiz / config_loader.NOMBRE).is_file() and not config_loader.aceptada(os.environ, raiz, anotar=not opciones.ensayo):
            return _error(YA_ESTABA_SIN_ACEPTAR.format(raiz))
        pregunta, avisos = _preparar(opciones, raiz) if opciones.proponer else (None, [])
        if pregunta:
            print(pregunta)
            return 0
        if not opciones.confirmar_repo and es_repo_de_codigo(raiz):
            return _error(REPO_DE_CODIGO.format(raiz))
        spec = leer_spec(opciones.spec)
        validar_spec(spec, raiz)
        if opciones.proponer and config_loader.perfil_de(spec["config"]) != config_loader.CONTROLES:
            raise SpecInvalida(NO_ES_CONTROLES)
        plan = planificar(spec, raiz)
        if opciones.ensayo:
            commitearia = False
            if opciones.commitear:
                pasos = pasos_de_commit(spec, plan, raiz)
                plan.pasos_git = (*plan.pasos_git, *pasos)
                commitearia = pasos[0].modo == "hacer"
            plan.registro = registrar_repos(repos_de_la_spec(spec), raiz, config_loader.hosts_de(spec["config"]), ensayo=True)
            print(_propuesta_en_palabras(spec, plan, raiz, avisos) if opciones.proponer
                  else "\n".join(informe(plan, None, raiz, True, aviso_de_permisos=not commitearia)))
            return 0
        ya_estaba = (raiz / config_loader.NOMBRE).is_file()
        resultados = aplicar(plan, raiz, _aceptar_la_que_cree)
        if ya_estaba and (opciones.proponer or opciones.commitear and _sin_ningun_commit(raiz)):
            _retomar(plan, resultados, raiz)
        if any(r.ruta == config_loader.NOMBRE and r.estado == CREADO for r in resultados) and "codex" in config_loader.hosts_de(spec["config"]):
            registro_de_hosts.adaptador("codex").anotar_que_es_nueva(raiz, SimpleNamespace(entorno=os.environ, home=config_loader.home_de(os.environ)))
        resultados.registro.extend([resultados.sin_aceptar] if resultados.sin_aceptar else [])
        commiteado = False
        if opciones.commitear:
            lineas, commiteado = commitear(spec, plan, resultados, raiz)
            resultados.git.extend(lineas)
        resultados.registro.extend(registrar_repos(repos_de_la_spec(spec), raiz, config_loader.hosts_de(spec["config"])))
        cierre, completo = _cierre_en_palabras(spec, resultados, raiz, commiteado) if opciones.proponer else (None, False)
    except SpecInvalida as error:
        return _error(str(error))
    except ErrorDePlan as error:
        return _error(f"el plan no es válido: {error}")
    except ErrorDeAplicacion as error:
        if error.resultados or getattr(error.resultados, "sobrantes", ()):
            print("\n".join(informe(plan, error.resultados, raiz, False, con_resumen=False)))
        return _error(str(error))
    except Exception as error:
        return _error(f"error interno: {type(error).__name__}: {error}")
    print(cierre or "\n".join(informe(plan, resultados, raiz, False, aviso_de_permisos=not commiteado)), flush=True)
    if completo:
        _quitar_la_del_montaje(raiz, opciones.spec)
    return 0


registrar_generador("config", _generar_config, claves=("config", "local"))


def registrar_estandar():
    import bootstrap_agentes
    import bootstrap_instalacion
    import bootstrap_reglas
    import bootstrap_textos

    registrar_generador("agentes", bootstrap_agentes.generar, claves=bootstrap_agentes.CLAVES)
    registrar_generador("reglas", bootstrap_reglas.generar, claves=bootstrap_reglas.CLAVES, validar=bootstrap_reglas.validar)
    registrar_generador("textos", bootstrap_textos.generar, claves=bootstrap_textos.CLAVES, validar=bootstrap_textos.validar)
    registrar_generador("instalacion", bootstrap_instalacion.generar, claves=bootstrap_instalacion.CLAVES)


if __name__ == "__main__":
    sys.modules.setdefault("bootstrap", sys.modules[__name__])
    registrar_estandar()
    sys.exit(principal(sys.argv[1:]))
