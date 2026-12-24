import collections
import json
import os
import subprocess
import time

from odd_ws import archivos
from odd_ws import calibracion
from odd_ws import capas as convencion
from odd_ws.comun import clave_foto, decodificar, entorno_git

TOPE_BYTES = 10 * 1024 * 1024
TIMEOUT_GIT = 10
IGNORAR_TODO = b"*\n"
EVENTOS = ("bloqueo", "aviso", "corregido")
EDICION = "edicion"
DESDE_LA_VERSION = "0.49.0"


def _ruta(raiz, relativa):
    return os.path.join(str(raiz), *relativa.split("/"))


def _id_de(hallazgo):
    id_ = hallazgo.get("id")
    return id_ if isinstance(id_, str) and id_ else None


def lineas(clave, capa, repo, relativa, host, hallazgos, previos, completa, momento=None):
    base = {"momento": momento or time.strftime("%Y-%m-%dT%H:%M:%S"), "clave": "%s/%s" % clave, "capa": capa,
            "repo": repo, "ruta": relativa, "host": host}
    cuenta = collections.Counter()
    for hallazgo in hallazgos:
        id_ = _id_de(hallazgo)
        if id_ is None:
            continue
        if hallazgo.get("modo") == "bloqueo":
            cuenta[(id_, "bloqueo", "")] += 1
        else:
            aviso_por = hallazgo.get(calibracion.CLAVE)
            motivo = aviso_por.get("motivo") if isinstance(aviso_por, dict) else None
            cuenta[(id_, "aviso", motivo if isinstance(motivo, str) else "")] += 1
    salida = [dict(base, id=id_, evento=evento, n=n, **({"motivo": motivo} if motivo else {}))
              for (id_, evento, motivo), n in sorted(cuenta.items())]
    actuales = sorted({id_ for id_, _, _ in cuenta})
    salida += [dict(base, id=id_, evento="corregido") for id_ in previos if id_ not in actuales]
    if completa:
        salida.append(dict(base, evento=EDICION, n=len(actuales)))
    return salida, actuales


def archivo_de_ultimos(raiz, sesion, agente, ruta):
    return os.path.join(_ruta(raiz, convencion.ULTIMOS_DISPAROS), sesion, agente, clave_foto(ruta) + ".json")


def leer_ultimos(archivo):
    try:
        with open(archivo, "rb") as entrada:
            datos = json.loads(decodificar(entrada.read()))
    except (OSError, ValueError):
        return None, []
    if not isinstance(datos, dict) or not isinstance(datos.get("revision"), str) or not isinstance(datos.get("ids"), list):
        return None, []
    return datos["revision"], sorted({id_ for id_ in datos["ids"] if isinstance(id_, str) and id_})


def guardar_ultimos(archivo, revision, ids):
    if ids:
        os.makedirs(os.path.dirname(archivo), exist_ok=True)
        archivos.reemplazar(archivo, json.dumps({"revision": revision, "ids": ids}, ensure_ascii=True).encode("ascii"))
    else:
        try:
            os.remove(archivo)
        except FileNotFoundError:
            pass


def _carpeta(raiz):
    carpeta = _ruta(raiz, convencion.MEDICION)
    os.makedirs(carpeta, exist_ok=True)
    try:
        with open(os.path.join(carpeta, ".gitignore"), "xb") as ignorar:
            ignorar.write(IGNORAR_TODO)
    except FileExistsError:
        pass


def agregar(raiz, nuevas):
    if not nuevas:
        return
    _carpeta(raiz)
    ruta = _ruta(raiz, convencion.DISPAROS)
    try:
        if os.path.getsize(ruta) >= TOPE_BYTES:
            os.replace(ruta, _ruta(raiz, convencion.DISPAROS_ANTERIORES))
    except OSError:
        pass
    datos = b"".join((json.dumps(linea, ensure_ascii=True) + "\n").encode("ascii") for linea in nuevas)
    descriptor = os.open(ruta, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o644)
    try:
        os.write(descriptor, datos)
    finally:
        os.close(descriptor)


def _valida(linea):
    return (isinstance(linea, dict) and linea.get("evento") in EVENTOS and all(
        isinstance(linea.get(clave), str) and linea[clave] for clave in ("id", "capa", "momento")))


def _edicion_valida(linea):
    if not isinstance(linea, dict) or linea.get("evento") != EDICION:
        return False
    n = linea.get("n")
    return (isinstance(n, int) and not isinstance(n, bool) and n >= 0
            and all(isinstance(linea.get(clave), str) and linea[clave] for clave in ("capa", "momento")))


def _todas(raiz):
    for relativa in (convencion.DISPAROS_ANTERIORES, convencion.DISPAROS):
        try:
            with open(_ruta(raiz, relativa), "rb") as entrada:
                crudo = entrada.read()
        except FileNotFoundError:
            continue
        for texto in decodificar(crudo).splitlines():
            try:
                yield json.loads(texto)
            except ValueError:
                continue


def leer(raiz):
    return (linea for linea in _todas(raiz) if _valida(linea))


def leer_ediciones(raiz):
    return (linea for linea in _todas(raiz) if _edicion_valida(linea))


def disputas_de_la_historia(raiz):
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=off", "log", "--diff-filter=A", "--name-only", "--format=", "--",
                            calibracion.DISPUTAS + "/"], cwd=str(raiz), env=entorno_git(), capture_output=True, timeout=TIMEOUT_GIT)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    cuenta = collections.Counter()
    for linea in decodificar(r.stdout).splitlines():
        base, extension = os.path.splitext(linea.rsplit("/", 1)[-1])
        if base and extension.lower() == ".md":
            cuenta[base.upper()] += 1
    return cuenta


def _n(linea):
    n = linea.get("n", 1)
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 1


def existe(raiz):
    return any(os.path.isfile(_ruta(raiz, relativa)) for relativa in (convencion.DISPAROS_ANTERIORES, convencion.DISPAROS))


def cuentas(raiz):
    por_regla = collections.defaultdict(lambda: {"bloqueo": 0, "aviso": 0, "corregido": 0, "motivos": collections.Counter()})
    desde = None
    for linea in leer(raiz):
        cuenta = por_regla[(linea["capa"], linea["id"])]
        cuenta[linea["evento"]] += _n(linea) if linea["evento"] != "corregido" else 1
        motivo = linea.get("motivo")
        if linea["evento"] == "aviso" and isinstance(motivo, str) and motivo:
            cuenta["motivos"][motivo] += _n(linea)
        desde = linea["momento"] if desde is None else min(desde, linea["momento"])
    return por_regla, desde


def ediciones(raiz):
    por_capa = collections.defaultdict(lambda: {"verificadas": 0, "limpias": 0})
    desde = None
    for linea in leer_ediciones(raiz):
        cuenta = por_capa[linea["capa"]]
        cuenta["verificadas"] += 1
        if linea["n"] == 0:
            cuenta["limpias"] += 1
        desde = linea["momento"] if desde is None else min(desde, linea["momento"])
    return por_capa, desde


def resumen(raiz):
    por_regla, desde = cuentas(raiz)
    por_capa, desde_las_ediciones = ediciones(raiz)
    salida = _de_cada_regla(raiz, por_regla, desde)
    if por_regla or por_capa:
        salida += _de_cada_capa(por_capa, desde_las_ediciones)
    return salida


def en_corto(raiz):
    por_capa, desde = ediciones(raiz)
    miradas = sum(cuenta["verificadas"] for cuenta in por_capa.values())
    if not miradas:
        return []
    malas = miradas - sum(cuenta["limpias"] for cuenta in por_capa.values())
    reglas = ", ".join(sorted({id_ for _, id_ in cuentas(raiz)[0]}))
    cierre = ("ninguna incumplió una regla. Cuántos errores evitó el agente por leerlas antes no se puede contar." if not malas else
              "%d %s una regla (%s). El agente lo supo en el momento." % (malas, "incumplió" if malas == 1 else "incumplieron", reglas))
    return ["En corto: desde el %s los chequeos miraron %d %s y %s" % (desde[:10], miradas, "edición" if miradas == 1 else "ediciones", cierre)]


def _de_cada_capa(por_capa, desde):
    if not por_capa:
        return ["sin ediciones verificadas anotadas en %s: se anotan desde la %s" % (convencion.DISPAROS, DESDE_LA_VERSION)]
    salida = ["ediciones verificadas de cada capa desde %s (%s):" % (desde, convencion.DISPAROS)]
    salida += ["%s verificadas=%d limpias=%d" % (capa, cuenta["verificadas"], cuenta["limpias"]) for capa, cuenta in sorted(por_capa.items())]
    return salida


def _de_cada_regla(raiz, por_regla, desde):
    if not por_regla:
        return ["sin disparos anotados en %s" % convencion.DISPAROS]
    historia = disputas_de_la_historia(raiz)
    try:
        abiertas = calibracion.disputas(raiz)
    except OSError:
        abiertas = frozenset()
    salida = ["disparos de cada regla desde %s (%s):" % (desde, convencion.DISPAROS)]
    for (capa, id_), cuenta in sorted(por_regla.items()):
        motivos = ", ".join("%s %d" % par for par in sorted(cuenta["motivos"].items()))
        disputas = "?" if historia is None else str(historia.get(id_.upper(), 0))
        salida.append("%s %s bloqueos=%d avisos=%d%s corregidos=%d disputas=%s%s" % (
            capa, id_, cuenta["bloqueo"], cuenta["aviso"], " (%s)" % motivos if motivos else "", cuenta["corregido"],
            disputas, " (abierta)" if id_.upper() in abiertas else ""))
    if historia is None:
        salida.append("disputas=?: no se pudo leer la historia de git de %s" % calibracion.DISPUTAS)
    return salida
