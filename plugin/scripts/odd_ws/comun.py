import contextlib
import importlib.util
import json
import math
import os
import posixpath
import re
import sys
from collections import namedtuple

from odd_ws import fallas, rutas
from odd_ws.capas import BITACORA
from odd_ws.eventos import POSIX, POWERSHELL, Bloquear, Contexto, Permitir, Preguntar, replace

COMANDO_RUTAS_DE_HOOKS = ("rev-parse", "--git-path", "hooks", "--git-dir", "--git-common-dir")
DecisionDeHooks = namedtuple("DecisionDeHooks", "puede motivo carpeta", defaults=(None,))

ID_RE = re.compile(r"[A-Za-z0-9_-]{1,128}")
FOTO_RE = re.compile(r"([0-9a-f]{40})\.(foto|nuevo)")
DIALECTOS = (POSIX, POWERSHELL)
SILENCIO = (0, "", b"")
PLAZO_POR_DEFECTO = 8
SIN_ACEPTAR = "%s trae una instancia de odd-ws que esta máquina no ha aceptado. Si confías en ella, acéptala con /odd-ws:doctor"
MARGEN_DEL_PLAZO = 0.5
SIN_PROMPTS = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": ""}
HOST_POR_DEFECTO = "claude-code"
PRECEDENCIA = (Bloquear, Preguntar, Contexto)
CABECERA_DEL_BYTECODE = 16
_BUSQUEDAS = None
if os.name == "nt":
    os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"

VARIABLES_DE_REPO_GIT = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT",
    "GIT_OBJECT_DIRECTORY", "GIT_DIR", "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE",
    "GIT_INDEX_FILE", "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE", "GIT_PREFIX",
    "GIT_SHALLOW_FILE", "GIT_COMMON_DIR",
)


CONFIG_DEL_GIT_PROPIO = (("diff.autoRefreshIndex", "false"), ("safe.bareRepository", "explicit"))


def entorno_git(base=None):
    origen = os.environ if base is None else base
    env = {k: v for k, v in origen.items() if k not in VARIABLES_DE_REPO_GIT}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_CONFIG_COUNT"] = str(len(CONFIG_DEL_GIT_PROPIO))
    for n, (clave, valor) in enumerate(CONFIG_DEL_GIT_PROPIO):
        env["GIT_CONFIG_KEY_%d" % n], env["GIT_CONFIG_VALUE_%d" % n] = clave, valor
    return env


def _ruta_de_git(texto, raiz):
    ruta = texto.strip()
    return os.path.normpath(ruta if os.path.isabs(ruta) else os.path.join(str(raiz), ruta))


def _misma_carpeta(a, b):
    from config_loader import canonica

    return canonica(a) == canonica(b)


def decidir_hooks(raiz, salida):
    lineas = [linea for linea in (salida or "").splitlines() if linea.strip()]
    if len(lineas) != 3:
        return DecisionDeHooks(False, "git no dijo dónde están los hooks del repo")
    carpeta, git_dir, git_comun = (_ruta_de_git(linea, raiz) for linea in lineas)
    if not _misma_carpeta(git_dir, git_comun):
        return DecisionDeHooks(False, "la raíz es un worktree enlazado y --local cambiaría la config de todos sus checkouts", carpeta)
    try:
        with os.scandir(carpeta) as entradas:
            propios = sorted(entrada.name for entrada in entradas if not entrada.name.endswith(".sample"))
    except FileNotFoundError:
        propios = []
    except OSError as error:
        return DecisionDeHooks(False, f"no se puede leer la carpeta de hooks {carpeta} ({error.strerror or error})", carpeta)
    if propios:
        return DecisionDeHooks(False, f"hay hooks propios en {carpeta} ({', '.join(propios)}), que dejarían de correr", carpeta)
    return DecisionDeHooks(True, "", carpeta)


def plazo_de(argv):
    try:
        valor = float(argv[argv.index("--plazo") + 1])
    except (ValueError, IndexError):
        return PLAZO_POR_DEFECTO
    return valor if math.isfinite(valor) and valor > 0 else PLAZO_POR_DEFECTO


def host_de(argv):
    for posicion, argumento in enumerate(argv):
        if argumento.startswith("--host="):
            return argumento[len("--host="):] or None
        if argumento == "--host":
            return argv[posicion + 1] if posicion + 1 < len(argv) else None
    return HOST_POR_DEFECTO


def _texto(decision):
    if isinstance(decision, (Bloquear, Preguntar)):
        return decision.motivo
    return decision.texto if isinstance(decision, Contexto) else None


def combinar(decisiones):
    textos = [texto for texto in map(_texto, decisiones) if texto is not None]
    for tipo in PRECEDENCIA:
        if any(isinstance(decision, tipo) for decision in decisiones):
            return tipo("\n\n".join(textos))
    return Permitir()


def _aislada(decidir, evento, al_fallar=None):
    try:
        return decidir(evento)
    except Exception as falla:
        if al_fallar is not None:
            try:
                al_fallar(falla)
            except Exception:
                pass
        return Permitir()


def por_ruta(evento, decidir, al_fallar=None):
    if len(evento.rutas) < 2:
        return decidir(evento)
    return combinar([_aislada(decidir, replace(evento, rutas=(ruta,)), al_fallar) for ruta in evento.rutas])


def temporal(entorno):
    if os.name == "nt":
        sistema = entorno.get("SYSTEMROOT") or entorno.get("WINDIR")
        return entorno.get("TEMP") or entorno.get("TMP") or (os.path.join(sistema, "temp") if sistema else None)
    return _temporal_posix(entorno)


def _temporal_posix(entorno):
    return entorno.get("TMPDIR") or "/tmp"


def _uid():
    return os.getuid()


def carpeta_scratch(entorno):
    if rutas.PLATAFORMA == "win32":
        carpeta = temporal(entorno)
        return os.path.join(carpeta, "claude") if carpeta else None
    carpeta = "/tmp" if rutas.PLATAFORMA == "darwin" else _temporal_posix(entorno)
    return posixpath.join(carpeta, "claude-%d" % _uid())


def id_valido(valor):
    return isinstance(valor, str) and ID_RE.fullmatch(valor) is not None


def clave_foto(ruta):
    import hashlib

    return hashlib.sha1(rutas.plegar(os.path.normcase(os.path.abspath(ruta))).encode("utf-8", "surrogatepass")).hexdigest()


def anotar_en_bitacora(carpeta, registro):
    linea = (json.dumps(registro, ensure_ascii=True) + "\n").encode("ascii")
    banderas = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0)
    descriptor = os.open(os.path.join(carpeta, BITACORA), banderas, 0o644)
    try:
        os.write(descriptor, linea)
    finally:
        os.close(descriptor)


def _cadena_valida(valor):
    if not isinstance(valor, str) or valor == "":
        return False
    try:
        valor.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _registro_valido(registro):
    if not isinstance(registro, dict):
        return False
    if registro.get("tipo") == "edicion":
        rutas = registro.get("rutas")
        return isinstance(rutas, list) and bool(rutas) and all(_cadena_valida(ruta) for ruta in rutas)
    if registro.get("tipo") == "shell":
        return _cadena_valida(registro.get("comando")) and registro.get("dialecto") in DIALECTOS
    return False


def leer_bitacora(carpeta):
    with open(os.path.join(carpeta, BITACORA), "rb") as f:
        crudo = f.read()
    registros, rotas = [], 0
    for linea in crudo.split(b"\n"):
        if not linea.strip():
            continue
        try:
            registro = json.loads(linea.decode("utf-8"))
        except ValueError:
            registro = None
        if _registro_valido(registro):
            registros.append(registro)
        else:
            rotas += 1
    return registros, rotas


def _fotos(carpeta):
    return [(encontrada.group(1), encontrada.group(2), os.path.join(carpeta, nombre)) for nombre in sorted(os.listdir(carpeta))
            for encontrada in [FOTO_RE.fullmatch(nombre)] if encontrada]


def _ruta_de_la_marca(marca, clave):
    try:
        with open(marca, encoding="utf-8") as f:
            ruta = f.read()
    except (OSError, ValueError):
        return None
    return ruta if ruta and os.path.isabs(ruta) and clave_foto(ruta) == clave else None


def archivos_de_la_bitacora(carpeta):
    faltas, registros, rotas, existe, leida = [], [], 0, True, False
    try:
        registros, rotas = leer_bitacora(carpeta)
        leida = True
    except FileNotFoundError:
        existe = False
    except OSError as error:
        faltas.append("no se pudo leer la bitácora: %r" % error)
    try:
        fotos = _fotos(carpeta)
    except FileNotFoundError:
        fotos = []
    except OSError as error:
        fotos = []
        faltas.append("no se pudo leer la carpeta de fotos: %r" % error)
    if not existe and fotos:
        faltas.append("la bitácora no está, aunque writer_guard sacó %d fotos de este writer" % len(fotos))
    if leida and not registros and not rotas:
        faltas.append("la bitácora está vacía")
    if rotas:
        faltas.append("la bitácora tiene %d líneas rotas" % rotas)
    archivos = []
    for registro in registros:
        for ruta in registro.get("rutas", ()):
            if ruta not in archivos:
                archivos.append(ruta)
    claves = {clave_foto(ruta) for ruta in archivos}
    recuperadas = perdidas = 0
    for clave, tipo, marca in fotos:
        if clave in claves:
            continue
        ruta = _ruta_de_la_marca(marca, clave) if tipo == "nuevo" else None
        if ruta is None:
            perdidas += 1
            continue
        archivos.append(ruta)
        claves.add(clave)
        recuperadas += 1
    if recuperadas:
        faltas.append("%d archivos nuevos no estaban en la bitácora y salen de su marca .nuevo" % recuperadas)
    if perdidas:
        faltas.append("%d archivos con foto no están en la bitácora y la compuerta no los puede medir" % perdidas)
    return archivos, faltas


def comandos_de_la_bitacora(carpeta):
    try:
        registros, _ = leer_bitacora(carpeta)
    except OSError:
        return None
    return [(registro["dialecto"], registro["comando"]) for registro in registros if registro["tipo"] == "shell"]


def decodificar(crudo):
    texto = crudo.decode("utf-16" if crudo[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", errors="replace")
    return texto[1:] if texto.startswith("﻿") else texto


def lineas(texto):
    partes = texto.split("\n")
    if partes and partes[-1] == "":
        partes.pop()
    return [(i + 1, t.rstrip("\r")) for i, t in enumerate(partes)]


def cargar_por_ruta(ruta, nombre):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def con_una_busqueda(funcion, *argumentos):
    global _BUSQUEDAS
    previas, _BUSQUEDAS = _BUSQUEDAS, {}
    try:
        return funcion(*argumentos)
    finally:
        _BUSQUEDAS = previas


def _clave_de_busqueda(entorno, cwd):
    try:
        clave = cwd, os.getcwd(), frozenset(entorno.items())
        hash(clave)
    except Exception:
        return None
    return clave


def buscar_instancia(entorno, cwd):
    import config_loader

    clave = None if _BUSQUEDAS is None else _clave_de_busqueda(entorno, cwd)
    if clave is None:
        return config_loader.buscar_instancia(entorno, cwd)
    if clave not in _BUSQUEDAS:
        _BUSQUEDAS[clave] = config_loader.buscar_instancia(entorno, cwd)
    return _BUSQUEDAS[clave]


def raiz_de_instancia(entorno, cwd):
    return buscar_instancia(entorno, cwd).raiz


def motivo_sin_instancia(entorno, cwd, si_no_hay):
    import config_loader

    ajena = buscar_instancia(entorno, cwd).sin_aceptar
    return si_no_hay if ajena is None else config_loader.lista_rota(entorno) or SIN_ACEPTAR % ajena


def _del_plugin(modulo, scripts):
    fuente, destino = getattr(modulo, "__file__", None), getattr(modulo, "__cached__", None)
    if not (isinstance(fuente, str) and isinstance(destino, str) and fuente.endswith(".py")):
        return None
    if not (os.path.isabs(fuente) and os.path.isabs(destino)):
        return None
    return (fuente, destino) if os.path.normcase(os.path.abspath(fuente)).startswith(scripts) else None


def _vigente(fuente, destino):
    try:
        estado = os.stat(fuente)
        with open(destino, "rb") as archivo:
            cabecera = archivo.read(CABECERA_DEL_BYTECODE)
    except OSError:
        return False
    marca = (int(estado.st_mtime) & 0xFFFFFFFF).to_bytes(4, "little") + (estado.st_size & 0xFFFFFFFF).to_bytes(4, "little")
    return cabecera == importlib.util.MAGIC_NUMBER + bytes(4) + marca


def _escribible(carpeta):
    sonda = os.path.join(carpeta, "sonda.%d" % os.getpid())
    try:
        os.makedirs(carpeta, exist_ok=True)
        os.close(os.open(sonda, os.O_WRONLY | os.O_CREAT | os.O_EXCL))
        os.remove(sonda)
    except OSError:
        return False
    return True


def _quitar_si_quedo_cortado(destino):
    import marshal

    try:
        with open(destino, "rb") as archivo:
            archivo.seek(CABECERA_DEL_BYTECODE)
            marshal.loads(archivo.read())
    except (EOFError, ValueError, TypeError):
        os.remove(destino)


def guardar_bytecode():
    if sys.flags.dont_write_bytecode:
        return
    try:
        scripts = os.path.normcase(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + os.sep
        pendientes = [par for par in (_del_plugin(modulo, scripts) for modulo in list(sys.modules.values()))
                      if par is not None and not _vigente(*par)]
        escribibles = {carpeta for carpeta in {os.path.dirname(destino) for _, destino in pendientes} if _escribible(carpeta)}
        pendientes = [(fuente, destino) for fuente, destino in pendientes if os.path.dirname(destino) in escribibles]
        if not pendientes:
            return
        import py_compile
    except Exception:
        return
    for fuente, destino in pendientes:
        try:
            py_compile.compile(fuente, cfile=destino, doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
            _quitar_si_quedo_cortado(destino)
        except Exception:
            pass


def correr_con_plazo(argumentos, plazo, **opciones):
    import subprocess
    import threading

    resultado = []

    def correr():
        try:
            resultado.append((True, subprocess.run(argumentos, timeout=plazo, **opciones)))
        except BaseException as falla:
            resultado.append((False, falla))

    hilo = threading.Thread(target=correr, daemon=True)
    hilo.start()
    hilo.join(plazo + MARGEN_DEL_PLAZO)
    if not resultado:
        raise subprocess.TimeoutExpired(argumentos, plazo)
    termino, valor = resultado[0]
    if termino:
        return valor
    raise valor


def correr_cli(main, nombre):
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    try:
        sys.exit(main())
    except Exception as exc:
        print("%s: error interno (%s)" % (nombre, exc), file=sys.stderr)
        sys.exit(2)


def callar_la_salida():
    with contextlib.suppress(OSError, ValueError, AttributeError):
        sys.stdout.flush()
        nada = os.open(os.devnull, os.O_WRONLY)
        os.dup2(nada, 1)
        os.close(nada)


@contextlib.contextmanager
def sin_lo_que_imprimen():
    previo = None
    try:
        sys.stdout.flush()
        previo, nada = os.dup(1), os.open(os.devnull, os.O_WRONLY)
        os.dup2(nada, 1)
        os.close(nada)
    except (OSError, ValueError, AttributeError):
        pass
    mudo = open(os.devnull, "w", encoding="utf-8", errors="replace")
    try:
        with contextlib.redirect_stdout(mudo):
            yield
    finally:
        with contextlib.suppress(Exception):
            mudo.close()
        if previo is not None:
            with contextlib.suppress(Exception):
                sys.__stdout__.flush()
            os.dup2(previo, 1)
            os.close(previo)


def correr_hook(manejador, entrada=None, salida=None, error=None, hook=None):
    try:
        return con_una_busqueda(_correr_hook, manejador, entrada, salida, error, hook)
    finally:
        if salida is None:
            callar_la_salida()
        guardar_bytecode()


def _correr_hook(manejador, entrada, salida, error, hook):
    entrada = entrada or sys.stdin.buffer
    salida = salida or sys.stdout
    error = error or sys.stderr
    leido = corrida = None
    try:
        leido = entrada.read()
        corrida = fallas.abrir_corrida(hook, leido) if hook else None
        with sin_lo_que_imprimen():
            codigo, texto, crudo = manejador(leido)
        if texto:
            salida.write(texto)
            salida.flush()
        if crudo:
            error.buffer.write(crudo)
            error.buffer.flush()
        return codigo
    except (Exception, SystemExit) as falla:
        if hook:
            fallas.anotar(hook, leido, falla)
        return 0
    finally:
        fallas.cerrar_corrida(corrida)
