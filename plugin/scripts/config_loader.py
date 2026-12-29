import json
import os
import posixpath
import re
from collections import namedtuple
from functools import lru_cache
from pathlib import Path

from odd_ws import capas as convencion
from odd_ws import hosts as registro_de_hosts
from odd_ws import rutas

NOMBRE = "workspace.config.json"
NOMBRE_LOCAL = "workspace.local.json"
VERSION_SOPORTADA = 1
MOLDES = ("repo", "propio")
PREFIJO_RE = re.compile(r"[A-Z][A-Z0-9]*")
CLAVES_DE_CONOCIMIENTO = ("docs", "index", "index_max_lines", "scan", "quantities")
CLAVES_DE_CONOCIMIENTO_SIN_USO = ("claims",)
INDICE_POR_DEFECTO = "CLAUDE.md"
TOPE_DEL_INDICE_POR_DEFECTO = 200
HOSTS_POR_DEFECTO = ("claude-code",)
HOOKS = ("verificar_capa", "guard_comandos", "revisar_turno", "writer_guard", "writer_stop")
CLAVE_DE_HOOKS_APAGADOS = "disabled_hooks"
PERFILES = ("completo", "controles")
COMPLETO, CONTROLES = PERFILES
CLAVE_DE_PERFIL = "profile"
CLAVE_DEL_PORQUE = "porque_al_editar"
MODOS_DEL_PORQUE = ("indice", "apagado")
PORQUE_INDICE, PORQUE_APAGADO = MODOS_DEL_PORQUE
PORQUE_RETIRADO = "todo"
PORQUE_POR_DEFECTO = PORQUE_INDICE
CLAVE_DE_TICKETS = "tickets"
CLAVE_DE_ARCHIVOS_LOCALES = "local_files"
PREFIJO_DE_TICKETS_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}")
EXTENSIONES_DE_DOCS = (".md", ".txt", ".rst")
SIN_EXTENSION = "(sin extensión)"
TOPE_DE_EXTENSIONES = 8
ESPERADOS_SIN_CAPA = (".json", ".jsonc", ".yml", ".yaml", ".toml", ".lock", ".ini", SIN_EXTENSION)
NOTA_ESPERADOS = "un cambio en ellos lleva /odd-ws:revisar a modo completo"
NOTA_ESPERADOS_CONTROLES = "ninguna regla de capa los chequea"
ID_COBERTURA = "capas-cobertura"
YA_AVISADO = "ya avisado en esta sesión; el cómo lo repite /odd-ws:doctor"
CLAVE_SIN_CAPA = "sin_capa"
CLAVE_PLANTILLAS = "plantillas"
VERSION_DEL_PLUGIN_RE = re.compile(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?")
SUMAR = f"Si son del mismo lenguaje que una capa (por ejemplo, .mjs o .js en una capa ts), súmalos a sus extensions en {NOMBRE}"
SUMAR_A_UNA_CAPA = SUMAR + "; si no, el aviso queda."
CAUSA_COBERTURA = "Un cambio en esos archivos lleva el triaje de /odd-ws:revisar a modo completo, porque no puede clasificarlos."
CAUSA_COBERTURA_CONTROLES = "Ninguna capa cubre esos archivos, así que ninguna regla de capa los chequea."
AYUDA_COBERTURA = f"{CAUSA_COBERTURA} {SUMAR_A_UNA_CAPA}"
AYUDA_COBERTURA_CONTROLES = f"{CAUSA_COBERTURA_CONTROLES} {SUMAR_A_UNA_CAPA}"
RECONOCER_SIN_CAPA = (f"Si van sin capa a propósito (imágenes, recursos, archivos de build), reconócelos una vez en {NOMBRE} con esta "
                      "línea, sin las extensiones que sí son código:")
SUMAR_A_SIN_CAPA = (f'Si van sin capa a propósito (imágenes, recursos, archivos de build), súmalos a la lista "{CLAVE_SIN_CAPA}" que ya '
                    f"tienes en {NOMBRE}, sin las extensiones que sí son código:")
YA_SON_DE_UNA_CAPA = f"Ya hay una capa para esas extensiones, y no cubre esos archivos: si se movieron, corrige su match o sus repos en {NOMBRE}."
SENSIBLES_A_LA_SEGURIDAD = (".rules", ".rego")
NO_VAN_SIN_CAPA = (f'No sumes {{}} a "{CLAVE_SIN_CAPA}": son reglas de seguridad, que deciden quién accede a qué, y ahí ningún aviso '
                   "las vería.")
UNA_CAPA_PARA_LOS_SENSIBLES = (f" Dales una capa propia en {NOMBRE} y vuelve a correr /odd-ws:bootstrap, que crea su skill y su regla "
                               "sin pisar nada.")
SETTINGS_DE_UN_REPO = (".claude/settings.json", ".claude/settings.local.json")
ID_HOOKS_DE_REPOS = "hooks-de-repos"
AYUDA_HOOKS_DE_REPOS = ("Esos hooks corren solo si la sesión arranca en el repo: una sesión abierta en la instancia no los corre. Si los "
                        "necesitas, como un guard o un formateador, abre la sesión en el repo o corre a mano lo que hacen.")
WINDOWS = os.name == "nt"
CARPETA_DEL_REGISTRO = (".odd-ws", "instancias.json")
REGISTRO_A_LA_VISTA = "~/" + "/".join(CARPETA_DEL_REGISTRO)
VERSION_DEL_REGISTRO = 1
MARCA_DE_GIT = ".git"
PREFIJO_DEL_GITDIR = "gitdir: "
NO_ES_INSTANCIA = f"esa carpeta no es una instancia (no tiene {NOMBRE})"
NO_RECLAMA = f"esa instancia no reclama este repo en su {NOMBRE_LOCAL}"
ARREGLO_DEL_REGISTRO = ("corrígelo, o bórralo y corre /odd-ws:doctor en la carpeta de tu instancia, que da el comando para registrar otra vez "
                        "tus repos")
CONFIG_ROTA = "su configuración está rota: %s"
FORMA_DE_UNA_ENTRADA = ("Cada entrada va de la raíz principal de un repo, no de un worktree enlazado, a la raíz de su instancia, las dos "
                        "con ruta absoluta")
CARPETA_DE_ACEPTADAS = (".odd-ws", "aceptadas.json")
ACEPTADAS_A_LA_VISTA = "~/" + "/".join(CARPETA_DE_ACEPTADAS)
SIN_EL_REGISTRO = "Mientras tanto, los hooks no encuentran ninguna instancia por el registro"
TOPE_DE_INVALIDAS_A_LA_VISTA = 3
VERSION_DE_LA_LISTA = 1
UNIDAD_AUSENTE = 1
UNIDAD_DE_RED = 4
DISCOS_MONTADOS = ("/Volumes/", "/media/", "/mnt/", "/run/media/")
EN_CLAUDE_CODE = "odd-ws@odd-workspace-template"
DESDE_QUE_SE_PIDE = "2026-12-26"

Estado = namedtuple("Estado", "tipo raiz config razon")
Ausente = namedtuple("Ausente", "motivo valores")
Cobertura = namedtuple("Cobertura", "aviso detalle ayuda")
Reparto = namedtuple("Reparto", "por_capa sin_capa sin_listar")
Dueno = namedtuple("Dueno", "repo arbol")
Busqueda = namedtuple("Busqueda", "raiz por_registro candidata motivo sin_aceptar", defaults=(None,))
NADA = Busqueda(None, False, None, None)
Registro = namedtuple("Registro", "ruta repos invalidas roto")


class ConfigRota(Exception):
    pass


class CapaReservada(ConfigRota):
    pass


class RegistroRoto(Exception):
    pass


class ListaRota(OSError):
    pass


def inicio_de_sesion(entorno, cwd):
    return rutas.sin_prefijo_largo(entorno.get("CLAUDE_PROJECT_DIR") or cwd)


def canonica(ruta):
    return rutas.plegar(os.path.normcase(rutas.como_unc(ruta) if rutas.en_la_red(ruta) else os.path.realpath(ruta)))


def carpetas_de(config):
    return [config["raiz"], *(arbol for repo in config["repos"].values() for arbol in (repo["path"], *repo.get("worktrees", [])))]


def encontrar_raiz(inicio):
    actual = Path(os.path.abspath(inicio))
    for carpeta in (actual, *actual.parents):
        if (carpeta / NOMBRE).is_file():
            return carpeta
    return None


def _leer_texto_de_git(ruta):
    try:
        return ruta.read_bytes().decode("utf-8").rstrip("\r\n")
    except (OSError, ValueError):
        return None


def _gitdir_de(marca):
    if marca.is_file():
        texto = _leer_texto_de_git(marca)
        if texto is None or not texto.startswith(PREFIJO_DEL_GITDIR):
            return None
        nombrada = texto[len(PREFIJO_DEL_GITDIR):]
        return Path(os.path.normpath(nombrada if os.path.isabs(nombrada) else os.path.join(marca.parent, nombrada)))
    return marca if (marca / "HEAD").is_file() else None


def _carpeta_comun(gitdir):
    commondir = gitdir / "commondir"
    if not commondir.is_file():
        return gitdir
    texto = _leer_texto_de_git(commondir)
    if texto is None:
        return None
    nombrada = texto.split("\0")[0]
    return Path(os.path.normpath(nombrada if os.path.isabs(nombrada) else os.path.join(gitdir, nombrada)))


def raiz_principal(inicio):
    actual = Path(os.path.abspath(inicio))
    for carpeta in (actual, *actual.parents):
        marca = carpeta / MARCA_DE_GIT
        if not marca.is_file() and not (marca / "HEAD").is_file():
            continue
        gitdir = _gitdir_de(marca)
        comun = None if gitdir is None else _carpeta_comun(gitdir)
        if comun is None:
            return None
        return comun.parent if comun.name.lower() == MARCA_DE_GIT else carpeta
    return None


def home_de(entorno):
    valor = entorno.get("USERPROFILE" if WINDOWS else "HOME")
    return Path(valor) if valor else Path.home()


def ruta_del_registro(entorno):
    return home_de(entorno).joinpath(*CARPETA_DEL_REGISTRO)


def _leer_registro(ruta):
    try:
        crudo = ruta.read_bytes()
    except FileNotFoundError:
        return {}
    except OSError as error:
        raise RegistroRoto(f"no se puede leer el registro {ruta} ({error.strerror or error})")
    try:
        datos = json.loads(crudo.decode("utf-8-sig"))
    except ValueError:
        raise RegistroRoto(f"el registro {ruta} es ilegible: no es JSON en UTF-8; {ARREGLO_DEL_REGISTRO}")
    completo = isinstance(datos, dict) and set(datos) == {"version", "repos"}
    version, repos = (datos["version"], datos["repos"]) if completo else (None, None)
    if type(version) is not int or version != VERSION_DEL_REGISTRO or not isinstance(repos, dict):
        raise RegistroRoto(f'el registro {ruta} es ilegible: no tiene la forma {{"version": {VERSION_DEL_REGISTRO}, "repos": '
                           '{"<raíz principal del repo>": "<raíz de la instancia>"}}; ' + ARREGLO_DEL_REGISTRO)
    return repos


def _entrada_valida(clave, valor):
    return os.path.isabs(clave) and isinstance(valor, str) and os.path.isabs(valor)


def leer_registro(entorno):
    ruta = ruta_del_registro(entorno)
    try:
        crudos = _leer_registro(ruta)
    except RegistroRoto as error:
        return Registro(ruta, {}, [], str(error))
    validas = {clave: valor for clave, valor in crudos.items() if _entrada_valida(clave, valor)}
    return Registro(ruta, validas, [clave for clave in crudos if clave not in validas], None)


def entradas_invalidas(registro):
    if not registro.invalidas:
        return None
    vistas = [json.dumps(clave, ensure_ascii=False) for clave in registro.invalidas[:TOPE_DE_INVALIDAS_A_LA_VISTA]]
    sobran = len(registro.invalidas) - len(vistas)
    lista = ", ".join(vistas) + (f" y {sobran} más" if sobran else "")
    if len(registro.invalidas) == 1:
        return f"el registro {registro.ruta} tiene 1 entrada inválida, que se salta: {lista}. {FORMA_DE_UNA_ENTRADA}; corrígela o bórrala"
    return (f"el registro {registro.ruta} tiene {len(registro.invalidas)} entradas inválidas, que se saltan: {lista}. "
            f"{FORMA_DE_UNA_ENTRADA}; corrígelas o bórralas")


def aviso_del_registro(entorno, cwd):
    inicio = inicio_de_sesion(entorno, cwd)
    if encontrar_aceptada(entorno, inicio)[0] is not None or raiz_principal(inicio) is None:
        return None
    registro = leer_registro(entorno)
    if registro.roto is not None:
        return f"{registro.roto}. {SIN_EL_REGISTRO}"
    return entradas_invalidas(registro)


def repo_que_se_movio(entorno, cwd):
    principal, registro = raiz_principal(inicio_de_sesion(entorno, cwd)), leer_registro(entorno)
    if principal is None or not registro.repos or entrada_del_registro(registro.repos, principal) is not None:
        return None
    for clave, instancia in registro.repos.items():
        mismo_nombre = os.path.normcase(os.path.basename(clave)) == os.path.normcase(principal.name)
        if mismo_nombre and not _puede_no_estar_conectada(clave) and not os.path.exists(os.path.join(clave, MARCA_DE_GIT)):
            return clave, instancia
    return None


def _plegada(ruta):
    return rutas.plegar(os.path.normcase(os.path.abspath(ruta)))


def entrada_del_registro(repos, principal):
    claves = {_plegada(clave): clave for clave in repos}
    for forma in (_plegada, canonica):
        clave = claves.get(forma(principal))
        if clave is not None:
            return clave, repos[clave]
    return None


def _escribir_registro(ruta, repos):
    import tempfile

    texto = json.dumps({"version": VERSION_DEL_REGISTRO, "repos": repos}, ensure_ascii=False, indent=2) + "\n"
    temporal, ruta = None, Path(os.path.realpath(ruta))
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporal = tempfile.mkstemp(prefix=ruta.name + ".", suffix=".tmp", dir=ruta.parent)
        with os.fdopen(descriptor, "wb") as archivo:
            archivo.write(texto.encode("utf-8"))
        os.replace(temporal, ruta)
    except OSError as error:
        if temporal is not None:
            try:
                os.unlink(temporal)
            except OSError:
                pass
        raise RegistroRoto(f"no se puede escribir el registro {ruta} ({error.strerror or error})")


def registrar_instancia(entorno, repo, instancia):
    from odd_ws import fallas

    principal = raiz_principal(repo)
    if principal is None:
        raise RegistroRoto(f"{repo} no está en un repo de git, así que no se puede registrar su instancia")
    ruta = ruta_del_registro(entorno)
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise RegistroRoto(f"no se puede escribir el registro {ruta} ({error.strerror or error})")
    with fallas.candado(ruta.with_name(ruta.name + ".candado")) as tomado:
        if not tomado:
            raise RegistroRoto(f"no se tomó el candado del registro {ruta}: otro proceso lo está escribiendo, o no se puede escribir ahí")
        repos = _leer_registro(ruta)
        clave = os.path.realpath(principal)
        propias = {_plegada(principal), _plegada(clave)}
        repos = {otra: valor for otra, valor in repos.items() if not os.path.isabs(otra) or _plegada(otra) not in propias}
        repos[clave] = os.path.abspath(instancia)
        _escribir_registro(ruta, repos)
    return clave


def _leer_aceptadas(ruta):
    from odd_ws import archivos

    try:
        datos = json.loads(archivos.con_paciencia(ruta.read_bytes).decode("utf-8-sig"))
        if datos["version"] != VERSION_DE_LA_LISTA or not isinstance(datos["instancias"], list):
            raise ValueError(datos)
        return [raiz for raiz in datos["instancias"] if isinstance(raiz, str) and os.path.isabs(raiz)]
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, ValueError, KeyError, TypeError):
        raise ListaRota(f"la lista de las instancias que aceptaste, {ruta}, está rota o no se puede leer. Corrígela. Si la borras, se "
                        f"arma sola con todas las de {REGISTRO_A_LA_VISTA}: quita antes de ahí la que no sea tuya")


def lista_rota(entorno):
    try:
        _leer_aceptadas(home_de(entorno).joinpath(*CARPETA_DE_ACEPTADAS))
    except ListaRota as error:
        return str(error)
    return None


def _tipo_de_unidad(ruta):
    unidad = os.path.splitdrive(ruta)[0]
    if not WINDOWS or not unidad:
        return None
    import ctypes

    return UNIDAD_DE_RED if len(unidad) > 2 else ctypes.windll.kernel32.GetDriveTypeW(unidad + "\\")


def _en_red(ruta):
    return _tipo_de_unidad(ruta) == UNIDAD_DE_RED


def _puede_no_estar_conectada(ruta):
    return _tipo_de_unidad(ruta) in (UNIDAD_AUSENTE, UNIDAD_DE_RED) or not WINDOWS and ruta.startswith(DISCOS_MONTADOS)


def _las_de_antes(entorno):
    from odd_ws.hosts import claude_code

    repos = leer_registro(entorno).repos
    anotadas, de_codigo = list(repos.values()), {_plegada(repo) for repo in repos}
    try:
        instalados = claude_code.raiz_de_plugins(entorno, home_de(entorno)) / claude_code.INSTALADOS
        anotadas += [entrada["projectPath"] for entrada in json.loads(instalados.read_text(encoding="utf-8-sig"))["plugins"][EN_CLAUDE_CODE]
                     if entrada["scope"] == "project" and entrada["installedAt"] < DESDE_QUE_SE_PIDE
                     and _plegada(entrada["projectPath"]) not in de_codigo]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return [os.path.realpath(raiz) for raiz in anotadas if isinstance(raiz, str) and os.path.isabs(raiz) and not _en_red(raiz)
            and os.path.isfile(os.path.join(raiz, NOMBRE))]


def aceptar(entorno, *raices):
    from odd_ws import archivos, fallas

    ruta = home_de(entorno).joinpath(*CARPETA_DE_ACEPTADAS)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with fallas.candado(ruta.with_name(ruta.name + ".candado")) as tomado:
        if not tomado:
            raise OSError(f"no se tomó el candado de {ruta}: otro proceso la está escribiendo, o no se puede escribir ahí")
        lista = _leer_aceptadas(ruta)
        previas = _las_de_antes(entorno) if lista is None else lista
        nuevas = list({_plegada(raiz): raiz for raiz in (*previas, *map(os.path.realpath, raices))}.values())
        if nuevas != lista:
            texto = json.dumps({"version": VERSION_DE_LA_LISTA, "instancias": nuevas}, ensure_ascii=False, indent=2) + "\n"
            archivos.reemplazar(ruta, texto.encode("utf-8"))
    return nuevas


def _es_una_de(raiz, instancias):
    propias = {_plegada(raiz), canonica(raiz)}
    return any(_plegada(instancia) in propias for instancia in instancias)


def _aceptadas(entorno, anotar=True):
    try:
        lista = _leer_aceptadas(home_de(entorno).joinpath(*CARPETA_DE_ACEPTADAS))
        if lista is None:
            lista = aceptar(entorno) if anotar else _las_de_antes(entorno)
        return lista
    except ListaRota:
        return []
    except OSError:
        return _las_de_antes(entorno)


def aceptada(entorno, raiz, anotar=True):
    return _es_una_de(raiz, _aceptadas(entorno, anotar))


def _candidata(inicio, entorno):
    registro = leer_registro(entorno)
    if registro.roto is not None:
        raise RegistroRoto(registro.roto)
    if not registro.repos:
        return None
    principal = raiz_principal(inicio)
    if principal is None:
        return None
    entrada = entrada_del_registro(registro.repos, principal)
    return None if entrada is None else entrada[1]


def _confirmar(candidata, inicio):
    if not (Path(candidata) / NOMBRE).is_file():
        return NO_ES_INSTANCIA
    try:
        config, ausentes = lo_que_hay(candidata)
    except ConfigRota as error:
        return CONFIG_ROTA % error
    if repo_de(inicio, config) is not None:
        return None
    return CONFIG_ROTA % "; ".join(ausente.motivo for ausente in ausentes.values()) if ausentes else NO_RECLAMA


def con_la_config_rota(busqueda):
    return None if busqueda.motivo in (None, NO_ES_INSTANCIA, NO_RECLAMA) else Path(os.path.abspath(busqueda.candidata))


def encontrar_aceptada(entorno, inicio, anotar=True):
    aceptadas, sin_aceptar, raiz = _aceptadas(entorno, anotar), None, encontrar_raiz(inicio)
    while raiz is not None and not _es_una_de(raiz, aceptadas):
        sin_aceptar = sin_aceptar or raiz
        raiz = encontrar_raiz(raiz.parent) if raiz.parent != raiz else None
    return raiz, sin_aceptar


def _es_worktree_de(carpeta, raiz):
    principal = raiz_principal(carpeta) if (carpeta / MARCA_DE_GIT).is_file() else None
    return principal is not None and canonica(principal) == canonica(raiz_principal(raiz) or raiz)


def worktree_de(raiz, cwd):
    carpeta = encontrar_raiz(cwd)
    return carpeta if carpeta is not None and canonica(carpeta) != canonica(raiz) and _es_worktree_de(carpeta, raiz) else None


def buscar_instancia(entorno, cwd, anotar=True):
    inicio = inicio_de_sesion(entorno, cwd)
    raiz, sin_aceptar = encontrar_aceptada(entorno, inicio, anotar)
    if raiz is not None:
        return Busqueda(raiz, False, None, None, None if sin_aceptar is None or _es_worktree_de(sin_aceptar, raiz) else sin_aceptar)
    ninguna = NADA._replace(sin_aceptar=sin_aceptar)
    try:
        candidata = _candidata(inicio, entorno)
        if candidata is None:
            return ninguna
        if (Path(candidata) / NOMBRE).is_file() and not aceptada(entorno, candidata, anotar):
            return ninguna._replace(sin_aceptar=sin_aceptar or Path(os.path.abspath(candidata)))
        motivo = _confirmar(candidata, inicio)
    except Exception:
        return ninguna
    if motivo is None:
        return Busqueda(Path(os.path.abspath(candidata)), True, None, None, sin_aceptar)
    return ninguna._replace(candidata=candidata, motivo=motivo)


def _leer_objeto(ruta):
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError) as error:
        raise ConfigRota(f"{ruta.name} no se puede leer como JSON: {error}")
    if not isinstance(datos, dict):
        raise ConfigRota(f"{ruta.name} debe ser un objeto JSON")
    return datos


def _version(config):
    version = config.get("schema_version")
    if isinstance(version, bool) or version != VERSION_SOPORTADA:
        raise ConfigRota(f"schema_version {version!r} no es la que entiende este plugin ({VERSION_SOPORTADA})")
    return version


def _molde(valor, donde):
    if valor not in MOLDES:
        raise ConfigRota(f"{donde} {valor!r} no es válido (repo | propio)")
    return valor


def _objeto(valor, donde, forma="un objeto JSON"):
    if valor is not None and not isinstance(valor, dict):
        raise ConfigRota(f"{donde} debe ser {forma}, no {valor!r}")
    return valor or {}


def _banderas(config):
    repos = config.get("repos") or {}
    if not isinstance(repos, dict):
        raise ConfigRota("repos debe ser un objeto con un repo por clave")
    for clave, valores in repos.items():
        valores = _objeto(valores, f"repos.{clave}")
        if "agent_readonly" in valores and not isinstance(valores["agent_readonly"], bool):
            raise ConfigRota(f"repos.{clave}.agent_readonly debe ser true o false, no {valores['agent_readonly']!r}")


def _repos(config, local):
    _banderas(config)
    rutas = _objeto(local.get("repos"), f"repos de {NOMBRE_LOCAL}", 'un objeto {"<repo>": {"path": "<su carpeta>"}}')
    repos, ausentes = {}, {}
    for clave, valores in (config.get("repos") or {}).items():
        ruta = _objeto(rutas.get(clave), f"repos.{clave} de {NOMBRE_LOCAL}", 'un objeto {"path": "<su carpeta>"}').get("path")
        if ruta and not isinstance(ruta, str):
            raise ConfigRota(f"repos.{clave}.path de {NOMBRE_LOCAL} debe ser un texto, no {ruta!r}")
        if not ruta:
            ausentes[clave] = Ausente(f"falta la ruta del repo {clave!r} en {NOMBRE_LOCAL}", valores or {})
        elif not os.path.isdir(ruta):
            ausentes[clave] = Ausente(f"la ruta del repo {clave!r} no existe: {ruta}", valores or {})
        else:
            repos[clave] = {**(valores or {}), "path": ruta, "worktrees": _worktrees(ruta)}
    return repos, ausentes


def _worktrees(ruta):
    registro = Path(ruta) / ".git" / "worktrees"
    try:
        entradas = sorted(registro.iterdir())
    except OSError:
        return []
    arboles = []
    for entrada in entradas:
        try:
            texto = (entrada / "gitdir").read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            continue
        if not texto:
            continue
        gitdir = texto if os.path.isabs(texto) else os.path.join(entrada, texto)
        arbol = os.path.dirname(os.path.normpath(gitdir))
        if os.path.isdir(arbol):
            arboles.append(arbol)
    return arboles


def _globs(capa, nombre, campo):
    if campo not in capa:
        return
    valor = capa[campo]
    if campo == "workshop" and valor in (None, []):
        return
    if not isinstance(valor, list) or not valor or not all(isinstance(p, str) and p for p in valor):
        raise ConfigRota(f"layers.{nombre}.{campo} debe ser una lista de globs no vacíos")
    for patron in valor:
        try:
            _glob_a_regex(patron)
        except re.error as error:
            raise ConfigRota(f"layers.{nombre}.{campo}: el glob {patron!r} no es válido ({error})")


def _linea_base(capa, nombre, repos):
    if "workshop_baseline" not in capa:
        return
    base = capa["workshop_baseline"]
    donde = f"layers.{nombre}.workshop_baseline"
    if not isinstance(base, dict) or set(base) - {"repo", "under", "strip_prefix"}:
        raise ConfigRota(f"{donde} debe ser un objeto con repo y, opcionales, under y strip_prefix")
    if not isinstance(base.get("repo"), str) or base["repo"] not in repos:
        raise ConfigRota(f"{donde}.repo {base.get('repo')!r} no está declarado en repos")
    if "under" in base:
        under = base["under"]
        if not isinstance(under, str) or not under or under.startswith("/") or "\\" in under or ":" in under or ".." in under.split("/"):
            raise ConfigRota(f"{donde}.under {under!r} debe ser una carpeta relativa al repo, con /")
    if "strip_prefix" in base and (not isinstance(base["strip_prefix"], str) or not base["strip_prefix"]):
        raise ConfigRota(f"{donde}.strip_prefix debe ser un texto no vacío")


def _cierre_de_clase(parte, i):
    j = i + 1
    if j < len(parte) and parte[j] in "!^":
        j += 1
    if j < len(parte) and parte[j] == "]":
        j += 1
    return parte.find("]", j)


def _segmento(parte):
    salida, i = [], 0
    while i < len(parte):
        letra = parte[i]
        if letra == "*":
            salida.append("[^/]*")
        elif letra == "?":
            salida.append("[^/]")
        elif letra == "[" and _cierre_de_clase(parte, i) != -1:
            fin = _cierre_de_clase(parte, i)
            inicio = i + 1
            negada = parte[inicio] in "!^"
            clase = parte[inicio + 1 if negada else inicio:fin]
            clase = "".join("\\" + ch if ch in "\\[]&~|^" else ch for ch in clase)
            salida.append("[%s%s]" % ("^/" if negada else "", clase))
            i = fin
        else:
            salida.append(re.escape(letra))
        i += 1
    return "".join(salida)


@lru_cache(maxsize=256)
def _glob_a_regex(patron):
    partes = patron.split("/")
    salida = []
    for i, parte in enumerate(partes):
        ultima = i == len(partes) - 1
        if parte == "**":
            salida.append(".*" if ultima else "(?:[^/]*/)*")
        else:
            salida.append(_segmento(parte) + ("" if ultima else "/"))
    return re.compile("".join(salida), re.IGNORECASE | re.DOTALL)


def coincide(ruta, patron):
    return _glob_a_regex(patron).fullmatch(ruta) is not None


def _capas(config, repos, molde):
    capas = config.get("layers")
    if not isinstance(capas, dict) or not capas:
        raise ConfigRota("layers debe declarar al menos una capa")
    for nombre, capa in capas.items():
        if nombre == convencion.CAPA_SIN_CAPA:
            raise CapaReservada(f"layers.{nombre}: el nombre «{nombre}» está reservado para writer-{nombre}, el writer de los archivos "
                                "que no son de ninguna capa; ponle otro nombre a la capa")
        if nombre == convencion.ANTES_DEL_CODIGO:
            raise CapaReservada(f"layers.{nombre}: el nombre «{nombre}» está reservado para el primer toque de lo que los criterios "
                                "piden antes del código; ponle otro nombre a la capa")
        if not isinstance(capa, dict):
            raise ConfigRota(f"layers.{nombre} debe ser un objeto")
        extensiones = capa.get("extensions")
        if not isinstance(extensiones, list) or not extensiones or not all(isinstance(e, str) and len(e) > 1 and e.startswith(".") for e in extensiones):
            raise ConfigRota(f"layers.{nombre}.extensions debe ser una lista de extensiones con punto")
        propios = capa.get("repos") or []
        if not isinstance(propios, list) or not all(isinstance(clave, str) for clave in propios):
            raise ConfigRota(f"layers.{nombre}.repos debe ser una lista de claves de repo")
        for clave in propios:
            if clave not in repos:
                raise ConfigRota(f"layers.{nombre} usa el repo {clave!r}, que no está declarado en repos")
        _molde(capa.get("mold_source", molde), f"layers.{nombre}.mold_source")
        _globs(capa, nombre, "workshop")
        _globs(capa, nombre, "match")
        _linea_base(capa, nombre, repos)
        if "rule_prefix" in capa:
            prefijo = capa["rule_prefix"]
            if not isinstance(prefijo, str) or not PREFIJO_RE.fullmatch(prefijo):
                raise ConfigRota(f"layers.{nombre}.rule_prefix {prefijo!r} debe ser mayúsculas y dígitos, empezando por letra")
            duenos = [otra for otra, datos in capas.items() if otra != nombre and isinstance(datos, dict) and datos.get("rule_prefix") == prefijo]
            if duenos:
                raise ConfigRota(f"layers.{nombre}.rule_prefix {prefijo!r} ya lo usa layers.{duenos[0]}")
    return capas


def _ruta_de_conocimiento(valor, donde):
    if not isinstance(valor, str) or not valor or valor.startswith("/") or "\\" in valor or ":" in valor or ".." in valor.split("/"):
        raise ConfigRota(f"{donde} debe ser una ruta relativa a la raíz de la instancia, con /")
    return posixpath.normpath(valor)


def _lista_de_textos(valor, donde):
    if not isinstance(valor, list) or not all(isinstance(t, str) and t.strip() and t == t.strip() for t in valor):
        raise ConfigRota(f"{donde} debe ser una lista de textos no vacíos y sin espacios en los bordes")
    return list(valor)


def _conocimiento(config):
    seccion = config.get("knowledge", {})
    if not isinstance(seccion, dict):
        raise ConfigRota("knowledge debe ser un objeto con las claves " + ", ".join(CLAVES_DE_CONOCIMIENTO))
    desconocidas = sorted(set(seccion).difference(CLAVES_DE_CONOCIMIENTO, CLAVES_DE_CONOCIMIENTO_SIN_USO))
    if desconocidas:
        raise ConfigRota(f"knowledge.{desconocidas[0]} no es una clave conocida ({', '.join(CLAVES_DE_CONOCIMIENTO)})")
    docs = _ruta_de_conocimiento(seccion["docs"], "knowledge.docs") if "docs" in seccion else None
    indice = _ruta_de_conocimiento(seccion["index"], "knowledge.index") if "index" in seccion else INDICE_POR_DEFECTO
    tope = seccion.get("index_max_lines", TOPE_DEL_INDICE_POR_DEFECTO)
    if isinstance(tope, bool) or not isinstance(tope, int) or tope <= 0:
        raise ConfigRota(f"knowledge.index_max_lines debe ser un entero mayor que 0, no {tope!r}")
    escaneo = _lista_de_textos(seccion.get("scan", []), "knowledge.scan")
    for patron in escaneo:
        try:
            _glob_a_regex(patron)
        except re.error as error:
            raise ConfigRota(f"knowledge.scan: el glob {patron!r} no es válido ({error})")
    cantidades = _lista_de_textos(seccion.get("quantities", []), "knowledge.quantities")
    return {"docs": docs, "index": indice, "index_max_lines": tope, "scan": escaneo, "quantities": cantidades}


def capas(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    molde = _molde(_objeto(config.get("defaults"), "defaults").get("mold_source", "repo"), "defaults.mold_source")
    _banderas(config)
    return _capas(config, config.get("repos") or {}, molde)


def conocimiento(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return _conocimiento(config)


def hosts_de(config):
    if "hosts" not in config:
        return list(HOSTS_POR_DEFECTO)
    valor = config["hosts"]
    conocidos = ", ".join(registro_de_hosts.NOMBRES)
    if not isinstance(valor, list) or not valor or not all(isinstance(nombre, str) for nombre in valor):
        raise ConfigRota(f"hosts debe ser una lista no vacía de nombres de host ({conocidos})")
    vistos = []
    for nombre in valor:
        if nombre not in registro_de_hosts.NOMBRES:
            raise ConfigRota(f"hosts: {nombre!r} no es un host conocido ({conocidos})")
        if nombre in vistos:
            raise ConfigRota(f"hosts: {nombre!r} está repetido")
        vistos.append(nombre)
    return vistos


def hosts(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return hosts_de(config)


def hooks_apagados_de(config):
    if CLAVE_DE_HOOKS_APAGADOS not in config:
        return []
    valor = config[CLAVE_DE_HOOKS_APAGADOS]
    conocidos = ", ".join(HOOKS)
    if not isinstance(valor, list) or not all(isinstance(nombre, str) for nombre in valor):
        raise ConfigRota(f"{CLAVE_DE_HOOKS_APAGADOS} debe ser una lista de nombres de hook ({conocidos})")
    vistos = []
    for nombre in valor:
        if nombre not in HOOKS:
            raise ConfigRota(f"{CLAVE_DE_HOOKS_APAGADOS}: {nombre!r} no es un hook conocido ({conocidos})")
        if nombre in vistos:
            raise ConfigRota(f"{CLAVE_DE_HOOKS_APAGADOS}: {nombre!r} está repetido")
        vistos.append(nombre)
    return vistos


def hooks_apagados(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return hooks_apagados_de(config)


def hook_apagado(raiz, nombre):
    if raiz is None:
        return False
    try:
        return nombre in hooks_apagados(raiz)
    except ConfigRota:
        return False


def sin_capa_de(config):
    if CLAVE_SIN_CAPA not in config:
        return []
    valor = config[CLAVE_SIN_CAPA]
    if not isinstance(valor, list) or not all(isinstance(e, str) and len(e) > 1 and e.startswith(".") for e in valor):
        raise ConfigRota(f'{CLAVE_SIN_CAPA} debe ser una lista de extensiones con punto (por ejemplo, [".png", ".xml"])')
    return list(valor)


def sin_capa(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return sin_capa_de(config)


def plantillas_de(config):
    if CLAVE_PLANTILLAS not in config:
        return None
    valor = config[CLAVE_PLANTILLAS]
    if not isinstance(valor, str) or VERSION_DEL_PLUGIN_RE.fullmatch(valor) is None:
        raise ConfigRota(f'{CLAVE_PLANTILLAS} debe ser la versión del plugin con que se copiaron las plantillas de la instancia '
                         f'(X.Y.Z, por ejemplo "0.14.0"), no {valor!r}')
    return valor


def plantillas(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return plantillas_de(config)


def perfil_de(config):
    if CLAVE_DE_PERFIL not in config:
        return COMPLETO
    valor = config[CLAVE_DE_PERFIL]
    if not isinstance(valor, str) or valor not in PERFILES:
        raise ConfigRota(f"{CLAVE_DE_PERFIL} {valor!r} no es válido ({' | '.join(PERFILES)})")
    return valor


def perfil(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return perfil_de(config)


def es_controles(raiz):
    if raiz is None:
        return False
    try:
        return perfil(raiz) == CONTROLES
    except ConfigRota:
        return False


def porque_al_editar_de(config):
    if CLAVE_DEL_PORQUE not in config:
        return PORQUE_POR_DEFECTO
    valor = config[CLAVE_DEL_PORQUE]
    if valor == PORQUE_RETIRADO:
        return PORQUE_INDICE
    if not isinstance(valor, str) or valor not in MODOS_DEL_PORQUE:
        raise ConfigRota(f"{CLAVE_DEL_PORQUE} {valor!r} no es válido ({' | '.join(MODOS_DEL_PORQUE)})")
    return valor


def porque_al_editar(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return porque_al_editar_de(config)


def modo_del_porque(raiz):
    if raiz is None:
        return PORQUE_POR_DEFECTO
    try:
        return porque_al_editar(raiz)
    except ConfigRota:
        return PORQUE_POR_DEFECTO


def tickets_de(config):
    if CLAVE_DE_TICKETS not in config:
        return None
    seccion = config[CLAVE_DE_TICKETS]
    if not isinstance(seccion, dict) or set(seccion) != {"prefix"}:
        raise ConfigRota("tickets debe ser un objeto con una sola clave, prefix")
    prefijo = seccion["prefix"]
    if not isinstance(prefijo, str) or PREFIJO_DE_TICKETS_RE.fullmatch(prefijo) is None:
        raise ConfigRota(f"tickets.prefix debe empezar por una letra y seguir con letras, números o guion bajo (hasta 32), no {prefijo!r}")
    return prefijo


def prefijo_de_tickets(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return tickets_de(config)


def aprobacion_de_commits(config):
    valor = config.get("ask_before_commit", False)
    if not isinstance(valor, bool):
        raise ConfigRota(f"ask_before_commit debe ser true o false, no {valor!r}")
    return valor


def pide_aprobar_commits(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return aprobacion_de_commits(config)


def propios_de(config):
    repos = config.get("repos") or {}
    if not isinstance(repos, dict):
        raise ConfigRota("repos debe ser un objeto con un repo por clave")
    propios = []
    for clave, valores in repos.items():
        if not isinstance(valores, dict) or "own" not in valores:
            continue
        if not isinstance(valores["own"], bool):
            raise ConfigRota(f"repos.{clave}.own debe ser true o false, no {valores['own']!r}")
        if valores["own"] and valores.get("agent_readonly") is True:
            raise ConfigRota(f"repos.{clave} no puede ser own y agent_readonly a la vez: own deja que el agente cree su worktree, "
                             "y agent_readonly le prohíbe escribir con git")
        if valores["own"]:
            propios.append(clave)
    return propios


def repos_propios(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return propios_de(config)


def _archivo_local(ruta, donde):
    if any(caracter in ruta for caracter in "\0\n\r"):
        raise ConfigRota(f"{donde}: {ruta!r} trae un carácter nulo o un salto de línea; escribe solo el nombre del archivo")
    if not ruta.strip():
        raise ConfigRota(f"{donde}: una ruta vacía no nombra ningún archivo; quítala o escribe el nombre del archivo")
    if ruta.startswith(("/", "\\", "~/", "~\\")) or ruta == "~" or ":" in ruta:
        raise ConfigRota(f'{donde}: {ruta!r} es una ruta de la máquina; escribe la ruta relativa al repo (por ejemplo, ".env")')
    if "\\" in ruta:
        raise ConfigRota(f"{donde}: {ruta!r} usa \\; separa las carpetas con /")
    if ".." in ruta.split("/"):
        raise ConfigRota(f"{donde}: {ruta!r} sale del repo con ..; nombra un archivo dentro del repo")
    if posixpath.normpath(ruta) == ".":
        raise ConfigRota(f"{donde}: {ruta!r} nombra la raíz del repo, no un archivo; escribe el nombre del archivo")


def archivos_locales_de(config):
    repos = config.get("repos") or {}
    if not isinstance(repos, dict):
        raise ConfigRota("repos debe ser un objeto con un repo por clave")
    locales = {}
    for clave, valores in repos.items():
        if not isinstance(valores, dict) or CLAVE_DE_ARCHIVOS_LOCALES not in valores:
            continue
        donde = f"repos.{clave}.{CLAVE_DE_ARCHIVOS_LOCALES}"
        valor = valores[CLAVE_DE_ARCHIVOS_LOCALES]
        if not isinstance(valor, list) or not all(isinstance(ruta, str) for ruta in valor):
            raise ConfigRota(f'{donde} debe ser una lista de rutas relativas al repo, con / (por ejemplo, [".env"])')
        for ruta in valor:
            _archivo_local(ruta, donde)
        locales[clave] = list(valor)
    return locales


def archivos_locales(raiz):
    config = _leer_objeto(Path(raiz) / NOMBRE)
    _version(config)
    return archivos_locales_de(config)


def cargar(raiz):
    config, ausentes = _leer(raiz)
    if ausentes:
        raise ConfigRota(next(iter(ausentes.values())).motivo)
    return config


def lo_que_hay(raiz):
    config, ausentes = _leer(raiz)
    if ausentes and not config["repos"]:
        raise ConfigRota(next(iter(ausentes.values())).motivo)
    return config, ausentes


def _leer(raiz):
    raiz = Path(raiz)
    config = _leer_objeto(raiz / NOMBRE)
    version = _version(config)
    ruta_local = raiz / NOMBRE_LOCAL
    local = _leer_objeto(ruta_local) if ruta_local.is_file() else {}
    molde = _molde(_objeto(config.get("defaults"), "defaults").get("mold_source", "repo"), "defaults.mold_source")
    repos, ausentes = _repos(config, local)
    capas = _capas(config, {**repos, **ausentes}, molde)
    if ausentes:
        capas = {nombre: {**capa, "repos": [clave for clave in capa.get("repos") or [] if clave in repos]} for nombre, capa in capas.items()}
    return {"raiz": str(raiz), "schema_version": version, "defaults": {"mold_source": molde}, "repos": repos, "layers": capas}, ausentes


def estado(inicio):
    raiz = encontrar_raiz(inicio)
    if raiz is None:
        return Estado("ausente", None, None, None)
    try:
        config, ausentes = lo_que_hay(raiz)
        return Estado("ok", str(raiz), config, "; ".join(ausente.motivo for ausente in ausentes.values()) or None)
    except ConfigRota as error:
        return Estado("rota", str(raiz), None, str(error))


def _dentro(ruta, carpeta):
    try:
        return os.path.commonpath([ruta, carpeta]) == carpeta
    except ValueError:
        return False


def _reclama(capa, extension):
    return extension in (e.lower() for e in capa["extensions"])


def _relativa(archivo, carpeta):
    try:
        return Path(os.path.relpath(archivo, carpeta)).as_posix()
    except ValueError:
        return None


def _dueno(archivo, config):
    for clave, repo in config["repos"].items():
        arboles = [(canonica(r), r) for r in [repo["path"], *repo.get("worktrees", [])]]
        arboles = [par for par in arboles if _dentro(archivo, par[0])]
        if arboles:
            canonico, arbol = max(arboles, key=lambda par: len(par[0]))
            return clave, canonico, arbol
    return None


def repo_de(ruta, config):
    dueno = _dueno(canonica(ruta), config)
    return None if dueno is None else Dueno(dueno[0], dueno[2])


def clasificar(ruta, config):
    archivo = canonica(ruta)
    extension = os.path.splitext(archivo)[1].lower()
    dueno = _dueno(archivo, config)
    if dueno is not None:
        clave, arbol, _ = dueno
        relativa = _relativa(archivo, arbol)
        if relativa is None:
            return None
        for nombre, capa in config["layers"].items():
            if clave in (capa.get("repos") or []) and _reclama(capa, extension):
                if "match" not in capa or any(coincide(relativa, patron) for patron in capa["match"]):
                    return (nombre, clave)
        return None
    raiz = canonica(config["raiz"])
    relativa = _relativa(archivo, raiz) if _dentro(archivo, raiz) else None
    if relativa is not None:
        for nombre, capa in config["layers"].items():
            if _reclama(capa, extension) and any(coincide(relativa, patron) for patron in capa.get("workshop") or []):
                return (nombre, "taller")
    return None


def contar_extensiones(rutas):
    cuenta = {}
    for ruta in rutas:
        clave = os.path.splitext(ruta)[1].lower() or SIN_EXTENSION
        cuenta[clave] = cuenta.get(clave, 0) + 1
    return cuenta


def _ordenadas(cuenta):
    return sorted(cuenta.items(), key=lambda par: (-par[1], par[0]))


def lista_de_extensiones(cuenta):
    ordenadas = _ordenadas(cuenta)
    lista = ", ".join("%s (%d)" % par for par in ordenadas[:TOPE_DE_EXTENSIONES])
    resto = " y %d más" % (len(ordenadas) - TOPE_DE_EXTENSIONES) if len(ordenadas) > TOPE_DE_EXTENSIONES else ""
    return lista + resto


def ayuda_de_cobertura(cuenta, sin_capa=(), controles=False, capas=None):
    de_una_capa = {extension.lower() for capa in (capas or {}).values() for extension in capa["extensions"]}
    listadas = de_una_capa.union(extension.lower() for extension in sin_capa)
    faltan = [clave for clave, _ in _ordenadas(cuenta) if clave.startswith(".") and clave not in listadas]
    sensibles = [clave for clave in faltan if clave in SENSIBLES_A_LA_SEGURIDAD]
    if not faltan and de_una_capa.intersection(cuenta):
        return f"{CAUSA_COBERTURA_CONTROLES if controles else CAUSA_COBERTURA} {YA_SON_DE_UNA_CAPA}"
    ayuda = _ayuda_para_sin_capa([clave for clave in faltan if clave not in sensibles], sin_capa, controles)
    if not sensibles:
        return ayuda
    return f"{ayuda} {NO_VAN_SIN_CAPA.format(' ni '.join(sensibles))}" + (UNA_CAPA_PARA_LOS_SENSIBLES if controles else "")


def _ayuda_para_sin_capa(nuevas, sin_capa, controles):
    if not nuevas:
        return AYUDA_COBERTURA_CONTROLES if controles else AYUDA_COBERTURA
    if sin_capa:
        propuesta = f"{SUMAR_A_SIN_CAPA} " + json.dumps(nuevas, ensure_ascii=False)[1:-1]
    else:
        propuesta = f'{RECONOCER_SIN_CAPA} "{CLAVE_SIN_CAPA}": ' + json.dumps(nuevas, ensure_ascii=False)
    return f"{CAUSA_COBERTURA_CONTROLES if controles else CAUSA_COBERTURA} {SUMAR}. {propuesta}"


def repartir(config, versionados):
    de_una_capa = {extension.lower() for capa in config["layers"].values() for extension in capa["extensions"]}
    por_capa, sin_capa, sin_listar = {}, [], set()
    for clave, repo in config["repos"].items():
        relativas = versionados(repo["path"])
        if relativas is None:
            sin_listar.add(clave)
        for relativa in relativas or ():
            extension = os.path.splitext(relativa)[1].lower()
            suya = clasificar(os.path.join(repo["path"], relativa), config) if extension in de_una_capa else None
            if suya is not None:
                por_capa.setdefault(suya[0], []).append(relativa)
            elif extension not in EXTENSIONES_DE_DOCS:
                sin_capa.append(relativa)
    return Reparto(por_capa, contar_extensiones(sin_capa), sin_listar)


def cobertura_de_los_repos(config, versionados, controles=False, sin_capa=()):
    return cobertura_del_reparto(config, repartir(config, versionados), controles, sin_capa)


def cobertura_del_reparto(config, reparto, controles, sin_capa):
    cuenta = reparto.sin_capa
    if not cuenta:
        return None
    esperadas = set(ESPERADOS_SIN_CAPA) | {extension.lower() for extension in sin_capa}
    no_esperadas = {clave: n for clave, n in cuenta.items() if clave not in esperadas}
    if no_esperadas:
        return Cobertura(True, "extensiones versionadas sin capa: " + lista_de_extensiones(no_esperadas),
                         ayuda_de_cobertura(no_esperadas, sin_capa, controles, config["layers"]))
    nota = NOTA_ESPERADOS_CONTROLES if controles else NOTA_ESPERADOS
    return Cobertura(False, f"sin capa y esperados: {lista_de_extensiones(cuenta)}; {nota}", "")


def _declara_hooks(ruta):
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    return isinstance(datos, dict) and isinstance(datos.get("hooks"), dict) and bool(datos["hooks"])


def declara_claude_code(raiz):
    try:
        return registro_de_hosts.FUENTE in hosts_de(_leer_objeto(Path(raiz) / NOMBRE))
    except ConfigRota:
        return False


def _hooks_del_repo(carpeta, host):
    if host == registro_de_hosts.FUENTE:
        return [nombre for nombre in SETTINGS_DE_UN_REPO if _declara_hooks(Path(carpeta) / nombre)]
    return registro_de_hosts.adaptador(host).hooks_del_repo(carpeta)


def archivos_de_hooks_de_un_repo(hosts):
    return [nombre for host in hosts
            for nombre in (SETTINGS_DE_UN_REPO if host == registro_de_hosts.FUENTE else registro_de_hosts.adaptador(host).HOOKS_DE_UN_REPO)]


def hooks_de_los_repos(config, hosts=(registro_de_hosts.FUENTE,)):
    con_hooks = []
    for clave, repo in config["repos"].items():
        archivos = [nombre for host in hosts for nombre in _hooks_del_repo(repo["path"], host)]
        if archivos:
            con_hooks.append(f"{clave} ({', '.join(archivos)})")
    return "repos con hooks propios: " + ", ".join(con_hooks) if con_hooks else None
