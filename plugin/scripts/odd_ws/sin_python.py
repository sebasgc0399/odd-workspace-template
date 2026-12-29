import contextlib
import os
import subprocess
import time
import zlib

import config_loader
from odd_ws import archivos, capas, rutas
from odd_ws.comun import entorno_git

MARCA = "sin-python"
VISTA = capas.ESTADO + "/sin-python.vista"
CUANTOS = 20
MARGEN = 600
LAS_RAMAS = ("for-each-ref", "--format=%(if)%(HEAD)%(then)%(push:remotename)%(end)", "refs/heads")
SIN_LO_QUE_PONE_LA_PERSONA = ("-c", "core.quotepath=false", "-c", "diff.relative=false", "-c", "log.showRoot=true", "-c", "log.showSignature=false")
LOS_CAMBIOS = ("log", "--stdin", "--no-walk=unsorted", "--format=", "-c")
AVISO = "odd-ws estuvo sin correr desde el %s hasta el %s, y tus reglas no miraron lo que cambió en ese rato. Revísalo tú:%s\n%sSi vuelve a pasar, corre /odd-ws:doctor."
ANTES_DE_CADA_PUSH = "Antes de cada push se buscan claves en los commits hechos desde entonces. "
CON_CLAVE = "\n- En «%s», esos commits traen lo que no debe salir de tu máquina: %s. Si ya lo subiste, cambia esa clave: borrarla no la saca del historial."
SIN_LEER = "\n- No pude leer «%s»: mira tú qué cambió ahí."


def _lineas(entorno):
    try:
        return (config_loader.home_de(entorno) / ".odd-ws" / MARCA).read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        return []


def _horas(lineas, config):
    propias = [os.path.join(config_loader.canonica(ruta), "") for ruta in config_loader.carpetas_de(config)] if lineas and config else []
    suya = {}
    horas = []
    for linea in lineas:
        hora, _, carpeta = linea.partition("\t")
        if carpeta not in suya:
            suya[carpeta] = not (carpeta and propias) or os.path.join(config_loader.canonica(rutas.sin_prefijo_largo(carpeta)), "").startswith(tuple(propias))
        if hora.isdigit() and suya[carpeta]:
            horas.append(int(hora))
    return horas


def desde(config, entorno):
    return min(_horas(_lineas(entorno), config), default=None)


def _git(arbol, limite, *args, entrada=""):
    r = subprocess.run(["git", *SIN_LO_QUE_PONE_LA_PERSONA, *args], cwd=arbol, input=entrada.encode("ascii"), capture_output=True, env=entorno_git(),
                       timeout=max(0.1, limite - time.monotonic()))
    if r.returncode != 0 or args == LAS_RAMAS and r.stderr:
        raise OSError("git %s salió con %d en %s: %s" % (args[0], r.returncode, arbol, r.stderr.decode("utf-8", "replace").strip()[:200]))
    return r.stdout.decode("utf-8", "replace")


def _con_clave(arbol, limite, commits):
    import pre_commit

    hallados, por_leer = [], {}
    try:
        partes = _git(arbol, limite, *LOS_CAMBIOS, *pre_commit.LO_STAGEADO[2:], entrada="\n".join(commits)).split("\0") if commits else []
        for meta, ruta in zip(partes[0::2], partes[1::2]):
            campos = meta.split()[:-1]
            if pre_commit.es_secreto(ruta):
                hallados.append(ruta)
            elif campos[len(campos) // 2 - 1] != pre_commit.SUBMODULO:
                por_leer.setdefault(campos[-1], ruta)
        if por_leer:
            entorno = entorno_git()
            with pre_commit.Lector(arbol, entorno) as lector:
                for blob, tamano in pre_commit.tamanos(arbol, list(por_leer), entorno).items():
                    if time.monotonic() >= limite:
                        raise TimeoutError("no alcanzó el tiempo")
                    if pre_commit.revisar_blob(lector, blob, tamano).clave:
                        hallados.append(por_leer[blob])
    except Exception as error:
        return list(dict.fromkeys(hallados)), "%s: %s" % (type(error).__name__, error)
    return list(dict.fromkeys(hallados)), None


def por_subir(arbol, remoto, desde_, limite):
    try:
        remotos, de_la_rama = _git(arbol, limite, "remote").split(), _git(arbol, limite, *LAS_RAMAS).strip()
        remoto = (remoto or de_la_rama or _git(arbol, limite, "config", "--default", "", "--get", "remote.pushDefault").strip()
                  or (remotos[0] if len(remotos) == 1 else "origin"))
        commits = _git(arbol, limite, "rev-list", "--ignore-missing", "--since=%d" % desde_, "--branches", "--tags", "HEAD",
                       *(["--not", "--remotes=%s" % remoto] if remoto in remotos else [])).split()
    except Exception as error:
        return [], "%s: %s" % (type(error).__name__, error)
    return _con_clave(arbol, limite, commits)


def _algunos(que, todos):
    return "%s %s%s" % (que, ", ".join(todos[:CUANTOS]), " y %d más" % (len(todos) - CUANTOS) if len(todos) > CUANTOS else "")


def _lo_que_paso(arbol, inicio, fin, limite, vistos):
    nombre = os.path.basename(os.path.normpath(arbol))
    _git(arbol, limite, *LAS_RAMAS)
    commits = [linea.split(" ", 1) for linea in _git(arbol, limite, "log", "--ignore-missing", "--since=%d" % inicio, "--until=%d" % fin,
                                                     "--format=%H %h «%s»", "--branches", "HEAD").splitlines()]
    commits = [(commit, titulo) for commit, titulo in commits if commit not in vistos]
    vistos.update(commit for commit, _ in commits)
    raiz = os.path.join(arbol, _git(arbol, limite, "rev-parse", "--show-cdup").strip())
    cambiados = []
    for entrada in _git(arbol, limite, "status", "--porcelain=v1", "-z", "-uall", "--no-renames", "--", ".").split("\0"):
        ruta = os.path.join(raiz, entrada[3:])
        if entrada and os.path.isfile(ruta) and inicio <= os.path.getmtime(ruta) <= fin:
            cambiados.append(entrada[3:])
    partes = [_algunos(que, todos) for que, todos in (("commits", [titulo for _, titulo in commits]), ("sin commitear", cambiados)) if todos]
    hallados, falta = _con_clave(arbol, limite, [commit for commit, _ in commits])
    return (("\n- En «%s»: %s." % (nombre, "; ".join(partes)) if partes else "") + (CON_CLAVE % (nombre, ", ".join(hallados)) if hallados else "")
            + (SIN_LEER % nombre if falta else ""))


def aviso(config, entorno, limite, marcar):
    lineas, vista = _lineas(entorno), os.path.join(config["raiz"], *VISTA.split("/"))
    primera = zlib.crc32(lineas[0].encode("utf-8", "replace")) if lineas else 0
    try:
        with open(vista, encoding="ascii") as archivo:
            ya, cual = map(int, archivo.read().split())
    except (OSError, ValueError):
        ya = cual = 0
    horas = _horas(lineas[ya if cual == primera else 0:], config)
    if not horas:
        return None
    inicio, fin = min(horas), max(horas) + MARGEN
    texto, vistos = "", set()
    for arbol in dict.fromkeys(config_loader.carpetas_de(config)):
        try:
            texto += _lo_que_paso(arbol, inicio, fin, limite, vistos)
        except Exception:
            texto += SIN_LEER % os.path.basename(os.path.normpath(arbol)) if arbol != config["raiz"] or config_loader.raiz_principal(arbol) else ""
    if marcar:
        with contextlib.suppress(OSError):
            os.makedirs(os.path.dirname(vista), exist_ok=True)
            archivos.reemplazar(vista, b"%d %d" % (len(lineas), primera))
    del_push = "" if config_loader.hook_apagado(config["raiz"], "guard_comandos") else ANTES_DE_CADA_PUSH
    return AVISO % (*(time.strftime("%d/%m a las %H:%M", time.localtime(hora)) for hora in (inicio, max(horas))), texto, del_push) if texto else None
